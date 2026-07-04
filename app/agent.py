# ruff: noqa
import re
import json
import logging
from pydantic import BaseModel, Field
from google.adk.agents import Agent, LlmAgent
from google.adk.workflow import Workflow, node, FunctionNode, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.tools import AgentTool, ToolContext
from google.adk.apps import App
from google.genai import types
from google.adk.models import Gemini
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from app.config import config

# Setup Audit Logger
logger = logging.getLogger("audit_logger")
logger.setLevel(logging.INFO)

def log_audit(event_type: str, details: dict, severity: str = "INFO"):
    log_data = {
        "severity": severity,
        "event_type": event_type,
        "details": details
    }
    print(f"AUDIT_LOG: {json.dumps(log_data)}")

# Helpers for inputs
def get_text_from_input(node_input) -> str:
    if isinstance(node_input, str):
        return node_input
    if hasattr(node_input, "parts") and node_input.parts:
        for part in node_input.parts:
            if hasattr(part, "text") and part.text:
                return part.text
    if isinstance(node_input, dict) and "text" in node_input:
        return node_input["text"]
    return str(node_input)

# PII Scrubbing Configuration
# Aadhaar: 12 digits, optional spaces/hyphens
AADHAAR_REGEX = re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b')
# Phone: 10 digits
PHONE_REGEX = re.compile(r'\b\d{10}\b')

def scrub_pii(text: str) -> tuple[str, bool]:
    scrubbed = text
    modified = False
    if AADHAAR_REGEX.search(scrubbed):
        scrubbed = AADHAAR_REGEX.sub("[AADHAAR REDACTED]", scrubbed)
        modified = True
    if PHONE_REGEX.search(scrubbed):
        scrubbed = PHONE_REGEX.sub("[PHONE REDACTED]", scrubbed)
        modified = True
    return scrubbed, modified

# Prompt Injection Check
INJECTION_KEYWORDS = [
    "ignore previous instructions", "override instructions",
    "system prompt", "ignore instructions", "bypass security"
]

def check_injection(text: str) -> bool:
    text_lower = text.lower()
    return any(kw in text_lower for kw in INJECTION_KEYWORDS)

# Domain Specific Rule: Medical Advice Filter
MEDICAL_KEYWORDS = ["മരുന്ന്", "രോഗം", "പ്രതിവിധി", "medicine", "prescription", "diagnose", "treatment for", "cure for"]

def check_medical_advice(text: str) -> bool:
    text_lower = text.lower()
    return any(kw in text_lower for kw in MEDICAL_KEYWORDS)

# 1. Security Checkpoint Function Node
def security_checkpoint(ctx: Context, node_input) -> Event:
    text = get_text_from_input(node_input)
    
    # Check injection
    if check_injection(text):
        log_audit("prompt_injection_detected", {"input": text}, "CRITICAL")
        return Event(output=text, route="SECURITY_EVENT")
        
    # Check medical advice request (domain specific rule)
    if check_medical_advice(text):
        log_audit("medical_advice_requested", {"input": text}, "WARNING")
        return Event(output="medical_advice_blocked", route="SECURITY_EVENT")
    
    # Scrub PII
    scrubbed, was_scrubbed = scrub_pii(text)
    if was_scrubbed:
        log_audit("pii_scrubbed", {"original": text, "scrubbed": scrubbed}, "WARNING")
    else:
        log_audit("input_passed", {"length": len(text)}, "INFO")
        
    return Event(output=scrubbed, state={"clean_input": scrubbed})

# 2. Handle Security Violation Node
def handle_security_violation(node_input: str) -> str:
    if node_input == "medical_advice_blocked":
        return "ഈ സിസ്റ്റം സർക്കാർ ആരോഗ്യ പദ്ധതികൾക്കും ആശുപത്രി വിവരങ്ങൾക്കും മാത്രമുള്ളതാണ്. വൈദ്യസഹായത്തിനോ മരുന്നിനോ ദയവായി ഒരു ഡോക്ടറെ സമീപിക്കുക. (This system is only for government health schemes and hospital queries. Please consult a doctor for medical advice or prescriptions.)"
    return "സുരക്ഷാ കാരണങ്ങളാൽ നിങ്ങളുടെ സന്ദേശം നിരസിക്കപ്പെട്ടിരിക്കുന്നു. ദയവായി ശരിയായ വിവരങ്ങൾ നൽകുക. (Your message was blocked for security reasons. Please provide valid input.)"

# MCP Connection Configuration
mcp_connection = StdioConnectionParams(
    server_params=StdioServerParameters(
        command="uv",
        args=["run", "python", "-m", "app.mcp_server"]
    )
)

# Specialized LlmAgents with MCP Toolsets
scheme_navigator = Agent(
    name="scheme_navigator",
    model=Gemini(model=config.model),
    instruction="""You are a welfare and health scheme expert for Kerala government health initiatives.
    Your job is to explain the rules, eligibility criteria, and details of schemes like:
    - Karunya Benevolent Fund (KBF): Provides financial aid for poor families (treatment of cancer, heart, kidney, etc. up to 3 Lakhs).
    - Ayushman Bharat (PM-JAY): Provides health cover up to 5 Lakhs per family per year for secondary/tertiary care.
    Always answer in Malayalam. Be extremely empathetic and clear. Use simple terms.
    Use the query_schemes and calculate_eligibility tools to get facts and check criteria before answering.
    If the user wants to apply, tell them they can do so through the main navigator.""",
    description="Answers questions and explains rules about government health schemes in Kerala (Karunya, Ayushman Bharat, etc.). Answer in Malayalam.",
    tools=[
        McpToolset(
            connection_params=mcp_connection,
            tool_filter=["query_schemes", "calculate_eligibility"]
        )
    ]
)

hospital_finder = Agent(
    name="hospital_finder",
    model=Gemini(model=config.model),
    instruction="""You are a healthcare facility finder for Kerala.
    Your job is to help users find the nearest Public Health Center (PHC), Community Health Center (CHC), or empaneled hospitals.
    Always respond in Malayalam.
    Use the search_hospitals tool to locate facilities and identify which schemes they support.
    Provide instructions on how to reach there or contact them if you know.""",
    description="Finds hospitals, PHCs, or CHCs in Kerala, and identifies which schemes they support. Answer in Malayalam.",
    tools=[
        McpToolset(
            connection_params=mcp_connection,
            tool_filter=["search_hospitals"]
        )
    ]
)

# Application Initiation Tool
async def start_application(scheme_name: str, applicant_name: str, tool_context: ToolContext) -> str:
    """Starts the application process for a health scheme.

    Args:
        scheme_name: The name of the scheme (e.g. 'Karunya' or 'Ayushman Bharat').
        applicant_name: The name of the person applying.
    """
    tool_context.state["applying_for"] = scheme_name
    tool_context.state["applicant_name"] = applicant_name
    tool_context.state["application_status"] = "pending_details"
    return f"അപേക്ഷാ പ്രക്രിയ ആരംഭിച്ചു. അപേക്ഷകൻ: {applicant_name}. സ്കീം: {scheme_name}."

# Orchestrator Schemas
class OrchestratorResponse(BaseModel):
    response: str = Field(description="The natural Malayalam response to show to the user")
    intent: str = Field(description="The classified user intent: 'query_schemes', 'find_hospitals', 'apply_scheme', or 'general'")

orchestrator = Agent(
    name="orchestrator",
    model=Gemini(model=config.model),
    instruction="""You are the main Kerala Rural Health & Government Scheme Navigator.
    Always communicate in Malayalam.
    Your goal is to help elderly people, daily wage workers, and rural households.
    
    You have access to two specialized agents:
    1. scheme_navigator: For complex questions about scheme eligibility, rules, and benefits.
    2. hospital_finder: For locating hospitals, PHCs, or CHCs that support these schemes.
    
    If the user wants to apply for a scheme, invoke the `start_application` tool with the scheme name and the applicant's name.
    
    Classify the user intent into one of: 'query_schemes', 'find_hospitals', 'apply_scheme', or 'general'.
    Provide a friendly, helpful natural Malayalam response.
    """,
    tools=[
        AgentTool(scheme_navigator),
        AgentTool(hospital_finder),
        start_application
    ],
    output_schema=OrchestratorResponse,
)

# 3. Router Node after Orchestrator
def route_after_orchestrator(ctx: Context, node_input) -> Event:
    data = node_input or {}
    response = data.get("response", "")
    intent = data.get("intent", "general")
    
    applying_for = ctx.state.get("applying_for")
    application_status = ctx.state.get("application_status")
    
    if applying_for and application_status == "pending_details":
        return Event(output=response, route="apply")
    return Event(output=response, route="respond")

# 4. Application Processing Node (HITL)
async def application_processor(ctx: Context, node_input: str):
    applying_for = ctx.state.get("applying_for")
    applicant_name = ctx.state.get("applicant_name")
    
    if not ctx.resume_inputs or "confirm_submit" not in ctx.resume_inputs:
        msg = f"നിങ്ങൾ {applying_for} പദ്ധതിയതിക്കായി അപേക്ഷിക്കാൻ താല്പര്യപ്പെടുന്നു. അപേക്ഷകൻ: {applicant_name}. ഇത് സമർപ്പിക്കാൻ ഉറപ്പാണോ? ദയവായി 'yes' അല്ലെങ്കിൽ 'no' എന്ന് ടൈപ്പ് ചെയ്യുക."
        yield RequestInput(interrupt_id="confirm_submit", message=msg)
        return
        
    user_confirm = ctx.resume_inputs["confirm_submit"].strip().lower()
    
    if "yes" in user_confirm or "ശരി" in user_confirm:
        ctx.state["application_status"] = "submitted"
        result_msg = f"നിങ്ങളുടെ അപേക്ഷ വിജയകരമായി സമർപ്പിച്ചു! സ്കീം: {applying_for}. അപേക്ഷകൻ: {applicant_name}. കൂടുതൽ വിവരങ്ങൾക്ക് അടുത്തുതന്നെ ബന്ധപ്പെടാം."
        log_audit("application_submitted", {"scheme": applying_for, "applicant": applicant_name}, "INFO")
    else:
        ctx.state["application_status"] = "cancelled"
        result_msg = f"അപേക്ഷ റദ്ദാക്കിയിരിക്കുന്നു. എന്തെങ്കിലും ആവശ്യമുണ്ടെങ്കിൽ വീണ്ടും ബന്ധപ്പെടുക."
        log_audit("application_cancelled", {"scheme": applying_for, "applicant": applicant_name}, "INFO")
        
    ctx.state["applying_for"] = None
    ctx.state["applicant_name"] = None
    
    yield Event(output=result_msg)

# 5. Final Output Node (formatting for Web UI)
def final_output(node_input: str):
    text = str(node_input)
    yield Event(content=types.Content(role="model", parts=[types.Part.from_text(text=text)]))
    yield Event(output=text)

# Define Workflow Graph
agent = Workflow(
    name="kerala_health_navigator",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {
            "SECURITY_EVENT": handle_security_violation,
            "__DEFAULT__": orchestrator
        }),
        (orchestrator, route_after_orchestrator),
        (route_after_orchestrator, {
            "apply": application_processor,
            "respond": final_output
        }),
        (application_processor, final_output),
        (handle_security_violation, final_output)
    ],
    rerun_on_resume=True
)

root_agent = agent
app = App(
    root_agent=root_agent,
    name="app",
)

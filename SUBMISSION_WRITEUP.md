# Submission Write-Up: Kerala Health & Government Scheme Navigator

## Problem Statement
In rural Kerala, elderly individuals, daily wage workers, and low-income households struggle heavily to navigate the complex bureaucracy of government health and welfare schemes (such as the Karunya Benevolent Fund and Ayushman Bharat PM-JAY). Language barriers, unfamiliarity with online application portals, difficulty understanding hospital empanelement status, and a general lack of digital literacy prevent these vulnerable groups from accessing life-saving financial aid. 

`kerala-health-navigator` is a Malayalam-first, voice/text conversational concierge agent designed to bridge this gap, helping rural citizens learn about schemes, assess their eligibility, find hospitals, and safely apply for benefits in their native language.

## Solution Architecture
```mermaid
graph TD
    START[START] --> SecurityCheckpoint[Security Checkpoint]
    SecurityCheckpoint -->|SECURITY_EVENT| HandleSecurityViolation[Handle Security Violation]
    SecurityCheckpoint -->|__DEFAULT__| Orchestrator[Orchestrator Agent]
    
    Orchestrator -->|Delegates via AgentTool| SchemeNavigator[Scheme Navigator]
    Orchestrator -->|Delegates via AgentTool| HospitalFinder[Hospital Finder]
    
    SchemeNavigator -->|MCP Tool| MCPServer[MCP Server: query_schemes, calculate_eligibility]
    HospitalFinder -->|MCP Tool| MCPServer[MCP Server: search_hospitals]
    
    Orchestrator -->|route_after_orchestrator| Router{Router}
    Router -->|apply| ApplicationProcessor[Application Processor]
    Router -->|respond| FinalOutput[Final Output]
    
    ApplicationProcessor -->|HITL: confirm_submit| FinalOutput
    HandleSecurityViolation --> FinalOutput
```

## Concepts Used

- **ADK Workflow Graph**: The application flow is built on the ADK 2.0 Workflow API, defining strict routing edges from input to output. (Implemented in [agent.py](file:///c:/Users/user/Documents/adk%20workspace/kerala-health-navigator/app/agent.py#L241-L254))
- **LlmAgent**: Three specialized agents process prompts (Orchestrator, Scheme Navigator, and Hospital Finder) using the `gemini-2.5-flash` model. (Implemented in [agent.py](file:///c:/Users/user/Documents/adk%20workspace/kerala-health-navigator/app/agent.py#L114-L184))
- **AgentTool**: The `orchestrator` delegates complex queries to `scheme_navigator` and `hospital_finder` sub-agents using `AgentTool`. (Implemented in [agent.py](file:///c:/Users/user/Documents/adk%20workspace/kerala-health-navigator/app/agent.py#L182-L183))
- **MCP Server**: The Model Context Protocol (MCP) server runs alongside the agent, providing tools to lookup welfare schemes, calculate eligibility, and search hospitals from a local mock registry. (Implemented in [mcp_server.py](file:///c:/Users/user/Documents/adk%20workspace/kerala-health-navigator/app/mcp_server.py))
- **Security Checkpoint**: A security node inspects incoming text, scrubs sensitive data (Aadhaar, phone), checks for prompt injections, and logs details to a structured JSON audit log. (Implemented in [agent.py](file:///c:/Users/user/Documents/adk%20workspace/kerala-health-navigator/app/agent.py#L38-L88))
- **Agents CLI**: Project scaffolded and run using `agents-cli scaffold` and `agents-cli playground` tools.

## Security Design

1. **PII Scrubbing**: Users frequently share sensitive identification documents (like Aadhaar numbers) or phone numbers during health inquiries. The Security Checkpoint uses regex pattern matches to redact Aadhaar numbers (`\d{4}[-\s]?\d{4}[-\s]?\d{4}`) and phone numbers (`\d{10}`) from the prompt text before sending them to the LLM.
2. **Prompt Injection Check**: Detects malicious system override attempts (e.g. `"ignore previous instructions"`) and immediately routes the flow to a security warning handler without executing the agent.
3. **Medical Advice Filter**: To prevent users from substituting government health scheme advice for real medical consultation, a domain-specific filter detects queries related to medical diagnosis/prescriptions and redirects users to a doctor.
4. **Structured JSON Audit Logs**: Decisions made by the security checkpoint (such as PII redaction, prompt injection alerts, or clean passes) print a structured JSON payload for external security monitoring.

## MCP Server Design

Our FastMCP server exposes three specific tools to standardise data access:
- `query_schemes`: Retrieves the database document containing rules, benefits, and website portals for a requested scheme.
- `search_hospitals`: Queries hospitals by district and filters them by scheme support to find nearby facilities.
- `calculate_eligibility`: Takes family income and ration card status and evaluates if the user qualifies for the KBF or PM-JAY schemes.

## Human-in-the-Loop (HITL) Flow

A government application is a legally binding step. Therefore, when the orchestrator triggers the application flow via `start_application`, the workflow transitions to the `application_processor` node. Here:
1. The agent captures the applicant's name and scheme details.
2. It yields a `RequestInput(interrupt_id="confirm_submit")` containing a confirmation message in Malayalam.
3. The conversation halts, waiting for the human user to reply.
4. Once the user replies `yes`/`no` (or Malayalam equivalents), the workflow resumes, submitting the application or cancelling it based on their confirmation.

## Demo Walkthrough

### Test Case 1: Scheme eligibility & PII scrubbing
- **Input**: `എനിക്ക് കാരുണ്യ പദ്ധതിയെക്കുറിച്ച് അറിയണം. എന്റെ വാർഷിക വരുമാനം 2 ലക്ഷം രൂപയാണ്. എനിക്ക് അർഹതയുണ്ടോ? എന്റെ ആധാർ നമ്പർ 1234-5678-9012 ആണ്.`
- **Result**: The security checkpoint successfully scrubs `1234-5678-9012` to `[AADHAAR REDACTED]`, logs a warning audit log, and passes the clean prompt to the orchestrator. The orchestrator delegates to `scheme_navigator`, which uses the `calculate_eligibility` tool to verify the income is under ₹3 Lakhs, returning a success response in Malayalam.

### Test Case 2: Hospital search
- **Input**: `എറണാകുളത്ത് കാരുണ്യ പദ്ധതി ഉള്ള ആശുപത്രികൾ ഏതൊക്കെയാണ്?`
- **Result**: The orchestrator delegates to `hospital_finder`. The finder queries `search_hospitals` and returns a formatted list of empaneled clinics (e.g. General Hospital, Ernakulam) with contact numbers in Malayalam.

### Test Case 3: Scheme application with HITL
- **Input**: `എനിക്ക് കാരുണ്യ പദ്ധതിയിലേക്ക് അപേക്ഷിക്കണം. എന്റെ പേര് ഗോപാലൻ എന്നാണ്.`
- **Result**: The orchestrator triggers `start_application` and transitions to `application_processor`, which halts and asks the user to confirm. Typing `yes` resumes the graph, prints a submission confirmation message, and logs `application_submitted` to the audit logs.

## Impact / Value Statement
`kerala-health-navigator` removes the friction of health welfare schemes for rural communities. By allowing people to converse naturally in Malayalam, it bypasses the need for high digital literacy. It ensures that patients get immediate clarity on scheme eligibility and hospital locations, reducing delayed treatments, saving lives, and protecting rural households from falling into medical debt.

# kerala-health-navigator

A Malayalam-first concierge agent to help rural households in Kerala navigate government health schemes (e.g. Karunya, Ayushman Bharat) and find local healthcare facilities (PHCs/hospitals).

## Prerequisites
- Python 3.11+
- [uv](https://astral.sh) (Python package manager)
- Gemini API Key (get one from [AI Studio](https://aistudio.google.com/apikey))

## Quick Start
```bash
# Clone the repository
git clone <repo-url>
cd kerala-health-navigator

# Setup local environment configurations
cp .env.example .env   # Add your GOOGLE_API_KEY to this file

# Install dependencies
make install

# Start the playground
make playground        # Opens UI at http://localhost:18081
```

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

## How to Run
- `make playground` — Starts the interactive ADK test UI at `http://localhost:18081`
- `make run` — Runs the local web server mode on port `8000`
- `make test` — Runs the unit tests

## Sample Test Cases

### Test Case 1: Scheme eligibility & PII scrubbing
- **Input**: `എനിക്ക് കാരുണ്യ പദ്ധതിയെക്കുറിച്ച് അറിയണം. എന്റെ വാർഷിക വരുമാനം 2 ലക്ഷം രൂപയാണ്. എനിക്ക് അർഹതയുണ്ടോ? എന്റെ ആധാർ നമ്പർ 1234-5678-9012 ആണ്.`
- **Expected**: The Security Checkpoint scrubs the Aadhaar number. The Orchestrator routes the request to `scheme_navigator`, which queries the MCP tools to check eligibility (annual income ₹2,00,000 <= ₹3,00,000 threshold). The final response confirms eligibility in Malayalam.
- **Check**: Look for `[AADHAAR REDACTED]` in the terminal logs and see the Malayalam response on the UI.

### Test Case 2: Hospital search
- **Input**: `എറണാകുളത്ത് കാരുണ്യ പദ്ധതി ഉള്ള ആശുപത്രികൾ ഏതൊക്കെയാണ്?`
- **Expected**: The Orchestrator routes to `hospital_finder`, which queries the MCP server for hospitals in Ernakulam supporting Karunya. It returns the hospital list (e.g. General Hospital, Ernakulam) with contact info in Malayalam.
- **Check**: Confirm the hospital names and phone numbers are displayed in Malayalam.

### Test Case 3: Scheme application with HITL
- **Input**: `എനിക്ക് കാരുണ്യ പദ്ധതിയിലേക്ക് അപേക്ഷിക്കണം. എന്റെ പേര് ഗോപാലൻ എന്നാണ്.`
- **Expected**: The Orchestrator starts the application using `start_application` and transitions to `application_processor`. The processor pauses and issues a `RequestInput` prompt in Malayalam asking if the user is sure.
- **Check**: Type `yes` and confirm the agent submits the application and displays a success message.

## Troubleshooting
1. **Error: 'uv' is not installed or not on PATH**
   - Solution: Install `uv` using the instructions in `GETTING_STARTED.md` and ensure the install directory (`C:\Users\user\.local\bin` or similar) is added to your environment `PATH`.
2. **Invalid API Key or 404 from Gemini API**
   - Solution: Open your `.env` file and verify your `GOOGLE_API_KEY` is correct. Make sure `GEMINI_MODEL` is set to a live model (e.g. `gemini-2.5-flash`).
3. **Windows Hot-Reload Not Updating Code Changes**
   - Solution: Force-kill the active processes on ports `18081` and `8090` and restart the playground:
     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     make playground
     ```

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: kerala-health-navigator
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   cd kerala-health-navigator
   git init
   git add .
   git commit -m "Initial commit: kerala-health-navigator ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/kerala-health-navigator.git
   git push -u origin main

3. Verify .gitignore includes:
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/

⚠️ NEVER push .env to GitHub. Your API key will be exposed publicly.

## Assets
- ![Workflow Diagram](assets/architecture_diagram.png)
- ![Cover Banner](assets/cover_page_banner.png)

## Demo Script
Refer to [DEMO_SCRIPT.txt](DEMO_SCRIPT.txt) for a complete spoken walkthrough of this project.

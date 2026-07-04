import logging
from mcp.server.fastmcp import FastMCP

# Setup basic logging to stderr to avoid breaking stdio communication
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp_server")

# Initialize FastMCP Server
mcp = FastMCP("Kerala Health Navigator MCP Server")

# Mock Database
SCHEMES_DB = {
    "karunya": {
        "name": "Karunya Benevolent Fund (KBF)",
        "malayalam_name": "കാരുണ്യ ബെനവലന്റ് ഫണ്ട്",
        "description": "Financial assistance to poor families for treatments of major illnesses like cancer, kidney disease, and heart ailments.",
        "benefits": "Provides up to ₹3,00,000 for critical care surgeries and treatments.",
        "eligibility": "Annual family income must be below ₹3,00,000. Priority given to BPL and marginalized households.",
        "requirements": "Income Certificate, Aadhaar Card, Ration Card, Medical Certificate from Government Hospital."
    },
    "ayushman": {
        "name": "Ayushman Bharat PM-JAY",
        "malayalam_name": "ആയുഷ്മാൻ ഭാരത് (PM-JAY)",
        "description": "National health insurance scheme covering secondary and tertiary healthcare.",
        "benefits": "Provides health cover of up to ₹5,00,000 per family per year.",
        "eligibility": "Families listed in the Socio-Economic Caste Census (SECC) or having PM-JAY letter/card.",
        "requirements": "Aadhaar Card, PM-JAY Letter/Card, Ration Card."
    }
}

HOSPITALS_DB = [
    {
        "name": "General Hospital, Ernakulam",
        "district": "Ernakulam",
        "type": "General Hospital",
        "contact": "0484-2361251",
        "schemes": ["Karunya", "Ayushman Bharat"]
    },
    {
        "name": "Government Medical College Hospital, Trivandrum",
        "district": "Trivandrum",
        "type": "Medical College",
        "contact": "0471-2528300",
        "schemes": ["Karunya", "Ayushman Bharat"]
    },
    {
        "name": "District Hospital, Palakkad",
        "district": "Palakkad",
        "type": "District Hospital",
        "contact": "0491-2533031",
        "schemes": ["Karunya", "Ayushman Bharat"]
    },
    {
        "name": "Primary Health Centre (PHC), Kumarakom",
        "district": "Kottayam",
        "type": "PHC",
        "contact": "0481-2524311",
        "schemes": ["Basic Primary Care"]
    },
    {
        "name": "Community Health Centre (CHC), Varkala",
        "district": "Trivandrum",
        "type": "CHC",
        "contact": "0470-2602334",
        "schemes": ["Basic Primary Care", "Karunya"]
    }
]

@mcp.tool()
def query_schemes(scheme_id: str) -> dict:
    """Look up details of government health schemes in Kerala.

    Args:
        scheme_id: The ID of the scheme, e.g. 'karunya' or 'ayushman'.
    """
    logger.info(f"Querying scheme for ID: {scheme_id}")
    scheme = SCHEMES_DB.get(scheme_id.lower())
    if scheme:
        return {"status": "success", "data": scheme}
    return {"status": "error", "message": f"Scheme '{scheme_id}' not found. Available schemes: {list(SCHEMES_DB.keys())}"}

@mcp.tool()
def search_hospitals(district: str, scheme_supported: str = None) -> list:
    """Search for healthcare facilities (PHCs, CHCs, hospitals) in Kerala.

    Args:
        district: The district name in Kerala (e.g. Ernakulam, Trivandrum, Kottayam, Palakkad).
        scheme_supported: Optional scheme filter (e.g. 'Karunya' or 'Ayushman Bharat').
    """
    logger.info(f"Searching hospitals in district: {district}, scheme: {scheme_supported}")
    results = []
    for h in HOSPITALS_DB:
        if h["district"].lower() == district.lower():
            if scheme_supported:
                if any(scheme_supported.lower() in s.lower() for s in h["schemes"]):
                    results.append(h)
            else:
                results.append(h)
    return results

@mcp.tool()
def calculate_eligibility(scheme_id: str, annual_income: float, has_ration_card: bool = True) -> dict:
    """Calculate potential eligibility for a health scheme.

    Args:
        scheme_id: The ID of the scheme ('karunya' or 'ayushman').
        annual_income: Annual household income in Indian Rupees.
        has_ration_card: True if the household has a ration card.
    """
    logger.info(f"Calculating eligibility for {scheme_id}: income={annual_income}")
    if scheme_id.lower() == "karunya":
        if annual_income <= 300000.0:
            return {
                "eligible": True,
                "reason": "Family income is within the limit (<= 3,00,000 INR).",
                "recommended_action": "Apply online at www.karunya.kerala.gov.in or contact nearest government medical college desk."
            }
        else:
            return {
                "eligible": False,
                "reason": "Family income exceeds the limit (> 3,00,000 INR) for Karunya Benevolent Fund.",
                "recommended_action": "Check other state health schemes or contact a social service worker."
            }
    elif scheme_id.lower() == "ayushman":
        if has_ration_card and annual_income <= 150000.0:
            return {
                "eligible": True,
                "reason": "Low family income and active ration card criteria met.",
                "recommended_action": "Provide Ration Card and Aadhaar at Akshaya Centre or PM-JAY hospital helpdesk."
            }
        else:
            return {
                "eligible": "undetermined",
                "reason": "Ayushman Bharat (PM-JAY) is SECC-database matched. Eligibility requires confirmation in SECC registries.",
                "recommended_action": "Check your name on the PM-JAY portal or visit an Akshaya Centre with your Aadhaar/Ration Card."
            }
    return {"eligible": False, "reason": f"Unknown scheme '{scheme_id}'."}

if __name__ == "__main__":
    mcp.run()

import os
from fastmcp import FastMCP
from google import genai

# Create MCP Server
mcp = FastMCP("Gemini Bridge")

# Connect to Gemini
@mcp.tool()
def ask_gemini(question: str) -> str:
    """
    Send a question to Google Gemini
    and return its answer.
    """

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return "Gemini API Key is missing!"

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=question
    )

    return response.text or "No response from Gemini"


# Start MCP Server
if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000))
    )

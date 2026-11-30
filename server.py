import os
from fastmcp import FastMCP
from google import genai

mcp = FastMCP("Gemini Bridge")

@mcp.tool()
def ask_gemini(question: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return "Gemini API Key is missing!"

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=question
        )
        return response.text or "Empty response"

    except Exception as e:
        return str(e)

if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        path="/mcp"
    )

import os
import time
from fastmcp import FastMCP
from google import genai

mcp = FastMCP("Gemini Bridge")

client = genai.Client(
api_key=os.getenv("GEMINI_API_KEY")
)

@mcp.tool()
def ask_gemini(question: str) -> str:
"""Ask Gemini and return its answer."""

models = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite"
]

if not os.getenv("GEMINI_API_KEY"):
    return "Error: Gemini API Key is missing!"

for model in models:
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=model,
                contents=question
            )

            if response.text:
                return response.text

            return "Gemini returned an empty response."

        except Exception as e:
            error = str(e)

            if "503" in error or "429" in error:
                time.sleep(2 ** attempt)
                continue

            break

return "Gemini is temporarily unavailable. Please try again later."

if name == "main":
mcp.run(
transport="http",
host="0.0.0.0",
port=int(os.getenv("PORT", 8000)),
path="/mcp"
)

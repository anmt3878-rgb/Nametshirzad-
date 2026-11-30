import os
import time
from io import BytesIO

from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from google import genai

mcp = FastMCP("Gemini Bridge")


@mcp.tool()
def ask_gemini(question: str) -> str:
    """Ask Google Gemini a question and return its answer."""

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Error: GEMINI_API_KEY is not set in Render."

    client = genai.Client(api_key=api_key)
    models = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

    for model in models:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=question,
                )
                return response.text or "Gemini returned an empty response."
            except Exception as exc:
                message = str(exc)
                temporary = any(code in message for code in ("503", "429", "500", "502", "504"))
                if temporary and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                if temporary:
                    break
                return f"Gemini API error using {model}: {message}"

    return "Gemini is temporarily busy. Please try again in a few minutes."


@mcp.tool()
def generate_gemini_image(prompt: str):
    """Generate an image with Gemini and return the actual image to Claude."""

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Error: GEMINI_API_KEY is not set in Render."

    client = genai.Client(api_key=api_key)
    models = ["gemini-3.1-flash-image", "gemini-2.5-flash-image"]

    for model in models:
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"response_modalities": ["IMAGE"]},
            )

            for part in response.parts:
                if part.inline_data is not None:
                    generated = part.as_image()
                    buffer = BytesIO()
                    generated.save(buffer, format="PNG")
                    return Image(data=buffer.getvalue(), format="png")

            return "Gemini did not return an image. Please try a more detailed prompt."

        except Exception as exc:
            message = str(exc)
            if any(code in message for code in ("503", "429", "500", "502", "504")):
                time.sleep(2)
                continue
            if model == models[-1]:
                return f"Gemini image generation error: {message}"

    return "Gemini image generation is temporarily busy. Please try again shortly."


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        path="/mcp",
    )

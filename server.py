import base64
import logging
import os
import time
from io import BytesIO

from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from google import genai

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("gemini_bridge")

mcp = FastMCP("Gemini Bridge")


def _http_status(exc):
    """Best-effort extraction of an HTTP status from Google SDK exceptions."""
    for attr in ("status_code", "code", "http_status"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(exc, "response", None)
    value = getattr(response, "status_code", None)
    return value if isinstance(value, int) else None


@mcp.tool()
def ask_gemini(question: str) -> str:
    """Ask Google Gemini a question and return its answer."""

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("GEMINI_API_KEY is not set")
        return "Error: GEMINI_API_KEY is not set in Render."

    client = genai.Client(api_key=api_key)
    models = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

    for model in models:
        for attempt in range(3):
            try:
                logger.info("Starting Gemini text request with model=%s", model)
                response = client.models.generate_content(
                    model=model,
                    contents=question,
                )
                return response.text or "Gemini returned an empty response."
            except Exception as exc:
                status = _http_status(exc)
                logger.exception(
                    "Gemini text request failed: model=%s status=%s attempt=%s",
                    model, status, attempt + 1
                )
                temporary = status in (429, 500, 502, 503, 504) or any(
                    code in str(exc) for code in ("429", "500", "502", "503", "504")
                )
                if temporary and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                if temporary:
                    break
                return f"Gemini API error using {model} (HTTP {status or 'unknown'}): {exc}"

    return "Gemini text generation failed after retries. Check Render application logs for the detailed error."


@mcp.tool()
def generate_gemini_image(prompt: str):
    """Generate an image with Gemini and return the actual image to Claude."""

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("GEMINI_API_KEY is not set")
        return "Error: GEMINI_API_KEY is not set in Render."

    client = genai.Client(api_key=api_key)
    model = "gemini-3.1-flash-image"

    try:
        logger.info("Starting Gemini image request with model=%s", model)
        # Gemini's current image-generation quickstart uses the Interactions API.
        interaction = client.interactions.create(
            model=model,
            input=prompt,
        )

        generated_image = getattr(interaction, "output_image", None)
        image_data = getattr(generated_image, "data", None) if generated_image else None
        if not image_data:
            logger.error(
                "Gemini image request completed without output_image; model=%s interaction_id=%s",
                model, getattr(interaction, "id", "unknown")
            )
            return (
                f"Gemini returned no image for model {model}. "
                "Check Render application logs for interaction details."
            )

        image_bytes = base64.b64decode(image_data)
        image_format = "png"
        mime_type = getattr(generated_image, "mime_type", None)
        if mime_type == "image/jpeg":
            image_format = "jpeg"

        logger.info(
            "Gemini image generated successfully: model=%s mime_type=%s bytes=%s",
            model, mime_type or "unknown", len(image_bytes)
        )
        return Image(data=image_bytes, format=image_format)

    except Exception as exc:
        status = _http_status(exc)
        logger.exception(
            "Gemini image generation failed: model=%s status=%s error_type=%s",
            model, status, type(exc).__name__
        )
        return (
            f"Gemini image generation failed. Model: {model}. "
            f"HTTP status: {status or 'unknown'}. "
            f"Error type: {type(exc).__name__}. Details: {exc}"
        )


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        path="/mcp",
    )

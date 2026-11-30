import json
import os
import time
from io import BytesIO

from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from google import genai
from google.genai import types

mcp = FastMCP("AI YouTube Studio")


def gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in Render.")
    return genai.Client(api_key=api_key)


@mcp.tool()
def ask_gemini(question: str) -> str:
    """Ask Google Gemini a question and return its answer."""
    try:
        client = gemini_client()
    except Exception as exc:
        return f"Configuration error: {exc}"

    for model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        for attempt in range(3):
            try:
                response = client.models.generate_content(model=model, contents=question)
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
    try:
        client = gemini_client()
    except Exception as exc:
        return f"Configuration error: {exc}"

    for model in ("gemini-3.1-flash-image", "gemini-2.5-flash-image"):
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
            if model == "gemini-2.5-flash-image":
                return f"Gemini image generation error: {message}"
    return "Gemini image generation is temporarily busy. Please try again shortly."


@mcp.tool()
def create_youtube_video_plan(
    topic: str,
    target_minutes: int = 20,
    language: str = "English",
    audience: str = "general YouTube audience",
    style: str = "cinematic storytelling",
) -> str:
    """
    Create a complete YouTube production plan: hook, narration script, scene prompts,
    thumbnail prompt, title, description, tags, and chapter timestamps.
    This plans the production; it does not spend Veo credits or generate video clips.
    """
    if not 1 <= target_minutes <= 30:
        return "Please choose a video length from 1 to 30 minutes."
    try:
        client = gemini_client()
    except Exception as exc:
        return f"Configuration error: {exc}"

    prompt = f"""
You are an expert YouTube showrunner, screenwriter, and video producer.
Create a complete production package as VALID JSON only (no markdown fences).
Topic: {topic}
Target duration: {target_minutes} minutes.
Narration language: {language}.
Audience: {audience}.
Visual style: {style}.

Return this JSON structure:
{{
  "working_title": "...",
  "youtube_title": "...",
  "hook": "...",
  "full_narration_script": "...",
  "estimated_word_count": 0,
  "visual_style_guide": "...",
  "scenes": [
    {{
      "scene_number": 1,
      "narration_excerpt": "...",
      "veo_prompt": "A detailed standalone cinematic video prompt. Describe subject, action, setting, camera movement, lighting, mood, and 16:9 composition. Do not request readable text in the image.",
      "approximate_duration_seconds": 8
    }}
  ],
  "thumbnail_prompt": "A detailed 16:9 YouTube thumbnail image prompt with a strong focal subject and empty space for later text overlay.",
  "thumbnail_text": "...",
  "description": "...",
  "tags": ["..."],
  "chapters": [{{"timestamp": "00:00", "title": "..."}}],
  "pinned_comment": "..."
}}

Make the narration long enough for the requested duration at a natural speaking pace.
Use at least 12 scene concepts for a 20-minute video, and keep character appearance and locations consistent across scenes.
The script must be original, engaging, fact-conscious, and suitable for YouTube.
"""
    for model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            raw = response.text or ""
            parsed = json.loads(raw)
            return json.dumps(parsed, ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            return "Gemini returned an invalid JSON plan. Please run the plan again."
        except Exception as exc:
            message = str(exc)
            if any(code in message for code in ("503", "429", "500", "502", "504")):
                continue
            return f"Video planning error: {message}"
    return "Gemini is temporarily busy. Please try again shortly."


@mcp.tool()
def generate_veo_scene(
    prompt: str,
    output_gcs_uri: str,
    duration_seconds: int = 8,
    aspect_ratio: str = "16:9",
) -> str:
    """
    Generate ONE Veo video scene and save it to a Google Cloud Storage folder.
    Requires Vertex AI / Gemini Enterprise access, Google Cloud project configuration,
    Application Default Credentials, and a writable gs:// output bucket.
    This tool can incur Google Cloud charges.
    """
    project = os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "global")
    if not project:
        return "Setup required: set GOOGLE_CLOUD_PROJECT in Render."
    if not output_gcs_uri.startswith("gs://"):
        return "output_gcs_uri must be a Google Cloud Storage path beginning with gs://"
    if duration_seconds not in (4, 5, 6, 8):
        return "For this starter version, duration_seconds must be 4, 5, 6, or 8."
    if aspect_ratio not in ("16:9", "9:16"):
        return "aspect_ratio must be 16:9 or 9:16."

    try:
        video_client = genai.Client(vertexai=True, project=project, location=location)
        operation = video_client.models.generate_videos(
            model=os.getenv("VEO_MODEL", "veo-3.1-fast-generate-001"),
            source=types.GenerateVideosSource(prompt=prompt),
            config=types.GenerateVideosConfig(
                aspect_ratio=aspect_ratio,
                duration_seconds=duration_seconds,
                output_gcs_uri=output_gcs_uri,
            ),
        )

        # Veo generation is asynchronous. Keep the wait bounded for the hosted MCP server.
        deadline = time.time() + 900
        while not operation.done and time.time() < deadline:
            time.sleep(15)
            operation = video_client.operations.get(operation)

        if not operation.done:
            return "Veo is still processing after 15 minutes. Check the Vertex AI operation in Google Cloud and try again later."
        if not operation.response:
            return "Veo finished without a response. Check the Google Cloud operation details."

        generated = operation.response.generated_videos or []
        if not generated:
            return "Veo completed but did not return a generated video."
        video_uri = generated[0].video.uri
        return json.dumps({
            "status": "completed",
            "video_uri": video_uri,
            "saved_to": output_gcs_uri,
            "note": "This is one scene, not the assembled full-length video."
        }, ensure_ascii=False, indent=2)
    except Exception as exc:
        return (
            "Veo generation error. Confirm Vertex AI is enabled, the service account "
            "has Vertex AI and Cloud Storage permissions, and the output bucket exists. "
            f"Details: {exc}"
        )


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        path="/mcp",
    )

# AI YouTube Studio (starter)

This branch adds the first production-building blocks to the existing Gemini Bridge MCP server.

## Tools exposed to Claude

- `ask_gemini(question)` — ask Gemini for text.
- `generate_gemini_image(prompt)` — generate an image (useful for a thumbnail).
- `create_youtube_video_plan(topic, target_minutes, language, audience, style)` — create a JSON production package with narration, scene prompts, thumbnail prompt, title, description, tags, and chapters.
- `generate_veo_scene(prompt, output_gcs_uri, duration_seconds, aspect_ratio)` — generate one Veo scene and save it to Google Cloud Storage.

## Render environment variables

Keep existing:
- `GEMINI_API_KEY` — Gemini API key for text and image generation.

For Veo:
- `GOOGLE_CLOUD_PROJECT` — Google Cloud project ID.
- `GOOGLE_CLOUD_LOCATION` — normally `global` for the documented Veo endpoint.
- `GOOGLE_APPLICATION_CREDENTIALS` — path to a service-account JSON key file available to the Render service.
- Optional `VEO_MODEL` — defaults to `veo-3.1-fast-generate-001`.

The Google Cloud project must have the relevant Vertex AI / Gemini Enterprise video-generation access enabled. The service account needs permission to invoke the model and write objects to the destination Cloud Storage bucket. Use a destination such as `gs://YOUR_BUCKET/youtube-projects/`.

Never put API keys or service-account JSON into source code or commit them to GitHub.

## Current scope and limitations

This is the first working foundation, not yet the complete 20-minute one-click publisher:
1. Create the full production plan.
2. Generate and save one Veo scene at a time.
3. Generate the thumbnail image with the existing Gemini image tool.

The next stages are narration/TTS, batch scene generation with budget controls, FFmpeg assembly, thumbnail text overlay, MP4 storage/download, and optional YouTube upload via YouTube Data API. A 20-minute video requires many generated clips and can incur substantial model and storage charges. The full batch should therefore include an explicit cost estimate and user approval before starting.

Google Flow's consumer website is not assumed to have a public automation API here; this starter uses the documented Veo API through Google Cloud instead.

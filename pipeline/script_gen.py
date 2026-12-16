import json
import re
import time

from . import config, state


class ScriptError(RuntimeError):
    pass


PROMPT_TEMPLATE = """You write original Hindi YouTube video scripts for the channel "{channel}".
Channel topic: historical mysteries, lost cities, ancient civilisations and strange events in world history.
The narration language is Hindi (Devanagari script). Audience: Hindi-speaking viewers in India.

TASK
Create ONE brand-new video episode. Topic must be historically grounded and different from the recent videos below.

RECENT VIDEOS (do NOT repeat these):
{recent}

{queued_block}

RULES
1. Pick a specific, curiosity-raising topic. Prefer less-covered stories over famous ones.
2. Write {scenes} scenes. Total narration must be about {words} Hindi words (between 850 and 1050).
3. Each scene: 75-110 words of spoken Hindi. Short, simple sentences. Conversational, like telling a story to a friend. Use "aap" form. No bullet points, no headings, no stage directions, no emojis, no English sentences.
4. ENGAGEMENT (very important):
   - Scene 1 must hook the viewer in the first sentence with a shocking fact or a direct question. End scene 1 with an open loop (for example: "lekin asli rahasya to ab shuru hota hai").
   - Every scene from 2 to {last_scene} must start with a short connecting line that creates curiosity about what comes next, and end with a mini cliffhanger so the viewer wants to keep watching.
   - In at least 3 scenes, talk directly to the viewer with a short question (for example: "aap sochte honge ki...", "kya aap jaante hain ki...", "aap khud socho...").
   - In one middle scene, add a twist line (for example: "lekin asli sach isse bhi alag tha").
   - The last scene gives a short summary, asks viewers one clear question and tells them to answer in the comments, then asks them to subscribe.
5. Present legends as legends ("maanyata hai", "kaha jaata hai"). Do not invent fake quotes, fake dates or fake evidence. No graphic violence.
6. Do not give medical, financial, legal or political advice. Stay family friendly.
7. For each scene give an image_prompt in English (12-24 words): one cinematic 3D-rendered, photorealistic scene with volumetric lighting and depth, like a high-budget 3D movie frame. No text, no letters, no logos, no watermarks, no real living people, no modern objects.
8. title: Hindi, maximum 65 characters, curiosity + clear topic, no clickbait lies.
9. thumbnail_text: 2-4 Hindi words, maximum 22 characters, punchy.
10. description: 2-3 Hindi lines about the video. End with one Hindi question that invites viewers to comment.
11. tags: 10-12 tags, mix of Hindi and English, lowercase.
12. topic: short English slug with 3-6 words (for internal use only).

Return ONLY valid JSON with this exact shape:
{{
  "topic": "string",
  "title": "string",
  "thumbnail_text": "string",
  "description": "string",
  "tags": ["string"],
  "scenes": [
    {{"narration": "string", "image_prompt": "string"}}
  ]
}}
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ScriptError("Model did not return JSON.")
    try:
        return json.loads(text[start : end + 1])
    except ValueError as exc:
        raise ScriptError(f"Bad JSON from model: {exc}") from exc


def _validate(data: dict) -> dict:
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) < 5:
        raise ScriptError("Script has too few scenes.")
    clean_scenes = []
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        narration = str(scene.get("narration", "")).strip()
        prompt = str(scene.get("image_prompt", "")).strip()
        if len(narration) < 40:
            continue
        if not prompt:
            prompt = "Cinematic 3D rendered historical scene, photorealistic, dramatic warm light, wide shot"
        clean_scenes.append({"narration": narration, "image_prompt": prompt})
    if len(clean_scenes) < 5:
        raise ScriptError("Script has too few usable scenes.")

    title = str(data.get("title", "")).strip()[:95]
    if not title:
        raise ScriptError("Script has no title.")
    tags = data.get("tags") or []
    if not isinstance(tags, list):
        tags = []
    tags = [str(t).strip().lower() for t in tags if str(t).strip()][:15]

    return {
        "topic": str(data.get("topic", title)).strip(),
        "title": title,
        "thumbnail_text": str(data.get("thumbnail_text", "")).strip()[:40] or title[:22],
        "description": str(data.get("description", "")).strip(),
        "tags": tags,
        "scenes": clean_scenes,
    }


def generate_script(queued_topic: str | None = None) -> dict:
    if not config.GEMINI_API_KEY:
        raise ScriptError("GEMINI_API_KEY is not set.")

    from google import genai
    from google.genai import types

    recent = state.recent_titles(40)
    recent_block = "\n".join(f"- {t}" for t in recent) if recent else "- (none yet)"
    queued_block = ""
    if queued_topic:
        queued_block = (
            f'TOPIC TO USE FOR THIS EPISODE (fixed by the channel owner): "{queued_topic}"\n'
            "Build the episode around exactly this topic.\n"
        )

    prompt = PROMPT_TEMPLATE.format(
        channel=config.CHANNEL_NAME,
        recent=recent_block,
        queued_block=queued_block,
        scenes=config.SCENE_COUNT,
        last_scene=config.SCENE_COUNT - 1,
        words=config.TARGET_WORDS,
    )

    # Stop a stuck request after 90 seconds, so one slow model cannot eat the whole job time.
    client = genai.Client(
        api_key=config.GEMINI_API_KEY,
        http_options=types.HttpOptions(timeout=90_000),
    )

    # Try the main model first, then the free fallback models.
    # A 503 (model overloaded) or 429 on one model should not stop the run.
    models: list[str] = []
    for name in [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS.split(",")]:
        name = name.strip()
        if name and name not in models:
            models.append(name)

    last_error: Exception | None = None
    for model_name in models:
        for attempt in range(2):
            try:
                print(f"[yt-bot] script: model {model_name} (try {attempt + 1})", flush=True)
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.95,
                        response_mime_type="application/json",
                    ),
                )
                text = getattr(response, "text", None)
                if not text:
                    raise ScriptError("Empty response from model.")
                data = _validate(_extract_json(text))
                if queued_topic:
                    data["topic"] = queued_topic
                return data
            except Exception as exc:  # rate limits, network, bad JSON
                last_error = exc
                print(
                    f"[yt-bot] script: {model_name} failed: {type(exc).__name__}: {str(exc)[:200]}",
                    flush=True,
                )
                if attempt == 0:
                    time.sleep(5)
        time.sleep(2)
    raise ScriptError(f"Script generation failed: {last_error}")

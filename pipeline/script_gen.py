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
4. Scene 1 is a strong hook (a question or a shocking detail). The last scene gives a short summary and asks viewers to subscribe.
5. Present legends as legends ("maanyata hai", "kaha jaata hai"). Do not invent fake quotes, fake dates or fake evidence. No graphic violence.
6. Do not give medical, financial, legal or political advice. Stay family friendly.
7. For each scene give an image_prompt in English (12-22 words): one cinematic, realistic illustration of the scene. No text, no letters, no logos, no watermarks, no real living people, no modern objects.
8. title: Hindi, maximum 65 characters, curiosity + clear topic, no clickbait lies.
9. thumbnail_text: 2-4 Hindi words, maximum 22 characters, punchy.
10. description: 2-3 Hindi lines about the video.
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
            prompt = "Cinematic historical illustration, dramatic warm light, wide shot"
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
        words=config.TARGET_WORDS,
    )

    client = genai.Client(api_key=config.GEMINI_API_KEY)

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
                if attempt == 0:
                    time.sleep(5)
        time.sleep(2)
    raise ScriptError(f"Script generation failed: {last_error}")

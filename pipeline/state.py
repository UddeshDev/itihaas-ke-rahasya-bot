import json

from . import config


def load_history() -> dict:
    if not config.STATE_FILE.exists():
        return {"videos": []}
    try:
        data = json.loads(config.STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("videos"), list):
            return data
    except (ValueError, OSError):
        pass
    return {"videos": []}


def save_video(entry: dict) -> None:
    data = load_history()
    data["videos"].append(entry)
    config.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.STATE_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def update_video(video_id: str, **fields) -> None:
    """Update fields of an already saved video entry."""
    data = load_history()
    for item in data["videos"]:
        if item.get("id") == video_id:
            item.update(fields)
            break
    else:
        return
    config.STATE_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def recent_titles(limit: int = 40) -> list[str]:
    videos = load_history()["videos"]
    titles = []
    for item in videos[-limit:]:
        titles.append(str(item.get("title", "")))
        titles.append(str(item.get("topic", "")))
    return [t for t in titles if t]


def peek_queued_topic() -> str | None:
    """Return the first queued topic that is not in the history."""
    done = " ".join(recent_titles(500)).lower()
    for topic in queued_topics():
        topic = topic.strip()
        if topic and topic.lower() not in done:
            return topic
    return None


def drop_queued_topic(topic: str) -> None:
    """Remove a topic from the queue after it was used."""
    remaining = [t for t in queued_topics() if t.strip().lower() != topic.strip().lower()]
    config.QUEUE_FILE.write_text(
        json.dumps(remaining, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def queued_topics() -> list[str]:
    if not config.QUEUE_FILE.exists():
        return []
    try:
        data = json.loads(config.QUEUE_FILE.read_text(encoding="utf-8"))
        return [str(x) for x in data] if isinstance(data, list) else []
    except (ValueError, OSError):
        return []

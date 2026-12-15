import time
from pathlib import Path

from . import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


class UploadError(RuntimeError):
    pass


def build_service():
    if not (config.YT_CLIENT_ID and config.YT_CLIENT_SECRET and config.YT_REFRESH_TOKEN):
        raise UploadError("YouTube OAuth secrets are missing (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN).")

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=config.YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=config.YT_CLIENT_ID,
        client_secret=config.YT_CLIENT_SECRET,
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload_video(
    video_path: Path,
    thumbnail_path: Path | None,
    subtitle_path: Path | None,
    title: str,
    description: str,
    tags: list[str],
) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    service = build_service()
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags[:15],
            "categoryId": "27",  # Education
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": config.YT_PRIVACY,
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
        },
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[yt-bot] upload progress: {int(status.progress() * 100)}%", flush=True)
        time.sleep(0.5)

    video_id = response["id"]

    if thumbnail_path and thumbnail_path.exists():
        try:
            service.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
            ).execute()
        except HttpError as exc:
            print(f"[yt-bot] warning: thumbnail upload failed: {exc}", flush=True)

    if subtitle_path and subtitle_path.exists():
        try:
            service.captions().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "language": "hi",
                        "name": "Hindi",
                        "isDraft": False,
                    }
                },
                media_body=MediaFileUpload(str(subtitle_path), mimetype="application/octet-stream"),
            ).execute()
        except HttpError as exc:
            print(f"[yt-bot] warning: caption upload failed: {exc}", flush=True)

    return video_id

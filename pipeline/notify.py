import urllib.parse
import urllib.request

from . import config


def notify(text: str) -> None:
    """Send a short Telegram message when Telegram secrets are set. Never raises."""
    print(f"[yt-bot] notify: {text}", flush=True)
    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        return
    try:
        url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
        data = urllib.parse.urlencode(
            {"chat_id": config.TELEGRAM_CHAT_ID, "text": text[:4000]}
        ).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=20):
            pass
    except Exception as exc:
        print(f"[yt-bot] warning: telegram alert failed: {exc}", flush=True)

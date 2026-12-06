"""Telegram Bot API sender."""

import os
import requests
import time

from config import BOT_TOKEN, CHAT_ID
from formatter import format_item, FormattedItem


def send_message(text: str) -> bool:
    """Send a text message to Telegram."""
    if not BOT_TOKEN or not CHAT_ID:
        print("[ERROR] BOT_TOKEN or CHAT_ID not set")
        return False

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    resp = requests.post(url, data={
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }, timeout=30)

    if resp.status_code == 200:
        return True
    print(f"[ERROR] sendMessage: {resp.status_code} {resp.text[:200]}")
    return False


def send_photo(photo_url: str, caption: str) -> bool:
    """Send a photo with caption to Telegram."""
    if not BOT_TOKEN or not CHAT_ID:
        print("[ERROR] BOT_TOKEN or CHAT_ID not set")
        return False

    # Telegram caption limit is 1024 chars
    if len(caption) > 1024:
        return send_message(caption)

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    resp = requests.post(url, data={
        "chat_id": CHAT_ID,
        "photo": photo_url,
        "caption": caption,
        "parse_mode": "HTML",
    }, timeout=30)

    if resp.status_code == 200:
        return True
    # Fallback to text if photo fails
    print(f"[WARN] sendPhoto failed: {resp.status_code}, falling back to text")
    return send_message(caption)


def send_news_batch(news_items: list) -> int:
    """Send a list of news items. Returns count of sent items."""
    sent = 0
    gemini_key = os.environ.get("GEMINI_API_KEY", "")

    if not gemini_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is required")

    for item in news_items:
        formatted: FormattedItem = format_item(item, gemini_key)

        if formatted.image_url:
            ok = send_photo(formatted.image_url, formatted.caption)
        else:
            ok = send_message(formatted.fallback_text)

        if ok:
            sent += 1
            time.sleep(1)  # Rate limit

    return sent
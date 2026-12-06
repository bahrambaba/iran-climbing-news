"""Formatter: build Telegram photo captions from news items.

Two modes:
- Template (default): fast, no API key needed
- Gemini LLM: rewrites title/summary, extracts main image from article page
"""

import os
import re
import html
import requests
from typing import Optional
from dataclasses import dataclass

# Try to import Gemini
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

from config import clean_text


@dataclass
class FormattedItem:
    """Result of formatting a news item."""
    image_url: str          # URL to send as photo (may be empty)
    caption: str            # Caption text (HTML, <= 1024 chars)
    fallback_text: str      # Text to send if photo fails


FOOTER = (
    "---------\n"
    "🏔️ کوهنامه | اخبار کوهنوردی\n"
    "🌐 <a href=\"https://www.koohnameh.ir/\">www.koohnameh.ir</a>\n"
    "✈️ <a href=\"https://t.me/koohnameh\">@koohnameh</a>\n"
    "📸 <a href=\"https://instagram.com/koohnameh\">instagram.com/koohnameh</a>"
)


def _truncate(text: str, limit: int = 1024) -> str:
    """Truncate to Telegram caption limit."""
    if len(text) <= limit:
        return text
    # Cut at last newline before limit
    cut = text.rfind("\n", 0, limit - 3)
    if cut == -1:
        cut = limit - 3
    return text[:cut] + "..."


def _extract_image_from_html(html_content: str, base_url: str) -> Optional[str]:
    """Try to find the main article image from HTML."""
    # Common patterns for main article image
    patterns = [
        r'<meta property="og:image" content="([^"]+)"',
        r'<meta name="twitter:image" content="([^"]+)"',
        r'<meta property="og:image:secure_url" content="([^"]+)"',
        r'<link rel="image_src" href="([^"]+)"',
        r'<img[^>]+class="[^"]*(?:main|featured|article|post|news)[^"]*"[^>]+src="([^"]+)"',
        r'<img[^>]+src="([^"]+)"[^>]*class="[^"]*(?:main|featured|article|post|news)[^"]*"',
    ]
    for pat in patterns:
        m = re.search(pat, html_content, re.IGNORECASE)
        if m:
            url = m.group(1)
            if url.startswith("//"):
                url = "https:" + url
            elif url.startswith("/"):
                from urllib.parse import urljoin
                url = urljoin(base_url, url)
            return url
    return None


def _fetch_article_image(url: str, timeout: int = 10) -> Optional[str]:
    """Fetch article page and extract main image."""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=timeout)
        if resp.status_code == 200:
            return _extract_image_from_html(resp.text, url)
    except Exception:
        pass
    return None


def format_template(item) -> FormattedItem:
    """Template-based formatting (fast, no API)."""
    title = clean_text(item.title)
    summary = clean_text(item.summary)
    source = item.source
    url = item.url

    # Use RSS enclosure image if available, else try fetching article
    image_url = item.image_url or ""

    caption = f"<b>{title}</b>\n\n{summary}\n\n"
    caption += f'<a href="{url}">منبع</a>\n\n'
    caption += FOOTER

    return FormattedItem(
        image_url=image_url,
        caption=_truncate(caption),
        fallback_text=caption,
    )


def format_gemini(item, api_key: str) -> FormattedItem:
    """Gemini LLM formatting: rewrite title/summary, fetch article image."""
    if not GEMINI_AVAILABLE:
        raise RuntimeError("google-generativeai not installed. Run: pip install google-generativeai")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash")

    # Fetch article content for better context + image
    article_text = ""
    article_image = ""
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(item.url, headers=headers, timeout=10)
        if resp.status_code == 200:
            # Extract text content (simple)
            from html.parser import HTMLParser
            class TextExtractor(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.text = []
                    self.skip = False
                def handle_starttag(self, tag, attrs):
                    if tag in ("script", "style", "nav", "header", "footer", "aside"):
                        self.skip = True
                def handle_endtag(self, tag):
                    if tag in ("script", "style", "nav", "header", "footer", "aside"):
                        self.skip = False
                def handle_data(self, data):
                    if not self.skip and data.strip():
                        self.text.append(data.strip())
            parser = TextExtractor()
            parser.feed(resp.text)
            article_text = " ".join(parser.text)[:3000]

            # Extract image
            article_image = _extract_image_from_html(resp.text, item.url) or ""
    except Exception:
        pass

    prompt = f"""خبر کوهنوردی زیر را برای کانال تلگرام بازنویسی کن.
خروجی فقط متن نهایی کپشن باشد (بدون توضیح اضافی).

قوانین:
1. عنوان: کوتاه، خبری، جذاب (حداکثر ۶۰ کاراکتر)
2. یک خط خالی
3. خلاصه: ۲-۳ جمله، واقع‌محور، زبان طبیعی فارسی
4. یک خط خالی
5. کلمه "منبع" به عنوان لینک به {item.url}
6. فوتر ثابت (بعداً اضافه می‌شود)

اطلاعات ورودی:
عنوان اصلی: {item.title}
خلاصه RSS: {item.summary}
منبع: {item.source}
متن کامل مقاله (اگر موجود): {article_text[:1500] if article_text else 'موجود نیست'}"""

    try:
        response = model.generate_content(prompt)
        rewritten = response.text.strip()
    except Exception as e:
        print(f"[WARN] Gemini failed: {e}, falling back to template")
        return format_template(item)

    # Build final caption
    caption = f"{rewritten}\n\n<a href=\"{item.url}\">منبع</a>\n\n{FOOTER}"
    caption = _truncate(caption)

    # Use article image if found, else RSS enclosure
    final_image = article_image or item.image_url or ""

    return FormattedItem(
        image_url=final_image,
        caption=caption,
        fallback_text=caption,
    )


def format_item(item, mode: str = "template", gemini_api_key: str = "") -> FormattedItem:
    """Main entry point: format a news item."""
    if mode == "gemini" and gemini_api_key:
        return format_gemini(item, gemini_api_key)
    return format_template(item)
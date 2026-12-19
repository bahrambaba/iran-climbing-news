"""Formatter: build Telegram photo captions from news items using Gemini LLM.

Rewrites title/summary, extracts main image from article page.
"""

import re
import requests
from typing import Optional
from dataclasses import dataclass

import google.generativeai as genai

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
    cut = text.rfind("\n", 0, limit - 3)
    if cut == -1:
        cut = limit - 3
    return text[:cut] + "..."


def _extract_image_from_html(html_content: str, base_url: str) -> Optional[str]:
    """Try to find the main article image from HTML."""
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


def _fetch_article_content(url: str, timeout: int = 10) -> tuple[str, str]:
    """Fetch article page, return (text_content, main_image_url)."""
    text = ""
    image = ""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=timeout)
        if resp.status_code == 200:
            # Extract main image
            image = _extract_image_from_html(resp.text, url) or ""

            # Extract text content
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
            text = " ".join(parser.text)[:3000]
    except Exception:
        pass
    return text, image


def format_item(item, api_key: str) -> FormattedItem:
    """Format a news item using Gemini LLM."""
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-flash-latest")

    # Fetch article content for better context + image
    article_text, article_image = _fetch_article_content(item.url)

    prompt = f"""خبر کوهنوردی زیر را برای کانال تلگرام بازنویسی کن.
خروجی فقط متن نهایی کپشن باشد (بدون توضیح اضافی).

قوانین:
1. عنوان: کوتاه، خبری، جذاب (حداکثر ۶۰ کاراکتر)
2. یک خط خالی
3. خلاصه: ۲-۳ جمله، واقع‌محور، زبان طبیعی فارسی
4. یک خط خالی
5. کلمه "منبع" به عنوان لینک به {item.url}
6. هیچ لینک یا مارک‌داون ننویس (لینک منبع و فوتر خودکار اضافه می‌شوند)

اطلاعات ورودی:
عنوان اصلی: {item.title}
خلاصه RSS: {item.summary}
منبع: {item.source}
متن کامل مقاله (اگر موجود): {article_text[:1500] if article_text else 'موجود نیست'}"""

    response = model.generate_content(prompt)
    rewritten = response.text.strip()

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
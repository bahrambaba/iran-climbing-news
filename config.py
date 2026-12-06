"""Config: sources, keywords, message formatting."""

import os
import re
import html

# ── Telegram (set via GitHub Secrets) ──────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")

# ── Seen URLs file (for dedup) ─────────────────────────────────
SEEN_FILE = "seen_urls.json"
# None = never expire (permanent dedup)
MAX_SEEN_AGE_HOURS = None

# ── Iranian news sources ───────────────────────────────────────
SOURCES = [
    {"name": "ISNA (دانشجویان)", "url": "https://www.isna.ir/rss/tp/9"},
    {"name": "مهر", "url": "https://www.mehrnews.com/rss/tp/12"},
    {"name": "ایرنا", "url": "https://www.irna.ir/rss"},
    {"name": "خبرآنلاین", "url": "https://www.khabaronline.ir/rss"},
    {"name": "مهر ورزشی", "url": "https://www.mehrnews.com/rss/tp/14"},
    {"name": "تابناک", "url": "https://www.tabnak.ir/fa/rss/allnews"},
    {"name": "همشهری آنلاین", "url": "https://www.hamshahrionline.ir/rss"},
    {"name": "همشهری ورزشی", "url": "https://www.hamshahrionline.ir/rss/tp/10"},
]


def normalize(text: str) -> str:
    """Unify ZWNJ, Arabic ي/ك and whitespace so one keyword covers all spellings."""
    text = text.replace("\u200c", "").replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"\s+", " ", text).lower().strip()


# ── Climbing keywords ───────────────────────────────────────────
# Tier 1: word stems — climbing on their own ("کوهنورد" matches کوهنوردی/کوهنوردان)
T1_KEYWORDS = [
    "کوهنورد", "قلهنورد", "سنگنورد", "صخرهنورد", "دیوارهنورد", "یخنورد",
    "بولدرینگ", "هیکینگ",
    "mountaineering", "rock climbing", "ice climbing", "alpinism", "bouldering",
]

# Tier 2: phrases that are climbing-specific only as a whole
T2_KEYWORDS = [
    "صعود به قله", "فتح قله", "صعود زمستانه",
    "حوادث کوهستان", "امداد کوهستان", "نجات کوهستان", "امدادگر کوهستان",
    "پناهگاه کوهستان",
    "گم شدن در ارتفاعات", "سقوط از ارتفاعات", "سقوط از کوه",
    "mountain rescue",
]

# Tier 3: mountain name → only when a mountain/accident word is present too
T3_MOUNTAIN_NAMES = ["البرز", "زاگرس", "دماوند", "سبلان", "هیمالیا", "علمکوه", "توچال"]
T3_CONTEXT_WORDS = [
    "قله", "صعود", "پناهگاه", "امداد", "نجات", "دیواره", "کوه", "کوهستان",
    "سقوط", "گم شد",
]

_T1 = [normalize(k).replace(" ", "") for k in T1_KEYWORDS]
_T2 = [normalize(k).replace(" ", "") for k in T2_KEYWORDS]
_T3_MOUNTAINS = [normalize(k) for k in T3_MOUNTAIN_NAMES]
_T3_CONTEXT = [normalize(k) for k in T3_CONTEXT_WORDS]


def _contains(text: str, words: list) -> bool:
    """Substring match — right for stems and multi-word phrases."""
    return any(w in text for w in words)


def _word(text: str, words: list) -> bool:
    """Whole-word match — keeps فیروزکوه/فتاح‌دماوندی from matching کوه/دماوند."""
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text) for w in words)


def clean_text(raw: str) -> str:
    """Strip RSS HTML/entities so keywords and Telegram don't choke on tags."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def is_climbing_related(title: str, summary: str) -> bool:
    """Tier 1: climbing stem. Tier 2: climbing phrase. Tier 3: mountain + context."""
    text = normalize(title + " " + summary)
    squashed = text.replace(" ", "")  # so "سنگ نوردی" and "سنگ‌نوردی" both hit one keyword

    if _contains(squashed, _T1) or _contains(squashed, _T2):
        return True

    return _word(text, _T3_MOUNTAINS) and _word(text, _T3_CONTEXT)


def format_message(title: str, summary: str, source: str, url: str, pub_date: str = "") -> str:
    """Format a Telegram message with Persian styling."""
    msg = f"🏔️ <b>{clean_text(title)}</b>\n\n"
    if summary:
        msg += f"{clean_text(summary)}\n\n"
    msg += f"📰 {source}\n"
    msg += f"🔗 <a href=\"{url}\">لینک خبر</a>\n\n"
    msg += "━━━━━━━━━━━━━━━\n"
    msg += "🏔️ کوه‌نامه | koohnameh.ir"
    return msg


def format_no_news_message() -> str:
    """Message when no climbing news found."""
    return (
        "🏔️ <b>کوه‌نامه</b>\n\n"
        "خبر جدیدی درباره کوهنوردی و حوادث کوهستان در سایت های خبری ایرانی یافت نشد.\n\n"
        "━━━━━━━━━━━━━━━\n"
        "🏔️ کوه‌نامه | koohnameh.ir"
    )

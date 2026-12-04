"""Self-check: python test_filters.py"""

from config import is_climbing_related as hits

YES = [
    "صعود تیم کوهنوردی ایران به قله دماوند",
    "سقوط سنگ‌نورد از دیواره علم‌کوه؛ امدادگران در مسیر",
    "گم شدن دو کوهنورد در ارتفاعات سبلان",
    "هیمالیا؛ صعود زمستانه بدون اکسیژن",
    "تیم ملی سنگ‌نوردی قهرمان آسیا شد",
    "جسد یخ‌نورد در علم‌کوه پیدا شد",
    "Mountaineering team summits K2",
    "گم شدن در ارتفاعات دماوند",
    "بارش برف و کولاک در قله توچال؛ هشدار به کوهنوردان",
]

NO = [
    "نفت در مسیر صعود، فلزات در انتظار تقاضا",
    "مدارس فیروزکوه غیرحضوری شد",
    "فتاح‌دماوندی: امنیت و اقتصاد ایران با همسایگان",
    "افزایش ارتفاع برف در استان البرز",
    "قیمت مسکن تهران صعود کرد",
    "جلوگیری از تردد در محورهای کوهستانی",
    "سقوط دوباره بورس تهران؛ شاخص کل",
    "تصویر دیدار روسای جمهور ایران و عراق",
]

# T3 needs a climbing context, not just weather over a mountain range
assert not hits("سامانه بارشی جدید در راه ایران| کاهش دما", "بارش برف در ارتفاعات زاگرس ادامه دارد")

for t in YES:
    assert hits(t, ""), f"missed: {t}"
for t in NO:
    assert not hits(t, ""), f"false positive: {t}"

# ZWNJ / Arabic ي must not change the result
assert hits("سنگ نوردی", "") and hits("سنگ‌نوردي", "")
print(f"ok: {len(YES)} hits, {len(NO)} rejected")

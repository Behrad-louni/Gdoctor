"""بررسی اولیهٔ رنگ تصویر؛ این ماژول مدل تشخیص بیماری نیست."""

from __future__ import annotations

from io import BytesIO
from typing import Any

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MIN_IMAGE_SIDE = 96


def analyze_leaf_image(image_bytes: bytes) -> dict[str, Any]:
    """Measure simple green/yellow/brown pixel ratios and return cautious advice.

    The method inspects the whole image, including its background and lighting.
    It must never be presented as a disease diagnosis or model confidence.
    """
    if not image_bytes:
        return {"ok": False, "error": "فایل تصویری خالی است؛ یک عکس دیگر انتخاب کن."}
    if len(image_bytes) > MAX_IMAGE_BYTES:
        return {"ok": False, "error": "حجم تصویر بیشتر از ۱۰ مگابایت است؛ تصویر کوچک‌تری بارگذاری کن."}

    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError:
        return {
            "ok": False,
            "error": "کتابخانهٔ Pillow نصب نیست؛ بررسی عکس در دسترس نیست، اما ارزیابی نشانه‌ها قابل انجام است.",
        }

    try:
        with Image.open(BytesIO(image_bytes)) as candidate:
            candidate.verify()
        with Image.open(BytesIO(image_bytes)) as source:
            if source.format not in {"PNG", "JPEG", "WEBP"}:
                return {
                    "ok": False,
                    "error": "قالب این تصویر پشتیبانی نمی‌شود؛ یک فایل PNG، JPG یا WEBP انتخاب کن.",
                }
            width, height = source.size
            if width < MIN_IMAGE_SIDE or height < MIN_IMAGE_SIDE:
                return {
                    "ok": False,
                    "error": "وضوح عکس برای بررسی کافی نیست. تصویر واضح‌تری با ضلع‌های دست‌کم ۹۶ پیکسل انتخاب کن.",
                }
            image = source.convert("RGB")
            image.thumbnail((180, 180))
            pixels = list(image.getdata())
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return {
            "ok": False,
            "error": "فایل خوانده نشد یا تصویر معتبر نیست. یک عکس PNG، JPG یا WEBP سالم بارگذاری کن.",
        }
    except Exception:
        return {
            "ok": False,
            "error": "خواندن تصویر ممکن نشد. لطفاً عکس دیگری با قالب PNG، JPG یا WEBP انتخاب کن.",
        }

    brightness = sum((r * 299 + g * 587 + b * 114) / 1000 for r, g, b in pixels) / len(pixels)
    if brightness < 28:
        return {"ok": False, "error": "عکس خیلی تاریک است؛ برگ را در نور طبیعی و بدون سایهٔ شدید دوباره ثبت کن."}
    if brightness > 246:
        return {"ok": False, "error": "عکس بیش از حد روشن است؛ نور مستقیم یا بازتاب را کم کن و دوباره عکس بگیر."}

    green = yellow = brown = 0
    for red, green_channel, blue in pixels:
        if green_channel > 45 and green_channel > red * 1.08 and green_channel > blue * 1.05:
            green += 1
        elif (
            red > 85
            and green_channel > 80
            and blue < 155
            and abs(red - green_channel) < 75
            and red > blue * 1.15
        ):
            yellow += 1
        elif red > 55 and red > green_channel * 1.12 and green_channel > blue * 1.04:
            brown += 1

    total = len(pixels)
    green_percent = round(green * 100 / total)
    yellow_percent = round(yellow * 100 / total)
    brown_percent = round(brown * 100 / total)
    plant_like_ratio = (green + yellow + brown) / total
    if plant_like_ratio < 0.04:
        return {
            "ok": False,
            "error": (
                "رنگ‌های سبز، زرد یا قهوه‌ایِ برگ در تصویر به‌اندازهٔ کافی دیده نشد. "
                "از خود برگ، نزدیک‌تر و با پس‌زمینهٔ ساده عکس بگیر. "
                "این روش ممکن است برای برگ‌های رنگی یا نورهای متفاوت مناسب نباشد."
            ),
        }

    attention = yellow_percent + brown_percent >= 18
    if attention:
        label = "در بخشی از تصویر رنگ زرد یا قهوه‌ای دیده می‌شود"
        summary = (
            "در قواعد سادهٔ رنگ، بخشی از پیکسل‌های تصویر زرد یا قهوه‌ای دسته‌بندی شد. "
            "این رنگ‌ها علت مشخصی را ثابت نمی‌کنند و ممکن است از نور، پس‌زمینه یا ویژگی طبیعی برگ باشند."
        )
        recommendations = [
            "رطوبت خاک را بررسی کن؛ زردی می‌تواند همراه با آبیاری زیاد یا کم دیده شود.",
            "برگ را از نظر نور مستقیم شدید، خشکی هوا و آسیب فیزیکی مشاهده کن.",
            "چند روز دیگر در نور و زاویهٔ مشابه عکس بگیر تا روند را با احتیاط مقایسه کنی.",
        ]
    elif green_percent >= 22:
        label = "رنگ سبز در بخش قابل‌توجهی از تصویر دیده می‌شود"
        summary = (
            "در این تصویر، بخش قابل‌توجهی از پیکسل‌ها با قاعدهٔ رنگی ساده سبز دسته‌بندی شد. "
            "این نتیجه سلامت قطعی گیاه را نشان نمی‌دهد؛ برگ و خاک را در روزهای بعد هم بررسی کن."
        )
        recommendations = [
            "برنامهٔ آبیاری و نور را متناسب با نوع همین گیاه ادامه بده.",
            "زیر و روی برگ را برای تغییرات تازه یا آفت بررسی کن.",
            "برای مقایسهٔ بهتر، عکس بعدی را با نور و فاصلهٔ مشابه ثبت کن.",
        ]
    else:
        label = "نتیجهٔ رنگی نامشخص است"
        summary = (
            "قواعد سادهٔ رنگ، نشانهٔ غالبی در این تصویر پیدا نکردند. "
            "این نتیجه دربارهٔ سلامت گیاه داوری نمی‌کند."
        )
        recommendations = [
            "عکس روشن و نزدیک‌تری از یک برگ، با پس‌زمینهٔ ساده بگیر.",
            "خاک، رطوبت و نور را جداگانه بررسی کن؛ رنگ تصویر به‌تنهایی کافی نیست.",
        ]

    return {
        "ok": True,
        "label": label,
        "summary": summary,
        "green_percent": green_percent,
        "yellow_percent": yellow_percent,
        "brown_percent": brown_percent,
        "attention": attention,
        "recommendations": recommendations,
    }

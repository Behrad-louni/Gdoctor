"""Rule-based plant symptom triage; this is not a validated diagnostic model."""

from __future__ import annotations

from typing import Any


SYMPTOMS = {
    "wilting": "پژمردگی یا افتادگی برگ",
    "yellowing": "زردی عمومی برگ",
    "interveinal_yellowing": "زردی بین رگبرگ‌ها",
    "dry_edges": "خشکی یا قهوه‌ای‌شدن حاشیهٔ برگ",
    "leaf_spots": "لکه‌های قهوه‌ای یا سیاه روی برگ",
    "powdery_coating": "پوشش سفید و پودری روی برگ",
    "stippling_webbing": "نقطه‌نقطه‌شدن برگ یا تارهای ظریف",
    "visible_pests": "حشرهٔ قابل مشاهده یا ترشح چسبناک",
    "bleached_patches": "لکه‌های روشن یا سوخته",
    "slow_growth": "رشد کند یا برگ‌های تازه کوچک",
    "leaf_drop": "ریزش غیرعادی برگ",
    "white_crust": "رسوب سفید روی خاک یا لبهٔ گلدان",
    "leaf_distortion": "بدشکلی یا پیچیدگی برگ",
}

SYMPTOM_OPTIONS = tuple(SYMPTOMS.values())


def _cause(title: str, evidence: list[str], recommendations: list[str]) -> dict[str, Any]:
    return {
        "title": title,
        "evidence": evidence,
        "recommendations": recommendations,
    }


def assess_symptoms(observations: dict[str, Any]) -> dict[str, Any]:
    """Suggest possible causes from user-reported signs without claiming certainty."""
    symptoms = set(observations.get("symptoms", []))
    soil = observations.get("soil_moisture", "نامشخص")
    leaf_age = observations.get("affected_leaves", "نامشخص")
    drainage = observations.get("drainage", "نامشخص")
    roots = observations.get("roots", "بررسی نشده")
    sunlight = observations.get("recent_direct_sun", "نامشخص")
    light = observations.get("light", "نامشخص")
    fertilizer = observations.get("fertilizer", "نامشخص")
    spreading = observations.get("spreading", "نامشخص")

    has = lambda key: SYMPTOMS[key] in symptoms
    causes: list[dict[str, Any]] = []

    water_stress_signs = [
        SYMPTOMS[key]
        for key in ("wilting", "dry_edges", "yellowing", "leaf_drop")
        if has(key)
    ]
    if soil == "خشک" and water_stress_signs:
        causes.append(
            _cause(
                "کم‌آبی یا خشک‌ماندن خاک",
                ["خاک را خشک گزارش کردی.", *water_stress_signs],
                [
                    "پیش از آب‌دادن نیاز همان گونه را بررسی کن و خاک را آرام و یکنواخت مرطوب کن؛ آب در زیرگلدانی نماند.",
                    "اگر خاک آب را پس می‌زند یا گیاه همچنان پژمرده است، ریشه و زهکشی را هم بررسی کن.",
                ],
            )
        )
    elif has("wilting") and has("dry_edges") and soil == "نامشخص":
        causes.append(
            _cause(
                "تنش آبی یا خشکی محیط",
                [SYMPTOMS["wilting"], SYMPTOMS["dry_edges"], "رطوبت خاک مشخص نشده است."],
                ["اول رطوبت خاک را بررسی کن؛ پژمردگی به‌تنهایی دلیل کافی برای آب‌دادن نیست."],
            )
        )

    waterlogging_signs = [
        SYMPTOMS[key]
        for key in ("yellowing", "interveinal_yellowing", "wilting", "leaf_drop", "dry_edges")
        if has(key)
    ]
    if soil == "خیس یا باتلاقی" and waterlogging_signs:
        evidence = ["خاک را خیس یا باتلاقی گزارش کردی.", *waterlogging_signs]
        if drainage == "خیر":
            evidence.append("گلدان را بدون سوراخ خروج آب گزارش کردی.")
        causes.append(
            _cause(
                "آبیاری زیاد یا زهکشی ناکافی",
                evidence,
                [
                    "پیش از آبیاری بعدی، رطوبت خاک و نیاز گونه را بررسی کن و آب جمع‌شده در زیرگلدانی را خالی کن.",
                    "مطمئن شو گلدان راه خروج آب دارد؛ خاک خیسِ مداوم می‌تواند به ریشه آسیب بزند.",
                ],
            )
        )

    if roots == "قهوه‌ای، نرم یا بدبو":
        evidence = ["ریشه را قهوه‌ای، نرم یا بدبو گزارش کردی."]
        if soil == "خیس یا باتلاقی":
            evidence.append("خاک نیز خیس گزارش شده است.")
        causes.append(
            _cause(
                "آسیب ریشه یا پوسیدگی احتمالی ریشه",
                evidence,
                [
                    "ریشهٔ نرم و تیره را با یک نشانهٔ احتمالی آسیب ریشه در نظر بگیر؛ برای تأیید، ریشه را با احتیاط بررسی کن.",
                    "زهکشی را اصلاح کن و از کوددهی یا آب‌دادن دوباره تا روشن‌شدن وضعیت خاک خودداری کن.",
                ],
            )
        )

    nutrition_signs = any(has(key) for key in ("yellowing", "interveinal_yellowing", "slow_growth"))
    nutrition_context = leaf_age == "برگ‌های قدیمی" or fertilizer == "مدت زیادی کود نداده‌ام"
    if nutrition_signs and (nutrition_context or has("interveinal_yellowing")):
        evidence = [
            SYMPTOMS[key]
            for key in ("yellowing", "interveinal_yellowing", "slow_growth")
            if has(key)
        ]
        if leaf_age == "برگ‌های قدیمی":
            evidence.append("بیشتر برگ‌های درگیر قدیمی‌اند.")
        if fertilizer == "مدت زیادی کود نداده‌ام":
            evidence.append("مدت زیادی کود نداده‌ای.")
        causes.append(
            _cause(
                "کمبود مواد غذایی یا دشواری جذب آن‌ها",
                evidence,
                [
                    "این نشانه‌ها می‌توانند با کمبود تغذیه‌ای سازگار باشند، اما آبیاری، نور، ریشه و pH خاک هم نشانه‌های مشابه می‌سازند.",
                    "نوع گیاه و برچسب کود را بررسی کن؛ از افزودن کود بیشتر بدون بررسی نیاز گیاه خودداری کن.",
                ],
            )
        )

    if fertilizer == "اخیراً بیش از مقدار برچسب کود داده‌ام" and (
        has("dry_edges") or has("white_crust")
    ):
        evidence = ["کوددهی بیش از مقدار روی برچسب گزارش شده."]
        evidence.extend(
            SYMPTOMS[key] for key in ("dry_edges", "white_crust") if has(key)
        )
        causes.append(
            _cause(
                "آسیب احتمالی ناشی از کود یا تجمع املاح",
                evidence,
                [
                    "فعلاً کود بیشتری نده و دستور مصرف روی برچسب را بررسی کن.",
                    "اگر رسوب یا سوختگی ادامه دارد، دربارهٔ شست‌وشوی خاک متناسب با گونه و زهکشی از کارشناس راهنمایی بگیر.",
                ],
            )
        )

    if has("bleached_patches") and sunlight == "بله، اخیراً آفتاب مستقیم یا شدید داشته":
        causes.append(
            _cause(
                "آفتاب‌سوختگی یا تنش نوری",
                [SYMPTOMS["bleached_patches"], "قرارگیری تازه در آفتاب مستقیم یا شدید گزارش شده."],
                [
                    "گیاه را به نور متناسب با گونه منتقل کن و تغییر نور را تدریجی انجام بده.",
                    "برگ آسیب‌دیده ممکن است دوباره سبز نشود؛ برگ‌های تازه را در روزهای بعد پایش کن.",
                ],
            )
        )

    if light == "کم" and has("slow_growth"):
        causes.append(
            _cause(
                "نور ناکافی برای رشد",
                ["نور محیط را کم گزارش کردی.", SYMPTOMS["slow_growth"]],
                ["نیاز نوری همان گونه را بررسی کن و در صورت نیاز، نور را تدریجی افزایش بده."],
            )
        )

    if has("stippling_webbing"):
        causes.append(
            _cause(
                "آفت‌های ریز مانند کنهٔ تارعنکبوتی",
                [SYMPTOMS["stippling_webbing"]],
                [
                    "پشت برگ‌ها و محل اتصال برگ به ساقه را با ذره‌بین بررسی کن؛ تار ظریف به‌تنهایی برای شناسایی قطعی کافی نیست.",
                    "اگر آفت دیدی، گیاه را موقتاً از گیاهان دیگر جدا کن و پیش از هر سم، آفت را دقیق شناسایی کن.",
                ],
            )
        )

    if has("visible_pests"):
        causes.append(
            _cause(
                "آفت‌های مکنده یا حشرات دیگر",
                [SYMPTOMS["visible_pests"]],
                [
                    "حشره را روی پشت برگ و ساقه بررسی و در صورت امکان شناسایی کن؛ ترشح چسبناک می‌تواند همراه بعضی آفت‌ها باشد.",
                    "گیاه آلوده را موقتاً جدا کن و از مصرف سم ناشناخته خودداری کن.",
                ],
            )
        )

    if has("powdery_coating"):
        causes.append(
            _cause(
                "پوشش قارچی مانند سفیدک پودری",
                [SYMPTOMS["powdery_coating"]],
                [
                    "پوشش را از گردوغبار یا رسوب آب جداگانه بررسی کن؛ این برنامه نوع عامل را تأیید نمی‌کند.",
                    "گیاه را پایش کن، برگ‌ها را بی‌دلیل خیس نکن و اگر پوشش گسترش یافت از کارشناس کمک بگیر.",
                ],
            )
        )

    if has("leaf_spots"):
        evidence = [SYMPTOMS["leaf_spots"]]
        if spreading == "بله":
            evidence.append("گسترش نشانه به برگ‌های دیگر یا گیاهان نزدیک گزارش شده.")
        causes.append(
            _cause(
                "لکه‌برگی؛ عامل قارچی یا باکتریایی یکی از احتمال‌هاست",
                evidence,
                [
                    "برگ‌ها را خشک نگه دار، ابزار رسیدگی را تمیز کن و گیاه را در صورت گسترش نشانه موقتاً جدا کن.",
                    "لکه‌ها علت‌های دیگری هم دارند؛ برای انتخاب درمان یا سم، از کارشناس یا مرکز گیاه‌پزشکی کمک بگیر.",
                ],
            )
        )

    if has("leaf_distortion") and not (has("visible_pests") or has("stippling_webbing")):
        causes.append(
            _cause(
                "تنش رشد یا آفت پنهان؛ علت نامشخص",
                [SYMPTOMS["leaf_distortion"]],
                [
                    "برگ‌های تازه و پشت آن‌ها را برای آفت بررسی کن و تغییرات اخیر نور، آب و کود را مرور کن.",
                    "بدشکلی برگ به‌تنهایی بیماری مشخصی را ثابت نمی‌کند؛ اگر رشد تازه هم آسیب‌دیده است از کارشناس کمک بگیر.",
                ],
            )
        )

    if causes:
        label = "نشانه‌هایی برای بررسی بیشتر پیدا شد"
        summary = (
            "با توجه به نشانه‌ها و شرایطی که گزارش کردی، چند علت احتمالی برای بررسی فهرست شده است. "
            "این پیشنهادها تشخیص قطعی نیستند؛ از علت‌هایی شروع کن که شواهد ثبت‌شدهٔ بیشتری دارند."
        )
        recommendations = [
            "یک یا دو روز دیگر همان نشانه‌ها را دوباره ثبت کن و از برگ در نور و زاویهٔ مشابه عکس بگیر.",
            "قبل از تغییر آبیاری یا افزودن کود، خاک و نیاز همان گونه را بررسی کن.",
        ]
    else:
        label = "برای تعیین علت، نشانهٔ کافی ثبت نشده است"
        summary = (
            "از پاسخ‌های فعلی علت مشخصی به دست نیامد. رطوبت خاک، پشت برگ، نور و تغییرات تازهٔ مراقبت را دوباره بررسی کن؛ "
            "اگر نشانه بدتر شد یا گسترش یافت از کارشناس کمک بگیر."
        )
        recommendations = [
            "چند روز آینده گیاه را پایش کن و وضعیت خاک و پشت برگ را ثبت کن.",
            "برنامهٔ آب یا کود را فقط بر اساس یک نشانه تغییر نده.",
        ]

    causes.sort(key=lambda item: len(item["evidence"]), reverse=True)
    return {
        "label": label,
        "summary": summary,
        "possible_causes": causes,
        "recommendations": recommendations,
        "attention": bool(causes),
    }

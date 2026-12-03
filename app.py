"""پزشک گیاهان (Gdoctor) — گلخانهٔ شخصی و ارزیابی احتمالی نشانه‌های گیاه."""

from collections import Counter
from pathlib import Path

import streamlit as st

from analysis import analyze_leaf_image
from diagnosis import SYMPTOM_OPTIONS, assess_symptoms
from storage import (
    add_check,
    add_plant,
    get_checks,
    get_plants,
    get_statistics,
    initialize_database,
)


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"


def find_asset(*candidates: Path) -> Path:
    """Use the packaged asset, or a familiar root-level file when supplied."""
    return next((path for path in candidates if path.is_file()), candidates[0])


LOGO_PATH = find_asset(ASSETS / "logo.png", ROOT / "لوگو.png")
CSS_PATH = find_asset(ASSETS / "style.css", ROOT / "style.css")
BANNER_PATH = find_asset(ASSETS / "home-banner.png", ROOT / "بنر فوتر سایت.png")
SPECIALIST_PATH = find_asset(ASSETS / "specialist.png", ROOT / "فرد متخصص.png")
ICON_PATHS = {
    "camera": find_asset(ASSETS / "camera.png", ROOT / "آیکون 1.png"),
    "watering": find_asset(ASSETS / "watering.png", ROOT / "آیکون 3.png"),
    "leaf": find_asset(ASSETS / "leaf-care.png", ROOT / "آیکون 4.png"),
    "history": find_asset(ASSETS / "history.png", ROOT / "ایکون 2.png"),
}

st.set_page_config(
    page_title="پزشک گیاهان | Gdoctor",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_styles() -> None:
    """Load custom CSS and always enforce a readable light fallback theme."""
    css = ""
    try:
        if CSS_PATH.is_file():
            css = CSS_PATH.read_text(encoding="utf-8")
    except OSError:
        css = ""

    fallback_css = """
    html, body, .stApp, [data-testid="stAppViewContainer"],
    [data-testid="stMain"], [data-testid="stMainBlockContainer"] {
      color-scheme: light !important; background:#f7faf7 !important;
      color:#26372f !important; direction:rtl; font-family:Tahoma,Arial,sans-serif !important;
    }
    [data-testid="stHeader"], [data-testid="stSidebar"],
    [data-testid="stSidebarContent"], [data-testid="stSidebar"] section {
      background:#fff !important;
    }
    [data-testid="stSidebar"] *:not(svg):not(path),
    .stMarkdown, [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"],
    [data-testid="stWidgetLabel"], [data-testid="stMetricLabel"], p, label {
      color:#26372f !important; font-family:Tahoma,Arial,sans-serif !important; text-align:right;
    }
    h1, h2, h3, h4, h5, h6 { color:#173d2b !important; }
    [data-testid="stHorizontalBlock"], [data-testid="stColumn"] { direction:rtl; }
    [data-testid="stAppViewContainer"] > .main .block-container {
      max-width:1160px; padding:1rem 2rem 3rem;
    }
    [data-testid="stMetric"], [data-testid="stVerticalBlockBorderWrapper"],
    [data-testid="stExpander"], [data-testid="stForm"] {
      background:#fff !important; border:1px solid #e3ece5 !important; border-radius:18px !important;
    }
    .stButton > button, .stFormSubmitButton > button {
      background:#2b8050 !important; color:#fff !important; border-radius:12px !important;
      font-family:Tahoma,Arial,sans-serif !important;
    }
    input, textarea, [data-baseweb="select"] > div {
      color:#26372f !important; background:#fff !important; direction:rtl; text-align:right;
    }
    div[class*="st-key-home-banner"] img { width:100%; height:clamp(220px,34vw,430px); object-fit:cover; border-radius:18px; }
    div[class*="st-key-expert-card"] img { border-radius:18px; }
    @media(max-width:760px) {
      [data-testid="stAppViewContainer"] > .main .block-container { padding:.7rem .8rem 2rem; }
      [data-testid="stHorizontalBlock"] { flex-wrap:wrap !important; gap:.7rem; }
      [data-testid="column"] { flex:1 1 100% !important; min-width:100% !important; }
      div[class*="st-key-home-banner"] img { height:250px; }
    }
    """
    st.markdown(f"<style>{css}\n{fallback_css}</style>", unsafe_allow_html=True)


def navigate_to(page: str) -> None:
    st.session_state["active_page"] = page


def safe_text(value: object, fallback: str = "—") -> str:
    if value is None or str(value).strip() == "":
        return fallback
    return str(value)


def show_brand_header() -> None:
    with st.container(key="brand-header"):
        logo_col, brand_col, badge_col = st.columns([0.75, 4, 1.4], vertical_alignment="center")
        with logo_col:
            if LOGO_PATH.exists():
                st.image(str(LOGO_PATH), width=82)
            else:
                st.markdown("<div class='fallback-logo'>🌿</div>", unsafe_allow_html=True)
        with brand_col:
            st.markdown(
                "<div class='brand-title'>پزشک گیاهان</div>"
                "<div class='brand-subtitle'>گلخانهٔ هوشمند خانگی · مراقبت آگاهانه</div>",
                unsafe_allow_html=True,
            )
        with badge_col:
            st.markdown("<div class='brand-badge'>🌱 نسخهٔ آموزشی</div>", unsafe_allow_html=True)


def show_page_heading(title: str, icon_name: str | None = None) -> None:
    icon_path = ICON_PATHS.get(icon_name or "")
    if icon_path is not None and icon_path.exists():
        icon_col, title_col = st.columns([0.8, 5], vertical_alignment="center")
        with icon_col:
            st.image(str(icon_path), width=76)
        with title_col:
            st.markdown(f"<div class='page-title'>{title}</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='page-title'>{title}</div>", unsafe_allow_html=True)


def stat_card(label: str, value: object, note: str, icon: str) -> None:
    st.markdown(
        "<div class='stat-card'>"
        f"<div class='stat-icon'>{icon}</div>"
        f"<div class='stat-value'>{value}</div>"
        f"<div class='stat-label'>{label}</div>"
        f"<div class='stat-note'>{note}</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def render_home(plants: list[dict], stats: dict) -> None:
    if BANNER_PATH.exists():
        with st.container(key="home-banner"):
            st.image(str(BANNER_PATH), width="stretch")
    else:
        st.markdown(
            "<section class='hero-fallback'><span>پروژهٔ جشنوارهٔ جوان خوارزمی</span>"
            "<h1>حالِ گیاهانت را بهتر بشناس 🌱</h1>"
            "<p>گیاهانت را ثبت کن، نشانه‌ها را بررسی کن و روند مراقبت را دنبال کن.</p></section>",
            unsafe_allow_html=True,
        )

    st.markdown(
        "<div class='notice-strip'><span class='notice-icon'>✦</span> "
        "در این نسخه، علت‌های احتمالی از روی نشانه‌هایی که وارد می‌کنی پیشنهاد می‌شوند؛ "
        "مدل آموزش‌دیده و تشخیص قطعی بیماری در دسترس نیست.</div>",
        unsafe_allow_html=True,
    )
    st.markdown("<div class='section-heading'>نمای کلی گلخانه</div>", unsafe_allow_html=True)
    columns = st.columns(3)
    values = [
        ("گیاه ثبت‌شده", stats["plants"], "در گلخانهٔ شخصی", "🪴"),
        ("بررسی انجام‌شده", stats["checks"], "ذخیره‌شده در سابقه", "🔎"),
        (
            "گیاه نیازمند بازبینی",
            stats["needs_attention"],
            "بر پایهٔ آخرین ارزیابی نشانه‌ها",
            "🌿",
        ),
    ]
    for col, item in zip(columns, values):
        with col:
            stat_card(*item)

    st.markdown("<div class='section-heading'>از کجا شروع کنیم؟</div>", unsafe_allow_html=True)
    actions = st.columns(3)
    action_items = [
        ("افزودن گیاه", "نام و اطلاعات مراقبت را ثبت کن.", "گلخانهٔ من", ICON_PATHS["leaf"], "🪴"),
        ("بررسی یک برگ", "نشانه‌ها و شرایط گیاه را ثبت کن.", "بررسی گیاه", ICON_PATHS["camera"], "📷"),
        ("دیدن سوابق", "تغییرات ثبت‌شده را مرور کن.", "سابقه و پایش", ICON_PATHS["history"], "🗓️"),
    ]
    for col, (title, body, target, icon_path, fallback_icon) in zip(actions, action_items):
        with col:
            with st.container(border=True):
                if icon_path.exists():
                    st.image(str(icon_path), width=70)
                else:
                    st.markdown(f"<div class='action-icon'>{fallback_icon}</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div class='action-title'>{title}</div><div class='action-copy'>{body}</div>",
                    unsafe_allow_html=True,
                )
                st.button(
                    f"رفتن به {title}",
                    key=f"home_go_{target}",
                    width="stretch",
                    on_click=navigate_to,
                    args=(target,),
                )

    if plants:
        st.markdown("<div class='section-heading'>آخرین وضعیت گلخانه</div>", unsafe_allow_html=True)
        preview = plants[:3]
        cols = st.columns(min(3, len(preview)))
        for col, plant in zip(cols, preview):
            with col:
                with st.container(border=True):
                    st.markdown(f"**🌿 {safe_text(plant['name'])}**")
                    st.caption(safe_text(plant['plant_type']))
                    st.caption(
                        f"وضعیت: {safe_text(plant['latest_label'], 'هنوز بررسی نشده')}"
                    )
    else:
        st.info("هنوز گیاهی ثبت نشده است؛ از بخش «گلخانهٔ من» شروع کن.")

    with st.container(key="expert-card"):
        expert_image_col, expert_text_col = st.columns([1, 3], vertical_alignment="center")
        with expert_image_col:
            if SPECIALIST_PATH.exists():
                st.image(str(SPECIALIST_PATH), width=190)
        with expert_text_col:
            st.markdown(
                "<div class='expert-eyebrow'>راهنمای همراه</div>"
                "<div class='expert-title'>نشانه‌ها را با دقت بررسی کن</div>"
                "<div class='expert-copy'>پیش از آب‌دادن یا کوددهی، خاک و نیاز همان گیاه را بسنج. "
                "اگر مشکل گسترش پیدا کرد، از کارشناس گیاه‌پزشکی کمک بگیر.</div>",
                unsafe_allow_html=True,
            )
            st.button(
                "رفتن به راهنمای مراقبت",
                key="home_care_guide",
                on_click=navigate_to,
                args=("راهنمای مراقبت",),
            )


def render_greenhouse(plants: list[dict]) -> None:
    show_page_heading("گلخانهٔ من", "leaf")
    st.write("اطلاعات گیاه و نکته‌های مراقبتی آن را ثبت کن تا در بررسی‌های بعدی در دسترس باشد.")
    with st.form("add_plant_form", clear_on_submit=True):
        name = st.text_input("نامی که برای گیاه انتخاب می‌کنی", max_chars=80)
        plant_type = st.text_input("نوع یا نام گیاه", placeholder="مثلاً: پتوس، شمعدانی", max_chars=100)
        c1, c2 = st.columns(2)
        with c1:
            watering = st.text_input(
                "برنامهٔ آبیاری", placeholder="مثلاً: وقتی سطح خاک خشک شد"
            )
        with c2:
            light = st.selectbox(
                "نور معمول گیاه",
                ["نور غیرمستقیم روشن", "نور مستقیم ملایم", "نور کم", "هنوز نمی‌دانم"],
            )
        care_notes = st.text_area(
            "یادداشت مراقبت",
            placeholder="هر نکته‌ای که می‌خواهی دربارهٔ خاک، گلدان یا رسیدگی ثبت شود…",
            max_chars=600,
        )
        submitted = st.form_submit_button("ثبت گیاه", width="stretch")
    if submitted:
        if not name.strip() or not plant_type.strip():
            st.error("برای ثبت، نام گیاه و نوع آن را وارد کن.")
        else:
            try:
                add_plant(
                    name=name.strip(),
                    plant_type=plant_type.strip(),
                    watering=watering.strip(),
                    light=light,
                    care_notes=care_notes.strip(),
                )
                st.success(f"«{name.strip()}» به گلخانه اضافه شد.")
                st.rerun()
            except Exception as exc:
                st.error(f"ثبت گیاه انجام نشد. جزئیات: {exc}")

    st.markdown("<div class='section-heading'>گیاهان ثبت‌شده</div>", unsafe_allow_html=True)
    plants = get_plants()
    if not plants:
        st.info("فهرست هنوز خالی است. با فرم بالا اولین گیاهت را ثبت کن.")
        return
    for plant in plants:
        with st.expander(
            f"🌿 {plant['name']} · {plant['plant_type']} — "
            f"{safe_text(plant['latest_label'], 'بدون بررسی')}"
        ):
            first, second = st.columns(2)
            with first:
                st.write(f"**آبیاری:** {safe_text(plant['watering'])}")
                st.write(f"**نور:** {safe_text(plant['light'])}")
            with second:
                st.write(f"**یادداشت:** {safe_text(plant['care_notes'])}")
                st.write(f"**تعداد بررسی‌ها:** {plant['check_count']}")
            if plant["last_checked"]:
                st.caption(f"آخرین بررسی: {plant['last_checked']}")


OBSERVATION_LABELS = {
    "soil_moisture": "رطوبت خاک",
    "affected_leaves": "برگ‌های درگیر",
    "drainage": "سوراخ خروج آب گلدان",
    "roots": "وضعیت ریشه",
    "recent_direct_sun": "آفتاب مستقیم یا شدید اخیر",
    "light": "مقدار نور محیط",
    "fertilizer": "کوددهی اخیر",
    "spreading": "گسترش نشانه به گیاهان دیگر",
}


def render_observations(observations: dict) -> None:
    symptoms = observations.get("symptoms", [])
    if symptoms:
        st.markdown("**نشانه‌های ثبت‌شده:** " + "، ".join(symptoms))
    for key, label in OBSERVATION_LABELS.items():
        value = observations.get(key, "نامشخص")
        if value not in (None, "", "نامشخص", "بررسی نشده"):
            st.markdown(f"- **{label}:** {value}")


def render_analysis_result(
    assessment: dict, plant_name: str, photo_result: dict | None, saved: bool
) -> None:
    if assessment["possible_causes"]:
        st.warning(f"ارزیابی احتمالی «{plant_name}»: {assessment['label']}")
    else:
        st.info(f"ارزیابی «{plant_name}»: {assessment['label']}")
    st.write(assessment["summary"])
    st.caption(
        "این ارزیابی با قواعد ساده و اطلاعاتی که وارد کردی ساخته می‌شود؛ مدل آموزش‌دیده و ارزیابی‌شده‌ای در پروژه نیست. "
        "نشانه‌های یکسان ممکن است علت‌های متفاوتی داشته باشند."
    )

    st.markdown("**علت‌های احتمالی برای بررسی**")
    if assessment["possible_causes"]:
        for cause in assessment["possible_causes"]:
            st.markdown(f"#### {cause['title']}")
            st.markdown("**نشانه‌های همخوان:** " + "، ".join(cause["evidence"]))
            st.markdown("**پیشنهاد:**")
            for tip in cause["recommendations"]:
                st.markdown(f"- {tip}")
    else:
        st.info("با اطلاعات فعلی علت مشخصی پیشنهاد نشد.")

    with st.expander("پاسخ‌های ثبت‌شده", expanded=False):
        render_observations(assessment["observations"])

    st.markdown("**پیشنهادهای پیگیری**")
    for tip in assessment["recommendations"]:
        st.markdown(f"- {tip}")

    if photo_result:
        with st.expander("سرنخ کمکی از رنگ عکس", expanded=False):
            st.write(photo_result["summary"])
            st.caption(
                "این بخش فقط پیکسل‌های کل تصویر را بر اساس رنگ دسته‌بندی می‌کند؛ "
                "پس‌زمینه و نور روی آن اثر دارند و برای تعیین بیماری به کار نمی‌رود."
            )
            metric_cols = st.columns(3)
            for col, label, key in zip(
                metric_cols,
                ["رنگ سبز", "رنگ زرد", "رنگ قهوه‌ای"],
                ["green_percent", "yellow_percent", "brown_percent"],
            ):
                with col:
                    st.metric(label, f"{photo_result[key]}٪")
    if saved:
        st.caption("ارزیابی و پاسخ‌ها در سابقهٔ پایش این گیاه ثبت شد.")


def render_check(plants: list[dict]) -> None:
    show_page_heading("بررسی گیاه", "camera")
    st.info(
        "علت‌های احتمالی با توجه به نشانه‌ها و شرایطی که گزارش می‌کنی پیشنهاد می‌شوند. "
        "این نسخه مدل آموزش‌دیده ندارد و تشخیص قطعی بیماری نیست. عکس اختیاری است و فقط رنگ‌های کل تصویر را می‌سنجد."
    )
    if not plants:
        st.warning("اول از بخش «گلخانهٔ من» یک گیاه ثبت کن.")
        return
    plant_options = {f"{p['name']} · {p['plant_type']}": p for p in plants}
    selected_label = st.selectbox("این بررسی مربوط به کدام گیاه است؟", list(plant_options))
    selected_plant = plant_options[selected_label]
    with st.expander("نشانه‌ها و شرایط گیاه", expanded=True):
        symptoms = st.multiselect(
            "چه چیزهایی روی گیاه دیده‌ای؟ (یک یا چند مورد)",
            SYMPTOM_OPTIONS,
            key="assessment_symptoms",
        )
        left, right = st.columns(2)
        with left:
            soil_moisture = st.selectbox(
                "خاک اکنون چه وضعی دارد؟",
                ["نامشخص", "خشک", "کمی مرطوب", "خیس یا باتلاقی"],
                key="assessment_soil",
            )
            affected_leaves = st.selectbox(
                "کدام برگ‌ها بیشتر درگیرند؟",
                ["نامشخص", "برگ‌های قدیمی", "برگ‌های تازه", "همهٔ برگ‌ها"],
                key="assessment_leaf_age",
            )
            drainage = st.selectbox(
                "گلدان سوراخ خروج آب دارد؟",
                ["نامشخص", "بله", "خیر"],
                key="assessment_drainage",
            )
            roots = st.selectbox(
                "اگر ریشه را دیده‌ای، چه وضعی دارد؟",
                ["بررسی نشده", "سفید یا سفت", "قهوه‌ای، نرم یا بدبو"],
                key="assessment_roots",
            )
        with right:
            sunlight = st.selectbox(
                "اخیراً آفتاب مستقیم یا شدید داشته؟",
                ["نامشخص", "بله، اخیراً آفتاب مستقیم یا شدید داشته", "خیر"],
                key="assessment_sun",
            )
            light = st.selectbox(
                "نور محل نگهداری چگونه است؟",
                ["نامشخص", "کم", "روشن و متناسب با گونه"],
                key="assessment_light",
            )
            fertilizer = st.selectbox(
                "وضعیت کوددهی اخیر",
                [
                    "نامشخص",
                    "مدت زیادی کود نداده‌ام",
                    "طبق مقدار روی برچسب کود داده‌ام",
                    "اخیراً بیش از مقدار برچسب کود داده‌ام",
                ],
                key="assessment_fertilizer",
            )
            spreading = st.selectbox(
                "نشانه‌ها به برگ‌های دیگر یا گیاهان نزدیک هم رسیده؟",
                ["نامشخص", "بله", "خیر"],
                key="assessment_spreading",
            )

    observations = {
        "symptoms": symptoms,
        "soil_moisture": soil_moisture,
        "affected_leaves": affected_leaves,
        "drainage": drainage,
        "roots": roots,
        "recent_direct_sun": sunlight,
        "light": light,
        "fertilizer": fertilizer,
        "spreading": spreading,
    }
    uploaded = st.file_uploader(
        "عکس اختیاری برگ برای بررسی کمکی رنگ",
        type=["png", "jpg", "jpeg", "webp"],
        help="فایل تصویر تا ۱۰ مگابایت؛ عکس روشن و نزدیک از برگ، با پس‌زمینهٔ ساده انتخاب کن.",
        max_upload_size=10,
    )
    if uploaded is not None:
        try:
            st.image(
                uploaded.getvalue(),
                caption=f"پیش‌نمایش: {uploaded.name}",
                width="stretch",
            )
        except Exception:
            st.warning("پیش‌نمایش این فایل ممکن نشد؛ برای دیدن پیام دقیق، بررسی را اجرا کن.")
    if st.button("ارزیابی نشانه‌ها", type="primary"):
        st.session_state.pop("last_assessment", None)
        if not symptoms:
            st.error("برای بررسی احتمالی، دست‌کم یک نشانه از فهرست انتخاب کن.")
        else:
            photo_result = None
            file_name = ""
            if uploaded is not None:
                checked_photo = analyze_leaf_image(uploaded.getvalue())
                if checked_photo["ok"]:
                    photo_result = checked_photo
                    file_name = uploaded.name
                else:
                    st.error(
                        f"عکس بررسی نشد: {checked_photo['error']} ارزیابی نشانه‌هایی که وارد کردی ادامه دارد."
                    )

            assessment = assess_symptoms(observations)
            assessment["observations"] = observations
            try:
                add_check(
                    plant_id=selected_plant["id"],
                    file_name=file_name,
                    result_label=assessment["label"],
                    green_percent=photo_result["green_percent"] if photo_result else 0,
                    yellow_percent=photo_result["yellow_percent"] if photo_result else 0,
                    brown_percent=photo_result["brown_percent"] if photo_result else 0,
                    summary=assessment["summary"],
                    recommendations=assessment["recommendations"],
                    observations=observations,
                    possible_causes=assessment["possible_causes"],
                    attention=assessment["attention"],
                )
                st.session_state["last_assessment"] = {
                    "plant_name": selected_plant["name"],
                    "assessment": assessment,
                    "photo_result": photo_result,
                    "saved": True,
                }
            except Exception as exc:
                st.error(f"ارزیابی انجام شد اما ذخیرهٔ سابقه ممکن نشد: {exc}")
    last = st.session_state.get("last_assessment")
    if last:
        render_analysis_result(
            last["assessment"], last["plant_name"], last["photo_result"], last["saved"]
        )


def render_history(plants: list[dict]) -> None:
    show_page_heading("سابقه و پایش", "history")
    if not plants:
        st.info("برای شروع پایش، ابتدا گیاهی به گلخانه اضافه کن.")
        return
    options = {f"{p['name']} · {p['plant_type']}": p for p in plants}
    label = st.selectbox("نمایش سابقهٔ کدام گیاه؟", list(options), key="history_plant")
    selected = options[label]
    checks = get_checks(plant_id=selected["id"])
    if not checks:
        st.info("برای این گیاه هنوز بررسی‌ای ثبت نشده است.")
        return
    st.caption("زمان‌ها بر اساس ساعت دستگاهی است که برنامه را اجرا می‌کند.")
    for check in checks:
        with st.expander(f"{check['checked_at']} · {check['result_label']}", expanded=False):
            st.write(check["summary"])
            if check["file_name"]:
                st.caption(f"عکس بررسی‌شده: {check['file_name']}")
                c1, c2, c3 = st.columns(3)
                c1.metric("رنگ سبز", f"{check['green_percent']}٪")
                c2.metric("رنگ زرد", f"{check['yellow_percent']}٪")
                c3.metric("رنگ قهوه‌ای", f"{check['brown_percent']}٪")
                st.caption("این درصدها فقط دسته‌بندی سادهٔ پیکسل‌های کل عکس هستند.")
            st.markdown("**نشانه‌ها و شرایط ثبت‌شده**")
            render_observations(check["observations"])
            if check["possible_causes"]:
                st.markdown("**علت‌های احتمالی ذخیره‌شده**")
                for cause in check["possible_causes"]:
                    st.markdown(f"#### {cause['title']}")
                    st.markdown("نشانه‌های همخوان: " + "، ".join(cause["evidence"]))
                    for tip in cause["recommendations"]:
                        st.markdown(f"- {tip}")
            else:
                st.info("برای این سابقه علت احتمالی مشخصی ثبت نشده است.")
            st.markdown("**پیشنهادهای ثبت‌شده**")
            for tip in check["recommendations"]:
                st.markdown(f"- {tip}")
    st.caption("برای حفظ حریم خصوصی، خود فایل عکس در پایگاه داده ذخیره نمی‌شود؛ نشانه‌ها، نتیجه و نام عکس معتبر ثبت می‌شوند.")


def render_statistics(plants: list[dict], checks: list[dict], stats: dict) -> None:
    show_page_heading("آمار گلخانه", "history")
    if not checks:
        st.info("هنوز دادهٔ بررسی‌ای وجود ندارد؛ بعد از ثبت اولین بررسی، نمودارها اینجا نمایش داده می‌شوند.")
        return
    c1, c2, c3 = st.columns(3)
    with c1:
        stat_card("تعداد گیاهان", stats["plants"], "ثبت‌شده در گلخانه", "🪴")
    with c2:
        stat_card("تعداد بررسی‌ها", stats["checks"], "در همهٔ گیاهان", "🔎")
    with c3:
        stat_card("نیازمند بازبینی", stats["needs_attention"], "آخرین بررسی هر گیاه", "🌱")

    st.markdown("<div class='section-heading'>تعداد بررسی برای هر گیاه</div>", unsafe_allow_html=True)
    checks_per_plant = Counter(check["plant_name"] for check in checks)
    st.bar_chart({"تعداد بررسی": dict(checks_per_plant)}, y_label="تعداد", x_label="گیاه")

    st.markdown("<div class='section-heading'>علت‌های احتمالی ثبت‌شده</div>", unsafe_allow_html=True)
    causes = Counter(
        cause["title"]
        for check in checks
        for cause in check["possible_causes"]
    )
    if causes:
        st.bar_chart({"تعداد ثبت": dict(causes)}, y_label="تعداد", x_label="علت احتمالی")
        st.caption("شمارش‌ها از پاسخ‌های ثبت‌شده می‌آیند و میزان شیوع یا تشخیص قطعی را نشان نمی‌دهند.")
    else:
        st.info("در سوابق فعلی علت احتمالی ثبت نشده است؛ نمودار ساختگی نمایش داده نمی‌شود.")


def render_care_guide() -> None:
    show_page_heading("راهنمای مراقبت", "watering")
    st.write("نیاز هر گیاه با نوع گیاه، فصل، اندازهٔ گلدان و شرایط خانه فرق دارد؛ این نکته‌ها عمومی‌اند.")
    sections = [
        (
            "💧 آبیاری",
            "پیش از آبیاری، رطوبت خاک را با انگشت بررسی کن. برنامهٔ ثابت روزانه برای همهٔ گیاهان مناسب نیست. "
            "گلدان باید راه خروج آب داشته باشد و آب اضافی در زیرگلدانی نماند.",
        ),
        (
            "☀️ نور",
            "نور مورد نیاز را با نوع گیاه هماهنگ کن. نور غیرمستقیم روشن برای بسیاری از گیاهان آپارتمانی مناسب است؛ "
            "تغییر ناگهانی از سایه به آفتاب مستقیم ممکن است به برگ آسیب بزند.",
        ),
        (
            "🪴 خاک و گلدان",
            "خاک باید با نیاز گیاه و اندازهٔ گلدان هماهنگ باشد. زهکشی مناسب کمک می‌کند ریشه مدت طولانی در آب نماند.",
        ),
        (
            "🔍 رسیدگی",
            "هر هفته پشت و روی برگ‌ها را نگاه کن، برگ خشک را با ابزار تمیز جدا کن و گیاه تازه‌خریده را مدتی از گیاهان دیگر جدا نگه دار.",
        ),
    ]
    for title, body in sections:
        with st.expander(title, expanded=True):
            st.write(body)
    st.warning("اگر نشانه‌ها سریع گسترش می‌یابند یا گیاه به‌سرعت بدحال می‌شود، از فرد باتجربه یا کارشناس گیاه‌پزشکی کمک بگیر؛ پیشنهادهای برنامه جای بررسی تخصصی را نمی‌گیرند.")


def main() -> None:
    inject_styles()
    try:
        initialize_database()
        plants = get_plants()
        checks = get_checks()
        stats = get_statistics()
    except Exception as exc:
        st.error(f"برنامه نتوانست پایگاه داده را آماده کند: {exc}")
        st.info("مسیر ذخیره‌سازی را با متغیر محیطی GDOCTOR_DB_PATH بررسی کن.")
        st.stop()

    show_brand_header()
    if LOGO_PATH.exists():
        st.sidebar.image(str(LOGO_PATH), width=86)
    st.sidebar.markdown(
        "<div class='sidebar-brand-title'>پزشک گیاهان</div>"
        "<div class='sidebar-brand-copy'>مراقبت آگاهانه از گیاهان خانگی</div>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("### مسیرهای برنامه")
    pages = ["خانه", "گلخانهٔ من", "بررسی گیاه", "سابقه و پایش", "آمار", "راهنمای مراقبت"]
    if st.session_state.get("active_page") not in pages:
        st.session_state["active_page"] = "خانه"
    page = st.sidebar.radio("انتخاب بخش", pages, key="active_page", label_visibility="collapsed")
    st.sidebar.markdown("---")
    st.sidebar.caption("سازنده: بهراد لونی · دانش‌آموز پایهٔ هشتم")
    st.sidebar.caption("جشنوارهٔ جوان خوارزمی · دست‌سازهٔ خلاقانه (آزاد)")

    if page == "خانه":
        render_home(plants, stats)
    elif page == "گلخانهٔ من":
        render_greenhouse(plants)
    elif page == "بررسی گیاه":
        render_check(plants)
    elif page == "سابقه و پایش":
        render_history(plants)
    elif page == "آمار":
        render_statistics(plants, checks, stats)
    else:
        render_care_guide()

    st.markdown(
        "<div class='app-footer'>پزشک گیاهان · همراه کوچک مراقبت از گیاهان خانگی 🌱</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()

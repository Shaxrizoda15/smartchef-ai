import os
import tempfile
import urllib.parse
import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
from ai_engine import (
    analyze_fridge,
    generate_custom_recipe,
    generate_weekly_budget_plan,
    generate_weight_loss_plan,
    analyze_receipt
)
from media_generator import generate_uzbek_audio, generate_recipe_video
from database import (
    init_db,
    register_user,
    login_user,
    add_family_member,
    get_family_members,
    delete_family_member,
    get_family_accounts,
    save_state,
    load_state,
    add_expense_items,
    get_all_expenses,
    clear_expenses,
    add_weight_log,
    get_weight_logs
)

st.set_page_config(
    page_title="SmartChef & Budget AI",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="expanded"
)

init_db()

if not os.getenv("GEMINI_API_KEY") and "GEMINI_API_KEY" in st.secrets:
    os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }

    .stApp {
        background-color: #F4F7F5;
    }

    .hero-banner {
        background: linear-gradient(135deg, #145A32 0%, #1E8449 55%, #27AE60 100%);
        padding: 24px 28px;
        border-radius: 18px;
        color: white;
        margin-bottom: 18px;
        box-shadow: 0 10px 25px rgba(20, 90, 50, 0.15);
    }
    .hero-title {
        font-size: 2rem;
        font-weight: 800;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .hero-sub {
        font-size: 1rem;
        opacity: 0.92;
        margin-top: 6px;
        margin-bottom: 0;
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF;
        border-radius: 16px !important;
        border: 1px solid #E2ECE6 !important;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
        padding: 8px;
    }

    .stButton > button, .stDownloadButton > button, .stLinkButton > a {
        border-radius: 12px !important;
        font-weight: 600 !important;
        padding: 0.55rem 1.1rem !important;
        min-height: 46px !important;
        transition: all 0.2s ease !important;
        border: none !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #1E8449 0%, #145A32 100%) !important;
        color: white !important;
        box-shadow: 0 4px 12px rgba(30, 132, 73, 0.25) !important;
    }
    .stButton > button[kind="primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(30, 132, 73, 0.35) !important;
    }
    .stButton > button[kind="secondary"] {
        background-color: #EBF5EF !important;
        color: #145A32 !important;
        border: 1px solid #C8E6D4 !important;
    }
    .stButton > button[kind="secondary"]:hover {
        background-color: #D6EDE0 !important;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        background-color: #FFFFFF;
        padding: 6px;
        border-radius: 14px;
        border: 1px solid #E2ECE6;
        box-shadow: 0 2px 8px rgba(0,0,0,0.02);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        padding: 10px 14px;
        font-weight: 600;
        color: #4A5568;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1E8449 !important;
        color: #FFFFFF !important;
    }

    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2ECE6;
        padding: 14px 16px;
        border-radius: 14px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.02);
    }

    .alert-box {background-color: #FDEDEC; border-left: 5px solid #E74C3C; padding: 12px 14px; border-radius: 10px; margin-bottom: 10px; color: #78281F;}
    .warn-box {background-color: #FEF9E7; border-left: 5px solid #F1C40F; padding: 12px 14px; border-radius: 10px; margin-bottom: 10px; color: #7D6608;}
    .ok-box {background-color: #EAFAF1; border-left: 5px solid #2ECC71; padding: 12px 14px; border-radius: 10px; margin-bottom: 10px; color: #145A32;}
    .diet-card {background-color: #F8FBF9; border: 1px solid #D4EFDF; padding: 14px 16px; border-radius: 12px; margin-bottom: 12px;}

    section[data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #E2ECE6;
    }
</style>
""", unsafe_allow_html=True)

def render_kitchen_timer():
    timer_html = """
    <div style="background:linear-gradient(135deg, #EAFAF1, #D4EFDF); border:1px solid #A9DFBF; border-radius:14px; padding:12px; text-align:center; font-family:sans-serif;">
        <div style="font-weight:700; color:#145A32; font-size:0.95rem; margin-bottom:8px;">⏱ Aqlli Oshxona Taymeri</div>
        <div style="display:flex; justify-content:center; align-items:center; gap:6px;">
            <input type="number" id="mins" value="10" min="1" max="180" style="width:52px; padding:5px; border-radius:8px; border:1px solid #82E0AA; text-align:center; font-weight:bold;">
            <span style="font-size:0.85rem; color:#1E8449;">daq</span>
            <button onclick="startTimer()" style="background:#1E8449; color:white; border:none; padding:6px 10px; border-radius:8px; cursor:pointer; font-weight:600;">▶</button>
            <button onclick="resetTimer()" style="background:#566573; color:white; border:none; padding:6px 9px; border-radius:8px; cursor:pointer;">⏹</button>
        </div>
        <div id="display" style="font-size:1.65rem; font-weight:800; color:#145A32; margin-top:8px; letter-spacing:1px;">10:00</div>
    </div>
    <script>
    let interval;
    let remaining = 600;
    function updateDisplay() {
        let m = Math.floor(remaining / 60);
        let s = remaining % 60;
        document.getElementById("display").innerText = String(m).padStart(2,'0') + ":" + String(s).padStart(2,'0');
    }
    function startTimer() {
        clearInterval(interval);
        let m = parseInt(document.getElementById("mins").value) || 1;
        remaining = m * 60;
        updateDisplay();
        interval = setInterval(() => {
            remaining--;
            updateDisplay();
            if (remaining <= 0) {
                clearInterval(interval);
                document.getElementById("display").innerText = "🔔 VAQT BO'LDI!";
                try {
                    let ctx = new (window.AudioContext || window.webkitAudioContext)();
                    let osc = ctx.createOscillator();
                    osc.type = "sine";
                    osc.frequency.setValueAtTime(880, ctx.currentTime);
                    osc.connect(ctx.destination);
                    osc.start();
                    osc.stop(ctx.currentTime + 1.2);
                } catch(e) {}
            }
        }, 1000);
    }
    function resetTimer() {
        clearInterval(interval);
        let m = parseInt(document.getElementById("mins").value) || 10;
        remaining = m * 60;
        updateDisplay();
    }
    </script>
    """
    components.html(timer_html, height=130)

def build_printable_html(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="uz">
<head><meta charset="UTF-8"><title>{title}</title>
<style>
body {{ font-family: 'Segoe UI', Arial, sans-serif; padding: 28px; color: #222; line-height: 1.6; }}
h1 {{ color: #145A32; border-bottom: 3px solid #1E8449; padding-bottom: 10px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 14px; }}
th, td {{ border: 1px solid #ccc; padding: 10px; text-align: left; }}
th {{ background-color: #EAFAF1; color: #145A32; }}
</style></head>
<body><h1>🥗 {title}</h1>{body_html}<p style="color:#777;font-size:12px;margin-top:24px;">SmartChef & Budget AI platformasida tayyorlandi.</p></body></html>"""

# ==================== KIRISH VA RO'YXATDAN O'TISH (AUTH GATE) ====================
if "auth_user" not in st.session_state:
    st.session_state["auth_user"] = None

if st.session_state["auth_user"] is None:
    st.markdown("""
    <div class="hero-banner">
        <div class="hero-title">🥗 SmartChef & Budget AI</div>
        <p class="hero-sub">Oilaviy aqlli oshxona, byudjet nazorati, audio/video retseptlar va sog'lom ozish ekotizimi</p>
    </div>
    """, unsafe_allow_html=True)

    _, auth_col, _ = st.columns([1, 1.4, 1])
    with auth_col:
        with st.container(border=True):
            st.markdown("### 🔐 Tizimga kirish yoki Ro'yxatdan o'tish")
            st.caption("Har bir oila o'z shaxsiy bazasiga ega. Oila a'zolaringizni taklif qilib birgalikda boshqaring!")

            auth_tab1, auth_tab2 = st.tabs(["🔑 Kirish", "📝 Yangi Ro'yxatdan O'tish"])

            with auth_tab1:
                with st.form("login_form"):
                    l_user = st.text_input("Login (foydalanuvchi nomi)", placeholder="Masalan: shaxrizoda")
                    l_pass = st.text_input("Parol", type="password", placeholder="••••••")
                    submitted_login = st.form_submit_button("🚀 Kabinetga Kirish", type="primary", use_container_width=True)
                    if submitted_login:
                        ok, msg, u_info = login_user(l_user, l_pass)
                        if ok:
                            st.session_state["auth_user"] = u_info
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

            with auth_tab2:
                with st.form("register_form"):
                    r_name = st.text_input("Ismingiz", placeholder="Masalan: Shaxrizoda")
                    r_user = st.text_input("Login yarating (kamida 3 ta harf)", placeholder="Masalan: shaxrizoda15")
                    r_pass = st.text_input("Parol yarating (kamida 4 ta belgi)", type="password", placeholder="••••••")
                    r_join = st.text_input(
                        "Mavjud oilaga qo'shilish kodi (ixtiyoriy)",
                        placeholder="Yangi oila ochmoqchi bo'lsangiz, bo'sh qoldiring (masalan: OILA-4821)"
                    )
                    submitted_reg = st.form_submit_button("✨ Ro'yxatdan O'tish va Oila Ochish", type="primary", use_container_width=True)
                    if submitted_reg:
                        ok, msg, u_info = register_user(r_user, r_name, r_pass, r_join)
                        if ok:
                            st.session_state["auth_user"] = u_info
                            st.success(f"{msg} Sizning oila kodingiz: {u_info['family_code']}")
                            st.rerun()
                        else:
                            st.error(msg)

    st.stop()

# ==================== TIZIMGA KIRGAN FOYDALANUVCHI PROFILI ====================
current_user = st.session_state["auth_user"]
family_code = current_user["family_code"]
username = current_user["username"]

members_rows = get_family_members(family_code)
total_people = max(len(members_rows), 1)

if members_rows:
    member_descriptions = []
    member_diets = []
    for _, m_name, m_age, m_cat, m_diet in members_rows:
        member_descriptions.append(f"{m_name} ({m_age} yosh, {m_cat})")
        if m_diet:
            member_diets.append(f"{m_name}: {m_diet}")
    family_profile = f"{len(members_rows)} kishi — " + ", ".join(member_descriptions)
    members_diet_summary = "; ".join(member_diets)
else:
    family_profile = "1 nafar katta"
    members_diet_summary = ""

# ==================== YON PANEL (SIDEBAR) ====================
with st.sidebar:
    with st.container(border=True):
        st.markdown(f"### 👤 {current_user['full_name']}")
        st.caption(f"Lavozim: **{current_user['role']}**")
        st.code(f"Oila kodi: {family_code}", language=None)
        if st.button("🚪 Tizimdan chiqish", use_container_width=True):
            st.session_state["auth_user"] = None
            st.session_state["active_family"] = None
            st.rerun()

    st.markdown("### 💰 Oila Byudjeti va Parhez")
    weekly_budget = st.number_input("Haftalik byudjet (so'm)", min_value=50000, max_value=20000000, value=500000, step=50000)

    diet_tags = st.multiselect(
        "Umumiy parhez filtrlari:",
        ["Shakar mumkin emas (Diabet)", "Kam tuzli (Qon bosimi)", "Yog'siz / Parhez", "Sut mahsulotisiz", "Yong'oq allergiyasi"],
        placeholder="Cheklovlarni tanlang..."
    )
    combined_diets = ([members_diet_summary] if members_diet_summary else []) + diet_tags
    diet_notes = ", ".join(combined_diets)

    st.divider()
    render_kitchen_timer()
    st.caption("♿ Inklyuziv rejim: Matnli yo'riqnoma, subtitrli video va o'zbekcha audio gid.")

if st.session_state.get("active_family") != family_code:
    st.session_state["active_family"] = family_code
    for state_key in ["fridge_result", "custom_recipe", "budget_plan", "weight_loss_plan"]:
        st.session_state[state_key] = load_state(family_code, state_key)

# ==================== YUQORI HERO BANNER & KPI PANEL ====================
st.markdown(f"""
<div class="hero-banner">
    <div class="hero-title">🥗 SmartChef & Budget AI</div>
    <p class="hero-sub">Xush kelibsiz, {current_user['full_name']}! Oila kodi: <b>{family_code}</b> — Aqlli muzlatkich, byudjet va sog'lom ovqatlanish tizimi</p>
</div>
""", unsafe_allow_html=True)

fridge_count = len(st.session_state["fridge_result"].get("topilgan_mahsulotlar", [])) if st.session_state.get("fridge_result") else 0
all_exp = get_all_expenses(family_code)
total_spent = sum(row[4] for row in all_exp) if all_exp else 0

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("👨‍👩‍👧‍👦 Oila a'zolari", f"{total_people} kishi")
kpi2.metric("💰 Haftalik byudjet", f"{weekly_budget:,.0f} so'm")
kpi3.metric("❄️ Muzlatkich zaxirasi", f"{fridge_count} xil mahsulot")
kpi4.metric("🧾 Oila xarajati", f"{total_spent:,.0f} so'm")

st.write("")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "❄️ Muzlatkich",
    "👨‍🍳 Retseptlar",
    "📅 Haftalik Menyu",
    "🏃 Ozish Ratsioni",
    "🧾 Chek & Statistika",
    "👨‍👩‍👧‍👦 Oila Boshqaruvi"
])

# ==================== 1-TAB: MUZLATKICH AUDITI ====================
with tab1:
    col1, col2 = st.columns([1, 1], gap="medium")

    with col1:
        with st.container(border=True):
            st.markdown("#### 📸 Muzlatkich rasmi")
            input_method = st.radio("Kiritish usuli:", ["Fayl yuklash", "Kamera orqali olish"], horizontal=True)
            uploaded_image = None
            if input_method == "Fayl yuklash":
                img_file = st.file_uploader("Rasmni tanlang (JPG, PNG, WEBP)", type=["jpg", "jpeg", "png", "webp"], key="fridge_up")
                if img_file:
                    uploaded_image = Image.open(img_file)
            else:
                cam_file = st.camera_input("Muzlatkichni rasmga oling", key="fridge_cam")
                if cam_file:
                    uploaded_image = Image.open(cam_file)

            if uploaded_image:
                st.image(uploaded_image, caption="Yuklangan muzlatkich rasmi", use_container_width=True)

    with col2:
        with st.container(border=True):
            st.markdown("#### ✍️ Bor mahsulotlarni yozing")
            text_items = st.text_area(
                "Mahsulotlarni vergul bilan kiriting:",
                height=175,
                placeholder="Masalan: 3 ta tuxum, pomidor, bodring, ochilgan sut, tovuq filesi, kartoshka, ko'kat..."
            )
            st.caption(f"👨‍👩‍👧‍👦 AI hozir sizning oilangiz ({total_people} kishi) tarkibiga moslab tahlil qiladi.")

    if st.button("🔍 Muzlatkichni Tahlil Qilish", type="primary", use_container_width=True):
        if uploaded_image is None and not text_items.strip():
            st.warning("Avval muzlatkich rasmini yuklang yoki mahsulotlarni yozing!")
        else:
            with st.status("🧠 AI muzlatkichingizni tahlil qilmoqda...", expanded=True) as status:
                st.write("📦 Mahsulotlar va ularning holati aniqlanmoqda...")
                try:
                    res_data = analyze_fridge(
                        image=uploaded_image,
                        text_items=text_items,
                        family_profile=family_profile,
                        diet_notes=diet_notes
                    )
                    st.write("🍳 Oila a'zolaringiz yoshi va parheziga mos taomlar tuzilmoqda...")
                    st.session_state["fridge_result"] = res_data
                    save_state(family_code, "fridge_result", res_data)
                    status.update(label="✅ Tahlil muvaffaqiyatli yakunlandi!", state="complete", expanded=False)
                    st.rerun()
                except Exception as e:
                    status.update(label="❌ Xatolik yuz berdi", state="error")
                    st.error(f"Xatolik: {e}")

    if st.session_state.get("fridge_result"):
        res = st.session_state["fridge_result"]
        st.write("")

        c1, c2 = st.columns([1, 1], gap="medium")
        with c1:
            with st.container(border=True):
                st.markdown("#### 📦 Aniqlangan mahsulotlar")
                items_list = res.get("topilgan_mahsulotlar", [])
                if items_list:
                    for item in items_list:
                        holat = item.get("holati", "")
                        badge = "🔴" if "tez" in holat.lower() or "yaqin" in holat.lower() else "🟢"
                        st.markdown(f"- {badge} **{item.get('nomi')}** ({item.get('taxminiy_miqdor')}) — *{holat}*")
                else:
                    st.info("Muzlatkichda mahsulot qolmadi.")

        with c2:
            with st.container(border=True):
                st.markdown("#### ⏳ Tez ishlatish shart!")
                urgent = res.get("tez_ishlatish_kerak", [])
                if urgent:
                    for u in urgent:
                        st.markdown(f'<div class="alert-box">⚠️ {u}</div>', unsafe_allow_html=True)
                else:
                    st.markdown('<div class="ok-box">✅ Barcha mahsulotlar yangi holatda!</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown("#### ❄️ Saqlash xatolari va uzoqroq saqlash sirlari")
            mistakes = res.get("saqlash_xatolari", [])
            if mistakes:
                for m in mistakes:
                    st.markdown(f"""
                    <div class="warn-box">
                        <strong>❗ {m.get('mahsulot')}:</strong> {m.get('muammo')}<br>
                        <strong>✅ To'g'ri saqlash:</strong> {m.get('togri_usul')}
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.markdown('<div class="ok-box">✅ Mahsulotlar to\'g\'ri saqlanmoqda!</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown(f"#### 🍽️ Oilangiz ({total_people} kishi) uchun tavsiya etilgan taomlar")
            meals = res.get("tavsiya_taomlar", [])
            if meals:
                meal_tabs = st.tabs([f"🍲 {m.get('taom_nomi')}" for m in meals])

                for idx, (tab, meal) in enumerate(zip(meal_tabs, meals)):
                    with tab:
                        mc1, mc2 = st.columns([1, 1.5], gap="medium")
                        with mc1:
                            st.info(f"⏱ **Vaqt:** {meal.get('tayyorlash_vaqti')}  \n🔥 **Kaloriya:** {meal.get('kaloriya_1_porsiya')}")
                            st.markdown("**🛒 Masalliqlar:**")
                            for ing in meal.get("ishlatiladigan_mahsulotlar", []):
                                st.write(f"• {ing}")

                            if st.button("✅ Tayyorladim! (Bazadan ayirish)", key=f"cooked_{idx}", use_container_width=True):
                                used_names = [u.lower() for u in meal.get("ishlatilgan_asosiy_nomlar", [])]
                                updated_items = [
                                    it for it in res.get("topilgan_mahsulotlar", [])
                                    if not any(un in it.get("nomi", "").lower() for un in used_names)
                                ]
                                res["topilgan_mahsulotlar"] = updated_items
                                st.session_state["fridge_result"] = res
                                save_state(family_code, "fridge_result", res)
                                st.success("Ishlatilgan mahsulotlar muzlatkich ro'yxatidan olib tashlandi!")
                                st.rerun()

                        with mc2:
                            st.markdown("**👨‍🍳 Tayyorlash bosqichlari:**")
                            steps = meal.get("qadamlar", [])
                            for s in steps:
                                st.write(s)

                            b1, b2 = st.columns(2)
                            with b1:
                                if st.button("🔊 O'zbekcha Audio Gid", key=f"aud_f_{idx}", use_container_width=True):
                                    with st.spinner("Ovoz yozilmoqda..."):
                                        full_text = f"{meal.get('taom_nomi')} tayyorlash usuli. " + " ".join(steps)
                                        tmp_mp3 = os.path.join(tempfile.gettempdir(), f"fridge_meal_{family_code}_{idx}.mp3")
                                        generate_uzbek_audio(full_text, tmp_mp3)
                                        st.audio(tmp_mp3)
                            with b2:
                                if st.button("🎬 Video-Retsept Yaratish", key=f"vid_f_{idx}", use_container_width=True):
                                    with st.spinner("Video-kartochkalar yig'ilmoqda..."):
                                        tmp_mp4 = os.path.join(tempfile.gettempdir(), f"fridge_meal_{family_code}_{idx}.mp4")
                                        generate_recipe_video(meal.get("taom_nomi"), steps, tmp_mp4)
                                        st.video(tmp_mp4)

# ==================== 2-TAB: PORSIYA KALKULYATORI & VIDEO ====================
with tab2:
    with st.container(border=True):
        st.markdown("#### 🧮 Porsiya Kalkulyatori va Multimedia Retsept")
        p_col1, p_col2 = st.columns([2, 1])
        with p_col1:
            desired_dish = st.text_input("Qaysi taomni tayyorlamoqchisiz?", placeholder="Masalan: Buxorocha osh, Mastava, Tovuq shashlik, Dimlama...")
        with p_col2:
            custom_people = st.text_input("Kimlar uchun:", value=f"{total_people} kishilik oila")

        if st.button("📋 Aniq Masalliqlar va Multimedia Retsept Tuzish", type="primary", use_container_width=True):
            if not desired_dish.strip():
                st.warning("Iltimos, taom nomini yozing!")
            else:
                with st.spinner(f"{desired_dish} uchun retsept hisoblanmoqda..."):
                    try:
                        known_items = ""
                        if st.session_state.get("fridge_result"):
                            known_items = ", ".join([x["nomi"] for x in st.session_state["fridge_result"].get("topilgan_mahsulotlar", [])])
                        crec_data = generate_custom_recipe(
                            dish_name=desired_dish,
                            family_profile=f"{custom_people} ({family_profile})",
                            available_items=known_items,
                            diet_notes=diet_notes
                        )
                        st.session_state["custom_recipe"] = crec_data
                        save_state(family_code, "custom_recipe", crec_data)
                    except Exception as e:
                        st.error(f"Xatolik: {e}")

    if st.session_state.get("custom_recipe"):
        crec = st.session_state["custom_recipe"]
        with st.container(border=True):
            st.markdown(f"### 🍲 {crec.get('taom_nomi')} — {custom_people}")
            st.caption(f"⏱ Vaqt: {crec.get('tayyorlash_vaqti')} | 🔥 1 porsiya: {crec.get('umumiy_kaloriya_1_porsiya')}")

            rc1, rc2 = st.columns([1, 1.5], gap="medium")
            with rc1:
                st.markdown("**⚖️ Aniq masalliqlar ro'yxati:**")
                recipe_share_lines = [f"🍲 {crec.get('taom_nomi')} ({custom_people}):"]
                for m in crec.get("masalliqlar", []):
                    status_icon = "✅" if m.get("uyda_bormi") == "Ha" else "🛒"
                    line = f"{status_icon} {m.get('nomi')} — {m.get('miqdori')}"
                    st.write(line)
                    recipe_share_lines.append(line)

                st.success(f"💡 **Oshpaz siri:** {crec.get('oshpaz_siri')}")

                yt_query = urllib.parse.quote(f"{crec.get('taom_nomi')} tayyorlash retsepti")
                st.link_button("▶️ YouTube'da video retseptlarni ko'rish", f"https://www.youtube.com/results?search_query={yt_query}", use_container_width=True)

                tg_text = urllib.parse.quote("\n".join(recipe_share_lines))
                st.link_button("📲 Retseptni Telegram'ga yuborish", f"https://t.me/share/url?url=SmartChef&text={tg_text}", use_container_width=True)

            with rc2:
                st.markdown("**📝 Qadamma-qadam ko'rsatma:**")
                c_steps = crec.get("qadamlar", [])
                for step in c_steps:
                    st.write(step)

                st.divider()
                ab1, ab2 = st.columns(2)
                with ab1:
                    if st.button("🔊 Audio Yo'riqnoma (MP3)", key="custom_audio_btn", use_container_width=True):
                        with st.spinner("O'zbekcha ovoz yaratilmoqda..."):
                            txt = f"{crec.get('taom_nomi')} retsepti. " + " ".join(c_steps)
                            c_mp3 = os.path.join(tempfile.gettempdir(), f"custom_recipe_{family_code}.mp3")
                            generate_uzbek_audio(txt, c_mp3)
                            st.audio(c_mp3)
                with ab2:
                    if st.button("🎬 Subtitrli Video Yaratish (MP4)", key="custom_video_btn", use_container_width=True):
                        with st.spinner("Video kartochkalar birlashtirilmoqda..."):
                            c_mp4 = os.path.join(tempfile.gettempdir(), f"custom_recipe_{family_code}.mp4")
                            generate_recipe_video(crec.get("taom_nomi"), c_steps, c_mp4)
                            st.video(c_mp4)

# ==================== 3-TAB: 3 REJIMLI HAFTALIK MENYU & BOZORLIK ====================
with tab3:
    with st.container(border=True):
        st.markdown(f"#### 📅 Oilangiz ({total_people} kishi) uchun 7 kunlik aqlli taomnoma")

        t_col1, t_col2 = st.columns([2.2, 1])
        with t_col1:
            tier_choice = st.radio(
                "Ovqatlanish rejimini tanlang:",
                [
                    "🌱 Tejamkor (Hamyonbop)",
                    "⚖️ Muvozanatli (Klassik)",
                    "👑 Premium (Boyitilgan)"
                ],
                index=1,
                horizontal=True
            )
        with t_col2:
            health_focus = st.checkbox("🥗 Sog'lom ovqatlanish qoidalariga qat'iy rioya qilish", value=True)

        mode_descriptions = {
            "🌱 Tejamkor (Hamyonbop)": "💡 **Tejamkor rejim:** Byudjetning ~30% qismini tejaydi. Tovuq go'shti, dukkaklilar (mosh, no'xat), tuxum, grechka va mavsumiy sabzavotlardan to'yimli milliy taomlar tuzadi.",
            "⚖️ Muvozanatli (Klassik)": "💡 **Muvozanatli rejim:** Belgilangan haftalik byudjet doirasida mol va tovuq go'shti, sut mahsulotlari, sabzavot va mevalar muvozanatida klassik oilaviy menyu tuzadi.",
            "👑 Premium (Boyitilgan)": "💡 **Premium rejim:** Lahm mol go'shti, baliq, pishloq, yong'oq, zaytun yog'i va xilma-xil mevalar qo'shilgan kengaytirilgan delikates taomnoma tuzadi."
        }
        st.caption(mode_descriptions[tier_choice])

        min_recommended = {
            "🌱 Tejamkor (Hamyonbop)": 70000 * total_people,
            "⚖️ Muvozanatli (Klassik)": 135000 * total_people,
            "👑 Premium (Boyitilgan)": 260000 * total_people
        }
        rec_sum = min_recommended[tier_choice]
        if weekly_budget < rec_sum:
            st.warning(f"⚠️ **Eslatma:** {total_people} kishilik oila uchun **{tier_choice}** rejimida kamida **{rec_sum:,} so'm** haftalik byudjet tavsiya etiladi (hozirgi byudjet: {weekly_budget:,} so'm).")

        pantry_list = []
        if st.session_state.get("fridge_result"):
            pantry_list = [x["nomi"] for x in st.session_state["fridge_result"].get("topilgan_mahsulotlar", [])]
        if pantry_list:
            st.caption(f"🔗 **Muzlatkich bilan bog'langan:** Uyda bor mahsulotlar ({', '.join(pantry_list)}) bozorlik ro'yxatidan avtomatik ayiriladi.")

        if st.button(f"✨ {tier_choice} Bo'yicha 7 Kunlik Menyu Tuzish", type="primary", use_container_width=True):
            with st.spinner(f"{tier_choice} rejimida real bozor narxlari hisoblanmoqda..."):
                try:
                    bplan_data = generate_weekly_budget_plan(
                        family_profile=family_profile,
                        weekly_budget=weekly_budget,
                        tier=tier_choice,
                        health_focus=health_focus,
                        pantry_items=", ".join(pantry_list),
                        diet_notes=diet_notes
                    )
                    st.session_state["budget_plan"] = bplan_data
                    save_state(family_code, "budget_plan", bplan_data)
                except Exception as e:
                    st.error(f"Xatolik: {e}")

    if st.session_state.get("budget_plan"):
        bplan = st.session_state["budget_plan"]
        st.write("")
        m1, m2, m3 = st.columns(3)
        m1.metric("💰 Taxminiy xarajat", bplan.get("taxminiy_umumiy_xarajat"))
        m2.metric("📉 Tejalgan mablag'", bplan.get("tejalgan_summa"))
        m3.metric("🥗 Sog'lomlik indeksi", bplan.get("soglomlik_indeksi", "Yuqori"))

        st.info(f"💡 **Mutaxassis maslahati:** {bplan.get('tejamkorlik_va_salomatlik_maslahati')}")

        uydan = bplan.get("uydan_ishlatiladiganlar", [])
        if uydan:
            st.success(f"🏠 **Sotib olinmaydi (uyda bor):** {', '.join(uydan)}")

        bp_col1, bp_col2 = st.columns([1, 1.4], gap="medium")
        with bp_col1:
            with st.container(border=True):
                st.markdown("#### 🛒 Bozorlik Ro'yxati")
                html_items = ""
                tg_shop_lines = [f"🛒 SmartChef Bozorlik ({tier_choice}):"]
                for i, item in enumerate(bplan.get("bozorlik_royxati", [])):
                    line_txt = f"{item.get('mahsulot')} — {item.get('miqdori')} (~{item.get('taxminiy_narxi')})"
                    st.checkbox(f"**{item.get('mahsulot')}** — {item.get('miqdori')} (~{item.get('taxminiy_narxi')})", key=f"shop_chk_{family_code}_{i}")
                    html_items += f"<li>{line_txt}</li>"
                    tg_shop_lines.append(f"• {line_txt}")

                html_rows = ""
                for d in bplan.get("haftalik_menyu", []):
                    html_rows += f"<tr><td><b>{d.get('kun')}</b></td><td>{d.get('nonushta')}</td><td>{d.get('tushlik')}</td><td>{d.get('kechki_ovqat')}</td></tr>"

                printable_html = build_printable_html(
                    f"Haftalik Menyu va Bozorlik ({bplan.get('tanlangan_daraja', '')})",
                    f"<h3>🛒 Bozorlik Ro'yxati</h3><ul>{html_items}</ul><h3>🗓️ 7 Kunlik Taomnoma</h3><table><tr><th>Kun</th><th>Nonushta</th><th>Tushlik</th><th>Kechki ovqat</th></tr>{html_rows}</table>"
                )
                st.download_button(
                    label="📥 Menyuni Yuklab Olish (HTML/Chop etish)",
                    data=printable_html,
                    file_name="smartchef_menyu_bozorlik.html",
                    mime="text/html",
                    use_container_width=True
                )
                tg_shop_url = urllib.parse.quote("\n".join(tg_shop_lines))
                st.link_button("📲 Bozorlikni Telegram'ga yuborish", f"https://t.me/share/url?url=SmartChef&text={tg_shop_url}", use_container_width=True)

        with bp_col2:
            with st.container(border=True):
                st.markdown("#### 🗓️ 7 Kunlik Taomnoma")
                menu_df = pd.DataFrame(bplan.get("haftalik_menyu", []))
                if not menu_df.empty:
                    st.dataframe(menu_df, use_container_width=True, hide_index=True)

# ==================== 4-TAB: QIYNALMAY OZISH RATSIONI ====================
with tab4:
    with st.container(border=True):
        st.markdown(f"#### 🏃‍♂️ {current_user['full_name']} uchun shaxsiy sog'lom ozish ratsioni")
        st.caption("Keskin ochlik va qimmat dorilarsiz, o'zimizning tabiiy mahsulotlar asosida tuzilgan shaxsiy taomnoma.")

        w_col1, w_col2, w_col3, w_col4 = st.columns(4)
        with w_col1:
            cur_weight = st.number_input("Hozirgi vazn (kg)", min_value=40.0, max_value=250.0, value=88.0, step=0.5)
        with w_col2:
            tar_weight = st.number_input("Maqsad vazn (kg)", min_value=35.0, max_value=200.0, value=72.0, step=0.5)
        with w_col3:
            height_cm = st.number_input("Bo'yingiz (sm)", min_value=130, max_value=220, value=172)
        with w_col4:
            gender = st.selectbox("Jinsingiz", ["Ayol", "Erkak"])

        w_col5, w_col6 = st.columns(2)
        with w_col5:
            activity = st.selectbox(
                "Kunlik harakat darajasi",
                ["Kam harakat (o'tirib ishlash)", "O'rtacha (kuniga 30-40 daqiqa piyoda yurish)", "Faol (sport bilan shug'ullanaman)"]
            )
        with w_col6:
            wl_budget_tier = st.selectbox(
                "Mahsulotlar byudjeti rejimi",
                ["🌱 Tejamkor (Hamyonbop mahsulotlar)", "⚖️ Muvozanatli (Klassik)", "👑 Premium (Boyitilgan)"]
            )

        if st.button("🥗 Shaxsiy Ozish Ratsionini Tuzish", type="primary", use_container_width=True):
            with st.spinner("Diyetolog AI siz uchun och qoldirmaydigan kunlik ratsionni hisoblamoqda..."):
                try:
                    wplan_data = generate_weight_loss_plan(
                        current_weight=cur_weight,
                        target_weight=tar_weight,
                        height_cm=height_cm,
                        gender=gender,
                        activity_level=activity,
                        budget_tier=wl_budget_tier,
                        diet_notes=diet_notes
                    )
                    st.session_state["weight_loss_plan"] = wplan_data
                    save_state(username, "weight_loss_plan", wplan_data)
                    add_weight_log(username, cur_weight)
                except Exception as e:
                    st.error(f"Xatolik: {e}")

    user_wplan = st.session_state.get("weight_loss_plan") or load_state(username, "weight_loss_plan")
    if user_wplan:
        st.write("")
        st.info(f"📊 **Holat tahlili:** {user_wplan.get('tmi_holati')}")

        km1, km2, km3, km4, km5 = st.columns(5)
        bju = user_wplan.get("bju_balansi", {})
        km1.metric("🔥 Kunlik kaloriya", user_wplan.get("kunlik_kaloriya_meyori"))
        km2.metric("💧 Suv me'yori", user_wplan.get("kunlik_suv_meyori"))
        km3.metric("🥩 Oqsil", bju.get("oqsil"))
        km4.metric("🥑 Yog'", bju.get("yog"))
        km5.metric("🌾 Uglevod", bju.get("uglevod"))

        with st.container(border=True):
            st.markdown("#### 🍽️ Kunlik 4 mahallik to'yimli ratsion")
            wl_html = ""
            for meal in user_wplan.get("kunlik_ratsion", []):
                st.markdown(f"""
                <div class="diet-card">
                    <strong>⏰ {meal.get('vaqt')} — {meal.get('taom_nomi')}</strong> ({meal.get('kaloriya')})<br>
                    <span>🥗 <b>Tarkibi:</b> {meal.get('tarkibi_va_miqdori')}</span><br>
                    <small style="color:#1E8449;">✨ {meal.get('nega_foydali')}</small>
                </div>
                """, unsafe_allow_html=True)
                wl_html += f"<p><b>{meal.get('vaqt')} — {meal.get('taom_nomi')} ({meal.get('kaloriya')})</b><br>{meal.get('tarkibi_va_miqdori')}</p>"

            st.markdown("#### 💡 Qiynalmay ozish sirlari")
            for tip in user_wplan.get("qiynalmay_ozish_sirlari", []):
                st.success(f"✅ {tip}")

            st.download_button(
                label="📥 Kunlik Ozish Ratsionini Yuklab Olish (HTML)",
                data=build_printable_html(f"Shaxsiy Sog'lom Ozish Ratsioni ({user_wplan.get('kunlik_kaloriya_meyori')})", wl_html),
                file_name="soglom_ozish_ratsioni.html",
                mime="text/html",
                use_container_width=True
            )

    with st.container(border=True):
        st.markdown("#### 📈 Shaxsiy vazn o'zgarishi kundaligi (Weight Tracker)")
        wt_c1, wt_c2 = st.columns([1, 2], gap="medium")
        with wt_c1:
            new_wt = st.number_input("Bugungi vazningiz (kg):", min_value=35.0, max_value=250.0, value=cur_weight, step=0.2)
            if st.button("➕ Vaznni Saqlash", use_container_width=True):
                add_weight_log(username, new_wt)
                st.success("Vazn ko'rsatkichi saqlandi!")
                st.rerun()
        with wt_c2:
            w_logs = get_weight_logs(username)
            if len(w_logs) >= 1:
                df_w = pd.DataFrame(w_logs, columns=["Sana", "Vazn (kg)"])
                fig_w = px.line(df_w, x="Sana", y="Vazn (kg)", markers=True, title="Vazn o'zgarish grafigi")
                fig_w.update_traces(line_color="#1E8449", marker_size=8)
                st.plotly_chart(fig_w, use_container_width=True)
            else:
                st.caption("Vazn o'zgarishini kuzatish uchun bugungi vazningizni saqlang.")

# ==================== 5-TAB: CHEK TAHLILI & STATISTIKA ====================
with tab5:
    with st.container(border=True):
        st.markdown("#### 🧾 Do'kon chekini skanerlash va xarajatlarni kuzatish")
        ch_col1, ch_col2 = st.columns([1, 1], gap="medium")

        with ch_col1:
            receipt_file = st.file_uploader("Do'kon yoki supermarket cheki rasmini yuklang", type=["jpg", "jpeg", "png", "webp"], key="rec_up")
            receipt_img = Image.open(receipt_file) if receipt_file else None
            if receipt_img:
                st.image(receipt_img, caption="Chek rasmi", use_container_width=True)

        with ch_col2:
            manual_exp = st.text_area(
                "Yoki bugungi xaridlaringizni matn bilan yozing:",
                height=145,
                placeholder="Masalan: Mol go'shti 1 kg - 95000, Kartoshka 3 kg - 18000, Sut 2 litr - 24000, Shirinlik - 30000"
            )

        if st.button("➕ Chekni Tahlil Qilish va Oila Bazasiga Saqlash", type="primary", use_container_width=True):
            if receipt_img is None and not manual_exp.strip():
                st.warning("Chek rasmini yuklang yoki xaridlar matnini kiriting!")
            else:
                with st.spinner("Chek o'qilmoqda va toifalarga ajratilmoqda..."):
                    try:
                        rec_data = analyze_receipt(image=receipt_img, manual_text=manual_exp)
                        items = rec_data.get("xaridlar", [])
                        if items:
                            add_expense_items(family_code, items)
                            st.success(f"✅ {len(items)} ta mahsulot oilaviy xarajatlar bazasiga qo'shildi!")
                        st.info(f"📊 **AI Tahlili:** {rec_data.get('moliyaviy_xulosa')}")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Xatolik: {e}")

    expenses = get_all_expenses(family_code)
    if expenses:
        with st.container(border=True):
            df_exp = pd.DataFrame(expenses, columns=["ID", "Sana", "Mahsulot", "Toifa", "Summa"])
            st.metric("💳 Umumiy oilaviy xarajat", f"{df_exp['Summa'].sum():,.0f} so'm")

            g_col1, g_col2 = st.columns([1, 1], gap="medium")
            with g_col1:
                fig = px.pie(df_exp, values="Summa", names="Toifa", title="Xarajatlar taqsimoti", hole=0.45)
                st.plotly_chart(fig, use_container_width=True)
            with g_col2:
                st.dataframe(df_exp[["Sana", "Mahsulot", "Toifa", "Summa"]], use_container_width=True, hide_index=True)

            if st.button("🗑️ Xarajatlar tarixini tozalash"):
                clear_expenses(family_code)
                st.rerun()
    else:
        st.caption("Hozircha saqlangan cheklar yo'q. Yuqoridan chek yuklang yoki xarid yozib sinab ko'ring!")

# ==================== 6-TAB: OILA A'ZOLARINI BOSHQARISH ====================
with tab6:
    fam_c1, fam_c2 = st.columns([1, 1.3], gap="medium")

    with fam_c1:
        with st.container(border=True):
            st.markdown("#### ➕ Yangi oila a'zosini qo'shish")
            st.caption("Qo'shilgan har bir a'zoning yoshi va parhezi AI menyu hamda retseptlarida avtomatik hisobga olinadi.")

            with st.form("add_member_form", clear_on_submit=True):
                m_name = st.text_input("A'zoning ismi", placeholder="Masalan: Shaxrizoda yoki Buvi")
                mc_1, mc_2 = st.columns(2)
                with mc_1:
                    m_age = st.number_input("Yoshi", min_value=1, max_value=110, value=10)
                with mc_2:
                    m_cat = st.selectbox("Toifasi", ["Katta", "Bola (12 yoshgacha)", "Keksa"])
                m_diet = st.text_input("Shaxsiy parhez / allergiya (ixtiyoriy)", placeholder="Masalan: shakar mumkin emas, sut ichmaydi...")

                if st.form_submit_button("✅ Oilaga Qo'shish", type="primary", use_container_width=True):
                    if not m_name.strip():
                        st.warning("Iltimos, oila a'zosining ismini kiriting!")
                    else:
                        add_family_member(family_code, m_name, m_age, m_cat, m_diet)
                        st.success(f"{m_name} oila ro'yxatiga qo'shildi!")
                        st.rerun()

        with st.container(border=True):
            st.markdown("#### 🔗 Yaqinlarni saytga taklif qilish")
            st.write(f"Oila a'zolaringiz saytda ro'yxatdan o'tayotganda **`{family_code}`** kodini kiritsalar, ular ham sizning umumiy muzlatkich va menyuingizga ulanadilar!")
            invite_msg = urllib.parse.quote(
                f"Salom! SmartChef & Budget AI ilovasidagi oilaviy oshxonamizga qo'shiling.\n"
                f"Ro'yxatdan o'tishda ushbu Oila kodini kiriting: {family_code}"
            )
            st.link_button("📲 Taklif kodini Telegram'dan yuborish", f"https://t.me/share/url?url=SmartChef&text={invite_msg}", use_container_width=True)

    with fam_c2:
        with st.container(border=True):
            st.markdown(f"#### 👨‍👩‍👧‍👦 Oila a'zolari ro'yxati ({len(members_rows)} kishi)")
            if members_rows:
                for mem_id, name, age, cat, diet in members_rows:
                    row_c1, row_c2 = st.columns([4, 1])
                    with row_c1:
                        diet_badge = f" — 🩺 *{diet}*" if diet else ""
                        st.markdown(f"**{name}** ({age} yosh, {cat}){diet_badge}")
                    with row_c2:
                        if len(members_rows) > 1:
                            if st.button("🗑️", key=f"del_mem_{mem_id}", help="O'chirish"):
                                delete_family_member(mem_id)
                                st.rerun()
            else:
                st.info("Hozircha oila a'zolari kiritilmagan.")

        with st.container(border=True):
            st.markdown("#### 📱 Ushbu oilaga ulangan akkauntlar")
            accounts = get_family_accounts(family_code)
            if accounts:
                acc_df = pd.DataFrame(accounts, columns=["Ism", "Login", "Maqomi"])
                st.dataframe(acc_df, use_container_width=True, hide_index=True)
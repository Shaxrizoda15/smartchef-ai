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
    layout="wide"
)

init_db()

# API kalitni ham .env dan, ham Streamlit Cloud Secrets dan o'qish
if not os.getenv("GEMINI_API_KEY") and "GEMINI_API_KEY" in st.secrets:
    os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]

st.markdown("""
<style>
    .main-title {font-size: 2.2rem; font-weight: 800; color: #1E8449; margin-bottom: 0;}
    .sub-title {font-size: 1.05rem; color: #555; margin-bottom: 1.2rem;}
    .alert-box {background-color: #FDEDEC; border-left: 5px solid #E74C3C; padding: 12px; border-radius: 6px; margin-bottom: 10px;}
    .warn-box {background-color: #FEF9E7; border-left: 5px solid #F1C40F; padding: 12px; border-radius: 6px; margin-bottom: 10px;}
    .ok-box {background-color: #EAFAF1; border-left: 5px solid #2ECC71; padding: 12px; border-radius: 6px; margin-bottom: 10px;}
    .diet-card {background-color: #F4F9F6; border: 1px solid #D4EFDF; padding: 14px; border-radius: 10px; margin-bottom: 12px;}
</style>
""", unsafe_allow_html=True)

def render_kitchen_timer():
    """Oshxonada ovqat pishayotganda ovozli signal beruvchi jonli taymer."""
    timer_html = """
    <div style="background:#EAFAF1; border:1px solid #2ECC71; border-radius:10px; padding:10px; text-align:center; font-family:sans-serif;">
        <div style="font-weight:bold; color:#1E8449; margin-bottom:6px;">⏱ Oshxona Taymeri</div>
        <input type="number" id="mins" value="10" min="1" max="180" style="width:55px; padding:4px; border-radius:5px; border:1px solid #ccc; text-align:center;"> daqiqa
        <button onclick="startTimer()" style="background:#1E8449; color:white; border:none; padding:5px 10px; border-radius:5px; cursor:pointer; margin-left:4px;">▶ Boshlash</button>
        <button onclick="resetTimer()" style="background:#7F8C8D; color:white; border:none; padding:5px 8px; border-radius:5px; cursor:pointer;">⏹</button>
        <div id="display" style="font-size:1.5rem; font-weight:800; color:#145A32; margin-top:6px;">10:00</div>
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
    components.html(timer_html, height=115)

def build_printable_html(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="uz">
<head><meta charset="UTF-8"><title>{title}</title>
<style>
body {{ font-family: Arial, sans-serif; padding: 24px; color: #222; line-height: 1.6; }}
h1 {{ color: #1E8449; border-bottom: 2px solid #1E8449; padding-bottom: 8px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
th, td {{ border: 1px solid #ccc; padding: 8px; text-align: left; }}
th {{ background-color: #EAFAF1; }}
</style></head>
<body><h1>🥗 {title}</h1>{body_html}<p style="color:#777;font-size:12px;margin-top:24px;">SmartChef & Budget AI platformasida tayyorlandi.</p></body></html>"""

st.markdown('<div class="main-title">🥗 SmartChef & Budget AI</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Aqlli muzlatkich auditi, audio/video retseptlar, tabaqalashgan menyu va sog\'lom ozish yordamchisi</div>', unsafe_allow_html=True)

with st.sidebar:
    st.header("🔐 Shaxsiy Oila Kabineti")
    user_id = st.text_input("Oila kodi (har bir foydalanuvchi uchun alohida baza):", value="Oila_2026").strip() or "Oila_2026"

    st.divider()
    st.header("👨‍👩‍👧‍👦 Oila tarkibi va Byudjet")
    adults_count = st.number_input("Kattalar soni", min_value=1, max_value=30, value=2)
    kids_count = st.number_input("Bolalar soni (12 yoshgacha)", min_value=0, max_value=20, value=2)
    seniors_count = st.number_input("Keksalar soni", min_value=0, max_value=10, value=0)

    total_people = adults_count + kids_count + seniors_count
    family_profile = f"{adults_count} nafar katta"
    if kids_count > 0:
        family_profile += f", {kids_count} nafar yosh bola"
    if seniors_count > 0:
        family_profile += f", {seniors_count} nafar keksa"

    weekly_budget = st.number_input("Haftalik byudjet (so'm)", min_value=50000, max_value=20000000, value=500000, step=50000)
    diet_notes = st.text_input("Parhez yoki allergiya", placeholder="Masalan: shakar mumkin emas, yog'siz...")

    st.divider()
    render_kitchen_timer()
    st.caption("♿ Inklyuziv rejim: Subtitrli video, vizual jadvallar va o'zbekcha ovozli audio gid hamma uchun qulay.")

# Tanlangan user_id bo'yicha ma'lumotlarni bazadan yuklash
if st.session_state.get("active_user") != user_id:
    st.session_state["active_user"] = user_id
    for state_key in ["fridge_result", "custom_recipe", "budget_plan", "weight_loss_plan"]:
        st.session_state[state_key] = load_state(user_id, state_key)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "❄️ 1. Muzlatkich Auditi",
    "👨‍🍳 2. Retsept va Audio/Video",
    "📅 3. Tabaqalashgan Menyu & Bozorlik",
    "🏃‍♂️ 4. Qiynalmay Ozish Ratsioni",
    "🧾 5. Chek Tahlili & Statistika"
])

# ==================== 1-TAB: MUZLATKICH AUDITI ====================
with tab1:
    col1, col2 = st.columns([1, 1])

    with col1:
        st.subheader("📸 Muzlatkich rasmi")
        input_method = st.radio("Rasm kiritish:", ["Fayl yuklash", "Kamera orqali olish"], horizontal=True)
        uploaded_image = None
        if input_method == "Fayl yuklash":
            img_file = st.file_uploader("Rasmni tanlang", type=["jpg", "jpeg", "png", "webp"], key="fridge_up")
            if img_file:
                uploaded_image = Image.open(img_file)
        else:
            cam_file = st.camera_input("Muzlatkichni rasmga oling", key="fridge_cam")
            if cam_file:
                uploaded_image = Image.open(cam_file)

        if uploaded_image:
            st.image(uploaded_image, caption="Yuklangan rasm", use_container_width=True)

    with col2:
        st.subheader("✍️ Bor mahsulotlarni yozing")
        text_items = st.text_area(
            "Mahsulotlarni vergul bilan yozing:",
            height=160,
            placeholder="Masalan: pomidor, bodring, banan, ochilgan sut, tovuq filesi, 3 ta tuxum, ko'kat..."
        )

    if st.button("🔍 Muzlatkichni Tahlil Qilish", type="primary", use_container_width=True):
        if uploaded_image is None and not text_items.strip():
            st.warning("Avval rasm yuklang yoki mahsulotlarni yozing!")
        else:
            with st.spinner("AI muzlatkichingizni sinchiklab tekshirmoqda..."):
                try:
                    res_data = analyze_fridge(
                        image=uploaded_image,
                        text_items=text_items,
                        family_profile=family_profile,
                        diet_notes=diet_notes
                    )
                    st.session_state["fridge_result"] = res_data
                    save_state(user_id, "fridge_result", res_data)
                except Exception as e:
                    st.error(f"Xatolik: {e}")

    if st.session_state.get("fridge_result"):
        res = st.session_state["fridge_result"]
        st.divider()

        c1, c2 = st.columns([1, 1])
        with c1:
            st.subheader("📦 Muzlatkichdagi mahsulotlar")
            items_list = res.get("topilgan_mahsulotlar", [])
            if items_list:
                for item in items_list:
                    holat = item.get("holati", "")
                    badge = "🔴" if "tez" in holat.lower() or "yaqin" in holat.lower() else "🟢"
                    st.markdown(f"- {badge} **{item.get('nomi')}** ({item.get('taxminiy_miqdor')}) — *{holat}*")
            else:
                st.info("Muzlatkichda mahsulot qolmadi.")

        with c2:
            st.subheader("⏳ Tez ishlatib yuborish shart!")
            urgent = res.get("tez_ishlatish_kerak", [])
            if urgent:
                for u in urgent:
                    st.markdown(f'<div class="alert-box">⚠️ {u}</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="ok-box">✅ Barcha mahsulotlar yangi holatda!</div>', unsafe_allow_html=True)

        st.subheader("❄️ Saqlash xatolari va uzoqroq saqlash sirlari")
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
            st.markdown('<div class="ok-box">✅ Saqlash qoidalari to\'g\'ri bajarilgan!</div>', unsafe_allow_html=True)

        st.subheader(f"🍽️ Oilangiz ({family_profile}) uchun tavsiya etilgan taomlar")
        meals = res.get("tavsiya_taomlar", [])
        if meals:
            meal_tabs = st.tabs([f"🍲 {m.get('taom_nomi')}" for m in meals])

            for idx, (tab, meal) in enumerate(zip(meal_tabs, meals)):
                with tab:
                    mc1, mc2 = st.columns([1, 1.5])
                    with mc1:
                        st.write(f"**⏱ Vaqt:** {meal.get('tayyorlash_vaqti')}")
                        st.write(f"**🔥 Kaloriya:** {meal.get('kaloriya_1_porsiya')}")
                        st.markdown("**🛒 Masalliqlar:**")
                        for ing in meal.get("ishlatiladigan_mahsulotlar", []):
                            st.write(f"• {ing}")

                        if st.button("✅ Tayyorladim! (Masalliqlarni ro'yxatdan o'chirish)", key=f"cooked_{idx}"):
                            used_names = [u.lower() for u in meal.get("ishlatilgan_asosiy_nomlar", [])]
                            updated_items = [
                                it for it in res.get("topilgan_mahsulotlar", [])
                                if not any(un in it.get("nomi", "").lower() for un in used_names)
                            ]
                            res["topilgan_mahsulotlar"] = updated_items
                            st.session_state["fridge_result"] = res
                            save_state(user_id, "fridge_result", res)
                            st.success("Ishlatilgan mahsulotlar muzlatkich ro'yxatidan olib tashlandi!")
                            st.rerun()

                    with mc2:
                        st.markdown("**👨‍🍳 Tayyorlash bosqichlari:**")
                        steps = meal.get("qadamlar", [])
                        for s in steps:
                            st.write(s)

                        b1, b2 = st.columns(2)
                        with b1:
                            if st.button("🔊 O'zbekcha Audio Gid", key=f"aud_f_{idx}"):
                                with st.spinner("Ovoz yozilmoqda..."):
                                    full_text = f"{meal.get('taom_nomi')} tayyorlash usuli. " + " ".join(steps)
                                    tmp_mp3 = os.path.join(tempfile.gettempdir(), f"fridge_meal_{user_id}_{idx}.mp3")
                                    generate_uzbek_audio(full_text, tmp_mp3)
                                    st.audio(tmp_mp3)
                        with b2:
                            if st.button("🎬 Video-Retsept Yaratish", key=f"vid_f_{idx}"):
                                with st.spinner("Video-kartochkalar va ovoz yig'ilmoqda..."):
                                    tmp_mp4 = os.path.join(tempfile.gettempdir(), f"fridge_meal_{user_id}_{idx}.mp4")
                                    generate_recipe_video(meal.get("taom_nomi"), steps, tmp_mp4)
                                    st.video(tmp_mp4)

# ==================== 2-TAB: PORSIYA KALKULYATORI & VIDEO ====================
with tab2:
    st.subheader("🧮 Istalgan taomni oila tarkibi yoki kishi soniga qarab hisoblash")
    p_col1, p_col2 = st.columns([2, 1])
    with p_col1:
        desired_dish = st.text_input("Qaysi taomni tayyorlamoqchisiz?", placeholder="Masalan: Buxorocha osh, Mastava, Tovuq shashlik, Napoleon torti...")
    with p_col2:
        custom_people = st.text_input("Kimlar uchun (kishi soni):", value=family_profile)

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
                        family_profile=custom_people,
                        available_items=known_items,
                        diet_notes=diet_notes
                    )
                    st.session_state["custom_recipe"] = crec_data
                    save_state(user_id, "custom_recipe", crec_data)
                except Exception as e:
                    st.error(f"Xatolik: {e}")

    if st.session_state.get("custom_recipe"):
        crec = st.session_state["custom_recipe"]
        st.divider()
        st.markdown(f"### 🍲 {crec.get('taom_nomi')} — {crec.get('auditoriya', custom_people)}")
        st.caption(f"⏱ Vaqt: {crec.get('tayyorlash_vaqti')} | 🔥 1 porsiya: {crec.get('umumiy_kaloriya_1_porsiya')}")

        rc1, rc2 = st.columns([1, 1.5])
        with rc1:
            st.markdown("**⚖️ Aniq masalliqlar ro'yxati:**")
            for m in crec.get("masalliqlar", []):
                status_icon = "✅" if m.get("uyda_bormi") == "Ha" else "🛒"
                st.write(f"{status_icon} **{m.get('nomi')}** — {m.get('miqdori')}")
            st.success(f"💡 **Oshpaz siri:** {crec.get('oshpaz_siri')}")

            yt_query = urllib.parse.quote(f"{crec.get('taom_nomi')} tayyorlash retsepti")
            st.link_button("▶️ YouTube'da haqiqiy video retseptlarni ko'rish", f"https://www.youtube.com/results?search_query={yt_query}")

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
                        c_mp3 = os.path.join(tempfile.gettempdir(), f"custom_recipe_{user_id}.mp3")
                        generate_uzbek_audio(txt, c_mp3)
                        st.audio(c_mp3)
            with ab2:
                if st.button("🎬 Subtitrli Video Yaratish (MP4)", key="custom_video_btn", use_container_width=True):
                    with st.spinner("Video kartochkalar va ovoz birlashtirilmoqda..."):
                        c_mp4 = os.path.join(tempfile.gettempdir(), f"custom_recipe_{user_id}.mp4")
                        generate_recipe_video(crec.get("taom_nomi"), c_steps, c_mp4)
                        st.video(c_mp4)

# ==================== 3-TAB: TABAQALASHGAN MENYU & BOZORLIK ====================
with tab3:
    st.subheader(f"📅 Oilangiz ({family_profile}) uchun haftalik taomnoma")

    t_col1, t_col2 = st.columns([2, 1])
    with t_col1:
        tier_choice = st.radio(
            "Ovqatlanish darajasini (tabaqasini) tanlang:",
            [
                "🌱 Minimal (Tejamkor & Foydali)",
                "⚖️ O'rta (Muvozanatli & Klassik)",
                "👑 Shohona (Premium & Delikates)"
            ],
            index=1,
            horizontal=True
        )
    with t_col2:
        health_focus = st.checkbox("🥗 Sog'lom ovqatlanish qoidalariga qat'iy rioya qilish", value=True)

    min_recommended = {
        "🌱 Minimal (Tejamkor & Foydali)": 75000 * total_people,
        "⚖️ O'rta (Muvozanatli & Klassik)": 140000 * total_people,
        "👑 Shohona (Premium & Delikates)": 280000 * total_people
    }
    rec_sum = min_recommended[tier_choice]
    if weekly_budget < rec_sum:
        st.warning(f"⚠️ **Eslatma:** {total_people} kishilik oila uchun **{tier_choice}** darajasida kamida **{rec_sum:,} so'm** haftalik byudjet tavsiya etiladi (hozirgi byudjet: {weekly_budget:,} so'm).")

    pantry_list = []
    if st.session_state.get("fridge_result"):
        pantry_list = [x["nomi"] for x in st.session_state["fridge_result"].get("topilgan_mahsulotlar", [])]
    if pantry_list:
        st.caption(f"🔗 **Muzlatkich bilan bog'langan:** Uyda bor mahsulotlar ({', '.join(pantry_list)}) bozorlik ro'yxatidan avtomatik chegirib tashlanadi.")

    if st.button("✨ Haftalik Menyu va Bozorlik Ro'yxatini Tuzish", type="primary", use_container_width=True):
        with st.spinner(f"{tier_choice} darajasida 7 kunlik sog'lom taomnoma tuzilmoqda..."):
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
                save_state(user_id, "budget_plan", bplan_data)
            except Exception as e:
                st.error(f"Xatolik: {e}")

    if st.session_state.get("budget_plan"):
        bplan = st.session_state["budget_plan"]
        st.divider()
        m1, m2, m3 = st.columns(3)
        m1.metric("💰 Taxminiy xarajat", bplan.get("taxminiy_umumiy_xarajat"))
        m2.metric("📉 Tejalgan mablag'", bplan.get("tejalgan_summa"))
        m3.metric("🥗 Sog'lomlik indeksi", bplan.get("soglomlik_indeksi", "Yuqori"))

        st.info(f"💡 **Mutaxassis maslahati:** {bplan.get('tejamkorlik_va_salomatlik_maslahati')}")

        uydan = bplan.get("uydan_ishlatiladiganlar", [])
        if uydan:
            st.success(f"🏠 **Sotib olinmaydi (uyda bor):** {', '.join(uydan)}")

        bp_col1, bp_col2 = st.columns([1, 1.4])
        with bp_col1:
            st.markdown("### 🛒 Bozorlik Ro'yxati")
            html_items = ""
            for i, item in enumerate(bplan.get("bozorlik_royxati", [])):
                line_txt = f"{item.get('mahsulot')} — {item.get('miqdori')} (~{item.get('taxminiy_narxi')})"
                st.checkbox(f"**{item.get('mahsulot')}** — {item.get('miqdori')} (~{item.get('taxminiy_narxi')})", key=f"shop_chk_{user_id}_{i}")
                html_items += f"<li>{line_txt}</li>"

            html_rows = ""
            for d in bplan.get("haftalik_menyu", []):
                html_rows += f"<tr><td><b>{d.get('kun')}</b></td><td>{d.get('nonushta')}</td><td>{d.get('tushlik')}</td><td>{d.get('kechki_ovqat')}</td></tr>"

            printable_html = build_printable_html(
                f"Haftalik Menyu va Bozorlik ({bplan.get('tanlangan_daraja', '')})",
                f"<h3>🛒 Bozorlik Ro'yxati</h3><ul>{html_items}</ul><h3>🗓️ 7 Kunlik Taomnoma</h3><table><tr><th>Kun</th><th>Nonushta</th><th>Tushlik</th><th>Kechki ovqat</th></tr>{html_rows}</table>"
            )
            st.download_button(
                label="📥 Chiroyli Chek/Menyuni Yuklab Olish (HTML/Chop etish)",
                data=printable_html,
                file_name="smartchef_menyu_bozorlik.html",
                mime="text/html",
                use_container_width=True
            )

        with bp_col2:
            st.markdown("### 🗓️ 7 Kunlik Taomnoma")
            menu_df = pd.DataFrame(bplan.get("haftalik_menyu", []))
            if not menu_df.empty:
                st.dataframe(menu_df, use_container_width=True, hide_index=True)

# ==================== 4-TAB: QIYNALMAY OZISH RATSIONI ====================
with tab4:
    st.subheader("🏃‍♂️ Qiynalmay, och qolmasdan sog'lom ozish uchun kunlik ratsion")
    st.caption("Keskin ochlik va qimmat dorilarsiz, o'zimizning tabiiy mahsulotlar asosida tuzilgan shaxsiy taomnoma.")

    w_col1, w_col2, w_col3, w_col4 = st.columns(4)
    with w_col1:
        cur_weight = st.number_input("Hozirgi vazningiz (kg)", min_value=40.0, max_value=250.0, value=88.0, step=0.5)
    with w_col2:
        tar_weight = st.number_input("Maqsad vazningiz (kg)", min_value=35.0, max_value=200.0, value=72.0, step=0.5)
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
            "Mahsulotlar byudjeti darajasi",
            ["🌱 Minimal (Hamyonbop mahsulotlar)", "⚖️ O'rta (Muvozanatli)", "👑 Shohona (Premium)"]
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
                save_state(user_id, "weight_loss_plan", wplan_data)
                add_weight_log(user_id, cur_weight)
            except Exception as e:
                st.error(f"Xatolik: {e}")

    if st.session_state.get("weight_loss_plan"):
        wplan = st.session_state["weight_loss_plan"]
        st.divider()

        st.info(f"📊 **Holat tahlili:** {wplan.get('tmi_holati')}")

        km1, km2, km3, km4, km5 = st.columns(5)
        bju = wplan.get("bju_balansi", {})
        km1.metric("🔥 Kunlik kaloriya", wplan.get("kunlik_kaloriya_meyori"))
        km2.metric("💧 Suv me'yori", wplan.get("kunlik_suv_meyori"))
        km3.metric("🥩 Oqsil", bju.get("oqsil"))
        km4.metric("🥑 Yog'", bju.get("yog"))
        km5.metric("🌾 Uglevod", bju.get("uglevod"))

        st.markdown("### 🍽️ Kunlik 4 mahallik to'yimli ratsion")
        wl_html = ""
        for meal in wplan.get("kunlik_ratsion", []):
            st.markdown(f"""
            <div class="diet-card">
                <strong>⏰ {meal.get('vaqt')} — {meal.get('taom_nomi')}</strong> ({meal.get('kaloriya')})<br>
                <span>🥗 <b>Tarkibi:</b> {meal.get('tarkibi_va_miqdori')}</span><br>
                <small style="color:#1E8449;">✨ {meal.get('nega_foydali')}</small>
            </div>
            """, unsafe_allow_html=True)
            wl_html += f"<p><b>{meal.get('vaqt')} — {meal.get('taom_nomi')} ({meal.get('kaloriya')})</b><br>{meal.get('tarkibi_va_miqdori')}</p>"

        st.markdown("### 💡 Qiynalmay ozish sirlari")
        for tip in wplan.get("qiynalmay_ozish_sirlari", []):
            st.success(f"✅ {tip}")

        st.download_button(
            label="📥 Kunlik Ozish Ratsionini Yuklab Olish (HTML)",
            data=build_printable_html(f"Shaxsiy Sog'lom Ozish Ratsioni ({wplan.get('kunlik_kaloriya_meyori')})", wl_html),
            file_name="soglom_ozish_ratsioni.html",
            mime="text/html",
            use_container_width=True
        )

    # Vazn o'zgarishi dinamikasi
    st.divider()
    st.subheader("📈 Vazn o'zgarishi kundaligi (Weight Tracker)")
    wt_c1, wt_c2 = st.columns([1, 2])
    with wt_c1:
        new_wt = st.number_input("Bugungi vazningizni qayd eting (kg):", min_value=35.0, max_value=250.0, value=cur_weight, step=0.2)
        if st.button("➕ Vaznni Saqlash", use_container_width=True):
            add_weight_log(user_id, new_wt)
            st.success("Vazn ko'rsatkichi saqlandi!")
            st.rerun()
    with wt_c2:
        w_logs = get_weight_logs(user_id)
        if len(w_logs) >= 1:
            df_w = pd.DataFrame(w_logs, columns=["Sana", "Vazn (kg)"])
            fig_w = px.line(df_w, x="Sana", y="Vazn (kg)", markers=True, title="Vazn o'zgarish grafigi")
            st.plotly_chart(fig_w, use_container_width=True)
        else:
            st.caption("Vazn o'zgarishini kuzatish uchun bugungi vazningizni saqlang.")

# ==================== 5-TAB: CHEK TAHLILI & STATISTIKA ====================
with tab5:
    st.subheader("🧾 Do'kon chekini skanerlash va xarajatlarni kuzatish")
    ch_col1, ch_col2 = st.columns([1, 1])

    with ch_col1:
        receipt_file = st.file_uploader("Do'kon yoki supermarket cheki rasmini yuklang", type=["jpg", "jpeg", "png", "webp"], key="rec_up")
        receipt_img = Image.open(receipt_file) if receipt_file else None
        if receipt_img:
            st.image(receipt_img, caption="Chek rasmi", use_container_width=True)

    with ch_col2:
        manual_exp = st.text_area(
            "Yoki bugungi xaridlaringizni matn bilan yozing:",
            height=140,
            placeholder="Masalan: Mol go'shti 1 kg - 95000, Kartoshka 3 kg - 18000, Sut 2 litr - 24000, Shirinlik - 30000"
        )

    if st.button("➕ Chekni Tahlil Qilish va Bazaga Saqlash", type="primary", use_container_width=True):
        if receipt_img is None and not manual_exp.strip():
            st.warning("Chek rasmini yuklang yoki xaridlar matnini kiriting!")
        else:
            with st.spinner("Chek o'qilmoqda va toifalarga ajratilmoqda..."):
                try:
                    rec_data = analyze_receipt(image=receipt_img, manual_text=manual_exp)
                    items = rec_data.get("xaridlar", [])
                    if items:
                        add_expense_items(user_id, items)
                        st.success(f"✅ {len(items)} ta mahsulot xarajatlar bazasiga qo'shildi!")
                    st.info(f"📊 **AI Tahlili:** {rec_data.get('moliyaviy_xulosa')}")
                except Exception as e:
                    st.error(f"Xatolik: {e}")

    st.divider()
    expenses = get_all_expenses(user_id)
    if expenses:
        df_exp = pd.DataFrame(expenses, columns=["ID", "Sana", "Mahsulot", "Toifa", "Summa"])
        st.metric("💳 Umumiy qayd etilgan xarajat", f"{df_exp['Summa'].sum():,.0f} so'm")

        g_col1, g_col2 = st.columns([1, 1])
        with g_col1:
            fig = px.pie(df_exp, values="Summa", names="Toifa", title="Xarajatlar taqsimoti (Toifalar bo'yicha)", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
        with g_col2:
            st.dataframe(df_exp[["Sana", "Mahsulot", "Toifa", "Summa"]], use_container_width=True, hide_index=True)

        if st.button("🗑️ Xarajatlar tarixini tozalash"):
            clear_expenses(user_id)
            st.rerun()
    else:
        st.caption("Hozircha saqlangan cheklar yo'q. Yuqoridan chek yuklang yoki xarid yozib sinab ko'ring!")
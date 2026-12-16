import os
import re
import json
import time
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image

load_dotenv()

def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key and "GEMINI_API_KEY" in st.secrets:
        api_key = st.secrets["GEMINI_API_KEY"]
    if not api_key or api_key == "SIZNING_API_KALITINGIZ":
        raise ValueError("Iltimos, .env fayliga (yoki Streamlit Secrets ga) haqiqiy GEMINI_API_KEY ni kiriting!")
    return genai.Client(api_key=api_key)

def _clean_and_parse_json(raw_text: str) -> dict:
    """Model javobidan ortiqcha markdown belgilarini tozalab, xavfsiz JSON o'qiydi."""
    if not raw_text:
        raise ValueError("Model bo'sh javob qaytardi.")
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)

def _call_gemini_json(contents: list, temperature: float = 0.25, high_vision: bool = False) -> dict:
    client = get_client()
    # Rasm o'qish (Vision/OCR) uchun eng kuchli modellar, matnli generatsiya uchun tezkor modellar
    if high_vision:
        models_to_try = [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-3.5-flash-lite",
            "gemini-2.0-flash"
        ]
    else:
        models_to_try = [
            "gemini-3.5-flash-lite",
            "gemini-2.5-flash",
            "gemini-2.0-flash"
        ]

    last_error = None
    for _ in range(2):
        for model_name in models_to_try:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=temperature
                    )
                )
                return _clean_and_parse_json(response.text)
            except Exception as e:
                last_error = e
                err_str = str(e)
                if "503" in err_str or "429" in err_str or "UNAVAILABLE" in err_str:
                    time.sleep(1.5)
                continue

    raise RuntimeError(f"AI serveri vaqtincha band. Qayta urinib ko'ring. Tafsilot: {last_error}")

def analyze_fridge(
    image: Image.Image = None,
    text_items: str = "",
    family_profile: str = "4 nafar katta",
    diet_notes: str = ""
) -> dict:
    processed_image = None
    if image is not None:
        processed_image = image.convert("RGB")
        # Yorliq va mayda yozuvlarni aniq o'qish uchun yuqori aniqlik (2000px)
        processed_image.thumbnail((2000, 2000), Image.Resampling.LANCZOS)

    prompt = f"""
Sen halol, o'ta sinchkov oziq-ovqat texnologi va o'zbek oshxonasi bosh oshpazisan.
Foydalanuvchi yuborgan muzlatkich rasmi va/yoki matnli ro'yxatni MAKSIMAL ANIQLIKDA tahlil qil.

QAT'IY DETALIZATSIYA VA OCR (YORLIQ O'QISH) QOIDALARI:
1. UMUMIY SO'ZLARNI ISHLATISH TAQIQLANADI!
   - "Ichimliklar", "gazli suv", "sharbat" deb yozma — shisha va qutilardagi yozuvni o'qib, ANIQ NOMINI yoz (masalan: "Coca-Cola 1.5L", "Fanta", "Chortoq mineral suvi", "Dena olcha sharbati", "Kefir 2.5%").
   - "Ko'katlar", "sabzavotlar", "mevalar" deb umumlashtirma — har birini alohida ajratib yoz (masalan: "Shivit (ukrop)", "Kashnich", "Ko'k piyoz", "Qizil pomidor", "Bodring", "Bolgar qalampiri", "Limon").
   - Muzlatkich eshigidagi va burchaklardagi kichik bankalar, souslar (mayonez, ketchup, adjika), tuxumlar soni, tvorog/smetana yorliqlarini ham birma-bir sanab chiq.
2. HALOLLIK QOIDASI:
   - Rasmda YO'Q narsani yoki TO'G'RI turgan narsani xato deb yozma! Qopqog'i yopiq qozon/konteynerga "qopqog'ini yoping" deb yozma.
   - Faqat haqiqatan ochiq qolgan idish, paketda terlab turgan sabzavot yoki muzlatkichda turmasligi kerak bo'lgan mahsulot (pomidor, banan, kartoshka, non) kabi REAL kamchiliklarni ko'rsat.
3. Oila tarkibini ({family_profile}) hisobga ol: bolalar va keksalarga ham mos, yumshoq va foydali o'zbekona taomlar taklif qil.
4. Agar rasm umuman yuklanmagan bo'lsa, "saqlash_xatolari" bo'sh ro'yxat `[]` bo'lsin.
5. Kamida 3 ta bir-biridan farqli (masalan: tez tayyorlanadigan nonushta, quyuq milliy taom va suyuq sho'rva/parhez taom) tavsiya ber.

Qo'shimcha ma'lumotlar:
- Matnli mahsulotlar: {text_items if text_items else "Kiritilmagan"}
- Oila tarkibi: {family_profile}
- Maxsus parhez / allergiya: {diet_notes if diet_notes else "Yo'q"}

Javobni FAQAT quyidagi aniq JSON strukturasida qaytar:
{{
  "topilgan_mahsulotlar": [
    {{"nomi": "Aniq mahsulot yoki brend nomi (masalan: Coca-Cola 1.5L, Shivit, Tovuq tuxumi)", "holati": "Yangi / Tez eskiradigan / Muddati yaqin", "taxminiy_miqdor": "masalan: 1 shisha, 1 bog' yoki 6 dona"}}
  ],
  "saqlash_xatolari": [
    {{
      "mahsulot": "Haqiqatan noto'g'ri saqlanayotgan mahsulot nomi",
      "muammo": "Rasmda ko'rinib turgan real kamchilik",
      "togri_usul": "Qanday saqlansa uzoqroq muddatga yetadi"
    }}
  ],
  "tez_ishlatish_kerak": [
    "Birinchi navbatda ishlatib yuborish shart bo'lgan mahsulotlar va sababi"
  ],
  "tavsiya_taomlar": [
    {{
      "taom_nomi": "Taom nomi",
      "turi": "Nonushta / Milliy asosiy taom / Bolalar va oilaga mos parhez taom",
      "tayyorlash_vaqti": "masalan: 25 daqiqa",
      "kaloriya_1_porsiya": "masalan: 380 kkal",
      "ishlatiladigan_mahsulotlar": ["{family_profile} ga mos aniq miqdorlar bilan masalliqlar ro'yxati"],
      "ishlatilgan_asosiy_nomlar": ["mahsulot1", "mahsulot2"],
      "qadamlar": [
        "1-qadam: ...",
        "2-qadam: ..."
      ]
    }}
  ]
}}
"""
    contents = [prompt]
    if processed_image is not None:
        contents.append(processed_image)
    return _call_gemini_json(contents, temperature=0.1, high_vision=(processed_image is not None))

@st.cache_data(ttl=3600, show_spinner=False)
def generate_custom_recipe(dish_name: str, family_profile: str, available_items: str = "", diet_notes: str = "") -> dict:
    prompt = f"""
Sen tajribali o'zbek va jahon oshxonasi bosh oshpazisan.
Foydalanuvchi "{dish_name}" taomini quyidagi tarkib uchun tayyorlamoqchi: {family_profile}.

Uyda bor mahsulotlar: {available_items if available_items else "Ko'rsatilmagan"}
Maxsus parhez / cheklov: {diet_notes if diet_notes else "Yo'q"}

Javobni FAQAT quyidagi JSON formatda qaytar:
{{
  "taom_nomi": "{dish_name}",
  "auditoriya": "{family_profile}",
  "tayyorlash_vaqti": "masalan: 45 daqiqa",
  "umumiy_kaloriya_1_porsiya": "masalan: 520 kkal",
  "masalliqlar": [
    {{"nomi": "Masalliq nomi", "miqdori": "Aniq gramm/ml/dona", "uyda_bormi": "Ha / Yo'q / Tekshiring"}}
  ],
  "qadamlar": [
    "1-qadam: Aniq va tushunarli ko'rsatma...",
    "2-qadam: ..."
  ],
  "oshpaz_siri": "Taom yanada mazali va bolalar/keksalar uchun ham yengil chiqishi uchun 1 ta foydali maslahat"
}}
"""
    return _call_gemini_json([prompt], temperature=0.25, high_vision=False)

@st.cache_data(ttl=3600, show_spinner=False)
def generate_weekly_budget_plan(
    family_profile: str,
    weekly_budget: int,
    tier: str = "⚖️ Muvozanatli (Klassik)",
    health_focus: bool = True,
    pantry_items: str = "",
    diet_notes: str = ""
) -> dict:
    health_rule = (
        "SOG'LOM OVQATLANISH QOIDASI: Har kuni sabzavot/ko'katlar, sifatli oqsil (go'sht, tuxum, tvorog yoki dukkaklilar) "
        "bo'lishi shart. Qovurilgan va ortiqcha yog'li/shakarli ovqatlarni kamaytirib, foydali pishirish usullarini tanla."
        if health_focus else "An'anaviy mazali uy taomlariga urg'u ber."
    )

    pantry_rule = (
        f"MUHIM BOG'LIQLIK: Muzlatkichda hozir mana bu mahsulotlar ALLAQACHON BOR: [{pantry_items}]. "
        "Menyuni tuzishda avvalo shu bor mahsulotlardan foydalan va ularni bozorlik ro'yxatiga QAYTA QO'SHMA!"
        if pantry_items else "Muzlatkich bo'sh deb hisobla."
    )

    if "Tejamkor" in tier:
        tier_strict_rules = f"""
TANLANGAN REJIM: TEJAMKOR REJIM (Hamyonbop va foydali).
- MAQSADLI XARAJAT: Haftalik byudjetdan ({weekly_budget:,} so'm) kamida 25-35% TEJAB QOLISH SHART (ya'ni umumiy xarajat taxminan {int(weekly_budget * 0.68):,} so'm atrofida chiqsin).
- MAHSULOT TARKIBI: Qimmat mol go'shti o'rniga asosan tovuq go'shti (40 000 so'm/kg), tuxum, mosh, loviya, no'xat, grechka, guruch, kartoshka, sabzi, karam va mavsumiy arzon sabzavotlar ishlatilsin.
- TAOMLAR USLUBI: Moshkichiri, mastava, no'xat sho'rva, grechka palov, sabzavotli dimlama, kartoshkali taomlar, suli bo'tqasi (gerkules).
"""
    elif "Premium" in tier:
        tier_strict_rules = f"""
TANLANGAN REJIM: PREMIUM REJIM (Boyitilgan va xilma-xil delikates ratsion).
- MAQSADLI XARAJAT: Yuqori sifatli mahsulotlar hisobiga umumiy xarajat {int(weekly_budget * 1.15):,} - {int(weekly_budget * 1.35):,} so'm atrofida bo'lishi mumkin (agar kiritilgan byudjet yetmasa, real bozor narxini aniq ko'rsat va tejalgan summani '0 so'm (Premium kengaytirilgan byudjet)' deb yoz).
- MAHSULOT TARKIBI: Lahm mol go'shti (110 000 so'm/kg), qo'y go'shti, baliq filesi/losos, kurka go'shti, tabiiy pishloq, zaytun yog'i, yong'oq-bodom, quritilgan mevalar, avokado, brokkoli, qo'ziqorin va xilma-xil mevalar kiritilsin.
- TAOMLAR USLUBI: Buxorocha palov (lahm go'shtli), pechda pishirilgan baliq sabzavotlar bilan, mol go'shtli steyk/do'lma, pishloqli va yong'oqli salatlar, tvorogli pishiriqlar.
"""
    else:
        tier_strict_rules = f"""
TANLANGAN REJIM: MUVOZANATLI KLASSIK REJIM (O'rtacha oilaviy standart).
- MAQSADLI XARAJAT: Haftalik byudjet ({weekly_budget:,} so'm) doirasida — taxminan {int(weekly_budget * 0.88):,} - {int(weekly_budget * 0.96):,} so'm atrofida bo'lsin, 5-12% tejalgan mablag' qolsin.
- MAHSULOT TARKIBI: Mol go'shti (me'yorida, haftasiga 1.5-2 kg) va tovuq go'shti uyg'unligi, guruch, makaron, tuxum, tvorog, qatiq, standart sabzavotlar va mavsumiy mevalar.
- TAOMLAR USLUBI: Qaynatma sho'rva, tovuqli say/dimlama, klassik palov, teftel sho'rva, chuchvara, tuxum va tvorogli nonushtalar.
"""

    prompt = f"""
Sen professional diyetolog, oila byudjeti mutaxassisi va o'zbek oshxonasi bosh oshpazisan.
O'zbekistonning 2026-yilgi REAL bozor narxlari asosida 7 kunlik menyu va bozorlik ro'yxatini tuz:
- Lahm mol go'shti: 110 000 so'm/kg | Suyakli mol go'shti: 95 000 so'm/kg
- Tovuq filesi: 48 000 so'm/kg | Butun tovuq: 38 000 so'm/kg | Baliq: 65 000 - 140 000 so'm/kg
- Guruch: 22 000 so'm/kg | Mosh/Grechka: 15 000 so'm/kg | Kartoshka/Sabzi/Piyoz: 5 000 - 7 000 so'm/kg
- Tuxum (10 dona): 16 000 so'm | Sut (1 l): 12 000 so'm | Pishloq: 95 000 so'm/kg | Yong'oq: 70 000 so'm/kg

{tier_strict_rules}

Boshqa parametrlar:
- Oila tarkibi: {family_profile}
- {health_rule}
- {pantry_rule}
- Maxsus parhez / cheklov: {diet_notes if diet_notes else "Yo'q"}

DIQQAT: Bozorlik ro'yxatidagi barcha mahsulotlar narxini qo'shganda chiqadigan yig'indi "taxminiy_umumiy_xarajat" qiymatiga ANIQ MOS TUSHSIN!

Javobni FAQAT quyidagi JSON formatda qaytar:
{{
  "tanlangan_daraja": "{tier}",
  "taxminiy_umumiy_xarajat": "masalan: 340 000 so'm",
  "tejalgan_summa": "masalan: 160 000 so'm",
  "soglomlik_indeksi": "masalan: 9/10 — Oqsil va sabzavotlarga boy muvozanatli ratsion",
  "uydan_ishlatiladiganlar": ["Muzlatkichda bor bo'lgani uchun sotib olinmaydigan mahsulotlar"],
  "bozorlik_royxati": [
    {{"mahsulot": "Sotib olish kerak bo'lgan mahsulot nomi", "miqdori": "masalan: 2 kg", "taxminiy_narxi": "masalan: 80 000 so'm", "toifa": "Go'sht / Sabzavot / Don / Sut mahsulotlari"}}
  ],
  "haftalik_menyu": [
    {{
      "kun": "Dushanba",
      "nonushta": "Taom nomi",
      "tushlik": "Taom nomi",
      "kechki_ovqat": "Taom nomi"
    }}
  ],
  "tejamkorlik_va_salomatlik_maslahati": "Tanlangan {tier} rejimi bo'yicha 2 ta amaliy maslahat"
}}
"""
    return _call_gemini_json([prompt], temperature=0.35, high_vision=False)

@st.cache_data(ttl=3600, show_spinner=False)
def generate_weight_loss_plan(
    current_weight: float,
    target_weight: float,
    height_cm: int,
    gender: str,
    activity_level: str,
    budget_tier: str = "⚖️ Muvozanatli (Klassik)",
    diet_notes: str = ""
) -> dict:
    prompt = f"""
Sen malakali klinik diyetolog va endokrinolog maslahatchisisan.
Foydalanuvchi qiynalmasdan, och qolmasdan va o'zimizning oddiy o'zbekona mahsulotlardan (qaynatilgan tuxum, tvorog, qatiq, grechka, tovuq ko'kragi, sabzavotli salatlar, mosh, olma) foydalanib sog'lom ozmoqchi.

Foydalanuvchi ma'lumotlari:
- Jinsi: {gender}
- Hozirgi vazni: {current_weight} kg
- Maqsad vazni: {target_weight} kg
- Bo'yi: {height_cm} sm
- Kunlik harakat darajasi: {activity_level}
- Moliyaviy imkoniyat rejimi: {budget_tier}
- Cheklovlar / kasalliklar: {diet_notes if diet_notes else "Yo'q"}

Javobni FAQAT quyidagi JSON formatda qaytar:
{{
  "tmi_holati": "Tana massasi indeksi (BMI) va qisqa tahlil",
  "kunlik_kaloriya_meyori": "masalan: 1650 kkal (sog'lom ozish uchun)",
  "kunlik_suv_meyori": "masalan: 2.3 litr toza suv",
  "bju_balansi": {{
    "oqsil": "masalan: 120 g",
    "yog": "masalan: 50 g",
    "uglevod": "masalan: 160 g"
  }},
  "kunlik_ratsion": [
    {{
      "vaqt": "08:00 — Nonushta",
      "taom_nomi": "Taom nomi",
      "tarkibi_va_miqdori": "Aniq grammlar bilan",
      "kaloriya": "masalan: 360 kkal",
      "nega_foydali": "To'qlik hissini uzoq ushlab turadi"
    }},
    {{
      "vaqt": "13:00 — Tushlik",
      "taom_nomi": "...",
      "tarkibi_va_miqdori": "...",
      "kaloriya": "...",
      "nega_foydali": "..."
    }},
    {{
      "vaqt": "16:30 — Yengil tamaddi (Poldnik)",
      "taom_nomi": "...",
      "tarkibi_va_miqdori": "...",
      "kaloriya": "...",
      "nega_foydali": "..."
    }},
    {{
      "vaqt": "19:00 — Kechki ovqat",
      "taom_nomi": "...",
      "tarkibi_va_miqdori": "...",
      "kaloriya": "...",
      "nega_foydali": "..."
    }}
  ],
  "qiynalmay_ozish_sirlari": [
    "Shirinlik xohlaganda nima yeyish kerakligi haqida maslahat",
    "Kechqurun och qolmaslik siri",
    "Oddiy kunlik odat maslahati"
  ]
}}
"""
    return _call_gemini_json([prompt], temperature=0.25, high_vision=False)

def analyze_receipt(image: Image.Image = None, manual_text: str = "") -> dict:
    processed_image = None
    if image is not None:
        processed_image = image.convert("RGB")
        processed_image.thumbnail((2000, 2000), Image.Resampling.LANCZOS)

    prompt = f"""
Sen moliyaviy tahlilchi va OCR (chek o'quvchi) mutaxassisisiz.
Yuklangan do'kon/bozor cheki rasmi va/yoki yozilgan xaridlar matnidan barcha xarid qilingan mahsulotlarni ajratib ol.
Har bir mahsulot nomini chekda yozilganidek aniq o'qi va summani faqat butun son (so'mda, masalan: 25000) ko'rinishida yoz.

Qo'shimcha matnli xaridlar: {manual_text if manual_text else "Kiritilmagan"}

Javobni FAQAT quyidagi JSON formatda qaytar:
{{
  "xaridlar": [
    {{
      "nomi": "Mahsulot nomi",
      "toifa": "Go'sht va baliq / Sabzavot va meva / Sut va tuxum / Non va don / Shirinlik va ichimlik / Boshqa",
      "summa": 25000
    }}
  ],
  "moliyaviy_xulosa": "Xaridlarni tahlil qilib, qayerdan pul tejash mumkinligi haqida qisqa va foydali maslahat"
}}
"""
    contents = [prompt]
    if processed_image is not None:
        contents.append(processed_image)
    return _call_gemini_json(contents, temperature=0.1, high_vision=(processed_image is not None))
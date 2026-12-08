import os
import json
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image

load_dotenv()

def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "SIZNING_API_KALITINGIZ":
        raise ValueError("Iltimos, .env fayliga (yoki Streamlit Secrets ga) haqiqiy GEMINI_API_KEY ni kiriting!")
    return genai.Client(api_key=api_key)

def _call_gemini_json(contents: list, temperature: float = 0.25) -> dict:
    client = get_client()
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-3.5-flash-lite",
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
                return json.loads(response.text)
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
        processed_image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)

    prompt = f"""
Sen halol, o'ta aniqlik bilan ishlaydigan oziq-ovqat texnologi va professional bosh oshpazsan.
Foydalanuvchi yuborgan muzlatkich rasmi va/yoki matnli ro'yxatni FAQAT HAQIQIY VIZUAL FAKTLAR asosida tahlil qil.

QAT'IY HALOLLIK VA MOSLASHUV QOIDALARI:
1. Rasmda YO'Q narsani yoki TO'G'RI turgan narsani xato deb yozish QAT'IY TAQIQLANADI!
   - Agar qozon yoki konteynerning qopqog'i (hatto shaffof shisha qopqoq bo'lsa ham) ustida turgan bo'lsa, "qopqog'ini yoping" deb YOZMA!
   - Faqat haqiqatan ochiq qolgan idish, paketda siqilib/terlab turgan sabzavot, muzlatkichda turmasligi kerak bo'lgan mahsulot (pomidor, banan, kartoshka, non), tartibsiz ustma-ust bosilgan narsalar kabi REAL kamchiliklarni ko'rsat.
2. Oila tarkibini ({family_profile}) hisobga ol: agar bolalar yoki keksalar bo'lsa, achchiq va o'ta og'ir hazm bo'ladigan retseptlar o'rniga ularga ham mos, yumshoq va foydali taomlar taklif qil.
3. Agar rasm umuman yuklanmagan bo'lsa, "saqlash_xatolari" bo'sh ro'yxat `[]` bo'lsin.

Qo'shimcha ma'lumotlar:
- Matnli mahsulotlar: {text_items if text_items else "Kiritilmagan"}
- Oila tarkibi: {family_profile}
- Maxsus parhez / allergiya: {diet_notes if diet_notes else "Yo'q"}

Javobni FAQAT quyidagi aniq JSON strukturasida qaytar:
{{
  "topilgan_mahsulotlar": [
    {{"nomi": "Mahsulot nomi", "holati": "Yangi / Tez eskiradigan / Muddati yaqin", "taxminiy_miqdor": "masalan: 3 dona yoki 500 g"}}
  ],
  "saqlash_xatolari": [
    {{
      "mahsulot": "Haqiqatan noto'g'ri saqlanayotgan mahsulot nomi va aniq joyi",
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
    return _call_gemini_json(contents, temperature=0.1)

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
    return _call_gemini_json([prompt], temperature=0.25)

def generate_weekly_budget_plan(
    family_profile: str,
    weekly_budget: int,
    tier: str = "O'rta (Muvozanatli)",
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

    prompt = f"""
Sen professional diyetolog, oila byudjeti mutaxassisi va o'zbek oshxonasi bosh oshpazisan.
O'zbekistonning 2026-yilgi real bozor narxlarini hisobga olib, quyidagi parametrlar asosida 7 kunlik menyu va bozorlik ro'yxatini tuz:
- Oila tarkibi: {family_profile}
- Tanlangan ovqatlanish darajasi (tabaqasi): {tier}
- Mo'ljallangan haftalik byudjet: {weekly_budget:,} so'm
- {health_rule}
- {pantry_rule}
- Maxsus parhez / cheklov: {diet_notes if diet_notes else "Yo'q"}

Javobni FAQAT quyidagi JSON formatda qaytar:
{{
  "tanlangan_daraja": "{tier}",
  "taxminiy_umumiy_xarajat": "masalan: 485 000 so'm",
  "tejalgan_summa": "masalan: 45 000 so'm",
  "soglomlik_indeksi": "masalan: 9/10 — Oqsil va sabzavotlarga boy muvozanatli ratsion",
  "uydan_ishlatiladiganlar": ["Muzlatkichda bor bo'lgani uchun sotib olinmaydigan mahsulotlar"],
  "bozorlik_royxati": [
    {{"mahsulot": "Sotib olish kerak bo'lgan mahsulot nomi", "miqdori": "masalan: 3 kg", "taxminiy_narxi": "masalan: 45 000 so'm", "toifa": "Go'sht / Sabzavot / Don / Sut mahsulotlari"}}
  ],
  "haftalik_menyu": [
    {{
      "kun": "Dushanba",
      "nonushta": "Taom nomi",
      "tushlik": "Taom nomi",
      "kechki_ovqat": "Taom nomi"
    }}
  ],
  "tejamkorlik_va_salomatlik_maslahati": "Ham byudjetni saqlash, ham sog'lom ovqatlanish uchun 2 ta amaliy maslahat"
}}
"""
    return _call_gemini_json([prompt], temperature=0.25)

def generate_weight_loss_plan(
    current_weight: float,
    target_weight: float,
    height_cm: int,
    gender: str,
    activity_level: str,
    budget_tier: str = "O'rta (Muvozanatli)",
    diet_notes: str = ""
) -> dict:
    prompt = f"""
Sen malakali klinik diyetolog va endokrinolog maslahatchisisan.
Foydalanuvchi qiynalmasdan, och qolmasdan va o'zimizning oddiy o'zbekona mahsulotlardan foydalanib sog'lom ozmoqchi.

Foydalanuvchi ma'lumotlari:
- Jinsi: {gender}
- Hozirgi vazni: {current_weight} kg
- Maqsad vazni: {target_weight} kg
- Bo'yi: {height_cm} sm
- Kunlik harakat darajasi: {activity_level}
- Moliyaviy imkoniyat darajasi: {budget_tier}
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
    return _call_gemini_json([prompt], temperature=0.25)

def analyze_receipt(image: Image.Image = None, manual_text: str = "") -> dict:
    processed_image = None
    if image is not None:
        processed_image = image.convert("RGB")
        processed_image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)

    prompt = f"""
Sen moliyaviy tahlilchi va OCR (chek o'quvchi) mutaxassisisiz.
Yuklangan do'kon/bozor cheki rasmi va/yoki yozilgan xaridlar matnidan barcha xarid qilingan mahsulotlarni ajratib ol.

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
    return _call_gemini_json(contents, temperature=0.1)
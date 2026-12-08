import asyncio
import os
import re
import textwrap
import subprocess
import tempfile
import io
import math
import edge_tts
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

TARTIB_SONLAR = {
    1: "Birinchi", 2: "Ikkinchi", 3: "Uchinchi", 4: "To'rtinchi",
    5: "Beshinchi", 6: "Oltinchi", 7: "Yettinchi", 8: "Sakkizinchi",
    9: "To'qqizinchi", 10: "O'ninchi", 11: "O'n birinchi", 12: "O'n ikkinchi"
}

def _clean_text_for_uzbek_tts(text: str) -> str:
    """
    O'zbekcha ovoz (MadinaNeural) talaffuzini mukammal qilish uchun:
    - '1-qadam' -> 'Birinchi qadam' ko'rinishiga o'tkazadi
    - qisqartmalarni to'liq so'zga aylantiradi
    """
    def replace_step_num(match):
        num = int(match.group(1))
        word = TARTIB_SONLAR.get(num, f"{num}-")
        return f"{word} qadam."

    text = re.sub(r'(\d+)\s*-\s*qadam\s*[:.]?', replace_step_num, text, flags=re.IGNORECASE)

    # Boshqa tartib sonlarni ham to'g'rilash (masalan: 2-bosqich -> Ikkinchi bosqich)
    def replace_ordinal(match):
        num = int(match.group(1))
        suffix = match.group(2)
        word = TARTIB_SONLAR.get(num, f"{num}-")
        return f"{word} {suffix}"

    text = re.sub(r'\b(\d+)\s*-\s*(bosqich|usul|taom|qism)\b', replace_ordinal, text, flags=re.IGNORECASE)

    replacements = {
        r'\b(\d+)\s*g\b': r'\1 gramm',
        r'\b(\d+)\s*gr\b': r'\1 gramm',
        r'\b(\d+)\s*kg\b': r'\1 kilogramm',
        r'\b(\d+)\s*ml\b': r'\1 millilitr',
        r'\b(\d+)\s*l\b': r'\1 litr',
        r'\b(\d+)\s*daq\b': r'\1 daqiqa',
        r'\bosh q\.\b': 'osh qoshiq',
        r'\bchoy q\.\b': 'choy qoshiq',
        '&': 'va',
        '/': ' yoki ',
    }
    for pattern, repl in replacements.items():
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)

    text = text.replace("’", "'").replace("`", "'").replace("ʻ", "'").replace("ʼ", "'")
    text = re.sub(r'\s+', ' ', text).strip()
    return text

async def _generate_tts_async(text: str, output_path: str, voice: str = "uz-UZ-MadinaNeural"):
    clean_text = _clean_text_for_uzbek_tts(text)
    communicate = edge_tts.Communicate(clean_text, voice, rate="-6%", pitch="+0Hz")
    await communicate.save(output_path)

def generate_uzbek_audio(text: str, output_path: str, voice: str = "uz-UZ-MadinaNeural") -> str:
    """Matndan ravon o'zbekcha ovozli MP3 fayl yaratadi."""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_generate_tts_async(text, output_path, voice))
        loop.close()
    except RuntimeError:
        asyncio.run(_generate_tts_async(text, output_path, voice))
    return output_path

def _get_font(size: int, bold: bool = False):
    import PIL
    pil_font_dir = os.path.join(os.path.dirname(PIL.__file__), "fonts")
    font_candidates = [
        "C:\\Windows\\Fonts\\arialbd.ttf" if bold else "C:\\Windows\\Fonts\\arial.ttf",
        os.path.join(pil_font_dir, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in font_candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()

def _generate_cooking_step_image(dish_name: str, step_text: str, step_num: int) -> Image.Image | None:
    """
    Gemini Image Generation orqali tayyorlanish jarayonining haqiqiy oshxona rasmini yaratadi.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    client = genai.Client(api_key=api_key)
    prompt = (
        f"Photorealistic close-up cooking process photography of making '{dish_name}'. "
        f"Action being performed right now: {step_text}. "
        f"Warm appetizing kitchen lighting, fresh ingredients, steam, wooden table, professional food photography, no text."
    )

    # 1-usul: Gemini Flash Image modeli
    for img_model in ["gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]:
        try:
            resp = client.models.generate_content(
                model=img_model,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"]
                )
            )
            for part in resp.candidates[0].content.parts:
                if part.inline_data and part.inline_data.data:
                    return Image.open(io.BytesIO(part.inline_data.data)).convert("RGB")
        except Exception:
            continue

    # 2-usul: Imagen 3 modeli
    try:
        result = client.models.generate_images(
            model="imagen-3.0-generate-002",
            prompt=prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                output_mime_type="image/jpeg",
                aspect_ratio="16:9",
            )
        )
        if result.generated_images:
            img_bytes = result.generated_images[0].image.image_bytes
            return Image.open(io.BytesIO(img_bytes)).convert("RGB")
    except Exception:
        pass

    return None

def _draw_visual_cooking_scene(W: int, H: int, step_num: int, step_text: str) -> Image.Image:
    """
    Agar AI rasm generatsiyasi cheklangan bo'lsa, bosqich mazmuniga mos
    vizual oshxona sahnasini (qozon, olov, sabzavotlar, lagan) chizib beradi.
    """
    # Issiq oshxona foni (gradient)
    img = Image.new("RGB", (W, H), (38, 28, 22))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        r = int(45 + (y / H) * 35)
        g = int(32 + (y / H) * 25)
        b = int(24 + (y / H) * 18)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    cx, cy = W // 2, H // 2 - 45
    txt_lower = step_text.lower()

    # Stol yuzasi
    draw.ellipse([cx - 340, cy + 40, cx + 340, cy + 190], fill=(139, 90, 43), outline=(101, 67, 33), width=6)

    if any(k in txt_lower for k in ["to'g'ra", "maydala", "arch", "yuv", "sabzi", "piyoz", "kartoshka"]):
        # Taxtakach va sabzavotlar sahnasi
        draw.rounded_rectangle([cx - 210, cy - 30, cx + 210, cy + 120], radius=20, fill=(210, 166, 121), outline=(160, 110, 60), width=5)
        # Sabzi bo'laklari
        for dx, dy in [(-110, 20), (-60, 45), (-10, 25), (40, 50)]:
            draw.ellipse([cx + dx, cy + dy, cx + dx + 36, cy + dy + 28], fill=(230, 126, 34))
        # Ko'katlar
        for dx, dy in [(90, 15), (120, 40), (105, 65)]:
            draw.ellipse([cx + dx, cy + dy, cx + dx + 28, cy + dy + 22], fill=(46, 204, 113))
        # Pichoq
        draw.polygon([(cx - 140, cy - 10), (cx + 70, cy - 10), (cx + 50, cy + 15), (cx - 140, cy + 15)], fill=(220, 225, 230))
        draw.rectangle([cx - 200, cy - 12, cx - 140, cy + 17], fill=(44, 62, 80))

    elif any(k in txt_lower for k in ["qovur", "qozon", "tova", "yog'", "olov", "qayna", "dimla", "pishir"]):
        # Qozon va olov sahnasi
        draw.chord([cx - 180, cy - 60, cx + 180, cy + 130], start=0, end=180, fill=(44, 62, 80), outline=(28, 40, 51), width=6)
        draw.ellipse([cx - 180, cy - 15, cx + 180, cy + 45], fill=(211, 84, 0))
        # Olov tillari
        for fx in range(cx - 100, cx + 101, 50):
            draw.polygon([(fx - 15, cy + 155), (fx, cy + 120), (fx + 15, cy + 155)], fill=(241, 196, 15))
        # Bug' chiziqlari
        for sx in [cx - 60, cx, cx + 60]:
            draw.arc([sx - 15, cy - 110, sx + 15, cy - 30], start=90, end=270, fill=(236, 240, 241), width=4)

    else:
        # Tayyor taom laganda sahnasi
        draw.ellipse([cx - 200, cy - 10, cx + 200, cy + 120], fill=(236, 240, 241), outline=(189, 195, 199), width=6)
        draw.ellipse([cx - 150, cy + 5, cx + 150, cy + 100], fill=(230, 126, 34))
        for gx, gy in [(-50, 35), (0, 25), (55, 40), (-20, 60), (30, 55)]:
            draw.ellipse([cx + gx, cy + gy, cx + gx + 24, cy + gy + 16], fill=(39, 174, 96))

    # Katta bosqich nishoni
    badge_font = _get_font(26, bold=True)
    draw.rounded_rectangle([cx - 110, 100, cx + 110, 148], radius=20, fill=(30, 132, 73))
    draw.text((cx - 72, 110), f"{step_num}-BOSQICH", fill=(255, 255, 255), font=badge_font)

    return img

def _create_cooking_frame(dish_name: str, step_num: int, total_steps: int, step_text: str, out_img_path: str):
    """
    Tayyorlanish jarayoni rasmi + subtitr panelini birlashtirib HD kadr (1280x720) yaratadi.
    """
    W, H = 1280, 720
    bg_img = _generate_cooking_step_image(dish_name, step_text, step_num)

    if bg_img is not None:
        img = bg_img.resize((W, H), Image.Resampling.LANCZOS)
    else:
        img = _draw_visual_cooking_scene(W, H, step_num, step_text)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay)

    # Yuqori sarlavha paneli
    ov_draw.rectangle([0, 0, W, 76], fill=(20, 90, 50, 225))
    # Pastki subtitr paneli
    ov_draw.rectangle([0, H - 185, W, H], fill=(15, 20, 18, 230))

    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    title_font = _get_font(30, bold=True)
    badge_font = _get_font(24, bold=True)
    sub_font = _get_font(27, bold=False)

    draw.text((35, 20), f"🍲 {dish_name}", fill=(255, 255, 255), font=title_font)
    draw.text((W - 235, 23), f"Qadam {step_num} / {total_steps}", fill=(234, 250, 241), font=badge_font)

    wrapped_lines = textwrap.wrap(step_text, width=70)
    y_text = H - 168
    for line in wrapped_lines[:4]:
        draw.text((40, y_text), line, fill=(255, 255, 255), font=sub_font)
        y_text += 39

    img.save(out_img_path, quality=95)

def generate_recipe_video(dish_name: str, steps: list[str], output_video_path: str) -> str:
    """
    Har bir bosqich uchun tayyorlash jarayoni tasviri + 'Birinchi qadam...' deb o'qiydigan
    ravon o'zbekcha ovoz yaratib, jonli video-retsept (.mp4) yig'adi.
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    temp_dir = tempfile.mkdtemp(prefix="smartchef_vid_")
    segment_files = []

    total = len(steps)
    for idx, step in enumerate(steps, start=1):
        img_path = os.path.join(temp_dir, f"frame_{idx}.png")
        aud_path = os.path.join(temp_dir, f"audio_{idx}.mp3")
        seg_path = os.path.join(temp_dir, f"seg_{idx}.mp4")

        _create_cooking_frame(dish_name, idx, total, step, img_path)
        generate_uzbek_audio(step, aud_path)

        cmd = [
            ffmpeg_exe, "-y",
            "-loop", "1",
            "-i", img_path,
            "-i", aud_path,
            "-vf", "scale=1360:765,zoompan=z='min(zoom+0.0005,1.06)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720",
            "-c:v", "libx264",
            "-c:a", "aac",
            "-b:a", "160k",
            "-pix_fmt", "yuv420p",
            "-shortest",
            seg_path
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        segment_files.append(seg_path)

    concat_list_path = os.path.join(temp_dir, "concat.txt")
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for seg in segment_files:
            safe_path = seg.replace("\\", "/")
            f.write(f"file '{safe_path}'\n")

    concat_cmd = [
        ffmpeg_exe, "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_list_path,
        "-c", "copy",
        output_video_path
    ]
    subprocess.run(concat_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return output_video_path
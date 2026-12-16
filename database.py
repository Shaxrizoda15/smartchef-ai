import sqlite3
import json
import os
import hashlib
import random
import string
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "smartchef_v2.db")

def _get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=15.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def _generate_family_code() -> str:
    digits = "".join(random.choices(string.digits, k=4))
    return f"OILA-{digits}"

def init_db():
    conn = _get_conn()
    c = conn.cursor()
    # Foydalanuvchilar jadvali
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            full_name TEXT,
            password_hash TEXT,
            family_code TEXT,
            role TEXT,
            created_at TEXT
        )
    """)
    # Oila a'zolari jadvali
    c.execute("""
        CREATE TABLE IF NOT EXISTS family_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            family_code TEXT,
            member_name TEXT,
            age INTEGER,
            category TEXT,
            diet_note TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            sana TEXT,
            mahsulot TEXT,
            toifa TEXT,
            summa REAL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS app_state (
            user_id TEXT,
            key TEXT,
            value_json TEXT,
            updated_at TEXT,
            PRIMARY KEY (user_id, key)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS weight_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            sana TEXT,
            vazn REAL
        )
    """)
    conn.commit()
    conn.close()

# ==================== AUTH & OILA BOSHQARUVI ====================

def register_user(username: str, full_name: str, password: str, join_family_code: str = "") -> tuple[bool, str, dict | None]:
    init_db()
    username = username.strip().lower()
    if len(username) < 3 or len(password) < 4:
        return False, "Login kamida 3 ta, parol kamida 4 ta belgidan iborat bo'lishi kerak!", None

    conn = _get_conn()
    c = conn.cursor()
    c.execute("SELECT username FROM users WHERE username = ?", (username,))
    if c.fetchone():
        conn.close()
        return False, "Bu login allaqachon band! Boshqa login tanlang.", None

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    join_code = join_family_code.strip().upper()

    if join_code:
        c.execute("SELECT family_code FROM users WHERE family_code = ?", (join_code,))
        if not c.fetchone():
            conn.close()
            return False, f"'{join_code}' kodli oila topilmadi! Kodni tekshiring yoki bo'sh qoldirib yangi oila oching.", None
        family_code = join_code
        role = "A'zo"
    else:
        family_code = _generate_family_code()
        role = "Oila Boshlig'i"

    c.execute(
        "INSERT INTO users (username, full_name, password_hash, family_code, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (username, full_name.strip() or username, _hash_password(password), family_code, role, now_str)
    )

    # Ro'yxatdan o'tgan odamning o'zini ham oila a'zolari ro'yxatiga avtomatik qo'shish
    c.execute(
        "INSERT INTO family_members (family_code, member_name, age, category, diet_note) VALUES (?, ?, ?, ?, ?)",
        (family_code, full_name.strip() or username, 30, "Katta", "")
    )
    conn.commit()
    conn.close()

    user_info = {
        "username": username,
        "full_name": full_name.strip() or username,
        "family_code": family_code,
        "role": role
    }
    return True, "Muvaffaqiyatli ro'yxatdan o'tdingiz!", user_info

def login_user(username: str, password: str) -> tuple[bool, str, dict | None]:
    init_db()
    clean_input = username.strip()
    lower_input = clean_input.lower()
    conn = _get_conn()
    c = conn.cursor()
    # Ham login (username), ham ism (full_name) bo'yicha qidirish
    c.execute(
        """
        SELECT username, full_name, password_hash, family_code, role
        FROM users
        WHERE LOWER(username) = ? OR LOWER(full_name) = ?
        """,
        (lower_input, lower_input)
    )
    rows = c.fetchall()
    conn.close()

    if not rows:
        return False, "Bunday login yoki ism topilmadi. Avval ro'yxatdan o'ting!", None

    pass_hash = _hash_password(password)
    for row in rows:
        if row[2] == pass_hash:
            user_info = {
                "username": row[0],
                "full_name": row[1],
                "family_code": row[3],
                "role": row[4]
            }
            return True, f"Xush kelibsiz, {row[1]}!", user_info

    return False, "Parol noto'g'ri kiritildi! Qaytadan tekshirib ko'ring.", None
def add_family_member(family_code: str, member_name: str, age: int, category: str, diet_note: str = ""):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO family_members (family_code, member_name, age, category, diet_note) VALUES (?, ?, ?, ?, ?)",
        (family_code, member_name.strip(), int(age), category, diet_note.strip())
    )
    conn.commit()
    conn.close()

def get_family_members(family_code: str) -> list[tuple]:
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute(
        "SELECT id, member_name, age, category, diet_note FROM family_members WHERE family_code = ? ORDER BY id ASC",
        (family_code,)
    )
    rows = c.fetchall()
    conn.close()
    return rows

def delete_family_member(member_id: int):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM family_members WHERE id = ?", (member_id,))
    conn.commit()
    conn.close()

def get_family_accounts(family_code: str) -> list[tuple]:
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("SELECT full_name, username, role FROM users WHERE family_code = ?", (family_code,))
    rows = c.fetchall()
    conn.close()
    return rows

# ==================== ILOVA HOLATI VA XARAJATLAR ====================

def save_state(user_id: str, key: str, data):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute(
        "INSERT OR REPLACE INTO app_state (user_id, key, value_json, updated_at) VALUES (?, ?, ?, ?)",
        (user_id, key, json.dumps(data, ensure_ascii=False), now_str)
    )
    conn.commit()
    conn.close()

def load_state(user_id: str, key: str):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("SELECT value_json FROM app_state WHERE user_id = ? AND key = ?", (user_id, key))
    row = c.fetchone()
    conn.close()
    if row:
        try:
            return json.loads(row[0])
        except Exception:
            return None
    return None

def add_expense_items(user_id: str, items: list[dict]):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    for item in items:
        c.execute(
            "INSERT INTO expenses (user_id, sana, mahsulot, toifa, summa) VALUES (?, ?, ?, ?, ?)",
            (user_id, now_str, item.get("nomi", "Noma'lum"), item.get("toifa", "Boshqa"), float(item.get("summa", 0)))
        )
    conn.commit()
    conn.close()

def get_all_expenses(user_id: str) -> list[tuple]:
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("SELECT id, sana, mahsulot, toifa, summa FROM expenses WHERE user_id = ? ORDER BY id DESC", (user_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def clear_expenses(user_id: str):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM expenses WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def add_weight_log(user_id: str, weight: float):
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    today_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute("INSERT INTO weight_logs (user_id, sana, vazn) VALUES (?, ?, ?)", (user_id, today_str, float(weight)))
    conn.commit()
    conn.close()

def get_weight_logs(user_id: str) -> list[tuple]:
    init_db()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("SELECT sana, vazn FROM weight_logs WHERE user_id = ? ORDER BY id ASC", (user_id,))
    rows = c.fetchall()
    conn.close()
    return rows
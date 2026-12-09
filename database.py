import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "smartchef_v2.db")

def _get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=15.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

def init_db():
    conn = _get_conn()
    c = conn.cursor()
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
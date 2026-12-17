import sqlite3
import hashlib
from pathlib import Path

DB_PATH = Path("data/bot.db")
DB_PATH.parent.mkdir(exist_ok=True)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            tg_id INTEGER PRIMARY KEY,
            username TEXT,
            email TEXT UNIQUE,
            password_hash TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chats (
            chat_id INTEGER PRIMARY KEY,
            title TEXT,
            added_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_roles (
            chat_id INTEGER,
            user_id INTEGER,
            role TEXT DEFAULT 'user',
            assigned_by INTEGER,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (chat_id, user_id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS mod_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            message_id INTEGER,
            user_id INTEGER,
            user_name TEXT,
            content TEXT,
            verdict TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS blacklist (
            chat_id INTEGER,
            user_id INTEGER,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (chat_id, user_id)
        )
    """)
    conn.commit()
    conn.close()

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def register_account(tg_id: int, username: str, email: str, password: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO accounts (tg_id, username, email, password_hash)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username = excluded.username,
                email = excluded.email,
                password_hash = excluded.password_hash
        """, (tg_id, username, email.strip().lower(), hash_pw(password)))
        conn.commit()
        ok = True
        err = None
    except sqlite3.IntegrityError:
        ok = False
        err = "Этот email уже зарегистрирован"
    conn.close()
    return ok, err

def get_account(tg_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT username, email, created_at FROM accounts WHERE tg_id = ?", (tg_id,))
    row = cur.fetchone()
    conn.close()
    if row:
        return {"username": row[0], "email": row[1], "created_at": row[2]}
    return None

def add_chat(chat_id: int, title: str, added_by: int = 0):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO chats (chat_id, title, added_by) VALUES (?, ?, ?)
        ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title
    """, (chat_id, title, added_by))
    conn.commit()
    conn.close()

def get_chats():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT chat_id, title FROM chats ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()
    return [{"chat_id": r[0], "title": r[1]} for r in rows]

def set_role(chat_id: int, user_id: int, role: str, assigned_by: int = 0):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO chat_roles (chat_id, user_id, role, assigned_by)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(chat_id, user_id) DO UPDATE SET
            role = excluded.role,
            assigned_by = excluded.assigned_by,
            updated_at = CURRENT_TIMESTAMP
    """, (chat_id, user_id, role, assigned_by))
    conn.commit()
    conn.close()

def get_role(chat_id: int, user_id: int) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT role FROM chat_roles WHERE chat_id = ? AND user_id = ?", (chat_id, user_id))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else "user"

def get_chat_roles(chat_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT user_id, role FROM chat_roles WHERE chat_id = ?", (chat_id,))
    rows = cur.fetchall()
    conn.close()
    return [{"user_id": r[0], "role": r[1]} for r in rows]

def add_mod_case(chat_id: int, message_id: int, user_id: int, user_name: str, content: str, verdict: str) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO mod_cases (chat_id, message_id, user_id, user_name, content, verdict)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (chat_id, message_id, user_id, user_name, content, verdict))
    case_id = cur.lastrowid
    conn.commit()
    conn.close()
    return case_id

def get_mod_case(case_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, chat_id, message_id, user_id, user_name, content, verdict, status FROM mod_cases WHERE id = ?", (case_id,))
    row = cur.fetchone()
    conn.close()
    if row:
        return {
            "id": row[0], "chat_id": row[1], "message_id": row[2], "user_id": row[3],
            "user_name": row[4], "content": row[5], "verdict": row[6], "status": row[7]
        }
    return None

def get_pending_cases(chat_id: int = None):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if chat_id:
        cur.execute("SELECT id, chat_id, message_id, user_id, user_name, content, verdict, created_at FROM mod_cases WHERE status = 'pending' AND chat_id = ? ORDER BY created_at DESC", (chat_id,))
    else:
        cur.execute("SELECT id, chat_id, message_id, user_id, user_name, content, verdict, created_at FROM mod_cases WHERE status = 'pending' ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()
    return [
        {"id": r[0], "chat_id": r[1], "message_id": r[2], "user_id": r[3], "user_name": r[4], "content": r[5], "verdict": r[6], "created_at": r[7]}
        for r in rows
    ]

def update_mod_case(case_id: int, status: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE mod_cases SET status = ? WHERE id = ?", (status, case_id))
    conn.commit()
    conn.close()

def add_blacklist(chat_id: int, user_id: int, reason: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO blacklist (chat_id, user_id, reason) VALUES (?, ?, ?)", (chat_id, user_id, reason))
    conn.commit()
    conn.close()

def is_blacklisted(chat_id: int, user_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM blacklist WHERE chat_id = ? AND user_id = ?", (chat_id, user_id))
    row = cur.fetchone()
    conn.close()
    return bool(row)

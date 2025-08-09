import os
import sqlite3
import random
import datetime
import logging
from typing import List
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# === Настройка логов ===
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# === Загружаем env ===
load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")  # вставь токен в .env
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # твой Telegram ID как админ
FREE_PER_DAY = int(os.getenv("FREE_PER_DAY", "5"))  # бесплатных генераций в день

# === База данных (SQLite) ===
DB_PATH = os.getenv("DB_PATH", "nickbot.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        last_reset DATE,
        used_today INTEGER DEFAULT 0
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        prompt TEXT,
        style TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()
    conn.close()

def get_user(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT user_id, username, last_reset, used_today FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row:
        return {"user_id": row[0], "username": row[1], "last_reset": row[2], "used_today": row[3]}
    return None

def ensure_user(user_id: int, username: str):
    u = get_user(user_id)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if u is None:
        today = datetime.date.today().isoformat()
        cur.execute("INSERT INTO users (user_id, username, last_reset, used_today) VALUES (?,?,?,?)",
                    (user_id, username, today, 0))
    else:
        # обновим имя если изменилось
        if u["username"] != username:
            cur.execute("UPDATE users SET username=? WHERE user_id=?", (username, user_id))
    conn.commit()
    conn.close()

def reset_daily_if_needed(user_id: int):
    u = get_user(user_id)
    if not u:
        return
    last_reset = u["last_reset"]
    today = datetime.date.today().isoformat()
    if last_reset != today:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE users SET last_reset=?, used_today=0 WHERE user_id=?", (today, user_id))
        conn.commit()
        conn.close()

def increment_usage(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE users SET used_today = used_today + 1 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

def get_usage(user_id: int) -> int:
    u = get_user(user_id)
    return u["used_today"] if u else 0

def log_usage(user_id: int, prompt: str, style: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT INTO logs (user_id, prompt, style) VALUES (?,?,?)", (user_id, prompt, style))
    conn.commit()
    conn.close()

# === Логика генерации ников ===
BASE_PREFIXES = ["x", "_", ".", "the", "real", "pro", "mr", "ms", "sir", "lady", "i_am"]
BASE_SUFFIXES = ["007", "x", "xX", "_OFFICIAL_", "YT", "HQ", "master", "pro", "god", "101"]
EMOJI = ["🔥", "✨", "💥", "🛡️", "⚡", "🌟"]

def clean_name(text: str) -> str:
    s = text.strip()
    parts = s.split()
    if len(parts) == 0:
        return ""
    name = parts[0]
    name = "".join(ch for ch in name if ch.isalnum() or ch in ['-', '_'])
    return name.lower()

def gen_basic(name: str, count=8) -> List[str]:
    n = clean_name(name)
    if not n:
        return []
    res = set()
    while len(res) < count:
        pre = random.choice(BASE_PREFIXES + [""])
        suf = random.choice(BASE_SUFFIXES + [""])
        mid = n
        style = random.choice(["plain", "underscore", "leet", "caps"])
        if style == "plain":
            candidate = f"{pre}{mid}{suf}"
        elif style == "underscore":
            candidate = f"{pre}_{mid}_{suf}"
        elif style == "leet":
            leet = mid.replace("a","4").replace("o","0").replace("e","3").replace("i","1").replace("s","5")
            candidate = f"{pre}{leet}{suf}"
        else:
            candidate = f"{pre}{mid.capitalize()}{suf}"
        if random.random() < 0.2:
            candidate = f"{random.choice(EMOJI)}{candidate}"
        candidate = candidate.replace("__","_").strip("_").strip(".")
        res.add(candidate)
    return list(res)

def gen_aesthetic(name: str, count=8) -> List[str]:
    n = clean_name(name)
    if not n:
        return []
    patterns = [
        lambda x: f"~{x}~",
        lambda x: f".{x}.",
        lambda x: f"{x}.art",
        lambda x: f"{x}_vibes",
        lambda x: f"{x}_aesthetic",
        lambda x: f"✦{x}✦",
        lambda x: f"soft_{x}"
    ]
    res = set()
    while len(res) < count:
        candidate = random.choice(patterns)(n)
        if random.random() < 0.15:
            candidate = candidate.replace(".", "_")
        res.add(candidate)
    return list(res)

def gen_gamer(name: str, count=8) -> List[str]:
    n = clean_name(name)
    if not n:
        return []
    res = set()
    while len(res) < count:
        nnum = random.choice(["X","Z","90","99","13","77"])
        pre = random.choice(["Dr", "Lord", "Shadow", "Dark", "Neo", "Ultra"])
        candidate = f"{pre}{n}{nnum}"
        if random.random() < 0.3:
            candidate = candidate.replace("a","4").replace("o","0")
        res.add(candidate)
    return list(res)

STYLE_MAP = {
    "basic": gen_basic,
    "aesthetic": gen_aesthetic,
    "gamer": gen_gamer,
}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    ensure_user(user.id, user.username or "")
    reset_daily_if_needed(user.id)
    msg = (
        "👋 Привет! Я Никогенератор.\n\n"
        "Отправь команду:\n"
        "/generate <стиль> <имя или ФИО> — чтобы получить варианты ников.\n\n"
        "Доступные стили: basic, aesthetic, gamer\n"
        f"Бесплатно: {FREE_PER_DAY} генераций в день."
    )
    await update.message.reply_text(msg)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Примеры:\n"
        "/generate basic Иван Петров\n"
        "/generate aesthetic Anna\n"
        "/generate gamer ivan123\n\n"
        "Админ: /admin (только для владельца)"
    )

async def generate_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    ensure_user(user.id, user.username or "")
    reset_daily_if_needed(user.id)
    args = context.args
    if not args or len(args) < 2:
        await update.message.reply_text("Использование: /generate <стиль> <имя или ФИО>\nПример: /generate basic Иван")
        return
    style = args[0].lower()
    prompt = " ".join(args[1:])
    if style not in STYLE_MAP:
        await update.message.reply_text(f"Неизвестный стиль '{style}'. Доступные: {', '.join(STYLE_MAP.keys())}")
        return
    used = get_usage(user.id)
    if used >= FREE_PER_DAY:
        await update.message.reply_text(f"🚫 Лимит бесплатных генераций ({FREE_PER_DAY}) исчерпан. Обратитесь к администратору.")
        return
    fn = STYLE_MAP[style]
    nicks = fn(prompt, count=8)
    log_usage(user.id, prompt, style)
    increment_usage(user.id)
    await update.message.reply_text("Вот варианты ников:\n\n" + "\n".join(nicks))

async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Доступ запрещён.")
        return
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    users_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM logs")
    logs_count = cur.fetchone()[0]
    conn.close()
    await update.message.reply_text(f"Пользователей в БД: {users_count}\nВсего генераций: {logs_count}")

async def reset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Доступ запрещён.")
        return
    args = context.args
    if not args:
        await update.message.reply_text("Использование: /reset <user_id>")
        return
    try:
        uid = int(args[0])
    except:
        await update.message.reply_text("Неверный user_id")
        return
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    today = datetime.date.today().isoformat()
    cur.execute("UPDATE users SET used_today=0, last_reset=? WHERE user_id=?", (today, uid))
    conn.commit()
    conn.close()
    await update.message.reply_text(f"Сброшен лимит для {uid}")

def main():
    init_db()
    if not TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN не задан в переменных окружения.")
        return
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("generate", generate_cmd))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("reset", reset_cmd))
    logger.info("Bot started")
    app.run_polling()

if __name__ == "__main__":
    main()

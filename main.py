import os
import sqlite3
import threading
import secrets
from flask import Flask, render_template, abort
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.environ.get("BOT_TOKEN")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")
DB_PATH = os.environ.get("DB_PATH", "messages.db")

if not BOT_TOKEN:
    raise RuntimeError("Set BOT_TOKEN in environment variables.")
if not PUBLIC_URL:
    raise RuntimeError("Set PUBLIC_URL to your deployed website URL.")

app = Flask(__name__)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            code TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL
        )
    """)
    return conn

def save_message(title, body):
    code = secrets.token_urlsafe(7)
    conn = db()
    conn.execute("INSERT INTO messages(code, title, body) VALUES (?, ?, ?)", (code, title, body))
    conn.commit()
    conn.close()
    return code

def get_message(code):
    conn = db()
    row = conn.execute("SELECT title, body FROM messages WHERE code = ?", (code,)).fetchone()
    conn.close()
    return row

@app.get("/")
def home():
    return "Love Message is running ❤️ Open the link sent by your Telegram bot."

@app.get("/m/<code>")
def message_page(code):
    item = get_message(code)
    if not item:
        abort(404)
    return render_template("index.html", title=item[0], body=item[1])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Привет! ❤️ Я помогу создать романтическое послание.\n\n"
        "Нажми /create, чтобы сделать свою ссылку."
    )

async def create(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["step"] = "title"
    await update.message.reply_text(
        "Придумай короткое название послания.\n"
        "Например: Для самого особенного человека ❤️"
    )

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("step")
    text = (update.message.text or "").strip()

    if not step:
        await update.message.reply_text("Чтобы создать послание, напиши /create ❤️")
        return

    if step == "title":
        if len(text) > 80:
            await update.message.reply_text("Название слишком длинное. Напиши до 80 символов.")
            return
        context.user_data["title"] = text
        context.user_data["step"] = "body"
        await update.message.reply_text(
            "Теперь напиши сообщение, которое увидит человек на странице.\n"
            "Например: Ты делаешь мой мир лучше ❤️"
        )
        return

    if step == "body":
        if len(text) > 500:
            await update.message.reply_text("Сообщение слишком длинное. Напиши до 500 символов.")
            return
        code = save_message(context.user_data["title"], text)
        link = f"{PUBLIC_URL}/m/{code}"
        context.user_data.clear()
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("Открыть послание ❤️", url=link)
        ]])
        await update.message.reply_text(
            "Готово! ❤️ Вот твоя ссылка:\n"
            f"{link}\n\n"
            "Можешь отправить её человеку вместе с таким текстом:\n"
            "«Смотри, что я для тебя сделал ❤️»",
            reply_markup=keyboard,
            disable_web_page_preview=False
        )

def run_bot():
    import asyncio
    async def runner():
        application = Application.builder().token(BOT_TOKEN).build()
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("create", create))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
        await application.initialize()
        await application.start()
        await application.updater.start_polling()
        # Keep the bot alive while Flask runs in the main thread.
        await asyncio.Event().wait()
    asyncio.run(runner())

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)

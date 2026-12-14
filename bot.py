
import os
import logging
from flask import Flask, request
from telegram import Update
from telegram.ext import (
    Application,
    MessageHandler,
    ContextTypes,
    filters
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
BASE_URL = os.environ["RENDER_EXTERNAL_URL"]

app = Flask(__name__)
telegram_app = Application.builder().token(TOKEN).build()

async def receive_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message

    if message.photo:
        content = "صورة"
    elif message.video:
        content = "فيديو"
    elif message.text:
        content = "نص"
    else:
        content = "ملف"

    await message.reply_text(
        f"✅ تم استلام المنشور!\n"
        f"📦 النوع: {content}\n"
        "سيتم تجهيزه للنشر على منصاتك."
    )

telegram_app.add_handler(
    MessageHandler(filters.ALL, receive_post)
)

@app.get("/")
def home():
    return "KICKPRED DZ Bot is running!"

@app.post("/webhook")
async def webhook():
    data = request.get_json(force=True)
    update = Update.de_json(data, telegram_app.bot)
    await telegram_app.process_update(update)
    return {"ok": True}

@app.before_serving
async def startup():
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.bot.set_webhook(
        url=f"{BASE_URL}/webhook"
    )

@app.after_serving
async def shutdown():
    await telegram_app.bot.delete_webhook()
    await telegram_app.stop()
    await telegram_app.shutdown()


import os
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
BASE_URL = os.environ["RENDER_EXTERNAL_URL"]

telegram_app = Application.builder().token(TOKEN).build()

async def receive_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    if not message:
        return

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

telegram_app.add_handler(MessageHandler(filters.ALL, receive_post))

@asynccontextmanager
async def lifespan(app: FastAPI):
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.bot.set_webhook(f"{BASE_URL}/webhook")
    yield
    await telegram_app.bot.delete_webhook()
    await telegram_app.stop()
    await telegram_app.shutdown()

app = FastAPI(lifespan=lifespan)

@app.get("/")
async def home():
    return {"status": "KICKPRED DZ Bot is running"}

@app.get("/tiktokqbbVfXyKmgzDKQxr2C68tsrawOUiGBxd.txt")
async def tiktok_verification():
    return FileResponse(
        Path(__file__).parent / "tiktokqbbVfXyKmgzDKQxr2C68tsrawOUiGBxd.txt",
        media_type="text/plain"
    )

@app.post("/webhook")
async def webhook(request: Request):
    data = await request.json()
    update = Update.de_json(data, telegram_app.bot)
    await telegram_app.process_update(update)
    return {"ok": True}

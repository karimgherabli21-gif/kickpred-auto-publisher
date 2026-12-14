
import os
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode

import asyncpg
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
BASE_URL = os.environ["RENDER_EXTERNAL_URL"]
CLIENT_KEY = os.environ["TIKTOK_CLIENT_KEY"]
CLIENT_SECRET = os.environ["TIKTOK_CLIENT_SECRET"]
REDIRECT_URI = os.environ["TIKTOK_REDIRECT_URI"]
DATABASE_URL = os.environ["DATABASE_URL"]

db = None

telegram_app = Application.builder().token(TOKEN).build()


async def connect_tiktok(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = secrets.token_urlsafe(32)

    await db.execute(
        """
        INSERT INTO oauth_states (state, chat_id)
        VALUES ($1, $2)
        """,
        state,
        update.effective_chat.id,
    )

    params = {
        "client_key": CLIENT_KEY,
        "response_type": "code",
        "scope": "user.info.basic,video.upload",
        "redirect_uri": REDIRECT_URI,
        "state": state,
    }

    url = (
        "https://www.tiktok.com/v2/auth/authorize/?"
        + urlencode(params)
    )

    await update.message.reply_text(
        "اضغط على الرابط لربط حساب TikTok:\n\n" + url
    )


telegram_app.add_handler(CommandHandler("connect", connect_tiktok))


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


telegram_app.add_handler(
    MessageHandler(filters.ALL, receive_post),
    group=1
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db

    db = await asyncpg.connect(DATABASE_URL)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS oauth_states (
            state TEXT PRIMARY KEY,
            chat_id BIGINT NOT NULL
        )
    """)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS tiktok_accounts (
            chat_id BIGINT PRIMARY KEY,
            open_id TEXT,
            access_token TEXT NOT NULL,
            refresh_token TEXT NOT NULL,
            expires_at BIGINT
        )
    """)

    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.bot.set_webhook(f"{BASE_URL}/webhook")

    yield

    await telegram_app.bot.delete_webhook()
    await telegram_app.stop()
    await telegram_app.shutdown()
    await db.close()


app = FastAPI(lifespan=lifespan)


@app.get("/")
async def home():
    return {"status": "KICKPRED DZ Bot is running"}


@app.get("/tiktokqbbVfXyKmgzDKQxr2C68tsrawOUiGBxd.txt")
async def tiktok_verification():
    return FileResponse(
        Path(__file__).parent /
        "tiktokqbbVfXyKmgzDKQxr2C68tsrawOUiGBxd.txt",
        media_type="text/plain"
    )


@app.get("/tiktok/callback")
async def tiktok_callback(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    error = request.query_params.get("error")

    if error:
        return HTMLResponse("TikTok authorization was not completed.")

    if not code or not state:
        return HTMLResponse("Missing authorization information.", status_code=400)

    row = await db.fetchrow(
        "DELETE FROM oauth_states WHERE state = $1 RETURNING chat_id",
        state,
    )

    if not row:
        return HTMLResponse("Invalid or expired authorization state.", status_code=400)

    chat_id = row["chat_id"]

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            "https://open.tiktokapis.com/v2/oauth/token/",
            data={
                "client_key": CLIENT_KEY,
                "client_secret": CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": REDIRECT_URI,
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            },
        )

    result = response.json()

    if response.status_code != 200 or "access_token" not in result:
        logging.error("TikTok token exchange failed: %s", result)
        return HTMLResponse("TikTok connection failed. Please try again.", status_code=400)

    await db.execute(
        """
        INSERT INTO tiktok_accounts
        (chat_id, open_id, access_token, refresh_token, expires_at)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (chat_id) DO UPDATE SET
            open_id = EXCLUDED.open_id,
            access_token = EXCLUDED.access_token,
            refresh_token = EXCLUDED.refresh_token,
            expires_at = EXCLUDED.expires_at
        """,
        chat_id,
        result.get("open_id"),
        result["access_token"],
        result["refresh_token"],
        result.get("expires_in"),
    )

    await telegram_app.bot.send_message(
        chat_id=chat_id,
        text="✅ تم ربط حساب TikTok بنجاح!"
    )

    return HTMLResponse("TikTok account connected successfully. You can return to Telegram.")


@app.post("/webhook")
async def webhook(request: Request):
    data = await request.json()
    update = Update.de_json(data, telegram_app.bot)
    await telegram_app.process_update(update)
    return {"ok": True}

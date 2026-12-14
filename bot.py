
import os
import logging
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    ContextTypes,
    filters
)

logging.basicConfig(level=logging.INFO)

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

def main():
    token = os.environ["TELEGRAM_BOT_TOKEN"]

    app = ApplicationBuilder().token(token).build()

    app.add_handler(
        MessageHandler(filters.ALL, receive_post)
    )

    app.run_polling()

if __name__ == "__main__":
    main()

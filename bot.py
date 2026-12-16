from health_server import start_health_server
import base64
import logging
import os
import uuid

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from telegram.request import HTTPXRequest

from config import TELEGRAM_BOT_TOKEN
from providers.manager import generate_reply
from core.memory import save_message, get_history, clear_history
from core.capabilities import CAPABILITIES_TEXT

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

OWNER_ID = os.getenv("OWNER_TELEGRAM_ID", "").strip()
os.makedirs("storage", exist_ok=True)

def is_owner(user_id):
    return OWNER_ID.isdigit() and user_id == int(OWNER_ID)

async def send_capabilities(update: Update):
    clean_text = CAPABILITIES_TEXT.replace("**", "")
    for i in range(0, len(clean_text), 4000):
        await update.message.reply_text(clean_text[i:i + 4000])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "UKEME AI is online. No fluff — send a task, link, image, voice note, video, or file.\n\n"
        "Commands:\n"
        "/help - View full 16-step guide & capabilities\n"
        "/reset - Clear conversation memory\n"
        "/status - Check engine status"
    )
    await send_capabilities(update)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_capabilities(update)

async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    clear_history(update.effective_user.id)
    await update.message.reply_text("Memory cleared.")

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Restricted.")
        return
    await update.message.reply_text("UKEME AI Engine: Full suite active with auto-fallback.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    user_id = update.effective_user.id
    text = (update.message.text or update.message.caption or "").strip()
    media_b64 = None
    media_mime = None

    if update.message.photo:
        photo_file = await update.message.photo[-1].get_file()
        img_bytes = await photo_file.download_as_bytearray()
        media_b64 = base64.b64encode(img_bytes).decode("utf-8")
        media_mime = "image/jpeg"
        saved_path = f"storage/in_{uuid.uuid4().hex[:6]}.jpg"
        with open(saved_path, "wb") as f:
            f.write(img_bytes)
        text = f"[Uploaded image saved at: {saved_path}] " + (text or "Analyze this image.")

    elif update.message.voice or update.message.audio:
        v_obj = update.message.voice or update.message.audio
        v_file = await v_obj.get_file()
        v_bytes = await v_file.download_as_bytearray()
        media_b64 = base64.b64encode(v_bytes).decode("utf-8")
        media_mime = v_obj.mime_type or "audio/ogg"
        text = text or "Listen to this voice note and respond directly."

    elif update.message.video:
        vid_file = await update.message.video.get_file()
        saved_path = f"storage/in_{uuid.uuid4().hex[:6]}.mp4"
        await vid_file.download_to_drive(saved_path)
        text = f"[Uploaded video saved at: {saved_path}] " + (text or "Process this video.")

    elif update.message.document:
        doc = update.message.document
        doc_file = await doc.get_file()
        ext = os.path.splitext(doc.file_name or "file.bin")[1]
        saved_path = f"storage/in_{uuid.uuid4().hex[:6]}{ext}"
        await doc_file.download_to_drive(saved_path)
        text = f"[Uploaded file '{doc.file_name}' saved at: {saved_path}] " + (text or "Inspect or process this file.")

    if not text and not media_b64:
        return

    await update.message.chat.send_action("typing")

    try:
        history = get_history(user_id, limit=12)
        result = await generate_reply(text, history=history, media_b64=media_b64, media_mime=media_mime)

        answer = result["text"]
        files = result.get("files", [])

        save_message(user_id, "user", text)
        save_message(user_id, "model", answer)

        for start in range(0, len(answer), 4000):
            await update.message.reply_text(answer[start:start + 4000])

        for item in files:
            path = item.get("file_path")
            ftype = item.get("type")
            if not path or not os.path.exists(path):
                continue

            with open(path, "rb") as f:
                if ftype == "video":
                    await update.message.reply_video(video=f)
                elif ftype == "audio":
                    await update.message.reply_audio(audio=f)
                elif ftype == "voice":
                    await update.message.reply_voice(voice=f)
                elif ftype == "photo":
                    await update.message.reply_photo(photo=f)
                else:
                    await update.message.reply_document(document=f)

            os.remove(path)

    except Exception:
        logging.exception("Message processing failed")
        await update.message.reply_text("Error processing request. Check Termux logs.")

def main():
    start_health_server()
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("Telegram bot configuration is missing.")

    req = HTTPXRequest(connect_timeout=30, read_timeout=120, write_timeout=60, pool_timeout=30)
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).request(req).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO | filters.VOICE | filters.AUDIO | filters.VIDEO | filters.Document.ALL) & ~filters.COMMAND,
        handle_message
    ))

    print("UKEME AI Engine is running...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()

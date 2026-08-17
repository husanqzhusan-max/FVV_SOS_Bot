# debug_bot.py
# ENG ODDIY test bot — bironta murakkab logika yo'q.
# Maqsad: bot umuman javob bera oladimi-yo'qmi, shuni aniqlash.
#
# Ishlatish: python debug_bot.py
# Keyin Telegram'da botga istalgan xabar yozing (masalan "salom").
# Agar bot "Test OK! Xabaringiz keldi." deb javob bersa — muammo
# asosiy bot.py faylining logikasida, environment emas.
# Agar bu ham javob bermasa — muammo token/tarmoq/environment'da.

import logging
import os
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(">>> XABAR KELDI:", update.message.text)  # terminalda darhol ko'rinadi
    await update.message.reply_text("Test OK! Xabaringiz keldi.")


def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN topilmadi — .env faylni tekshiring.")

    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.ALL, echo))

    print("TEST BOT ISHGA TUSHDI. Telegram'da botga har qanday xabar yozing.")
    app.run_polling()


if __name__ == "__main__":
    main()

# get_group_id.py
# "Dispetcher" guruhining chat ID'sini avtomatik topib beradi.
#
# Ishlatish tartibi:
#   1. Botni ("FVV_SOS_2026_bot") "Dispetcher" guruhiga a'zo qiling
#   2. Shu skriptni ishga tushiring: python get_group_id.py
#   3. Guruhda istalgan xabar yozing (masalan: "salom")
#   4. Terminalda guruh nomi va ID'si chiqadi — shuni nusxa oling

import os
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")


async def show_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    print("=" * 50)
    print("Guruh nomi:", chat.title or "(shaxsiy chat)")
    print("Chat turi:", chat.type)
    print("CHAT ID:", chat.id)
    print("=" * 50)
    print("Bu ID'ni .env fayldagi DISPATCHER_CHAT_ID ga yozing.")
    await update.message.reply_text(f"Bu guruhning ID'si: {chat.id}")


def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN topilmadi — .env faylni tekshiring.")

    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.ALL, show_chat_id))

    print("Kutilmoqda... Guruhda istalgan xabar yozing.")
    app.run_polling()


if __name__ == "__main__":
    main()

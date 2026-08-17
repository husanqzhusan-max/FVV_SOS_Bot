# check_token.py
# Bu token qaysi botga tegishli ekanini ko'rsatadi.
# Natijadagi "username" ni Telegram'da suhbatlashayotgan bot username'i
# bilan solishtiring (chat oynasi tepasida, bot nomi ostida yoziladi,
# masalan @FVV_SOS_bot).

import os
import requests
from dotenv import load_dotenv

load_dotenv()
token = os.getenv("BOT_TOKEN")

if not token:
    print("XATOLIK: .env faylda BOT_TOKEN topilmadi.")
else:
    r = requests.get(f"https://api.telegram.org/bot{token}/getMe")
    data = r.json()
    if data.get("ok"):
        bot_info = data["result"]
        print("=" * 50)
        print("Bu token quyidagi botga tegishli:")
        print("  Nomi:", bot_info["first_name"])
        print("  Username: @" + bot_info["username"])
        print("=" * 50)
        print("Telegram'dagi chat oynasi tepasidagi username bilan solishtiring!")
    else:
        print("XATOLIK: Token noto'g'ri yoki bekor qilingan.", data)

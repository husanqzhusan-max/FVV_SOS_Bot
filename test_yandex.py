# test_yandex.py
# Yandex Geocoder API'ni to'g'ridan-to'g'ri sinab ko'rish uchun.
# Xatolik bo'lsa, aniq sababini ko'rsatadi.

import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("YANDEX_API_KEY")

print("=" * 50)
print("YANDEX_API_KEY .env'dan o'qildi:", repr(api_key))
print("=" * 50)

if not api_key:
    print("XATOLIK: .env faylda YANDEX_API_KEY topilmadi yoki bo'sh.")
    print("Tekshiring: .env faylda qator aynan shunday yozilganmi:")
    print("YANDEX_API_KEY=sizning_haqiqiy_kalitingiz")
else:
    lat, lon = 37.2242, 67.2783  # Termiz atrofidagi sinov koordinatasi
    params = {
        "apikey": api_key,
        "geocode": f"{lon},{lat}",
        "format": "json",
        "lang": "uz_UZ",
        "kind": "house",
        "results": 1,
    }
    url = "https://geocode-maps.yandex.ru/1.x/"

    print(f"So'rov yuborilmoqda: {url}")
    print(f"Parametrlar: {params}")
    print("-" * 50)

    try:
        response = requests.get(url, params=params, timeout=10)
        print("HTTP status kod:", response.status_code)
        print("Javob matni (birinchi 1000 belgi):")
        print(response.text[:1000])
    except Exception as e:
        print("SO'ROV YUBORISHDA XATOLIK:", e)

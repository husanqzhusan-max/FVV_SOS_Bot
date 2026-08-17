# geocode.py
# Koordinata (lat, lon) asosida ko'cha/mahalla manzilini topib beruvchi modul.
#
# Ikkita manba ishlatiladi:
#   1) Yandex Geocoder API — aniqroq, ayniqsa O'zbekiston/MDH hududida
#      (bepul API kalit talab qiladi, .env faylda YANDEX_API_KEY sifatida)
#   2) OpenStreetMap Nominatim — zaxira variant, API kalit shart emas,
#      lekin ba'zi hududlarda ko'cha darajasida aniq emas.

import os
import requests
import logging
from dotenv import load_dotenv

load_dotenv()  # bot.py'dan oldin import qilinsa ham, kalit to'g'ri o'qilishi uchun

logger = logging.getLogger(__name__)

YANDEX_API_KEY = os.getenv("YANDEX_API_KEY")
YANDEX_URL = "https://geocode-maps.yandex.ru/1.x/"

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
HEADERS = {"User-Agent": "FVV-SOS-Bot/1.0 (favqulodda-xabar-tizimi)"}


def _yandex_reverse_geocode(lat: float, lon: float) -> str | None:
    """Yandex Geocoder orqali aniq (ko'cha darajasidagi) manzilni qaytaradi."""
    if not YANDEX_API_KEY:
        return None
    try:
        params = {
            "apikey": YANDEX_API_KEY,
            "geocode": f"{lon},{lat}",
            "format": "json",
            "lang": "uz_UZ",
            "kind": "house",  # bino/ko'cha darajasidagi aniqlik
            "results": 1,
        }
        response = requests.get(YANDEX_URL, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        members = data["response"]["GeoObjectCollection"]["featureMember"]
        if members:
            return members[0]["GeoObject"]["metaDataProperty"]["GeocoderMetaData"]["text"]
        return None
    except Exception as e:
        logger.warning(f"Yandex Geocoder xatoligi: {e}")
        return None


def _nominatim_reverse_geocode(lat: float, lon: float) -> str:
    """OpenStreetMap Nominatim orqali manzil (zaxira variant)."""
    try:
        params = {
            "format": "json",
            "lat": lat,
            "lon": lon,
            "accept-language": "uz,ru,en",
            "zoom": 18,
        }
        response = requests.get(NOMINATIM_URL, params=params, headers=HEADERS, timeout=5)
        response.raise_for_status()
        data = response.json()
        if "display_name" in data:
            return data["display_name"]
        return "Manzil aniqlanmadi (koordinata orqali xaritada ko'ring)"
    except Exception as e:
        logger.warning(f"Nominatim xatoligi: {e}")
        return "Manzil aniqlanmadi (koordinata orqali xaritada ko'ring)"


def reverse_geocode(lat: float, lon: float) -> str:
    """
    Koordinata bo'yicha eng aniq topilgan manzilni qaytaradi.
    Avval Yandex (agar API kalit bo'lsa), bo'lmasa yoki natija bermasa — Nominatim.
    Xizmatlar ishlamasa ham, dastur hech qachon shu sabab bilan yiqilib qolmaydi.
    """
    address = _yandex_reverse_geocode(lat, lon)
    if address:
        return address
    return _nominatim_reverse_geocode(lat, lon)

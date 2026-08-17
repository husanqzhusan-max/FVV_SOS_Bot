# weather_util.py
# Ochiq, bepul Open-Meteo API orqali shamol ma'lumotini olib beruvchi modul.
# API kalit shart emas.

import logging
import requests

logger = logging.getLogger(__name__)

WIND_DIRECTIONS = [
    "Shimol", "Shimoli-sharq", "Sharq", "Janubi-sharq",
    "Janub", "Janubi-g'arb", "G'arb", "Shimoli-g'arb",
]


def _direction_text(degrees: float) -> str:
    """Shamol yo'nalishi burchagini (0-360) o'qiladigan matnga aylantiradi."""
    idx = round(degrees / 45) % 8
    return WIND_DIRECTIONS[idx]


def get_wind_info(latitude: float, longitude: float):
    """
    Berilgan koordinata uchun joriy shamol tezligi (km/soat) va yo'nalishini
    qaytaradi. Xizmat ishlamasa yoki xatolik bo'lsa, None qaytaradi (dastur
    hech qachon shu sabab bilan yiqilib qolmasligi kerak).
    """
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": "wind_speed_10m,wind_direction_10m",
                "wind_speed_unit": "kmh",
            },
            timeout=6,
        )
        response.raise_for_status()
        data = response.json()
        current = data.get("current", {})

        speed = current.get("wind_speed_10m")
        direction_deg = current.get("wind_direction_10m")

        if speed is None or direction_deg is None:
            return None

        return {
            "speed_kmh": speed,
            "direction_deg": direction_deg,
            "direction_text": _direction_text(direction_deg),
        }
    except Exception as e:
        logger.warning(f"Ob-havo ma'lumotini olishda xatolik: {e}")
        return None


def fire_spread_warning(wind_info: dict) -> str:
    """Shamol ma'lumoti asosida oddiy, foydali ogohlantirish matni tuzadi."""
    if not wind_info:
        return ""

    speed = wind_info["speed_kmh"]
    direction = wind_info["direction_text"]

    if speed >= 40:
        daraja = "⚠️ YUQORI XAVF"
    elif speed >= 20:
        daraja = "⚠️ O'rta xavf"
    else:
        daraja = "Past xavf"

    return (
        f"🌬 Shamol: {speed:.0f} km/soat, {direction} tomondan — "
        f"{daraja} (yong'in tarqalishi)"
    )

# disasters.py
# Sun'iy yo'ldosh va ochiq davlat manbalaridan tabiiy ofat/yong'in ma'lumotlarini
# olib beruvchi modul.
#
# 1) YONG'IN HOTSPOTLARI — NASA FIRMS (Fire Information for Resource Management
#    System). Bepul, lekin API kalit talab qiladi (ro'yxatdan o'tish kerak).
#    Piksel aniqligi ~375m, kechikish ~12 soat — shuning uchun BINO yong'ini
#    emas, FAQAT dala/o'rmon/katta ochiq hudud yong'inlari uchun mos.
#
# 2) ZILZILALAR — USGS (AQSh Geologik xizmati). To'liq bepul, API kalit
#    shart emas, butun dunyo bo'yicha ma'lumot beradi.

import os
import csv
import io
import logging
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

NASA_FIRMS_API_KEY = os.getenv("NASA_FIRMS_API_KEY")

# Surxondaryo viloyati uchun taxminiy chegara qutisi (bounding box):
# format: g'arb, janub, sharq, shimol (lon_min, lat_min, lon_max, lat_max)
SURXONDARYO_BBOX = (66.0, 37.0, 68.6, 38.6)


def get_fire_hotspots(days: int = 1):
    """
    NASA FIRMS orqali Surxondaryo hududidagi issiqlik nuqtalarini (yong'in
    xavfi) qaytaradi. VIIRS_SNPP_NRT manbasi ishlatiladi (~375m aniqlik).

    Diqqat: bu FAQAT dala/o'rmon/katta ochiq hudud yong'inlari uchun mos —
    bino ichidagi yong'inlarni aniqlay olmaydi (piksel juda katta, kechikish
    esa soatlab bo'lishi mumkin).

    API kalit yo'q bo'lsa yoki xatolik bo'lsa, bo'sh ro'yxat qaytaradi
    (dastur hech qachon shu sabab bilan yiqilib qolmasligi kerak).
    """
    if not NASA_FIRMS_API_KEY:
        logger.info("NASA_FIRMS_API_KEY sozlanmagan — yong'in hotspotlari o'chirilgan.")
        return []

    lon_min, lat_min, lon_max, lat_max = SURXONDARYO_BBOX
    area = f"{lon_min},{lat_min},{lon_max},{lat_max}"
    url = (
        f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
        f"{NASA_FIRMS_API_KEY}/VIIRS_SNPP_NRT/{area}/{days}"
    )

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        reader = csv.DictReader(io.StringIO(response.text))
        hotspots = []
        for row in reader:
            try:
                hotspots.append({
                    "latitude": float(row["latitude"]),
                    "longitude": float(row["longitude"]),
                    "brightness": float(row.get("bright_ti4", row.get("brightness", 0))),
                    "confidence": row.get("confidence", "n/a"),
                    "acq_date": row.get("acq_date", ""),
                    "acq_time": row.get("acq_time", ""),
                })
            except (ValueError, KeyError):
                continue  # nosoz qatorni o'tkazib yuboramiz

        return hotspots

    except Exception as e:
        logger.warning(f"NASA FIRMS'dan ma'lumot olishda xatolik: {e}")
        return []


def get_earthquakes(days: int = 30, min_magnitude: float = 3.0):
    """
    USGS orqali Surxondaryo va atrofidagi (kengroq mintaqa) so'nggi
    zilzilalarni qaytaradi. To'liq bepul, API kalit shart emas.
    """
    lon_min, lat_min, lon_max, lat_max = SURXONDARYO_BBOX
    # Zilzilalar uchun biroz kengroq mintaqa olamiz (qo'shni hududlardagi
    # kuchli zilzila ham Surxondaryoga ta'sir qilishi mumkin)
    padding = 2.0

    starttime = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    url = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    params = {
        "format": "geojson",
        "starttime": starttime,
        "minlatitude": lat_min - padding,
        "maxlatitude": lat_max + padding,
        "minlongitude": lon_min - padding,
        "maxlongitude": lon_max + padding,
        "minmagnitude": min_magnitude,
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        earthquakes = []
        for feature in data.get("features", []):
            props = feature["properties"]
            coords = feature["geometry"]["coordinates"]  # [lon, lat, depth]
            earthquakes.append({
                "latitude": coords[1],
                "longitude": coords[0],
                "depth_km": coords[2],
                "magnitude": props.get("mag"),
                "place": props.get("place"),
                "time": datetime.fromtimestamp(props["time"] / 1000).isoformat(timespec="seconds")
                        if props.get("time") else None,
            })
        return earthquakes

    except Exception as e:
        logger.warning(f"USGS'dan zilzila ma'lumotini olishda xatolik: {e}")
        return []

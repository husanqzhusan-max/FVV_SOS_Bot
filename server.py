# server.py
# FVV Raqamli Javob Tizimi — 2-BOSQICH
# Dispetcher veb-paneli uchun backend server.
#
# Bu server bot.py bilan BIR XIL "sos_signals.db" bazasini o'qiydi/yozadi,
# shuning uchun database.py fayli ikkalasi uchun ham umumiy.
#
# Ishga tushirish: uvicorn server:app --reload --port 8000
# Keyin brauzerda: http://127.0.0.1:8000

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel
import os
import hmac
import secrets
import requests
import time
from dotenv import load_dotenv

import database
import disasters
import geocode
import weather_util

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
DISPATCHER_CHAT_ID = os.getenv("DISPATCHER_CHAT_ID")

# ----------------------------------------------------------------------------
# KIRISH (AUTENTIFIKATSIYA) SOZLAMALARI
# ----------------------------------------------------------------------------
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
# Sessiya cookie'sini imzolash uchun maxfiy kalit. .env'da SESSION_SECRET
# bo'lmasa, dastur har ishga tushganda yangi tasodifiy kalit yaratadi — bu
# ishlaydi, lekin serverni qayta ishga tushirganingizda barcha kirishlar
# bekor bo'ladi (qayta login qilish kerak bo'ladi). Doimiy bo'lishi uchun
# .env'da SESSION_SECRET'ni o'zingiz belgilang.
SESSION_SECRET = os.getenv("SESSION_SECRET") or secrets.token_hex(32)

# Bu yo'llar login TALAB QILMAYDI:
#  - /login: kirish sahifasi va so'rovi
#  - /driver-track.html va /api/track/...: haydovchilar uchun (alohida
#    tasodifiy token orqali himoyalangan, dispetcher login'i bilan aloqasi yo'q)
#  - /assets/...: logotip kabi umumiy rasm fayllar
PUBLIC_PATH_PREFIXES = ("/login", "/driver-track.html", "/api/track/", "/assets/", "/api/iot-alert/", "/api/mobile-sos")


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if path.startswith(PUBLIC_PATH_PREFIXES) or path == "/favicon.ico":
            return await call_next(request)

        if request.session.get("authenticated"):
            return await call_next(request)

        # Kirilmagan holatda: API so'rovlariga JSON xato, sahifa so'roviga
        # esa /login'ga yo'naltirish qaytaramiz.
        if path.startswith("/api/"):
            return JSONResponse(status_code=401, content={"detail": "Tizimga kirish talab qilinadi."})
        return RedirectResponse(url="/login.html")


def _send_telegram_message(chat_id: int, text: str, parse_mode: str = "HTML"):
    """
    server.py alohida process bo'lgani uchun (bot.py'ning Application obyektiga
    to'g'ridan-to'g'ri kira olmaymiz), Telegram'ga oddiy HTTP so'rov orqali
    xabar yuboramiz. bot.py ishlab turmasa ham, bu funksiya xato bermaydi —
    faqat logga yozadi.
    """
    if not BOT_TOKEN:
        print("OGOHLANTIRISH: BOT_TOKEN topilmadi, xabar yuborilmadi.")
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": parse_mode},
            timeout=5,
        )
    except Exception as e:
        print(f"OGOHLANTIRISH: Telegram xabar yuborishda xatolik: {e}")


def notify_driver_assigned(driver_telegram_id: int, signal: dict):
    manzil = signal.get("address") or "ko'rsatilmagan"
    text = (
        f"🔥 <b>Sizga yangi signal biriktirildi!</b>\n\n"
        f"📍 Manzil: {manzil}\n"
        f"📞 Fuqaro telefoni: {signal.get('phone')}\n\n"
        f"Yo'lga chiqqaningizda, Telegram'ning 📎 tugmasi → <b>Location</b> → "
        f"<b>Share Live Location</b> orqali jonli joylashuvingizni ulashing."
    )
    _send_telegram_message(driver_telegram_id, text)

app = FastAPI(title="FVV Dispetcher Paneli")

# Dispetcher paneli boshqa portda ochilsa ham ishlashi uchun (masalan
# kelajakda alohida frontend serverga ko'chirilsa) CORS'ni ochiq qoldiramiz.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Diqqat: middleware'lar QO'SHILGAN TARTIBGA TESKARI ishlaydi (oxirgi
# qo'shilgani birinchi ishlaydi) — shuning uchun AuthMiddleware'ni
# SessionMiddleware'dan KEYIN qo'shamiz, shunda so'rov avval sessiyani
# o'qiydi, keyin autentifikatsiyani tekshiradi.
app.add_middleware(AuthMiddleware)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, max_age=8 * 60 * 60)


class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/login")
def login(body: LoginRequest, request: Request):
    if not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=500,
            detail="ADMIN_PASSWORD .env faylda sozlanmagan — administratorga murojaat qiling.",
        )

    username_ok = hmac.compare_digest(body.username, ADMIN_USERNAME)
    password_ok = hmac.compare_digest(body.password, ADMIN_PASSWORD)

    if not (username_ok and password_ok):
        raise HTTPException(status_code=401, detail="Login yoki parol noto'g'ri.")

    request.session["authenticated"] = True
    return {"ok": True}


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/login.html")
def login_page():
    return FileResponse("static/login.html")


class StatusUpdate(BaseModel):
    status: str


class HydrantCreate(BaseModel):
    name: str
    tur: str = "gidrant"
    latitude: float
    longitude: float
    holat: str = "ishlaydi"


class HydrantStatusUpdate(BaseModel):
    holat: str


class InspectorCreate(BaseModel):
    viloyat: str
    tuman: str
    fio: str
    phone: str
    photo_file_id: str = None


@app.on_event("startup")
def on_startup():
    database.init_db()


@app.get("/api/signals")
def list_signals(limit: int = 50):
    """Barcha (oxirgi) signallarni JSON ko'rinishida qaytaradi."""
    return database.get_recent_signals(limit=limit)


@app.get("/api/signals/{signal_id}")
def get_signal(signal_id: int):
    signal = database.get_signal_by_id(signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal topilmadi")
    return signal


@app.post("/api/signals/{signal_id}/status")
def set_status(signal_id: int, body: StatusUpdate):
    """Signal holatini yangilaydi: yangi -> qabul qilindi -> yakunlandi (yoki bekor qilindi)."""
    signal = database.get_signal_by_id(signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal topilmadi")

    allowed = {"yangi", "qabul qilindi", "yo'lda", "yakunlandi", "bekor qilindi"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Noto'g'ri holat. Ruxsat etilgan: {allowed}")

    database.update_status(signal_id, body.status)

    # Signal yakunlansa/bekor qilinsa, unga biriktirilgan haydovchini "bo'sh" qilamiz
    if body.status in {"yakunlandi", "bekor qilindi"} and signal.get("assigned_driver_id"):
        database.set_driver_holat(signal["assigned_driver_id"], "bosh")

    return {"ok": True, "id": signal_id, "status": body.status}


# ----------------------------------------------------------------------------
# 3-BOSQICH: GIDRANTLAR / SUV MANBALARI
# ----------------------------------------------------------------------------

@app.get("/api/hydrants")
def list_hydrants():
    """Faqat TASDIQLANGAN gidrant/suv manbalarini qaytaradi (xarita uchun)."""
    return database.get_confirmed_hydrants()


@app.get("/api/hydrants/pending")
def list_pending_hydrants():
    """Dispetcher tasdig'ini kutayotgan (inspektor yuborgan) yozuvlar."""
    return database.get_pending_hydrants()


@app.post("/api/hydrants/{hydrant_id}/confirm")
def confirm_hydrant_endpoint(hydrant_id: int):
    hydrant = database.get_all_hydrants()
    if not any(h["id"] == hydrant_id for h in hydrant):
        raise HTTPException(status_code=404, detail="Topilmadi")
    database.confirm_hydrant(hydrant_id)
    return {"ok": True, "id": hydrant_id, "tasdiq": "tasdiqlangan"}


@app.post("/api/hydrants/{hydrant_id}/reject")
def reject_hydrant_endpoint(hydrant_id: int):
    hydrant = database.get_all_hydrants()
    if not any(h["id"] == hydrant_id for h in hydrant):
        raise HTTPException(status_code=404, detail="Topilmadi")
    database.reject_hydrant(hydrant_id)
    return {"ok": True, "id": hydrant_id, "tasdiq": "rad etilgan"}


@app.post("/api/hydrants")
def create_hydrant(body: HydrantCreate):
    """Yangi gidrant/suv manbaini bazaga qo'shadi (xaritada bosish orqali — avtomatik tasdiqlangan)."""
    allowed_turs = {"gidrant", "hovuz", "kanal", "daryo", "boshqa"}
    if body.tur not in allowed_turs:
        raise HTTPException(status_code=400, detail=f"Noto'g'ri tur. Ruxsat etilgan: {allowed_turs}")
    hydrant_id = database.add_hydrant(body.name, body.tur, body.latitude, body.longitude, body.holat,
                                        tasdiq="tasdiqlangan")
    return {"ok": True, "id": hydrant_id}


@app.post("/api/hydrants/{hydrant_id}/status")
def set_hydrant_status(hydrant_id: int, body: HydrantStatusUpdate):
    if body.holat not in {"ishlaydi", "buzilgan"}:
        raise HTTPException(status_code=400, detail="holat 'ishlaydi' yoki 'buzilgan' bo'lishi kerak")
    database.update_hydrant_status(hydrant_id, body.holat)
    return {"ok": True, "id": hydrant_id, "holat": body.holat}


@app.delete("/api/hydrants/{hydrant_id}")
def remove_hydrant(hydrant_id: int):
    database.delete_hydrant(hydrant_id)
    return {"ok": True}


@app.get("/api/hydrants/nearest")
def nearest_hydrants(lat: float, lon: float, limit: int = 5):
    """Berilgan koordinatadan eng yaqin ishlayotgan gidrantlarni qaytaradi."""
    return database.get_nearest_hydrants(lat, lon, limit=limit, only_working=True)


# ----------------------------------------------------------------------------
# ASOSIY MENYU 1: MAS'UL INSPEKTORLAR
# ----------------------------------------------------------------------------

@app.get("/api/inspectors")
def list_inspectors():
    return database.get_all_responsible_inspectors()


@app.post("/api/inspectors")
def create_inspector(body: InspectorCreate):
    new_id = database.add_responsible_inspector(
        body.viloyat, body.tuman, body.fio, body.phone, body.photo_file_id
    )
    return {"ok": True, "id": new_id}


# ----------------------------------------------------------------------------
# ASOSIY MENYU 3: XODIMLAR — tasdiqlash
# ----------------------------------------------------------------------------

@app.get("/api/xodimlar/pending")
def list_pending_xodimlar():
    return database.get_pending_xodimlar()


@app.post("/api/xodimlar/{xodim_id}/confirm")
def confirm_xodim(xodim_id: int):
    database.set_xodim_holat(xodim_id, "tasdiqlangan")
    return {"ok": True, "id": xodim_id, "holat": "tasdiqlangan"}


@app.post("/api/xodimlar/{xodim_id}/reject")
def reject_xodim(xodim_id: int):
    database.set_xodim_holat(xodim_id, "rad etilgan")
    return {"ok": True, "id": xodim_id, "holat": "rad etilgan"}


# ----------------------------------------------------------------------------
# XODIMLAR YUBORGAN FAVQULODDA HODISA XABARLARI
# ----------------------------------------------------------------------------

@app.get("/api/voqealar")
def list_voqealar(limit: int = 50):
    return database.get_recent_voqealar(limit=limit)


# ----------------------------------------------------------------------------
# TAHLIL (statistika)
# ----------------------------------------------------------------------------

@app.get("/api/stats")
def get_stats(year: int, month: int = None):
    return database.get_stats_for_period(year, month)


# ----------------------------------------------------------------------------
# ASOSIY MENYU 4: KORRUPSIYA XABARLARI
# ----------------------------------------------------------------------------

class KorrupsiyaStatusUpdate(BaseModel):
    holat: str


class AssignDriver(BaseModel):
    driver_id: int


class DriverCreate(BaseModel):
    mashina_raqami: str
    fio: str
    phone: str
    tuman: str = None


class TopshiriqCreate(BaseModel):
    xodim_id: int
    mahalla: str = None
    tavsif: str
    muddat: str = None


class BroadcastMessage(BaseModel):
    tuman: str = "hammasi"
    matn: str


class IotDeviceCreate(BaseModel):
    bino_manzili: str
    padyezd: str = None
    qavat: str = None
    latitude: float = None
    longitude: float = None


class TrackLocation(BaseModel):
    latitude: float
    longitude: float


class MobileSOS(BaseModel):
    full_name: str = "noma'lum"
    phone: str
    latitude: float
    longitude: float


@app.get("/api/korrupsiya")
def list_korrupsiya(limit: int = 50):
    """
    Diqqat: bu javobda 'telegram_id' maydoni bor — bu FAQAT ICHKI
    suiiste'mol nazorati uchun, dispetcher panelida oddiy ko'rinishda
    (jamoatchilikka ochiq bo'lmagan holda) ko'rsatilishi kerak.
    """
    return database.get_recent_korrupsiya(limit=limit)


@app.post("/api/korrupsiya/{xabar_id}/status")
def set_korrupsiya_status(xabar_id: int, body: KorrupsiyaStatusUpdate):
    allowed = {"yangi", "tekshirilmoqda", "tasdiqlangan", "asossiz"}
    if body.holat not in allowed:
        raise HTTPException(status_code=400, detail=f"Ruxsat etilgan holatlar: {allowed}")
    database.set_korrupsiya_holat(xabar_id, body.holat)
    return {"ok": True, "id": xabar_id, "holat": body.holat}


# ----------------------------------------------------------------------------
# MOBIL ILOVA (fuqarolar) — SOS xabari
# Bu Telegram bot bilan BIR XIL bazaga yozadi, shuning uchun dispetcher
# panelida ikkalasi ham bir xil ro'yxatda ko'rinadi. Login talab qilinmaydi
# (fuqarolar uchun ochiq), lekin xato/spam'dan himoya uchun manzil va
# ob-havo aniqlash serverning o'zida (mobil ilovada emas) bajariladi.
# ----------------------------------------------------------------------------

@app.post("/api/mobile-sos")
def mobile_sos(body: MobileSOS):
    address = geocode.reverse_geocode(body.latitude, body.longitude)

    signal_id = database.save_signal(
        telegram_user_id=0,  # mobil ilova orqali kelgan, Telegram ID yo'q
        full_name=body.full_name,
        phone=body.phone,
        latitude=body.latitude,
        longitude=body.longitude,
        address=address,
    )

    if DISPATCHER_CHAT_ID:
        wind_info = weather_util.get_wind_info(body.latitude, body.longitude)
        wind_line = f"\n{weather_util.fire_spread_warning(wind_info)}\n" if wind_info else ""
        yandex_link = f"https://yandex.uz/maps/?whatshere%5Bpoint%5D={body.longitude}%2C{body.latitude}&z=17"
        google_link = f"https://maps.google.com/?q={body.latitude},{body.longitude}"

        matn = (
            f"🔥 YANGI SOS SIGNAL №{signal_id} (📱 mobil ilova)\n\n"
            f"👤 Ism: {body.full_name}\n"
            f"📞 Telefon: {body.phone}\n"
            f"📍 Manzil: {address}\n"
            f"{wind_line}\n"
            f"🗺 Yandex Maps: {yandex_link}\n"
            f"🗺 Google Maps: {google_link}"
        )
        _send_telegram_message(DISPATCHER_CHAT_ID, matn)

    return {"ok": True, "signal_id": signal_id, "address": address}


# ----------------------------------------------------------------------------
# 4-BOSQICH: HAYDOVCHILAR / MASHINALAR VA JONLI KUZATUV
# ----------------------------------------------------------------------------

@app.get("/api/tumanlar")
def list_tumanlar():
    """Surxondaryo viloyatining 14 ta shahar/tumani ro'yxati (dropdown uchun)."""
    return database.SURXONDARYO_TUMANLARI


@app.get("/api/drivers")
def list_drivers():
    return database.get_all_drivers()


@app.get("/api/drivers/available")
def list_available_drivers():
    return database.get_available_drivers()


@app.post("/api/drivers")
def create_driver(body: DriverCreate):
    """Dispetcher/shtab tomonidan yangi mashina/haydovchi yozuvini yaratadi."""
    new_id = database.add_driver(body.mashina_raqami, body.fio, body.phone, body.tuman)
    driver = database.get_driver_by_id(new_id)
    return {"ok": True, "id": new_id, "tracking_token": driver["tracking_token"]}


@app.delete("/api/drivers/{driver_id}")
def remove_driver(driver_id: int):
    database.delete_driver(driver_id)
    return {"ok": True}


@app.post("/api/signals/{signal_id}/assign_driver")
def assign_driver(signal_id: int, body: AssignDriver):
    signal = database.get_signal_by_id(signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal topilmadi")

    driver = database.get_driver_by_id(body.driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="Haydovchi topilmadi")
    if driver["holat"] != "bosh":
        raise HTTPException(status_code=400, detail="Bu haydovchi hozir band")

    database.assign_driver_to_signal(signal_id, body.driver_id)

    # Agar haydovchi botga ulangan bo'lsa, Telegram orqali xabar yuboramiz.
    if driver.get("telegram_id"):
        notify_driver_assigned(driver["telegram_id"], signal)

    return {"ok": True, "signal_id": signal_id, "driver_id": body.driver_id,
            "driver_linked": bool(driver.get("telegram_id"))}


# ----------------------------------------------------------------------------
# 4-BOSQICH (ZAXIRA): Telegram'siz, brauzer orqali jonli kuzatuv
# Bu sahifa (static/driver-track.html) Telegram ishlamay qolgan taqdirda ham
# ishlaydi — chunki u to'g'ridan-to'g'ri shu serverga so'rov yuboradi.
# ----------------------------------------------------------------------------

@app.get("/api/track/{token}/info")
def get_track_info(token: str):
    driver = database.get_driver_by_tracking_token(token)
    if not driver:
        raise HTTPException(status_code=404, detail="Havola noto'g'ri yoki eskirgan")
    return {
        "fio": driver["fio"],
        "mashina_raqami": driver["mashina_raqami"],
        "tuman": driver["tuman"],
        "holat": driver["holat"],
    }


@app.post("/api/track/{token}")
def post_track_location(token: str, body: TrackLocation):
    driver = database.get_driver_by_tracking_token(token)
    if not driver:
        raise HTTPException(status_code=404, detail="Havola noto'g'ri yoki eskirgan")

    database.update_driver_location(driver["id"], body.latitude, body.longitude)

    # Agar bu haydovchiga hozir faol signal biriktirilgan bo'lsa, fuqaroga ham
    # (agar u bilan Telegram orqali "tracking" boshlangan bo'lsa) yangilaymiz.
    signal = database.get_active_signal_for_driver(driver["id"])
    if signal and signal.get("tracking_message_id"):
        try:
            _edit_live_location_via_http(
                signal["tracking_chat_id"], signal["tracking_message_id"],
                body.latitude, body.longitude,
            )
        except Exception as e:
            print(f"OGOHLANTIRISH: jonli joylashuvni yangilashda xatolik: {e}")

    return {"ok": True}


def _edit_live_location_via_http(chat_id: int, message_id: int, lat: float, lon: float):
    if not BOT_TOKEN:
        return
    requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageLiveLocation",
        json={"chat_id": chat_id, "message_id": message_id, "latitude": lat, "longitude": lon},
        timeout=5,
    )


# ----------------------------------------------------------------------------
# TABIIY OFATLAR QATLAMI: sun'iy yo'ldosh yong'in hotspotlari + zilzilalar
# ----------------------------------------------------------------------------

@app.get("/api/hotspots")
def get_hotspots(days: int = 1):
    """
    Dala/o'rmon yong'inlari uchun sun'iy yo'ldosh (NASA FIRMS) issiqlik
    nuqtalari. API kalit sozlanmagan bo'lsa, bo'sh ro'yxat qaytadi (xato emas).
    """
    return disasters.get_fire_hotspots(days=days)


@app.get("/api/earthquakes")
def get_earthquakes(days: int = 30, min_magnitude: float = 3.0):
    """So'nggi zilzilalar (USGS, butunlay bepul, kalit shart emas)."""
    return disasters.get_earthquakes(days=days, min_magnitude=min_magnitude)


# ----------------------------------------------------------------------------
# INSPEKTORLARNI NAZORAT QILISH: topshiriqlar, hisobotlar, joylashuv tarixi
# ----------------------------------------------------------------------------

@app.get("/api/xodimlar")
def list_confirmed_xodimlar():
    """Tasdiqlangan xodimlar ro'yxati (topshiriq berish uchun dropdown)."""
    import sqlite3
    conn = sqlite3.connect(database.DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM xodimlar WHERE holat = 'tasdiqlangan' ORDER BY fio")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/topshiriqlar")
def create_topshiriq_endpoint(body: TopshiriqCreate):
    new_id = database.create_topshiriq(body.xodim_id, body.mahalla, body.tavsif, body.muddat)
    return {"ok": True, "id": new_id}


@app.get("/api/topshiriqlar")
def list_all_topshiriqlar_endpoint():
    return database.get_all_topshiriqlar()


@app.get("/api/hisobotlar")
def list_all_hisobotlar_endpoint(limit: int = 100):
    return database.get_all_hisobotlar(limit=limit)


@app.get("/api/location-history/{telegram_id}")
def get_location_history_endpoint(telegram_id: int, date: str = None):
    """Xodimning bir kunlik yo'l tarixi (xarita uchun)."""
    return database.get_location_history(telegram_id, date_str=date)


@app.get("/api/tracking-summary/{telegram_id}")
def get_tracking_summary_endpoint(telegram_id: int, date: str = None):
    """Xodimning bir kunlik HAQIQIY kuzatilgan vaqti (sessiyalar, jami daqiqa)."""
    return database.get_tracking_summary(telegram_id, date_str=date)


# ----------------------------------------------------------------------------
# OMMAVIY OGOHLANTIRISH (3-taklif)
# ----------------------------------------------------------------------------

@app.get("/api/foydalanuvchilar/tumanlar")
def get_foydalanuvchilar_tumanlar():
    """Har bir tuman uchun nechta foydalanuvchi borligini qaytaradi (dropdown uchun)."""
    return database.get_foydalanuvchilar_count_by_tuman()


@app.post("/api/broadcast")
def send_broadcast(body: BroadcastMessage):
    """
    Berilgan tuman (yoki "hammasi") bo'yicha barcha foydalanuvchilarga
    Telegram orqali xabar yuboradi. Sekinlashtirish uchun har xabar orasida
    kichik pauza qo'yiladi (Telegram cheklovlariga tushmaslik uchun).
    """
    if not BOT_TOKEN:
        raise HTTPException(status_code=500, detail="BOT_TOKEN sozlanmagan — .env faylni tekshiring.")

    users = database.get_foydalanuvchilar_by_tuman(body.tuman)
    yuborildi = 0
    xato = 0

    for u in users:
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={
                    "chat_id": u["telegram_id"],
                    "text": f"📢 <b>OGOHLANTIRISH</b>\n\n{body.matn}",
                    "parse_mode": "HTML",
                },
                timeout=5,
            )
            if resp.status_code == 200 and resp.json().get("ok"):
                yuborildi += 1
            else:
                xato += 1
        except Exception:
            xato += 1
        time.sleep(0.05)  # Telegram limitiga (30 xabar/soniya) tushmaslik uchun

    return {"ok": True, "jami": len(users), "yuborildi": yuborildi, "xato": xato}


# ----------------------------------------------------------------------------
# KO'P QAVATLI UYLARDAGI IoT TUTUN/YONG'IN SENSORLARI
# ----------------------------------------------------------------------------

@app.get("/api/iot-devices")
def list_iot_devices():
    """Dispetcher paneli uchun — barcha ro'yxatga olingan sensorlar."""
    return database.get_all_iot_devices()


@app.post("/api/iot-devices")
def create_iot_device(body: IotDeviceCreate):
    """
    Dispetcher yangi sensor (bino/padyezd/qavat) ro'yxatga oladi.
    Natijada qaytgan 'token' shu qurilmaning o'ziga (yoki uni sozlovchi
    ustaga) beriladi — sensor keyinchalik shu token bilan signal yuboradi.
    """
    result = database.add_iot_device(
        body.bino_manzili, body.padyezd, body.qavat, body.latitude, body.longitude
    )
    return {"ok": True, **result}


@app.delete("/api/iot-devices/{device_id}")
def remove_iot_device(device_id: int):
    database.delete_iot_device(device_id)
    return {"ok": True}


@app.post("/api/iot-alert/{token}")
def receive_iot_alert(token: str):
    """
    Sensorning O'ZI shu manzilga signal yuboradi (login talab qilinmaydi —
    token orqali autentifikatsiya qilinadi). Aniqlangach, dispetcher
    guruhiga darhol Telegram xabari yuboriladi.
    """
    device = database.get_iot_device_by_token(token)
    if not device:
        raise HTTPException(status_code=404, detail="Noto'g'ri yoki ro'yxatdan o'tmagan qurilma tokeni.")

    signal_id = database.record_iot_alert(device["id"])

    if DISPATCHER_CHAT_ID:
        matn = (
            f"🏢🔥 <b>KO'P QAVATLI UYDA YONG'IN SENSORI ISHGA TUSHDI!</b>\n\n"
            f"📍 Manzil: {device['bino_manzili']}\n"
            f"🚪 Padyezd: {device['padyezd'] or '-'}\n"
            f"🔢 Qavat: {device['qavat'] or '-'}\n\n"
            f"⚠️ Bu AVTOMAT sensor signali — darhol tekshiring!"
        )
        _send_telegram_message(DISPATCHER_CHAT_ID, matn)

    return {"ok": True, "signal_id": signal_id}


@app.get("/api/iot-signals")
def list_iot_signals(limit: int = 50):
    """Dispetcher paneli uchun — so'nggi sensor signallari."""
    return database.get_recent_iot_signals(limit=limit)


# Statik fayllarni (index.html, css, js) xizmat qilamiz.
# Bu qator eng oxirida bo'lishi kerak — aks holda /api/... yo'llarini "yutib qo'yadi".
app.mount("/", StaticFiles(directory="static", html=True), name="static")

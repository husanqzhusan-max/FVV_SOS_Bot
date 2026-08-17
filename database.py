# database.py
# SOS signallarini saqlash uchun oddiy SQLite bazasi.
# Keyingi bosqichlarda bu PostgreSQL + PostGIS'ga almashtiriladi,
# lekin funksiyalar nomi bir xil qolishi uchun shu tarzda yozilgan.

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from math import radians, sin, cos, sqrt, atan2

DB_PATH = Path(__file__).parent / "sos_signals.db"


def init_db():
    """Baza va jadvalni yaratadi (agar mavjud bo'lmasa)."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_user_id INTEGER NOT NULL,
            full_name TEXT,
            phone TEXT,
            latitude REAL,
            longitude REAL,
            address TEXT,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'yangi'
        )
        """
    )
    # Eski bazada "address" ustuni bo'lmasligi mumkin — xavfsiz qo'shib qo'yamiz.
    try:
        cur.execute("ALTER TABLE signals ADD COLUMN address TEXT")
    except sqlite3.OperationalError:
        pass  # ustun allaqachon mavjud

    # --- 4-BOSQICH: signalga biriktirilgan haydovchi va jonli kuzatuv xabari ---
    for col_def in [
        "assigned_driver_id INTEGER",
        "tracking_chat_id INTEGER",
        "tracking_message_id INTEGER",
        "escalated_count INTEGER NOT NULL DEFAULT 0",
        "last_escalated_at TEXT",
    ]:
        try:
            cur.execute(f"ALTER TABLE signals ADD COLUMN {col_def}")
        except sqlite3.OperationalError:
            pass

    # --- 4-BOSQICH: haydovchilar / mashinalar ---
    # Diqqat: eski versiyada "telegram_id" PRIMARY KEY edi (haydovchi o'zi
    # ro'yxatdan o'tkazardi). Endi mashinani DISPETCHER yaratadi, haydovchi esa
    # faqat telefon raqami orqali "bog'lanadi" — shuning uchun jadval tuzilishi
    # o'zgardi. Eski jadval mavjud bo'lsa (eski sxema), uni zaxira nomga
    # ko'chirib, yangisini yaratamiz (test ma'lumotlar yo'qolishi mumkin, lekin
    # bu bosqichda hali production ma'lumot yo'q edi).
    cur.execute("PRAGMA table_info(drivers)")
    existing_cols = [row[1] for row in cur.fetchall()]
    if existing_cols and "id" not in existing_cols:
        cur.execute("ALTER TABLE drivers RENAME TO drivers_old_backup")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS drivers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mashina_raqami TEXT NOT NULL,
            fio TEXT NOT NULL,
            phone TEXT NOT NULL,
            tuman TEXT,
            telegram_id INTEGER,
            tracking_token TEXT UNIQUE,
            holat TEXT NOT NULL DEFAULT 'bosh',
            latitude REAL,
            longitude REAL,
            location_updated_at TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    # --- 3-BOSQICH: gidrantlar / suv manbalari jadvali ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS hydrants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            tur TEXT NOT NULL DEFAULT 'gidrant',
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            holat TEXT NOT NULL DEFAULT 'ishlaydi',
            viloyat TEXT,
            tuman TEXT,
            mahalla TEXT,
            submitted_by INTEGER,
            submitted_by_name TEXT,
            tasdiq TEXT NOT NULL DEFAULT 'tasdiqlangan',
            created_at TEXT NOT NULL
        )
        """
    )
    # Eski bazada bu ustunlar bo'lmasligi mumkin — xavfsiz qo'shib qo'yamiz.
    for col_def in [
        "viloyat TEXT", "tuman TEXT", "mahalla TEXT",
        "submitted_by INTEGER", "submitted_by_name TEXT",
        "tasdiq TEXT NOT NULL DEFAULT 'tasdiqlangan'",
    ]:
        try:
            cur.execute(f"ALTER TABLE hydrants ADD COLUMN {col_def}")
        except sqlite3.OperationalError:
            pass  # ustun allaqachon mavjud

    # --- Asosiy menyu: mas'ul inspektorlar (hudud bo'yicha) ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS responsible_inspectors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            viloyat TEXT NOT NULL,
            tuman TEXT NOT NULL,
            fio TEXT NOT NULL,
            phone TEXT NOT NULL,
            photo_file_id TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    # --- Asosiy menyu: xodimlar (ro'yxatdan o'tgan/tasdiqlangan xodimlar) ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS xodimlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER NOT NULL UNIQUE,
            fio TEXT,
            lavozim TEXT,
            holat TEXT NOT NULL DEFAULT 'kutilmoqda',
            created_at TEXT NOT NULL
        )
        """
    )

    # --- Xodimlar yuborgan favqulodda hodisa xabarlari ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS voqealar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            xodim_telegram_id INTEGER,
            xodim_fio TEXT,
            tur TEXT NOT NULL,
            tavsif TEXT,
            photo_file_id TEXT,
            latitude REAL,
            longitude REAL,
            created_at TEXT NOT NULL
        )
        """
    )

    # --- ASOSIY MENYU 4: Korrupsiya haqida xabarlar ---
    # telegram_id ICHKI maqsadda saqlanadi (suiiste'molni aniqlash uchun),
    # jamoatchilikka ko'rinadigan hisobotlarda ko'rsatilmaydi.
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS korrupsiya_xabarlari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER,
            matn TEXT,
            photo_file_id TEXT,
            holat TEXT NOT NULL DEFAULT 'yangi',
            created_at TEXT NOT NULL
        )
        """
    )

    # --- Ommaviy ogohlantirish uchun: botdan foydalangan barcha odamlar ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS foydalanuvchilar (
            telegram_id INTEGER PRIMARY KEY,
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            tuman TEXT
        )
        """
    )

    # --- Ko'p qavatli uylardagi IoT tutun/yong'in sensorlari ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS iot_qurilmalar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            bino_manzili TEXT NOT NULL,
            padyezd TEXT,
            qavat TEXT,
            latitude REAL,
            longitude REAL,
            holat TEXT NOT NULL DEFAULT 'faol',
            last_ping_at TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS iot_signallar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


def _init_inspector_monitoring_tables():
    """
    Inspektorlarni nazorat qilish moduli uchun jadvallar:
    - location_history: xodimning kun davomidagi joylashuv tarixi (jonli kuzatuv)
    - topshiriqlar: rahbariyat tomonidan berilgan vazifalar
    - hisobotlar: xodim yuborgan hisobot (matn + rasm + rasm barmoq izi)
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS location_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            recorded_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_location_history_telegram_id ON location_history(telegram_id)"
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS topshiriqlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            xodim_id INTEGER NOT NULL,
            mahalla TEXT,
            tavsif TEXT NOT NULL,
            muddat TEXT,
            holat TEXT NOT NULL DEFAULT 'kutilmoqda',
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS hisobotlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topshiriq_id INTEGER NOT NULL,
            xodim_id INTEGER NOT NULL,
            matn TEXT,
            photo_file_id TEXT,
            photo_hash TEXT,
            shubhali INTEGER NOT NULL DEFAULT 0,
            shubha_sababi TEXT,
            submitted_at TEXT NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


_init_inspector_monitoring_tables()


def save_signal(telegram_user_id: int, full_name: str, phone: str,
                 latitude: float, longitude: float, address: str = None) -> int:
    """Yangi SOS signalni bazaga yozadi. Yozilgan qatorning id sini qaytaradi."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO signals (telegram_user_id, full_name, phone, latitude, longitude, address, created_at, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'yangi')
        """,
        (telegram_user_id, full_name, phone, latitude, longitude, address, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    signal_id = cur.lastrowid
    conn.close()
    return signal_id


def get_recent_signals(limit: int = 20):
    """Oxirgi kelgan signallar ro'yxatini qaytaradi (eng yangisi birinchi)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM signals ORDER BY id DESC LIMIT ?", (limit,)
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_signal_by_id(signal_id: int):
    """Bitta signalni id bo'yicha qaytaradi (topilmasa None)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM signals WHERE id = ?", (signal_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_status(signal_id: int, status: str):
    """Signal holatini yangilaydi (masalan: 'yangi' -> 'qabul qilindi')."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE signals SET status = ? WHERE id = ?", (status, signal_id))
    conn.commit()
    conn.close()


# ----------------------------------------------------------------------------
# DISPETCHER SLA — javob berilmagan signallarni eslatish (eskalatsiya)
# ----------------------------------------------------------------------------

def get_overdue_new_signals(minutes_threshold: int):
    """
    'yangi' holatida qolgan va kamida `minutes_threshold` daqiqadan beri hech
    kim javob bermagan signallarni qaytaradi. Agar signal allaqachon
    eslatilgan bo'lsa, keyingi eslatish ham xuddi shu chegara (masalan yana
    5 daqiqadan keyin) asosida takrorlanadi — spam bo'lmasligi uchun.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cutoff = (datetime.now() - timedelta(minutes=minutes_threshold)).isoformat(timespec="seconds")
    cur.execute(
        """
        SELECT * FROM signals
        WHERE status = 'yangi'
          AND created_at <= ?
          AND (last_escalated_at IS NULL OR last_escalated_at <= ?)
        ORDER BY created_at
        """,
        (cutoff, cutoff),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_escalated(signal_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "UPDATE signals SET escalated_count = escalated_count + 1, last_escalated_at = ? WHERE id = ?",
        (datetime.now().isoformat(timespec="seconds"), signal_id),
    )
    conn.commit()
    conn.close()


# ----------------------------------------------------------------------------
# OMMAVIY OGOHLANTIRISH — botdan foydalangan odamlarni kuzatish
# ----------------------------------------------------------------------------

def upsert_foydalanuvchi(telegram_id: int, tuman: str = None):
    """
    Foydalanuvchini ro'yxatga qo'shadi (yoki mavjud bo'lsa, last_seen'ni
    yangilaydi). tuman berilsa (masalan SOS orqali manzildan aniqlanган
    bo'lsa), uni ham yangilaydi — bo'lmasa, avvalgi qiymat saqlanadi.
    """
    now = datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if tuman:
        cur.execute(
            """
            INSERT INTO foydalanuvchilar (telegram_id, first_seen, last_seen, tuman)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET last_seen = excluded.last_seen, tuman = excluded.tuman
            """,
            (telegram_id, now, now, tuman),
        )
    else:
        cur.execute(
            """
            INSERT INTO foydalanuvchilar (telegram_id, first_seen, last_seen, tuman)
            VALUES (?, ?, ?, NULL)
            ON CONFLICT(telegram_id) DO UPDATE SET last_seen = excluded.last_seen
            """,
            (telegram_id, now, now),
        )
    conn.commit()
    conn.close()


def get_foydalanuvchilar_by_tuman(tuman: str = None):
    """
    tuman berilsa — faqat o'sha hududdagi (aniqlangan) foydalanuvchilarni,
    berilmasa (None yoki "hammasi") — barcha foydalanuvchilarni qaytaradi.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    if tuman and tuman != "hammasi":
        cur.execute("SELECT * FROM foydalanuvchilar WHERE tuman = ?", (tuman,))
    else:
        cur.execute("SELECT * FROM foydalanuvchilar")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_foydalanuvchilar_count_by_tuman():
    """Har bir tuman uchun nechta foydalanuvchi borligini qaytaradi (admin uchun)."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT COALESCE(tuman, 'Noma''lum'), COUNT(*) FROM foydalanuvchilar GROUP BY tuman"
    )
    rows = cur.fetchall()
    conn.close()
    return {r[0]: r[1] for r in rows}


# ----------------------------------------------------------------------------
# KO'P QAVATLI UYLARDAGI IoT TUTUN/YONG'IN SENSORLARI
# ----------------------------------------------------------------------------

def _generate_device_token() -> str:
    import secrets
    return secrets.token_urlsafe(16)


def add_iot_device(bino_manzili: str, padyezd: str = None, qavat: str = None,
                    latitude: float = None, longitude: float = None) -> dict:
    """Yangi IoT qurilma (sensor) yozuvini yaratadi va uning tokenini qaytaradi."""
    token = _generate_device_token()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO iot_qurilmalar (token, bino_manzili, padyezd, qavat, latitude, longitude, holat, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'faol', ?)
        """,
        (token, bino_manzili, padyezd, qavat, latitude, longitude,
         datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"id": new_id, "token": token}


def get_iot_device_by_token(token: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM iot_qurilmalar WHERE token = ?", (token,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_iot_devices():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM iot_qurilmalar ORDER BY bino_manzili")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_iot_device(device_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM iot_qurilmalar WHERE id = ?", (device_id,))
    conn.commit()
    conn.close()


def record_iot_alert(device_id: int) -> int:
    """Sensordan yong'in signali kelganda chaqiriladi — signalni yozadi va
    qurilmaning oxirgi aloqa vaqtini yangilaydi."""
    now = datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO iot_signallar (device_id, created_at) VALUES (?, ?)",
        (device_id, now),
    )
    conn.commit()
    new_id = cur.lastrowid
    cur.execute("UPDATE iot_qurilmalar SET last_ping_at = ? WHERE id = ?", (now, device_id))
    conn.commit()
    conn.close()
    return new_id


def get_recent_iot_signals(limit: int = 50):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT s.*, d.bino_manzili, d.padyezd, d.qavat, d.latitude, d.longitude
        FROM iot_signallar s
        LEFT JOIN iot_qurilmalar d ON d.id = s.device_id
        ORDER BY s.id DESC LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------------------------------
# INSPEKTORLARNI NAZORAT QILISH: joylashuv tarixi, topshiriqlar, hisobotlar
# ----------------------------------------------------------------------------

def add_location_point(telegram_id: int, latitude: float, longitude: float):
    """Xodimning joriy joylashuvini TARIXGA (yo'q qilib yuborilmaydigan
    jurnalga) qo'shadi — vehicle location'dan farqli, bu yerda oxirgi nuqta
    ustidan yozilmaydi, balki har bir nuqta saqlanadi."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO location_history (telegram_id, latitude, longitude, recorded_at) VALUES (?, ?, ?, ?)",
        (telegram_id, latitude, longitude, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()


def get_location_history(telegram_id: int, date_str: str = None):
    """
    Xodimning bir kunlik (yoki barcha) joylashuv tarixini vaqt bo'yicha
    tartiblab qaytaradi. date_str format: 'YYYY-MM-DD'. Berilmasa, bugungi
    kun olinadi.
    """
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM location_history
        WHERE telegram_id = ? AND recorded_at LIKE ?
        ORDER BY recorded_at
        """,
        (telegram_id, f"{date_str}%"),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_last_location_date(telegram_id: int):
    """Xodim oxirgi marta qachon (qaysi kunda) joylashuv ulashganini qaytaradi."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT recorded_at FROM location_history WHERE telegram_id = ? ORDER BY id DESC LIMIT 1",
        (telegram_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None


def get_tracking_summary(telegram_id: int, date_str: str = None):
    """
    Berilgan kun uchun xodimning HAQIQIY kuzatilgan vaqtini hisoblaydi.
    Nuqtalar orasida 20 daqiqadan ortiq bo'shliq bo'lsa, bu "kuzatuv o'chirilgan"
    deb hisoblanadi va yangi "sessiya" boshlanadi — shunga ko'ra umumiy vaqt
    faqat HAQIQIY faol kuzatuv daqiqalarini yig'adi (uzilishlarni emas).

    Qaytaradi: {
        "sessiyalar": [{"boshlanish": ..., "tugash": ..., "daqiqa": ...}, ...],
        "jami_daqiqa": umumiy kuzatilgan daqiqalar soni,
        "birinchi_nuqta": ..., "oxirgi_nuqta": ...,
        "nuqtalar_soni": ...
    }
    """
    points = get_location_history(telegram_id, date_str)
    if not points:
        return {
            "sessiyalar": [], "jami_daqiqa": 0,
            "birinchi_nuqta": None, "oxirgi_nuqta": None, "nuqtalar_soni": 0,
        }

    GAP_THRESHOLD_MIN = 20  # shuncha daqiqadan ortiq boshliq -> yangi sessiya
    sessiyalar = []
    session_start = datetime.fromisoformat(points[0]["recorded_at"])
    prev_time = session_start

    for p in points[1:]:
        t = datetime.fromisoformat(p["recorded_at"])
        gap_minutes = (t - prev_time).total_seconds() / 60
        if gap_minutes > GAP_THRESHOLD_MIN:
            duration = (prev_time - session_start).total_seconds() / 60
            sessiyalar.append({
                "boshlanish": session_start.isoformat(timespec="seconds"),
                "tugash": prev_time.isoformat(timespec="seconds"),
                "daqiqa": round(duration, 1),
            })
            session_start = t
        prev_time = t

    duration = (prev_time - session_start).total_seconds() / 60
    sessiyalar.append({
        "boshlanish": session_start.isoformat(timespec="seconds"),
        "tugash": prev_time.isoformat(timespec="seconds"),
        "daqiqa": round(duration, 1),
    })

    jami_daqiqa = round(sum(s["daqiqa"] for s in sessiyalar), 1)

    return {
        "sessiyalar": sessiyalar,
        "jami_daqiqa": jami_daqiqa,
        "birinchi_nuqta": points[0]["recorded_at"],
        "oxirgi_nuqta": points[-1]["recorded_at"],
        "nuqtalar_soni": len(points),
    }


def create_topshiriq(xodim_id: int, mahalla: str, tavsif: str, muddat: str = None) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO topshiriqlar (xodim_id, mahalla, tavsif, muddat, holat, created_at)
        VALUES (?, ?, ?, ?, 'kutilmoqda', ?)
        """,
        (xodim_id, mahalla, tavsif, muddat, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_topshiriqlar_for_xodim(xodim_id: int, faqat_faol: bool = True):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    if faqat_faol:
        cur.execute(
            "SELECT * FROM topshiriqlar WHERE xodim_id = ? AND holat = 'kutilmoqda' ORDER BY id DESC",
            (xodim_id,),
        )
    else:
        cur.execute("SELECT * FROM topshiriqlar WHERE xodim_id = ? ORDER BY id DESC", (xodim_id,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_topshiriqlar():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT t.*, x.fio as xodim_fio
        FROM topshiriqlar t
        LEFT JOIN xodimlar x ON x.id = t.xodim_id
        ORDER BY t.id DESC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_topshiriq_by_id(topshiriq_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM topshiriqlar WHERE id = ?", (topshiriq_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_topshiriq_holat(topshiriq_id: int, holat: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE topshiriqlar SET holat = ? WHERE id = ?", (holat, topshiriq_id))
    conn.commit()
    conn.close()


def get_all_photo_hashes_for_xodim(xodim_id: int):
    """Shu xodimning barcha oldingi hisobotlaridagi rasm barmoq izlari."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT photo_hash FROM hisobotlar WHERE xodim_id = ? AND photo_hash IS NOT NULL",
        (xodim_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return [r[0] for r in rows]


def add_hisobot(topshiriq_id: int, xodim_id: int, matn: str, photo_file_id: str = None,
                photo_hash: str = None, shubhali: bool = False, shubha_sababi: str = None) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO hisobotlar (topshiriq_id, xodim_id, matn, photo_file_id, photo_hash,
                                 shubhali, shubha_sababi, submitted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (topshiriq_id, xodim_id, matn, photo_file_id, photo_hash, int(shubhali), shubha_sababi,
         datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_hisobotlar_for_topshiriq(topshiriq_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM hisobotlar WHERE topshiriq_id = ? ORDER BY id DESC", (topshiriq_id,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_hisobotlar(limit: int = 100):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT h.*, x.fio as xodim_fio, t.mahalla as topshiriq_mahalla, t.tavsif as topshiriq_tavsif
        FROM hisobotlar h
        LEFT JOIN xodimlar x ON x.id = h.xodim_id
        LEFT JOIN topshiriqlar t ON t.id = h.topshiriq_id
        ORDER BY h.id DESC LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------------------------------
# 3-BOSQICH: GIDRANTLAR / SUV MANBALARI
# ----------------------------------------------------------------------------

def add_hydrant(name: str, tur: str, latitude: float, longitude: float, holat: str = "ishlaydi",
                 viloyat: str = None, tuman: str = None, mahalla: str = None,
                 submitted_by: int = None, submitted_by_name: str = None,
                 tasdiq: str = "tasdiqlangan") -> int:
    """
    Yangi gidrant/suv manbaini bazaga qo'shadi.
    tasdiq='tasdiqlangan' — dispetcher o'zi xaritaga qo'shganda (avtomatik tasdiqlangan).
    tasdiq='tasdiqlanmagan' — inspektor bot orqali yuborganda (dispetcher tekshirishi kerak).
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO hydrants (name, tur, latitude, longitude, holat, viloyat, tuman, mahalla,
                               submitted_by, submitted_by_name, tasdiq, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (name, tur, latitude, longitude, holat, viloyat, tuman, mahalla,
         submitted_by, submitted_by_name, tasdiq, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    hydrant_id = cur.lastrowid
    conn.close()
    return hydrant_id


def get_all_hydrants():
    """Barcha (tasdiqlangan + tasdiqlanmagan + rad etilgan) yozuvlarni qaytaradi."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM hydrants ORDER BY id")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_confirmed_hydrants():
    """Faqat tasdiqlangan gidrant/suv manbalarini qaytaradi (xarita/qidiruv uchun)."""
    return [h for h in get_all_hydrants() if h["tasdiq"] == "tasdiqlangan"]


def get_pending_hydrants():
    """Dispetcher tasdig'ini kutayotgan (inspektor yuborgan) yozuvlarni qaytaradi."""
    return [h for h in get_all_hydrants() if h["tasdiq"] == "tasdiqlanmagan"]


def confirm_hydrant(hydrant_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE hydrants SET tasdiq = 'tasdiqlangan' WHERE id = ?", (hydrant_id,))
    conn.commit()
    conn.close()


def reject_hydrant(hydrant_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE hydrants SET tasdiq = 'rad etilgan' WHERE id = ?", (hydrant_id,))
    conn.commit()
    conn.close()


def delete_hydrant(hydrant_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM hydrants WHERE id = ?", (hydrant_id,))
    conn.commit()
    conn.close()


def update_hydrant_status(hydrant_id: int, holat: str):
    """Gidrant holatini yangilaydi: 'ishlaydi' <-> 'buzilgan'."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE hydrants SET holat = ? WHERE id = ?", (holat, hydrant_id))
    conn.commit()
    conn.close()


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Ikki koordinata orasidagi masofani km da hisoblaydi (to'g'ri chiziq bo'yicha)."""
    R = 6371.0  # Yer radiusi, km
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlambda / 2) ** 2
    return 2 * R * atan2(sqrt(a), sqrt(1 - a))


def get_nearest_hydrants(latitude: float, longitude: float, limit: int = 5, only_working: bool = True):
    """
    Berilgan koordinatadan eng yaqin gidrant/suv manbalarini masofa bo'yicha
    tartiblab qaytaradi. Faqat TASDIQLANGAN yozuvlar orasidan qidiradi.
    Har biriga 'distance_km' maydoni qo'shiladi.
    """
    hydrants = get_confirmed_hydrants()
    if only_working:
        hydrants = [h for h in hydrants if h["holat"] == "ishlaydi"]

    for h in hydrants:
        h["distance_km"] = round(
            _haversine_km(latitude, longitude, h["latitude"], h["longitude"]), 3
        )

    hydrants.sort(key=lambda h: h["distance_km"])
    return hydrants[:limit]


# ----------------------------------------------------------------------------
# ASOSIY MENYU 4: KORRUPSIYA HAQIDA XABARLAR
# ----------------------------------------------------------------------------

def can_submit_korrupsiya_today(telegram_id: int) -> bool:
    """Foydalanuvchi bugun allaqachon xabar yuborganmi — kuniga 1 ta xabar chegarasi."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    today_prefix = datetime.now().strftime("%Y-%m-%d")
    cur.execute(
        "SELECT COUNT(*) FROM korrupsiya_xabarlari WHERE telegram_id = ? AND created_at LIKE ?",
        (telegram_id, f"{today_prefix}%"),
    )
    count = cur.fetchone()[0]
    conn.close()
    return count == 0


def add_korrupsiya_xabari(telegram_id: int, matn: str, photo_file_id: str = None) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO korrupsiya_xabarlari (telegram_id, matn, photo_file_id, holat, created_at)
        VALUES (?, ?, ?, 'yangi', ?)
        """,
        (telegram_id, matn, photo_file_id, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_recent_korrupsiya(limit: int = 50):
    """
    Xabarlarni qaytaradi. Diqqat: chaqiruvchi tomon (masalan dispetcher paneli)
    telegram_id maydonini jamoatchilikka ko'rsatmasligi kerak — bu faqat ichki
    suiiste'mol nazorati uchun.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM korrupsiya_xabarlari ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_korrupsiya_holat(xabar_id: int, holat: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE korrupsiya_xabarlari SET holat = ? WHERE id = ?", (holat, xabar_id))
    conn.commit()
    conn.close()

# ----------------------------------------------------------------------------
# 4-BOSQICH: HAYDOVCHILAR / MASHINALAR VA JONLI KUZATUV
# ----------------------------------------------------------------------------

# ----------------------------------------------------------------------------
# 4-BOSQICH: HAYDOVCHILAR / MASHINALAR VA JONLI KUZATUV
# ----------------------------------------------------------------------------

SURXONDARYO_TUMANLARI = [
    "Termiz shahri", "Angor tumani", "Bandixon tumani", "Boysun tumani",
    "Denov tumani", "Jarqo'rg'on tumani", "Muzrabot tumani", "Oltinsoy tumani",
    "Qiziriq tumani", "Qumqo'rg'on tumani", "Sariosiyo tumani", "Sherobod tumani",
    "Sho'rchi tumani", "Uzun tumani",
]


def _generate_tracking_token() -> str:
    import secrets
    return secrets.token_urlsafe(16)


def add_driver(mashina_raqami: str, fio: str, phone: str, tuman: str = None) -> int:
    """
    Dispetcher tomonidan yangi mashina/haydovchi yozuvini yaratadi.
    Haydovchi hali botga ulanmagan (telegram_id=None) — u faqat telefon
    raqamini ulashib, shu yozuvga "bog'lanadi".
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    token = _generate_tracking_token()
    cur.execute(
        """
        INSERT INTO drivers (mashina_raqami, fio, phone, tuman, tracking_token, holat, created_at)
        VALUES (?, ?, ?, ?, ?, 'bosh', ?)
        """,
        (mashina_raqami, fio, phone, tuman, token, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_driver_by_id(driver_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM drivers WHERE id = ?", (driver_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_driver_by_telegram_id(telegram_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM drivers WHERE telegram_id = ?", (telegram_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def _normalize_phone(phone: str) -> str:
    """Solishtirish uchun telefon raqamidan faqat raqamlarni qoldiradi
    (masalan '+998 90 123-45-67' va '998901234567' bir xil deb topilishi uchun)."""
    return "".join(ch for ch in phone if ch.isdigit())[-9:]  # oxirgi 9 ta raqam (kod-siz)


def get_driver_by_phone(phone: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM drivers")
    rows = cur.fetchall()
    conn.close()
    target = _normalize_phone(phone)
    for row in rows:
        d = dict(row)
        if _normalize_phone(d["phone"]) == target:
            return d
    return None


def get_driver_by_tracking_token(token: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM drivers WHERE tracking_token = ?", (token,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def link_driver_telegram(driver_id: int, telegram_id: int):
    """Haydovchi telefon raqamini ulashgach, uning Telegram ID'sini yozuvga bog'laydi."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE drivers SET telegram_id = ? WHERE id = ?", (telegram_id, driver_id))
    conn.commit()
    conn.close()


def get_all_drivers():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM drivers ORDER BY tuman, mashina_raqami")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_available_drivers():
    return [d for d in get_all_drivers() if d["holat"] == "bosh"]


def delete_driver(driver_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM drivers WHERE id = ?", (driver_id,))
    conn.commit()
    conn.close()


def set_driver_holat(driver_id: int, holat: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE drivers SET holat = ? WHERE id = ?", (holat, driver_id))
    conn.commit()
    conn.close()


def update_driver_location(driver_id: int, latitude: float, longitude: float):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "UPDATE drivers SET latitude = ?, longitude = ?, location_updated_at = ? WHERE id = ?",
        (latitude, longitude, datetime.now().isoformat(timespec="seconds"), driver_id),
    )
    conn.commit()
    conn.close()


def assign_driver_to_signal(signal_id: int, driver_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE signals SET assigned_driver_id = ? WHERE id = ?", (driver_id, signal_id))
    conn.commit()
    conn.close()
    set_driver_holat(driver_id, "band")


def set_signal_tracking_message(signal_id: int, chat_id: int, message_id: int):
    """Fuqaroga yuborilgan 'jonli joylashuv' xabarining ID'sini saqlaydi —
    keyinchalik shu xabarni tahrirlab (edit_message_live_location) yangilab
    turish uchun kerak."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "UPDATE signals SET tracking_chat_id = ?, tracking_message_id = ? WHERE id = ?",
        (chat_id, message_id, signal_id),
    )
    conn.commit()
    conn.close()


def get_active_signal_for_driver(driver_id: int):
    """Shu haydovchiga (mashinaga) biriktirilgan, hali yakunlanmagan signalni topadi."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM signals
        WHERE assigned_driver_id = ? AND status NOT IN ('yakunlandi', 'bekor qilindi')
        ORDER BY id DESC LIMIT 1
        """,
        (driver_id,),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def add_responsible_inspector(viloyat: str, tuman: str, fio: str, phone: str, photo_file_id: str = None) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO responsible_inspectors (viloyat, tuman, fio, phone, photo_file_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (viloyat, tuman, fio, phone, photo_file_id, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_all_responsible_inspectors():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM responsible_inspectors ORDER BY viloyat, tuman")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_responsible_inspector(inspector_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM responsible_inspectors WHERE id = ?", (inspector_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


# ----------------------------------------------------------------------------
# ASOSIY MENYU 3: XODIMLAR (ro'yxatdan o'tish / tasdiqlash)
# ----------------------------------------------------------------------------

def get_xodim(telegram_id: int):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM xodimlar WHERE telegram_id = ?", (telegram_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def register_xodim(telegram_id: int, fio: str, lavozim: str) -> int:
    """Yangi xodim so'rovini 'kutilmoqda' holatida yozadi."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO xodimlar (telegram_id, fio, lavozim, holat, created_at)
        VALUES (?, ?, ?, 'kutilmoqda', ?)
        """,
        (telegram_id, fio, lavozim, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_pending_xodimlar():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM xodimlar WHERE holat = 'kutilmoqda' ORDER BY id")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_xodim_holat(xodim_id: int, holat: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE xodimlar SET holat = ? WHERE id = ?", (holat, xodim_id))
    conn.commit()
    conn.close()


# ----------------------------------------------------------------------------
# XODIM YUBORGAN FAVQULODDA HODISA XABARLARI
# ----------------------------------------------------------------------------

def add_voqea(xodim_telegram_id: int, xodim_fio: str, tur: str, tavsif: str = None,
              photo_file_id: str = None, latitude: float = None, longitude: float = None) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO voqealar (xodim_telegram_id, xodim_fio, tur, tavsif, photo_file_id,
                               latitude, longitude, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (xodim_telegram_id, xodim_fio, tur, tavsif, photo_file_id, latitude, longitude,
         datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_recent_voqealar(limit: int = 50):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM voqealar ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------------------------------
# TAHLIL (statistika) — oy/yil bo'yicha
# ----------------------------------------------------------------------------

def get_stats_for_period(year: int, month: int = None):
    """
    Berilgan yil (va ixtiyoriy oy) uchun signallar va gidrantlar statistikasini
    qaytaradi. Sodda, birinchi versiya — keyinchalik kengaytiriladi.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    prefix = f"{year:04d}-{month:02d}" if month else f"{year:04d}"

    cur.execute("SELECT status, COUNT(*) as soni FROM signals WHERE created_at LIKE ? GROUP BY status",
                (f"{prefix}%",))
    signal_stats = {row["status"]: row["soni"] for row in cur.fetchall()}

    cur.execute("SELECT COUNT(*) as soni FROM signals WHERE created_at LIKE ?", (f"{prefix}%",))
    total_signals = cur.fetchone()["soni"]

    cur.execute("SELECT viloyat, COUNT(*) as soni FROM hydrants WHERE tasdiq = 'tasdiqlangan' "
                "GROUP BY viloyat")
    hydrant_by_region = {(row["viloyat"] or "noma'lum"): row["soni"] for row in cur.fetchall()}

    conn.close()
    return {
        "period": prefix,
        "jami_signallar": total_signals,
        "signallar_holat_boyicha": signal_stats,
        "gidrantlar_hudud_boyicha": hydrant_by_region,
    }

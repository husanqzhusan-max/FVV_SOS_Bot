# backup_util.py
# Bazani avtomatik zaxiralash (backup) moduli.
# Har kuni bir marta sos_signals.db faylining nusxasini "backups/" papkasiga
# vaqt belgisi bilan saqlaydi, va eskirgan nusxalarni (standart: 30 tadan
# ortiq) o'chirib, disk joyini tejaydi.

import shutil
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "sos_signals.db"
BACKUP_DIR = BASE_DIR / "backups"


def create_backup(max_backups: int = 30) -> str | None:
    """
    sos_signals.db faylining nusxasini backups/ papkasiga saqlaydi.
    Muvaffaqiyatli bo'lsa, yaratilgan fayl yo'lini qaytaradi.
    Agar asosiy baza fayli hali mavjud bo'lmasa (masalan bot birinchi marta
    ishga tushmagan bo'lsa), xato bermay, None qaytaradi.
    """
    if not DB_PATH.exists():
        logger.info("Baza fayli hali mavjud emas — zaxiralash o'tkazib yuborildi.")
        return None

    BACKUP_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_path = BACKUP_DIR / f"sos_signals_{timestamp}.db"

    try:
        shutil.copy2(DB_PATH, backup_path)
        logger.info(f"Zaxira yaratildi: {backup_path.name}")
    except Exception as e:
        logger.error(f"Zaxiralashda xatolik: {e}")
        return None

    _prune_old_backups(max_backups)
    return str(backup_path)


def _prune_old_backups(max_backups: int):
    """Eng eski zaxiralarni o'chirib, faqat oxirgi `max_backups` tasini qoldiradi."""
    backups = sorted(BACKUP_DIR.glob("sos_signals_*.db"), key=lambda p: p.stat().st_mtime)
    while len(backups) > max_backups:
        oldest = backups.pop(0)
        try:
            oldest.unlink()
            logger.info(f"Eski zaxira o'chirildi: {oldest.name}")
        except Exception as e:
            logger.warning(f"Eski zaxirani o'chirishda xatolik: {e}")


def list_backups():
    """Mavjud zaxiralar ro'yxatini (yangisi birinchi) qaytaradi."""
    if not BACKUP_DIR.exists():
        return []
    backups = sorted(BACKUP_DIR.glob("sos_signals_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {"nomi": p.name, "hajmi_kb": round(p.stat().st_size / 1024, 1),
         "vaqt": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")}
        for p in backups
    ]

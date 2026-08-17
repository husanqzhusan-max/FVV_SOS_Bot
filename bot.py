# bot.py
# FVV Raqamli Javob Tizimi — 1-BOSQICH
# Aholi SOS xabari + GPS koordinata + telefon raqamini avtomatik yuborish boti.
#
# Ishlash mantig'i:
#   1. Foydalanuvchi /start bosadi -> tushuntirish + "SOS - YONG'IN!" tugmasi chiqadi
#   2. SOS tugmasi bosiladi -> bot telefon raqamini so'raydi (Share Contact tugmasi)
#   3. Telefon raqami kelgach -> bot joylashuvni so'raydi (Share Location tugmasi)
#   4. Joylashuv kelgach -> signal bazaga yoziladi VA dispetcher guruhiga
#      (hozircha Telegram guruhi) avtomatik yuboriladi: joylashuv + telefon + vaqt.

import logging
import os
import asyncio
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

import database
import geocode
import imagehash_util
import weather_util
import backup_util

# ----------------------------------------------------------------------------
# SOZLAMALAR
# ----------------------------------------------------------------------------
load_dotenv()  # .env faylidan BOT_TOKEN va DISPATCHER_CHAT_ID ni o'qiydi

BOT_TOKEN = os.getenv("BOT_TOKEN")
DISPATCHER_CHAT_ID = os.getenv("DISPATCHER_CHAT_ID")  # dispetcher guruhi ID'si

# Ruxsat berilgan inspektorlar ro'yxati (Telegram user ID'lari, vergul bilan
# ajratilgan, masalan: "123456789,987654321"). Bo'sh bo'lsa, hech kim
# /inspektor buyrug'idan foydalana olmaydi (xavfsiz standart holat).
_raw_inspector_ids = os.getenv("INSPECTOR_IDS", "")
INSPECTOR_IDS = {
    int(x.strip()) for x in _raw_inspector_ids.split(",") if x.strip().isdigit()
}

# Eslatma: 4-BOSQICH endi DRIVER_IDS whitelist ishlatmaydi — mashinalarni
# dispetcher veb panel orqali yaratadi, haydovchi esa telefon raqami orqali
# "bog'lanadi" (database.get_driver_by_phone orqali tekshiriladi).

# Xodim hisobot topshirganda, shu kuni kamida shuncha daqiqa (sessiyalar
# yig'indisi) jonli kuzatilgan bo'lishi kerak — aks holda hisobot "shubhali"
# deb belgilanadi. .env orqali sozlanadi (standart: 120 daqiqa = 2 soat).
MIN_TRACKING_MINUTES = int(os.getenv("MIN_TRACKING_MINUTES", "120"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.INFO)  # vaqtincha: ulanishni tekshirish uchun
logger = logging.getLogger(__name__)


async def error_handler(update, context):
    logger.error("XATOLIK yuz berdi:", exc_info=context.error)

# Foydalanuvchi holatini vaqtincha eslab turish uchun (RAM ichida, sodda usul)
# key = telegram user_id, value = "waiting_phone" | "waiting_location" |
#       "insp_waiting_hudud" | "insp_waiting_name" | "insp_waiting_location"
user_state: dict[int, str] = {}
# Telefon raqami kelgach, joylashuv kelguncha vaqtincha saqlab turish uchun
pending_phone: dict[int, str] = {}
# Inspektor yuborayotgan gidrant ma'lumotlarini bosqichma-bosqich saqlab turish uchun
inspector_pending: dict[int, dict] = {}

SOS_BUTTON_TEXT = "🆘 SOS — YONG'IN!"
ALLOWED_HYDRANT_TURS = {"gidrant", "hovuz", "kanal", "daryo", "boshqa"}

# ----------------------------------------------------------------------------
# ASOSIY MENYU 2: MA'LUMOT VA BUKLETLAR (namunaviy matn — keyin rasmiy
# materiallar bilan almashtiriladi)
# ----------------------------------------------------------------------------
BUKLETLAR = {
    "zilzila": {
        "sarlavha": "🌍 Zilzila vaqtida harakatlar",
        "matn": (
            "<b>Zilzila vaqtida:</b>\n\n"
            "• Xonada bo'lsangiz — eshik ostonasi, mustahkam stol tagiga o'ting, boshingizni "
            "himoya qiling.\n"
            "• Deraza, oyna, shkaflardan uzoqroqda turing.\n"
            "• Liftdan foydalanmang.\n"
            "• Silkinish to'xtagach, tinch va tartibli ravishda binodan chiqing.\n"
            "• Ochiq maydonda — daraxt, elektr ustunlari, binolardan uzoqda turing.\n"
            "• Gaz, elektr, suv kranlarini yoping.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy FVV qo'llanmasi keyinroq shu yerga joylashtiriladi.</i>"
        ),
    },
    "yongin": {
        "sarlavha": "🔥 Yong'in vaqtida harakatlar",
        "matn": (
            "<b>Yong'in chiqqanda:</b>\n\n"
            "• Darhol 101 raqamiga yoki ushbu bot orqali SOS xabari yuboring.\n"
            "• Tutundan pastroq egilib harakatlaning.\n"
            "• Yopiq eshikni ochishdan oldin qo'l bilan uning haroratini tekshiring.\n"
            "• Liftdan foydalanmang, faqat zinapoyadan chiqing.\n"
            "• Kiyim yonsa — \"Yot, dumalab, bos\" (Stop, Drop, Roll) usulidan foydalaning.\n"
            "• Binodan chiqqach, qaytib kirmang.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy FVV qo'llanmasi keyinroq shu yerga joylashtiriladi.</i>"
        ),
    },
    "sel": {
        "sarlavha": "🌊 Sel keltirganda harakatlar",
        "matn": (
            "<b>Sel xavfi bo'lganda:</b>\n\n"
            "• Tog' yonbag'ri, jarlik va quruq soy o'zanlaridan uzoqlashing.\n"
            "• Kuchli yomg'irdan keyin past joylarda qolmang.\n"
            "• Avtomobil bilan suv oqimidan o'tishga urinmang.\n"
            "• Mahalliy hokimiyat va FVV ogohlantiruvlariga e'tibor bering.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy FVV qo'llanmasi keyinroq shu yerga joylashtiriladi.</i>"
        ),
    },
    "suv_toshqini": {
        "sarlavha": "💧 Suv toshqini vaqtida harakatlar",
        "matn": (
            "<b>Suv toshqini bo'lganda:</b>\n\n"
            "• Baland joyga ko'chib o'ting, suv bosgan hududda qolmang.\n"
            "• Elektr jihozlarini o'chiring, ho'l qo'l bilan tokqa tegmang.\n"
            "• Suv oqimi kuchli bo'lsa, piyoda ham, mashinada ham undan o'tmang.\n"
            "• Mahalliy FVV bo'limi ko'rsatmalariga rioya qiling.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy FVV qo'llanmasi keyinroq shu yerga joylashtiriladi.</i>"
        ),
    },
    "terrorizm": {
        "sarlavha": "⚠️ Terroristik xavf haqida",
        "matn": (
            "<b>Shubhali holat yoki tahdid sezsangiz:</b>\n\n"
            "• Shubhali predmet yoki xatti-harakatni ko'rsangiz, unga tegmang.\n"
            "• Darhol 1102 (Milliy xavfsizlik xizmati) yoki 102 (politsiya) ga qo'ng'iroq qiling.\n"
            "• Hududni tark eting, boshqalarni ham ogohlantiring.\n"
            "• Vahima qilmang, aniq va qisqa ma'lumot bering: joyi, vaqti, ko'rgan narsangiz.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy qo'llanma keyinroq shu yerga joylashtiriladi.</i>"
        ),
    },
    "korrupsiya": {
        "sarlavha": "📢 Korrupsiya haqida ma'lumot qoldirish",
        "matn": (
            "<b>Korrupsiya holati haqida xabar berish:</b>\n\n"
            "Agar FVV xodimi tomonidan noqonuniy harakat (pora so'rash, xizmatni sun'iy "
            "cho'zish va h.k.) haqida ma'lumotingiz bo'lsa:\n\n"
            "• Ishonch telefoni: <b>1003</b> (Bosh prokuratura)\n"
            "• Onlayn: <b>ishonch.prokuratura.uz</b>\n\n"
            "Ma'lumot berish maxfiy saqlanadi.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy raqam/manzil tasdiqlangach yangilanadi.</i>"
        ),
    },
    "umumiy": {
        "sarlavha": "📋 Umumiy tayyorgarlik qo'llanmasi",
        "matn": (
            "<b>Favqulodda vaziyatlarga umumiy tayyorgarlik:</b>\n\n"
            "• Uyingizda birinchi yordam apteчkasi, fонарik, zaxira suv va oziq-ovqat saqlang.\n"
            "• Muhim hujjatlarning nusxasini xavfsiz joyda saqlang.\n"
            "• Oila a'zolari bilan \"favqulodda vaziyatda qayerda uchrashamiz\" rejasini kelishib "
            "qo'ying.\n"
            "• Ushbu botni doim qo'l ostida tuting — SOS tugmasi orqali tezkor yordam chaqirish "
            "mumkin.\n\n"
            "<i>Bu — namunaviy matn. Rasmiy FVV qo'llanmasi keyinroq shu yerga joylashtiriladi.</i>"
        ),
    },
}


# ----------------------------------------------------------------------------
# 4-BOSQICH: HAYDOVCHI OQIMI — ro'yxatdan o'tish va jonli joylashuv
# ----------------------------------------------------------------------------

async def haydovchi_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /haydovchi buyrug'i — endi ro'yxatdan o'tkazmaydi (buni dispetcher veb
    panel orqali qiladi), faqat TELEFON RAQAMINI TASDIQLAB, mavjud yozuvga
    "bog'laydi". Shuning uchun oldindan ruxsat ro'yxati (whitelist) shart emas.
    """
    user_id = update.effective_user.id

    existing = database.get_driver_by_telegram_id(user_id)
    if existing:
        hudud = existing["tuman"] or "hudud ko'rsatilmagan"
        await update.message.reply_text(
            f"✅ Siz allaqachon bog'langansiz: {existing['fio']} — {existing['mashina_raqami']} "
            f"({hudud})\n\n"
            "Signal biriktirilganda xabar keladi. Yo'lga chiqqaningizda, Telegram'ning "
            "📎 (ilova) tugmasi → <b>Location</b> → <b>Share Live Location</b> orqali jonli "
            "joylashuvingizni ulashing.",
            parse_mode="HTML",
        )
        return

    contact_keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📞 Telefon raqamimni tasdiqlash", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await update.message.reply_text(
        "🚒 <b>Haydovchi sifatida bog'lanish</b>\n\n"
        "Dispetcherlik shtabi sizning mashinangizni allaqachon tizimga kiritgan "
        "bo'lishi kerak. Shu yozuvga bog'lanish uchun telefon raqamingizni "
        "tasdiqlang:",
        parse_mode="HTML",
        reply_markup=contact_keyboard,
    )
    user_state[user_id] = "driver_waiting_phone_confirm"


# ----------------------------------------------------------------------------
# INSPEKTOR OQIMI — gidrant/suv manbai haqida ma'lumot yuborish
# ----------------------------------------------------------------------------

async def inspektor_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/inspektor buyrug'i — gidrant/suv manbai haqida ma'lumot yuborishni boshlaydi."""
    user_id = update.effective_user.id

    if user_id not in INSPECTOR_IDS:
        await update.message.reply_text(
            "⛔ Sizda bu buyruqdan foydalanish huquqi yo'q.\n"
            "Agar siz FVV inspektori bo'lsangiz, administratordan ro'yxatga "
            "qo'shilishingizni so'rang."
        )
        logger.warning(f"Ruxsatsiz /inspektor urinishi: user_id={user_id}, "
                        f"ism={update.effective_user.full_name}")
        return

    user_state[user_id] = "insp_waiting_hudud"
    inspector_pending[user_id] = {}

    await update.message.reply_text(
        "🧑‍🚒 <b>Gidrant/suv manbai ma'lumotini yuborish</b>\n\n"
        "1-qadam: Hudud nomini yozing (viloyat, tuman, mahalla), vergul bilan ajratib.\n\n"
        "Masalan: <i>Surxondaryo, Termiz tumani, Bog'ishamol MFY</i>\n\n"
        "Bekor qilish uchun /cancel yozing.",
        parse_mode="HTML",
    )


async def handle_inspector_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Inspektor oqimidagi matnli javoblarni qayta ishlaydi (hudud, keyin nom+tur)."""
    user_id = update.effective_user.id
    state = user_state.get(user_id)
    text = update.message.text.strip()

    if state == "insp_waiting_hudud":
        inspector_pending.setdefault(user_id, {})["hudud"] = text
        user_state[user_id] = "insp_waiting_name"
        await update.message.reply_text(
            "2-qadam: Manba nomi va turini yozing, vergul bilan ajratib.\n\n"
            f"Turlar: {', '.join(sorted(ALLOWED_HYDRANT_TURS))}\n\n"
            "Masalan: <i>Markaziy bozor gidranti, gidrant</i>",
            parse_mode="HTML",
        )

    elif state == "insp_waiting_name":
        parts = [p.strip() for p in text.split(",")]
        name = parts[0] if parts else text
        tur = parts[1].lower() if len(parts) > 1 else "gidrant"
        if tur not in ALLOWED_HYDRANT_TURS:
            tur = "gidrant"

        inspector_pending.setdefault(user_id, {})["name"] = name
        inspector_pending[user_id]["tur"] = tur
        user_state[user_id] = "insp_waiting_location"

        location_keyboard = ReplyKeyboardMarkup(
            [[KeyboardButton("📍 Manba joylashuvini yuborish", request_location=True)]],
            resize_keyboard=True,
            one_time_keyboard=True,
        )
        await update.message.reply_text(
            "3-qadam: Endi shu manbaning joyida turib, joylashuvni yuboring.",
            reply_markup=location_keyboard,
        )
    # Boshqa holatlarda (masalan oddiy fuqaro yozib qo'ysa) — e'tiborsiz qoldiramiz.

    elif state == "xodim_waiting_fio":
        context.user_data["xodim_fio"] = text
        user_state[user_id] = "xodim_waiting_lavozim"
        await update.message.reply_text("Lavozimingizni yozing (masalan: Katta inspektor):")

    elif state == "xodim_waiting_lavozim":
        fio = context.user_data.pop("xodim_fio", "noma'lum")
        database.register_xodim(user_id, fio, text)
        user_state.pop(user_id, None)
        await update.message.reply_text(
            "✅ So'rovingiz yuborildi. Administrator tasdiqlagach, sizga xabar beriladi.\n\n"
            "Holatni tekshirish uchun istalgan vaqtda /menyu yozing va \"👷 Xodim\" bo'limini oching."
        )

    elif state == "voqea_waiting_tavsif":
        voqea_pending.setdefault(user_id, {})["tavsif"] = text
        user_state[user_id] = "voqea_waiting_photo"
        await update.message.reply_text(
            "Agar hodisa haqida fotosurat bo'lsa, yuboring.\n"
            "Fotosurat yo'q bo'lsa, /skip yozing."
        )

    elif state == "korr_waiting_matn":
        korrupsiya_pending[user_id] = {"matn": text}
        user_state[user_id] = "korr_waiting_photo"
        await update.message.reply_text(
            "Agar dalil sifatida fotosurat/hujjat bo'lsa, yuboring.\n"
            "Bo'lmasa, /skip yozing."
        )

    elif state == "hisobot_waiting_matn":
        hisobot_pending.setdefault(user_id, {})["matn"] = text
        user_state[user_id] = "hisobot_waiting_photo"
        await update.message.reply_text(
            "📷 Endi bajarilgan ish haqida FOTOSURAT yuboring — hisobot uchun rasm majburiy."
        )


# ----------------------------------------------------------------------------
# /start BUYRUG'I
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# ASOSIY MENYU — 3 ta tugma
# ----------------------------------------------------------------------------

def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🆘 SOS — YONG'IN!", callback_data="menu_sos")],
        [
            InlineKeyboardButton("👨‍🚒 Hudud inspektori", callback_data="menu_inspector"),
            InlineKeyboardButton("📚 Ma'lumot va eslatmalar", callback_data="menu_bukletlar"),
        ],
        [
            InlineKeyboardButton("📝 Korrupsiya xabari", callback_data="menu_korrupsiya"),
            InlineKeyboardButton("🔒 Mas'ul", callback_data="menu_xodim"),
        ],
    ])


def back_home_keyboard(back_callback: str):
    """Har bir ichki sahifada ikkita tugma: bir qadam orqaga va bosh menyu."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("◀️ Orqaga", callback_data=back_callback),
         InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    database.upsert_foydalanuvchi(update.effective_user.id)

    logo_path = Path(__file__).parent / "static" / "assets" / "logo.jpg"
    caption = (
        "🇺🇿 <b>FAVQULODDA VAZIYATLAR VAZIRLIGI</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "<b>Yagona tezkor yordam va xabar tizimi</b>\n\n"
        "Quyidagi bo'limlardan birini tanlang 👇"
    )

    if logo_path.exists():
        with open(logo_path, "rb") as photo:
            sent_message = await update.message.reply_photo(
                photo=photo,
                caption=caption,
                parse_mode="HTML",
                reply_markup=main_menu_keyboard(),
            )
        # Logotipli xabarni chat yuqorisiga "qadab" qo'yamiz — shunda foydalanuvchi
        # skroll qilsa ham, u doimiy ko'rinib turadi.
        try:
            await context.bot.pin_chat_message(
                chat_id=update.effective_chat.id,
                message_id=sent_message.message_id,
                disable_notification=True,
            )
        except Exception as e:
            logger.warning(f"Xabarni pin qilishda xatolik (muhim emas): {e}")
    else:
        await update.message.reply_text(caption, parse_mode="HTML", reply_markup=main_menu_keyboard())


async def menyu_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/menyu buyrug'i — asosiy menyuni qayta ko'rsatadi."""
    await update.message.reply_text(
        "🏠 <b>Bosh menyu</b>\n\nQuyidagi bo'limlardan birini tanlang:",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )


# ----------------------------------------------------------------------------
# SOS TUGMASI BOSILGANDA
# ----------------------------------------------------------------------------
async def _start_sos_flow(chat_id: int, user_id: int, bot):
    user_state[user_id] = "waiting_phone"

    contact_keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📞 Telefon raqamimni yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await bot.send_message(
        chat_id=chat_id,
        text="🆘 Yaxshi. Avval telefon raqamingizni tasdiqlang — pastdagi tugmani bosing.",
        reply_markup=contact_keyboard,
    )


async def handle_sos_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _start_sos_flow(update.effective_chat.id, update.effective_user.id, context.bot)


# ----------------------------------------------------------------------------
# TELEFON RAQAMI KELGANDA
# ----------------------------------------------------------------------------
async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = user_state.get(user_id)

    if state == "driver_waiting_phone_confirm":
        await handle_driver_phone_confirm(update, context)
        return

    if state != "waiting_phone":
        # Kutilmagan holatda kontakt kelsa, e'tiborsiz qoldiramiz
        return

    phone = update.message.contact.phone_number
    pending_phone[user_id] = phone
    user_state[user_id] = "waiting_location"

    location_keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📍 Joylashuvimni yuborish", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await update.message.reply_text(
        "Rahmat! Endi joylashuvingizni yuboring — bu yong'in joyini aniq "
        "belgilash uchun juda muhim.",
        reply_markup=location_keyboard,
    )


# ----------------------------------------------------------------------------
# JOYLASHUV KELGANDA — signal yakunlanadi
# ----------------------------------------------------------------------------
async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    location = update.message.location

    # Agar bu tasdiqlangan XODIM bo'lsa, joylashuvni TARIXGA yozamiz (kun
    # davomidagi yo'lini keyinroq ko'rish uchun) — bu haydovchi oqimidan mustaqil.
    xodim_for_location = None
    if location.live_period:
        xodim_for_location = database.get_xodim(user_id)
        if xodim_for_location and xodim_for_location["holat"] == "tasdiqlangan":
            database.add_location_point(user_id, location.latitude, location.longitude)

    # Agar bu HAYDOVCHINING jonli joylashuvi (live location) bo'lsa — alohida
    # ishlaymiz, oddiy SOS/inspektor/voqea oqimlariga aralashmaydi.
    if location.live_period and database.get_driver_by_telegram_id(user_id):
        await handle_driver_live_location_start(update, context)
        return

    # Agar faqat XODIM (haydovchi emas) jonli joylashuv boshlagan bo'lsa,
    # shu yerda tasdiqlab qo'yamiz.
    if location.live_period and xodim_for_location and xodim_for_location["holat"] == "tasdiqlangan":
        await update.message.reply_text(
            "📍 Kunlik jonli kuzatuv boshlandi. Ish kuni davomida joylashuvingiz "
            "avtomatik qayd etib boriladi. Kuzatuvni to'xtatish uchun Telegram'da "
            "\"Stop Sharing\" tugmasini bosishingiz mumkin."
        )
        return

    state = user_state.get(user_id)

    if state == "insp_waiting_location":
        await handle_inspector_location(update, context)
        return

    if state == "voqea_waiting_location":
        await handle_voqea_location(update, context)
        return

    if state != "waiting_location":
        return

    location = update.message.location
    lat, lon = location.latitude, location.longitude
    phone = pending_phone.get(user_id, "noma'lum")
    full_name = update.effective_user.full_name or "noma'lum"

    # Manzilni aniqlaymiz (tarmoq so'rovi — bot bloklanib qolmasligi uchun
    # alohida thread'da bajaramiz)
    await update.message.reply_text("📍 Manzil aniqlanmoqda...")
    address = await asyncio.to_thread(geocode.reverse_geocode, lat, lon)

    # Manzil matnidan tumanni aniqlashga harakat qilamiz (ommaviy ogohlantirish
    # uchun) — Surxondaryo tumanlari ro'yxati bilan oddiy solishtirish orqali.
    aniqlangan_tuman = next(
        (t for t in database.SURXONDARYO_TUMANLARI if address and t in address), None
    )
    database.upsert_foydalanuvchi(user_id, tuman=aniqlangan_tuman)

    # 1) Bazaga yozamiz
    signal_id = database.save_signal(
        telegram_user_id=user_id,
        full_name=full_name,
        phone=phone,
        latitude=lat,
        longitude=lon,
        address=address,
    )

    # 2) Foydalanuvchiga tasdiq
    await update.message.reply_text(
        f"✅ Xabaringiz qabul qilindi (№{signal_id}).\n"
        f"📍 Aniqlangan manzil: {address}\n\n"
        "Dispetcherlik xizmati signalni oldi va yong'in o'chirish mashinasi "
        "yo'lga chiqmoqda.\n\n"
        "Xavfsiz joyda kuting va imkon qadar hududni tark eting.",
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton(SOS_BUTTON_TEXT)]], resize_keyboard=True
        ),
    )

    # 3) Dispetcher guruhiga yuboramiz (hozircha Telegram guruhi = vaqtinchalik "panel")
    if DISPATCHER_CHAT_ID:
        yandex_link = f"https://yandex.uz/maps/?whatshere%5Bpoint%5D={lon}%2C{lat}&z=17"
        google_link = f"https://maps.google.com/?q={lat},{lon}"

        # Shamol ma'lumoti — yong'in tarqalish xavfini baholash uchun
        wind_info = await asyncio.to_thread(weather_util.get_wind_info, lat, lon)
        wind_line = f"\n{weather_util.fire_spread_warning(wind_info)}\n" if wind_info else ""

        alert_text = (
            f"🔥 YANGI SOS SIGNAL №{signal_id}\n\n"
            f"👤 Ism: {full_name}\n"
            f"📞 Telefon: {phone}\n"
            f"📍 Manzil: {address}\n"
            f"🕒 Vaqt: {database.get_recent_signals(1)[0]['created_at']}\n"
            f"{wind_line}\n"
            f"🗺 Yandex Maps: {yandex_link}\n"
            f"🗺 Google Maps: {google_link}"
        )

        try:
            await context.bot.send_message(chat_id=DISPATCHER_CHAT_ID, text=alert_text)
            await context.bot.send_location(
                chat_id=DISPATCHER_CHAT_ID, latitude=lat, longitude=lon
            )
        except Exception as e:
            logger.error(f"Dispetcher guruhiga yuborishda xatolik: {e}")
    else:
        logger.warning(
            "DISPATCHER_CHAT_ID sozlanmagan — signal faqat bazaga yozildi, "
            "hech kimga yuborilmadi. .env faylni tekshiring."
        )

    # Holatni tozalaymiz
    user_state.pop(user_id, None)
    pending_phone.pop(user_id, None)


# ----------------------------------------------------------------------------
# INSPEKTOR JOYLASHUVI KELGANDA — ma'lumot bazaga (tasdiqlanmagan holda) yoziladi
# ----------------------------------------------------------------------------
async def handle_inspector_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    location = update.message.location
    data = inspector_pending.pop(user_id, {})

    hudud_parts = [p.strip() for p in data.get("hudud", "").split(",")]
    viloyat = hudud_parts[0] if len(hudud_parts) > 0 and hudud_parts[0] else None
    tuman = hudud_parts[1] if len(hudud_parts) > 1 and hudud_parts[1] else None
    mahalla = hudud_parts[2] if len(hudud_parts) > 2 and hudud_parts[2] else None

    hydrant_id = database.add_hydrant(
        name=data.get("name", "nomsiz"),
        tur=data.get("tur", "gidrant"),
        latitude=location.latitude,
        longitude=location.longitude,
        holat="ishlaydi",
        viloyat=viloyat,
        tuman=tuman,
        mahalla=mahalla,
        submitted_by=user_id,
        submitted_by_name=update.effective_user.full_name,
        tasdiq="tasdiqlanmagan",
    )

    await update.message.reply_text(
        f"✅ Ma'lumot qabul qilindi (№{hydrant_id}).\n"
        "Dispetcher tekshirib tasdiqlagach, tizimga qo'shiladi.\n\n"
        "Yana bir manba haqida ma'lumot yubormoqchi bo'lsangiz, /inspektor yozing.",
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton(SOS_BUTTON_TEXT)]], resize_keyboard=True
        ),
    )
    user_state.pop(user_id, None)


# ----------------------------------------------------------------------------
# XODIM VOQEA OQIMI — foto (ixtiyoriy) va joylashuv
# ----------------------------------------------------------------------------

async def handle_voqea_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = user_state.get(user_id)

    if state == "voqea_waiting_photo":
        photo_file_id = update.message.photo[-1].file_id  # eng katta o'lchamdagisi
        voqea_pending.setdefault(user_id, {})["photo_file_id"] = photo_file_id
        await _voqea_ask_location(update, context)

    elif state == "korr_waiting_photo":
        photo_file_id = update.message.photo[-1].file_id
        korrupsiya_pending.setdefault(user_id, {})["photo_file_id"] = photo_file_id
        await _korrupsiya_save(update, context)

    elif state == "hisobot_waiting_photo":
        await _handle_hisobot_photo(update, context)


async def _handle_hisobot_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Topshiriq hisoboti uchun rasm keldi — rasmni Telegram'dan yuklab olib,
    "barmoq izi"ni (perceptual hash) hisoblaymiz va shu xodimning avvalgi
    hisobotlari bilan solishtiramiz. Bir xil/juda o'xshash rasm topilsa,
    hisobot avtomatik "shubhali" deb belgilanadi (lekin baribir saqlanadi —
    admin o'zi ko'rib qaror qiladi).
    """
    user_id = update.effective_user.id
    xodim = database.get_xodim(user_id)
    if not xodim:
        return

    photo_file_id = update.message.photo[-1].file_id
    data = hisobot_pending.pop(user_id, {})
    topshiriq_id = data.get("topshiriq_id")
    matn = data.get("matn", "")

    photo_hash = None
    shubhali = False
    shubha_sababi = None

    try:
        tg_file = await context.bot.get_file(photo_file_id)
        photo_bytes = await tg_file.download_as_bytearray()
        photo_hash = imagehash_util.compute_image_hash(bytes(photo_bytes))

        oldingi_hashlar = database.get_all_photo_hashes_for_xodim(xodim["id"])
        for old_hash in oldingi_hashlar:
            if imagehash_util.is_likely_duplicate(photo_hash, old_hash):
                shubhali = True
                shubha_sababi = "Rasm avvalgi hisobotlardan biriga juda o'xshaydi (ehtimol qayta ishlatilgan)."
                break
    except Exception as e:
        logger.warning(f"Rasm hash hisoblashda xatolik: {e}")

    # Bugungi HAQIQIY kuzatilgan vaqtni tekshiramiz (uzilishlarni hisobga olib)
    if not shubhali:
        bugun = datetime.now().strftime("%Y-%m-%d")
        summary = database.get_tracking_summary(user_id, bugun)
        if summary["jami_daqiqa"] == 0:
            shubhali = True
            shubha_sababi = "Bugun jonli joylashuv umuman ulashilmagan."
        elif summary["jami_daqiqa"] < MIN_TRACKING_MINUTES:
            soat = round(summary["jami_daqiqa"] / 60, 1)
            shubhali = True
            shubha_sababi = (
                f"Bugun jami atigi {soat} soat kuzatilgan "
                f"(talab qilingan minimal: {MIN_TRACKING_MINUTES/60:.0f} soat)."
            )

    database.add_hisobot(
        topshiriq_id=topshiriq_id, xodim_id=xodim["id"], matn=matn,
        photo_file_id=photo_file_id, photo_hash=photo_hash,
        shubhali=shubhali, shubha_sababi=shubha_sababi,
    )
    database.update_topshiriq_holat(topshiriq_id, "bajarildi")
    user_state.pop(user_id, None)

    await update.message.reply_text(
        "✅ Hisobotingiz qabul qilindi. Rahmat!\n\n"
        "/menyu — bosh menyuga qaytish"
    )


async def skip_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/skip — foto/hujjat bosqichini o'tkazib yuborish (voqea yoki korrupsiya oqimi uchun)."""
    user_id = update.effective_user.id
    state = user_state.get(user_id)

    if state == "voqea_waiting_photo":
        await _voqea_ask_location(update, context)
    elif state == "korr_waiting_photo":
        await _korrupsiya_save(update, context)
    # Diqqat: "hisobot_waiting_photo" uchun /skip ISHLAMAYDI — rasm majburiy
    # (bu — soxta hisobotlarni oldini olish uchun asosiy chora).


async def _korrupsiya_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    data = korrupsiya_pending.pop(user_id, {})
    xabar_id = database.add_korrupsiya_xabari(
        telegram_id=user_id,
        matn=data.get("matn", ""),
        photo_file_id=data.get("photo_file_id"),
    )
    await update.message.reply_text(
        f"✅ Xabaringiz qabul qilindi (№{xabar_id}). E'tiboringiz uchun rahmat.\n\n"
        "/menyu — bosh menyuga qaytish"
    )
    user_state.pop(user_id, None)


async def _voqea_ask_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = "voqea_waiting_location"
    location_keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📍 Hodisa joyini yuborish", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await update.message.reply_text(
        "Endi hodisa yuz bergan joyni (joylashuvni) yuboring.",
        reply_markup=location_keyboard,
    )


async def handle_voqea_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    location = update.message.location
    data = voqea_pending.pop(user_id, {})
    fio = database.get_xodim(user_id)
    fio_text = fio["fio"] if fio else update.effective_user.full_name

    voqea_id = database.add_voqea(
        xodim_telegram_id=user_id,
        xodim_fio=fio_text,
        tur=data.get("tur", "boshqa"),
        tavsif=data.get("tavsif"),
        photo_file_id=data.get("photo_file_id"),
        latitude=location.latitude,
        longitude=location.longitude,
    )

    await update.message.reply_text(
        f"✅ Hodisa haqida xabar qabul qilindi (№{voqea_id}). Rahmat!",
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton(SOS_BUTTON_TEXT)]], resize_keyboard=True
        ),
    )
    user_state.pop(user_id, None)


# ----------------------------------------------------------------------------
# 4-BOSQICH: HAYDOVCHI JONLI JOYLASHUVI — boshlanishi va yangilanishi
# ----------------------------------------------------------------------------

async def handle_driver_phone_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Haydovchi telefon raqamini ulashgach shu yerga keladi. Telegram'ning
    request_contact tugmasi orqali ulashilgan raqam har doim FOYDALANUVCHINING
    O'ZINIKI bo'lishi Telegram tomonidan kafolatlanadi — shuning uchun bu
    xavfsiz "identifikatsiya" usuli hisoblanadi.
    """
    user_id = update.effective_user.id
    phone = update.message.contact.phone_number

    driver = database.get_driver_by_phone(phone)
    if not driver:
        user_state.pop(user_id, None)
        await update.message.reply_text(
            "⛔ Bu telefon raqami bo'yicha tizimda mashina topilmadi.\n\n"
            "Dispetcherlik shtabiga murojaat qilib, sizni tizimga "
            "kiritishlarini so'rang.",
            reply_markup=ReplyKeyboardMarkup(
                [[KeyboardButton(SOS_BUTTON_TEXT)]], resize_keyboard=True
            ),
        )
        return

    database.link_driver_telegram(driver["id"], user_id)
    user_state.pop(user_id, None)
    hudud = driver["tuman"] or "hudud ko'rsatilmagan"
    await update.message.reply_text(
        f"✅ Tabriklaymiz, {driver['fio']}! Siz <b>{driver['mashina_raqami']}</b> "
        f"({hudud}) mashinasiga bog'landingiz.\n\n"
        "Signal biriktirilganda sizga xabar keladi. Yo'lga chiqqaningizda, Telegram'ning "
        "📎 (ilova) tugmasi → <b>Location</b> → <b>Share Live Location</b> orqali jonli "
        "joylashuvingizni ulashing.",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton(SOS_BUTTON_TEXT)]], resize_keyboard=True
        ),
    )


async def handle_driver_live_location_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Haydovchi 'Share Live Location'ni yoqqanda kelgan BIRINCHI xabar shu yerda ishlanadi."""
    user_id = update.effective_user.id
    location = update.message.location
    driver = database.get_driver_by_telegram_id(user_id)
    if not driver:
        return  # ehtiyot chorasi — bu yergacha handle_location'da tekshirilgan bo'ladi

    database.update_driver_location(driver["id"], location.latitude, location.longitude)

    signal = database.get_active_signal_for_driver(driver["id"])
    if not signal:
        await update.message.reply_text(
            "📍 Joylashuvingiz qabul qilindi, lekin sizga hozircha biriktirilgan "
            "signal topilmadi."
        )
        return

    citizen_chat_id = signal["telegram_user_id"]

    try:
        await context.bot.send_message(
            chat_id=citizen_chat_id,
            text=(
                f"🚒 <b>Yordam mashinasi yo'lga chiqdi!</b>\n"
                f"Mashina raqami: <b>{driver['mashina_raqami']}</b>\n\n"
                "Quyida uning jonli joylashuvini kuzatishingiz mumkin:"
            ),
            parse_mode="HTML",
        )
        sent = await context.bot.send_location(
            chat_id=citizen_chat_id,
            latitude=location.latitude,
            longitude=location.longitude,
            live_period=location.live_period,
        )
        database.set_signal_tracking_message(signal["id"], citizen_chat_id, sent.message_id)
        await update.message.reply_text(
            "✅ Jonli joylashuvingiz fuqaroga uzatilmoqda. Yetib borgach, "
            "joylashuvni ulashishni to'xtatishingiz mumkin."
        )
    except Exception as e:
        logger.error(f"Fuqaroga jonli joylashuv yuborishda xatolik: {e}")
        await update.message.reply_text(
            "⚠️ Joylashuvingiz saqlandi, lekin fuqaroga xabar yuborishda xatolik "
            "yuz berdi (ehtimol, u botni bloklagan)."
        )


async def handle_live_location_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Haydovchi/xodim joylashuvni ulashgandan keyin, Telegram har necha soniyada
    shu xabarni TAHRIRLAB (edited_message) yuboradi — shu yerda ushlaymiz."""
    message = update.edited_message
    if not message or not message.location:
        return

    user_id = message.from_user.id
    location = message.location

    # Xodim bo'lsa — tarixga yozib boramiz (kunlik yo'l).
    xodim = database.get_xodim(user_id)
    if xodim and xodim["holat"] == "tasdiqlangan":
        database.add_location_point(user_id, location.latitude, location.longitude)

    driver = database.get_driver_by_telegram_id(user_id)
    if not driver:
        return

    database.update_driver_location(driver["id"], location.latitude, location.longitude)

    signal = database.get_active_signal_for_driver(driver["id"])
    if not signal or not signal.get("tracking_message_id"):
        return

    try:
        await context.bot.edit_message_live_location(
            chat_id=signal["tracking_chat_id"],
            message_id=signal["tracking_message_id"],
            latitude=location.latitude,
            longitude=location.longitude,
        )
    except Exception as e:
        logger.warning(f"Fuqarodagi jonli joylashuvni yangilashda xatolik: {e}")


# ----------------------------------------------------------------------------
# /cancel — jarayonni bekor qilish
# ----------------------------------------------------------------------------
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state.pop(user_id, None)
    pending_phone.pop(user_id, None)
    inspector_pending.pop(user_id, None)
    voqea_pending.pop(user_id, None)
    korrupsiya_pending.pop(user_id, None)
    hisobot_pending.pop(user_id, None)
    context.user_data.pop("xodim_fio", None)
    await update.message.reply_text(
        "Bekor qilindi.",
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton(SOS_BUTTON_TEXT)]], resize_keyboard=True
        ),
    )


# ----------------------------------------------------------------------------
# ASOSIY MENYU — CALLBACK QUERY HANDLER (barcha inline tugmalar shu yerdan o'tadi)
# ----------------------------------------------------------------------------

voqea_pending: dict[int, dict] = {}  # xodim yuborayotgan hodisa ma'lumotlari
korrupsiya_pending: dict[int, dict] = {}  # korrupsiya xabari matni (foto kelguncha)
hisobot_pending: dict[int, dict] = {}  # topshiriq hisoboti matni (foto kelguncha)
VOQEA_TURLARI = {
    "zilzila": "🌍 Zilzila", "yongin": "🔥 Yong'in", "sel": "🌊 Sel",
    "suv_toshqini": "💧 Suv toshqini", "terrorizm": "⚠️ Terroristik harakat",
    "boshqa": "❓ Boshqa",
}


async def safe_edit(query, text, reply_markup=None, parse_mode=None):
    """
    query.edit_message_text — agar asl xabar RASM (masalan /start'dagi logotipli
    xabar) bo'lsa, ishlamaydi (Telegram bunday tahrirlashga ruxsat bermaydi).
    Shu sababli xabar turiga qarab to'g'ri metodni tanlaymiz.
    """
    if query.message.photo:
        await query.edit_message_caption(caption=text, reply_markup=reply_markup, parse_mode=parse_mode)
    else:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=parse_mode)


async def menu_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    # ---------- ASOSIY MENYUGA QAYTISH ----------
    if data == "menu_main":
        await safe_edit(query, "🏠 <b>Bosh menyu</b>\n\nQuyidagi bo'limlardan birini tanlang:",
                         parse_mode="HTML", reply_markup=main_menu_keyboard())

    # ---------- SOS (asosiy menyudagi tugma orqali) ----------
    elif data == "menu_sos":
        await _start_sos_flow(query.message.chat_id, user_id, context.bot)

    # ---------- 4-TUGMA: KORRUPSIYA HAQIDA XABAR ----------
    elif data == "menu_korrupsiya":
        if not database.can_submit_korrupsiya_today(user_id):
            await safe_edit(query,
                "⏳ Siz bugun allaqachon xabar yubordingiz.\n"
                "Navbatdagi xabarni ertaga yuborishingiz mumkin.",
                reply_markup=back_home_keyboard("menu_main"),
            )
            return
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Ha, davom etaman", callback_data="korr_confirm_start")],
            [InlineKeyboardButton("❌ Yo'q, bekor qilish", callback_data="menu_main")],
        ])
        await safe_edit(query,
            "📝 <b>Korrupsiya haqida ma'lumot qoldirish</b>\n\n"
            "Xabaringiz maxfiy saqlanadi.\n\n"
            "⚠️ <b>Diqqat:</b> Bilib turib yolg'on ma'lumot berish qonun bo'yicha "
            "javobgarlikka tortilishi mumkin. Faqat ishonchli, aniq faktlarni yozing.\n\n"
            "Davom etasizmi?",
            parse_mode="HTML",
            reply_markup=buttons,
        )

    elif data == "korr_confirm_start":
        user_state[user_id] = "korr_waiting_matn"
        await safe_edit(query,
            "Voqeani batafsil yozing: qachon, qayerda, kim, nima sodir bo'lgan.",
        )

    # ---------- 1-TUGMA: HUDUD INSPEKTORI ----------
    elif data == "menu_inspector":
        inspectors = database.get_all_responsible_inspectors()
        if not inspectors:
            await safe_edit(query, 
                "Hozircha bu bo'lim uchun ma'lumot kiritilmagan.",
                reply_markup=back_home_keyboard("menu_main"),
            )
            return
        buttons = [
            [InlineKeyboardButton(f"{i['tuman']} ({i['viloyat']})", callback_data=f"insp_region:{i['id']}")]
            for i in inspectors
        ]
        buttons.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")])
        await safe_edit(query, 
            "Hududingizni tanlang:", reply_markup=InlineKeyboardMarkup(buttons)
        )

    elif data.startswith("insp_region:"):
        inspector_id = int(data.split(":")[1])
        insp = database.get_responsible_inspector(inspector_id)
        if not insp:
            await safe_edit(query, "Topilmadi.")
            return
        caption = (
            f"👨‍🚒 <b>{insp['fio']}</b>\n"
            f"📍 {insp['tuman']}, {insp['viloyat']}\n"
            f"📞 {insp['phone']}"
        )
        back_kb = back_home_keyboard("menu_inspector")
        if insp.get("photo_file_id"):
            await context.bot.send_photo(chat_id=query.message.chat_id, photo=insp["photo_file_id"],
                                          caption=caption, parse_mode="HTML", reply_markup=back_kb)
        else:
            await safe_edit(query, caption, parse_mode="HTML", reply_markup=back_kb)

    # ---------- 2-TUGMA: MA'LUMOT VA BUKLETLAR ----------
    elif data == "menu_bukletlar":
        buttons = [[InlineKeyboardButton(v["sarlavha"], callback_data=f"buklet:{k}")]
                   for k, v in BUKLETLAR.items()]
        buttons.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")])
        await safe_edit(query, "Qaysi mavzu bo'yicha ma'lumot kerak?", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("buklet:"):
        key = data.split(":")[1]
        buklet = BUKLETLAR.get(key)
        if not buklet:
            return
        back_kb = back_home_keyboard("menu_bukletlar")
        await safe_edit(query, buklet["matn"], parse_mode="HTML", reply_markup=back_kb)

    # ---------- 3-TUGMA: XODIM ----------
    elif data == "menu_xodim":
        await show_xodim_menu(query, user_id)

    elif data == "xodim_register_start":
        user_state[user_id] = "xodim_waiting_fio"
        await safe_edit(query, "F.I.Sh ni to'liq yozing (masalan: Aliyev Vali Aliyevich):")

    elif data == "xodim_add_hydrant":
        user_state[user_id] = "insp_waiting_hudud"
        inspector_pending[user_id] = {}
        await safe_edit(query, 
            "1-qadam: Hudud nomini yozing (viloyat, tuman, mahalla), vergul bilan ajratib.\n\n"
            "Masalan: <i>Surxondaryo, Termiz tumani, Bog'ishamol MFY</i>\n\n"
            "Bekor qilish uchun /cancel yozing.",
            parse_mode="HTML",
        )

    elif data == "xodim_add_voqea":
        voqea_pending[user_id] = {}
        buttons = [[InlineKeyboardButton(v, callback_data=f"voqea_tur:{k}")] for k, v in VOQEA_TURLARI.items()]
        buttons.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")])
        await safe_edit(query, "Hodisa turini tanlang:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("voqea_tur:"):
        tur = data.split(":")[1]
        voqea_pending.setdefault(user_id, {})["tur"] = tur
        user_state[user_id] = "voqea_waiting_tavsif"
        await safe_edit(query, "Hodisa haqida qisqacha tavsif yozing (matn ko'rinishida):")

    # ---------- TOPSHIRIQLAR (inspektorlarni nazorat qilish) ----------
    elif data == "xodim_topshiriqlar":
        xodim = database.get_xodim(user_id)
        if not xodim:
            return
        tasks = database.get_topshiriqlar_for_xodim(xodim["id"], faqat_faol=True)
        if not tasks:
            await safe_edit(query,
                "📋 Sizda hozircha bajarilmagan topshiriq yo'q.",
                reply_markup=back_home_keyboard("menu_xodim"),
            )
            return
        buttons = []
        for t in tasks:
            hudud = t["mahalla"] or "hudud ko'rsatilmagan"
            label = f"📍 {hudud} — {t['tavsif'][:30]}"
            buttons.append([InlineKeyboardButton(label, callback_data=f"topshiriq:{t['id']}")])
        buttons.append([InlineKeyboardButton("⬅️ Orqaga", callback_data="menu_xodim"),
                         InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")])
        await safe_edit(query,
            f"📋 <b>Sizning faol topshiriqlaringiz ({len(tasks)})</b>\n\nBirini tanlang:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    elif data.startswith("topshiriq:"):
        topshiriq_id = int(data.split(":")[1])
        task = database.get_topshiriq_by_id(topshiriq_id)
        if not task:
            return
        hisobot_pending[user_id] = {"topshiriq_id": topshiriq_id}
        user_state[user_id] = "hisobot_waiting_matn"

        hudud_matni = task["mahalla"] or "Hudud ko'rsatilmagan"
        muddat_matni = f"\n🗓 Muddat: {task['muddat']}" if task.get("muddat") else ""
        await safe_edit(query,
            f"📍 <b>{hudud_matni}</b>\n"
            f"📝 {task['tavsif']}{muddat_matni}\n\n"
            "Hisobot matnini yozing (nima qilingani, nechta honadon va h.k.):",
            parse_mode="HTML",
        )

    elif data == "xodim_tahlil":
        this_year = datetime.now().year
        buttons = [[InlineKeyboardButton(str(y), callback_data=f"tahlil_yil:{y}")]
                   for y in (this_year, this_year - 1)]
        buttons.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")])
        await safe_edit(query, "Qaysi yil bo'yicha tahlil kerak?", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("tahlil_yil:"):
        year = int(data.split(":")[1])
        months = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
                  "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"]
        buttons = [[InlineKeyboardButton(m, callback_data=f"tahlil:{year}:{i+1}")] for i, m in enumerate(months)]
        buttons.append([InlineKeyboardButton("📅 Butun yil", callback_data=f"tahlil:{year}:0")])
        buttons.append([InlineKeyboardButton("◀️ Orqaga", callback_data="xodim_tahlil"),
                         InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")])
        await safe_edit(query, f"{year}-yil, qaysi oy?", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("tahlil:"):
        _, year, month = data.split(":")
        year, month = int(year), int(month)
        stats = database.get_stats_for_period(year, month if month else None)

        holat_matni = "\n".join(f"  • {k}: {v}" for k, v in stats["signallar_holat_boyicha"].items()) or "  ma'lumot yo'q"
        hudud_matni = "\n".join(f"  • {k}: {v}" for k, v in stats["gidrantlar_hudud_boyicha"].items()) or "  ma'lumot yo'q"

        text = (
            f"📊 <b>Tahlil — {stats['period']}</b>\n\n"
            f"Jami SOS signallari: <b>{stats['jami_signallar']}</b>\n"
            f"Holat bo'yicha:\n{holat_matni}\n\n"
            f"Tasdiqlangan gidrantlar (hudud bo'yicha):\n{hudud_matni}"
        )
        back_kb = back_home_keyboard("xodim_tahlil")
        await safe_edit(query, text, parse_mode="HTML", reply_markup=back_kb)


async def show_xodim_menu(query, user_id: int):
    xodim = database.get_xodim(user_id)

    if not xodim:
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("📝 Ro'yxatdan o'tish", callback_data="xodim_register_start")],
            [InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")],
        ])
        await safe_edit(query, 
            "🔒 <b>Mas'ul bo'limi</b>\n\n"
            "Siz hali xodim sifatida ro'yxatdan o'tmagansiz.\n"
            "Ro'yxatdan o'tish uchun tugmani bosing — so'rovingiz administratorga yuboriladi.",
            parse_mode="HTML",
            reply_markup=buttons,
        )
    elif xodim["holat"] == "kutilmoqda":
        await safe_edit(query, 
            "⏳ So'rovingiz ko'rib chiqilmoqda. Administrator tasdiqlagach, sizga xabar beriladi.",
            reply_markup=back_home_keyboard("menu_main"),
        )
    elif xodim["holat"] == "rad etilgan":
        await safe_edit(query, 
            "⛔ So'rovingiz rad etilgan. Savol bo'lsa, administratorga murojaat qiling.",
            reply_markup=back_home_keyboard("menu_main"),
        )
    else:  # tasdiqlangan
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Mening topshiriqlarim", callback_data="xodim_topshiriqlar")],
            [InlineKeyboardButton("💧 Gidrant/manba qo'shish", callback_data="xodim_add_hydrant")],
            [InlineKeyboardButton("📸 Favqulodda hodisa xabari", callback_data="xodim_add_voqea")],
            [InlineKeyboardButton("📊 Tahlil", callback_data="xodim_tahlil")],
            [InlineKeyboardButton("🏠 Bosh menyu", callback_data="menu_main")],
        ])
        await safe_edit(query, 
            f"🔒 Xush kelibsiz, {xodim['fio']}!\nQaysi amalni bajaramiz?",
            reply_markup=buttons,
        )


# ----------------------------------------------------------------------------
# DASTURNI ISHGA TUSHIRISH
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# FON VAZIFALARI: SLA eskalatsiya + avtomatik zaxira
# ----------------------------------------------------------------------------

SLA_MINUTES = int(os.getenv("SLA_MINUTES", "5"))


async def check_overdue_signals_job(context: ContextTypes.DEFAULT_TYPE):
    """
    Har daqiqada ishlaydi: 'yangi' holatda SLA_MINUTES dan ortiq qolib ketgan
    signallarni topib, dispetcher guruhiga ESKALATSIYA (qayta eslatish)
    xabarini yuboradi.
    """
    if not DISPATCHER_CHAT_ID:
        return

    overdue = database.get_overdue_new_signals(SLA_MINUTES)
    for signal in overdue:
        try:
            marta = signal["escalated_count"] + 1
            await context.bot.send_message(
                chat_id=DISPATCHER_CHAT_ID,
                text=(
                    f"⏰ <b>ESKALATSIYA ({marta}-marta)</b>\n\n"
                    f"Signal №{signal['id']} hali ham \"yangi\" holatda — "
                    f"{SLA_MINUTES} daqiqadan ortiq javob berilmagan!\n\n"
                    f"👤 {signal['full_name']}\n"
                    f"📞 {signal['phone']}\n"
                    f"📍 {signal['address']}\n\n"
                    "Iltimos, DARHOL diqqat qarating."
                ),
                parse_mode="HTML",
            )
            database.mark_escalated(signal["id"])
        except Exception as e:
            logger.error(f"Eskalatsiya xabarini yuborishda xatolik: {e}")


async def daily_backup_job(context: ContextTypes.DEFAULT_TYPE):
    """Har kuni bir marta ishlaydi: bazaning zaxira nusxasini yaratadi."""
    path = backup_util.create_backup(max_backups=30)
    if path:
        logger.info(f"Kunlik zaxira yaratildi: {path}")


def main():
    if not BOT_TOKEN:
        raise SystemExit(
            "XATOLIK: BOT_TOKEN topilmadi. .env faylni tekshiring "
            "(README.md'dagi ko'rsatmaga qarang)."
        )

    database.init_db()

    # Python 3.14'da asyncio o'z-o'zidan event loop yaratmaydi (3.12'da yaratardi).
    # Shu sababli bu yerda uni qo'lda yaratib beramiz.
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("skip", skip_command))
    app.add_handler(CommandHandler("menyu", menyu_command))
    app.add_handler(CommandHandler("inspektor", inspektor_start))
    app.add_handler(CommandHandler("haydovchi", haydovchi_start))
    app.add_handler(CallbackQueryHandler(menu_callback_handler))
    app.add_handler(MessageHandler(filters.Regex(f"^{SOS_BUTTON_TEXT}$"), handle_sos_button))
    app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    app.add_handler(MessageHandler(filters.LOCATION & filters.UpdateType.MESSAGE, handle_location))
    app.add_handler(MessageHandler(filters.LOCATION & filters.UpdateType.EDITED_MESSAGE, handle_live_location_update))
    app.add_handler(MessageHandler(filters.PHOTO, handle_voqea_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_inspector_text))
    app.add_error_handler(error_handler)

    # ---- FON VAZIFALARI (1-taklif: SLA eskalatsiya, 4-taklif: avtomatik zaxira) ----
    if app.job_queue:
        app.job_queue.run_repeating(check_overdue_signals_job, interval=60, first=30)
        app.job_queue.run_repeating(daily_backup_job, interval=24 * 60 * 60, first=60)
    else:
        logger.warning(
            "JobQueue mavjud emas — SLA eskalatsiya va avtomatik zaxira ISHLAMAYDI. "
            "'pip install \"python-telegram-bot[job-queue]\"' bilan o'rnating."
        )


    logger.info("Bot ishga tushdi. To'xtatish uchun Ctrl+C bosing.")
    app.run_polling()


if __name__ == "__main__":
    main()

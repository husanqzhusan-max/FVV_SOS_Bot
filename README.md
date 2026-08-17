# FVV SOS Bot — 1-босқич ўрнатиш қўлланмаси

Бу — ФВВ Рақамли Жавоб Тизимининг биринчи, мустақил ишлайдиган модули: аҳоли Telegram bot орқали ёнғин ҳақида хабар беради, GPS координата ва телефон рақами автоматик диспетчер гуруҳига юборилади.

---

## 1-ҚАДАМ: Компьютерингизга керакли дастурлар

1. **Python 3.12** ўрнатилганини текширинг (терминалда ёзинг):
   ```
   python --version
   ```
   Агар йўқ бўлса ёки 3.14 чиқса — python.org сайтидан **3.12** версиясини ўрнатинг (сизда олдин 3.14 билан муаммо чиққан эди, шунинг учун 3.12 тавсия этилади).

2. Файлларни бир папкага жойлаштиринг, масалан: `C:\FVV_SOS_Bot\`
   - `bot.py`
   - `database.py`
   - `requirements.txt`
   - `.env.example`

---

## 2-ҚАДАМ: Kерakли kutubxonalarni o'rnatish

Терминал (PowerShell)ни шу папкада очинг ва ёзинг:

```
pip install -r requirements.txt
```

---

## 3-ҚАДАМ: Telegram bot yaratish (BotFather orqali)

1. Telegram'да **@BotFather** botini toping va oching
2. `/newbot` buyrug'ini yuboring
3. Botga nom bering (masalan: "FVV SOS Xabar Boti")
4. Botga username bering (masalan: `FVV_SOS_bot` — oxiri albatta "bot" bilan tugashi kerak)
5. BotFather sizga **token** beradi — masalan:
   ```
   7123456789:AAExampleTokenBuMisolUchunIshlatilmaydi
   ```
   Bu tokenni saqlab qo'ying — hech kimga bermang.

---

## 4-ҚАДАМ: Dispetcher guruhini yaratish va ID'sini topish

1. Telegram'da yangi **guruh** yarating (masalan: "ФВВ Диспетчерлик — Termiz")
2. Yaratgan botingizni shu guruhga a'zo qilib qo'shing
3. Guruh ID'sini topish uchun eng oson yo'l — **@userinfobot** yoki **@RawDataBot** botini guruhga qo'shib, u yerga istalgan xabar yozing. Bot sizga guruh ID'sini ko'rsatadi (masalan: `-1001234567890`)
4. Bu ID manfiy son bo'ladi (minus bilan boshlanadi) — bu normal, guruh ID'lari shunday bo'ladi

---

## 5-ҚАДАМ: `.env` faylini sozlash

1. `.env.example` faylidan nusxa oling va nomini `.env` deb o'zgartiring (kengaytmasiz, faqat nuqta bilan boshlanadi)
2. Faylni oching va quyidagicha to'ldiring:

```
BOT_TOKEN=7123456789:AAExampleTokenBuMisolUchunIshlatilmaydi
DISPATCHER_CHAT_ID=-1001234567890
```

(o'zingizning haqiqiy token va guruh ID'ingizni yozing — yuqoridagilar faqat namuna)

---

## 6-ҚАДАМ: Botni ishga tushirish

Terminalda (bot.py joylashgan papkada):

```
python bot.py
```

Agar hammasi to'g'ri bo'lsa, terminalda shunday yozuv chiqadi:
```
Bot ishga tushdi. To'xtatish uchun Ctrl+C bosing.
```

Bot endi ishlamoqda! To'xtatish uchun `Ctrl+C` bosing.

---

## 7-ҚАДАМ: Sinab ko'rish

1. Telegram'da botingizni toping (o'zingiz BotFather'da bergan username orqali)
2. `/start` bosing
3. **"🆘 SOS — YONG'IN!"** tugmasini bosing
4. Telefon raqamingizni ulashing (tugma orqali)
5. Joylashuvingizni ulashing (tugma orqali)
6. Diqqat bilan tekshiring: dispetcher guruhida yangi xabar + joylashuv (location pin) avtomatik paydo bo'lishi kerak

---

## Muammo yuzaga kelsa

- **"BOT_TOKEN topilmadi" xatoligi** — `.env` fayl nomi to'g'ri ekanini tekshiring (`.env.example` emas, aynan `.env`)
- **Bot javob bermayapti** — terminalda `python bot.py` hali ham ishlab turganini tekshiring (oyna yopilib qolmagan bo'lsin)
- **Dispetcher guruhiga xabar kelmayapti** — `DISPATCHER_CHAT_ID` to'g'ri kiritilganini va botning shu guruhga a'zo ekanini tekshiring
- **`pip install` xatolik bersa** — `pip install -r requirements.txt --user` deb sinab ko'ring

---

## Keyingi qadam

Bu modul mustaqil ishlaydi va hoziroq amaliy foyda beradi. Signal ma'lumotlari `sos_signals.db` faylida (SQLite) saqlanadi — buni keyinchalik dispetcher veb-paneliga ulash uchun ishlatamiz (2-bosqich).

---

## YANDEX API KALIT OLISH (ko'cha darajasida aniq manzil uchun)

Standart holatda tizim OpenStreetMap orqali manzil topadi — bu ba'zi hududlarda (masalan qishloq joylarda) unchalik aniq bo'lmasligi mumkin. Aniqroq natija uchun Yandex Geocoder kaliti oling (bepul):

1. https://developer.tech.yandex.ru/ saytiga kiring
2. Yandex hisobingiz bilan kiring (yo'q bo'lsa — ro'yxatdan o'ting)
3. **"Получить ключ"** yoki **"Подключить API"** tugmasini bosing
4. **"JavaScript API и HTTP Геокодер"** yoki **"Geocoder API"** xizmatini tanlang
5. So'ralgan ma'lumotlarni to'ldiring (sayt/loyiha nomi — masalan "FVV SOS Bot")
6. Sizga API kalit beriladi (masalan: `a1b2c3d4-...`)
7. `.env` fayldagi `YANDEX_API_KEY=` qatoriga shu kalitni yozing

Kalit bo'lmasa ham tizim ishlayveradi — shunchaki manzil kamroq aniq bo'ladi.

---

# 2-BOSQICH — Dispetcher veb-paneli

Bu panel 1-bosqichdagi bot bilan **bir xil bazani** (`sos_signals.db`) ishlatadi — bot qanday signal yozsa, panel shuni real vaqtda ko'rsatadi.

## Kerakli fayllar

- `server.py` — backend (FastAPI)
- `static/index.html` — dispetcher ekrani (xarita + signallar ro'yxati)

## O'rnatish

1. Barcha fayllarni (`server.py` va `static/` papkasini ichidagi `index.html` bilan birga) `bot.py` turgan papkaga joylashtiring
2. Kerakli kutubxonalarni o'rnating:
```
pip install -r requirements.txt
```

## Ishga tushirish

**Muhim: bot.py va server.py ikkalasi ham BIR VAQTDA, ALOHIDA terminal oynalarida ishlashi kerak** (biri xabar qabul qiladi, ikkinchisi ularni ko'rsatadi).

1-terminal (agar hali ishlamayotgan bo'lsa):
```
python bot.py
```

2-terminal (yangi terminal oynasi oching, xuddi shu papkada):
```
uvicorn server:app --reload --port 8000
```

Keyin brauzerda oching:
```
http://127.0.0.1:8000
```

## Panelda nima bor

- Chap tomonda — barcha signallar ro'yxati (telefon, manzil, vaqt, holat)
- O'ng tomonda — xarita, har bir signal rangli nuqta bilan (qizil = yangi, sariq = qabul qilindi, ko'k = yo'lda, yashil = yakunlandi)
- Har bir signal kartochkasida tugmalar: **Qabul qilish → Yo'lda → Yakunlash** (yoki Bekor qilish)
- Panel har 8 soniyada avtomatik yangilanadi — qo'lda F5 bosish shart emas

## Muammo yuzaga kelsa

- **Panel ochilmasa** — `uvicorn server:app --reload --port 8000` terminalida xatolik bor-yo'qligini tekshiring
- **Signallar ko'rinmasa** — bot.py orqali kamida bitta SOS yuborilganini tekshiring, va ikkala dastur BIR XIL papkada (demak bir xil `sos_signals.db` bilan) ishlayotganini tekshiring
- **Xarita yuklanmasa** — internet aloqasini tekshiring (xarita OpenStreetMap'dan yuklanadi)

---

# 3-BOSQICH — Gidrantlar / suv manbalari (GIS)

Bu qism 2-bosqichdagi panelga qo'shildi — alohida fayl ishga tushirish shart emas, shunchaki `database.py`, `server.py` va `static/index.html` fayllarini yangilang.

## Nima qo'shildi

- Bazada yangi `hydrants` jadvali — har bir gidrant/suv manbai: nomi, turi (gidrant/hovuz/kanal/daryo/boshqa), koordinata, holati (ishlaydi/buzilgan)
- Panelda yuqorida **"💧 Gidrant qo'shish"** tugmasi — bosib, xaritada istalgan nuqtani bossangiz, nom va turini so'raydi va bazaga qo'shadi
- Har bir gidrant xaritada rangli belgi bilan ko'rinadi (yashil = ishlaydi, kulrang = buzilgan). Belgini bosib holatini o'zgartirish yoki o'chirish mumkin
- **Signal kartochkasini bossangiz** — endi o'ng yuqorida "Yaqin suv manbalari" paneli ochiladi: eng yaqin 5 ta ishlayotgan manba, masofasi (km) bilan, va xaritada signal-dan har biriga chiziq tortiladi

## Gidrantlar ro'yxatini qanday to'ldirish kerak

Ikkita yo'l bor:

**1. Dispetcher o'zi, qo'lda (xaritada bosib)** — yuqorida tushuntirilgan, darhol tasdiqlangan hisoblanadi.

**2. Inspektorlar orqali, Telegram bot bilan (avtomatik tasdiqlash kutadi)**

⚠️ **Xavfsizlik:** `/inspektor` buyrug'idan faqat `.env` fayldagi `INSPECTOR_IDS` ro'yxatiga qo'shilgan Telegram foydalanuvchilar foydalana oladi. Ro'yxatda bo'lmagan kimdir buyruqni yozsa, bot rad etadi va bu holat terminalda ogohlantirish sifatida qayd etiladi.

**Inspektorni ro'yxatga qo'shish:**
1. Inspektor botga `/start` yozsin
2. Uning Telegram ID'sini aniqlang (masalan @userinfobot orqali, yoki `get_group_id.py` skriptidagi kabi usul bilan)
3. `.env` fayldagi `INSPECTOR_IDS=` qatoriga shu ID'ni qo'shing (bir nechta bo'lsa, vergul bilan: `INSPECTOR_IDS=111111,222222`)
4. Botni qayta ishga tushiring

Har bir inspektor xuddi shu botga (masalan @FVV_SOS_2026_bot) kirib, quyidagicha ishlaydi:

1. `/inspektor` buyrug'ini yuboradi
2. Hududni yozadi: <i>Surxondaryo, Termiz tumani, Bog'ishamol MFY</i> (vergul bilan ajratib: viloyat, tuman, mahalla)
3. Manba nomi va turini yozadi: <i>Markaziy bozor gidranti, gidrant</i> (turlar: gidrant, hovuz, kanal, daryo, boshqa)
4. Joyning o'zida turib, joylashuvni yuboradi (tugma orqali)
5. Bot: "✅ Ma'lumot qabul qilindi. Dispetcher tekshirib tasdiqlagach, tizimga qo'shiladi." deb javob beradi

**Dispetcher panelida tasdiqlash:**
- Yuqorida **"🕓 Tasdiqlash"** tugmasi — yonida qancha yozuv kutayotgani (raqam bilan) ko'rinadi
- Bosilganda, har bir kutayotgan yozuv: nomi, hududi, kim yuborgani, qachon — ko'rinadi
- **"✓ Tasdiqlash"** — asosiy xaritaga va "eng yaqin qidiruv"ga qo'shiladi
- **"✕ Rad etish"** — tizimga qo'shilmaydi (masalan xato/takroriy yozuv bo'lsa)

Bekor qilish uchun inspektor istalgan vaqtda `/cancel` yozishi mumkin.

---

# LOGOTIP / BRENDING

Loyihada FVV rasmiy logotipi ishlatiladi: `static/assets/logo.jpg`

**Dispetcher panelida** — avtomatik ko'rinadi (header'da), qo'shimcha sozlash shart emas.

**Telegram botda** — ikkita joyda ko'rinadi:
1. **Bot profil rasmi** (har doim, chat yuqorisida) — buni BotFather orqali sozlash kerak:
   - @BotFather → `/mybots` → botingizni tanlang → **Edit Bot** → **Edit Botpic** → `logo.jpg` faylini yuboring
2. **`/start` xabari** — logotip rasm sifatida yuboriladi va chatga avtomatik "qadab" (pin) qo'yiladi

---

# ASOSIY MENYU — 3 ta bo'lim (aholi uchun)

`/start` bosilgandan keyin, logotipli xabar ostida 3 ta tugmali menyu chiqadi. Istalgan vaqtda `/menyu` yozib qayta chaqirish mumkin.

## 1️⃣ Mas'ul inspektor

Foydalanuvchi hududini (tumanni) tanlaydi → shu hudud uchun mas'ul inspektorning F.I.Sh, xizmat telefoni va (agar bo'lsa) rasmi ko'rsatiladi.

**Ma'lumot qanday kiritiladi (hozircha API orqali, keyin panelga qo'shiladi):**
```
curl -X POST http://127.0.0.1:8000/api/inspectors \
  -H "Content-Type: application/json" \
  -d '{"viloyat":"Surxondaryo","tuman":"Termiz tumani","fio":"Aziz Karimov","phone":"+998901112233"}'
```

## 2️⃣ Ma'lumot va bukletlar

Zilzila, yong'in, sel, suv toshqini, terrorizm, korrupsiya haqida xabar berish, umumiy tayyorgarlik — har biri bo'yicha qisqa yo'riqnoma. **Hozirgi matnlar — namunaviy**, `bot.py` fayldagi `BUKLETLAR` lug'atini rasmiy FVV materiallari bilan almashtirish mumkin.

## 3️⃣ Xodim

Bu bo'lim eski `/inspektor` buyrug'ini almashtiradi — endi tugma orqali, va **admin tasdig'i** talab qilinadi:

1. Foydalanuvchi "👷 Xodim" → "📝 Ro'yxatdan o'tish" bosadi
2. F.I.Sh va lavozimini yozadi → so'rov **"kutilmoqda"** holatida saqlanadi
3. **Dispetcher panelida** yuqorida **"👷 Xodimlar"** tugmasi (son bilan) — bosib, so'rovni **✓ Tasdiqlash** yoki **✕ Rad etish** mumkin
4. Tasdiqlangandan keyin, xodim botda "👷 Xodim" tugmasini qayta bossa, 3 ta ichki bo'lim ochiladi:
   - **💧 Gidrant/manba qo'shish** — eski inspektor-hydrant oqimi bilan bir xil (hudud → nom/tur → joylashuv)
   - **📸 Favqulodda hodisa xabari** — hodisa turi (tugma) → tavsif (matn) → foto (ixtiyoriy, yoki `/skip`) → joylashuv
   - **📊 Tahlil** — yil → oy (yoki "Butun yil") tanlanadi, signallar va gidrantlar statistikasi chiqadi

**Muhim:** `INSPECTOR_IDS` whitelist (`.env` fayldagi) — bu eski `/inspektor` buyrug'i uchun ishlaydi. Yangi "Mas'ul" tugmasi esa **bazadagi tasdiqlash holatiga** asoslanadi (whitelist shart emas, dispetcher panel orqali tasdiqlanadi). Ikkalasi ham parallel ishlaydi, xohlagan birini ishlating.

## 4️⃣ Korrupsiya haqida xabar (yangi)

Foydalanuvchi "📝 Korrupsiya xabari" tugmasini bosadi → ogohlantirish matni (yolg'on xabar uchun qonuniy javobgarlik haqida) + tasdiqlash so'raladi → matn yoziladi → foto/hujjat (ixtiyoriy, yoki `/skip`) → xabar saqlanadi.

**Suiiste'moldan himoya:**
- Har foydalanuvchi **kuniga faqat 1 marta** xabar yubora oladi (avtomatik tekshiriladi)
- Telegram ID xabar bilan birga saqlanadi, lekin bu **faqat ichki nazorat** uchun — dispetcher panelida buni jamoatchilikka ochiq qilib ko'rsatmaslik tavsiya etiladi
- Yuborishdan oldin qonuniy javobgarlik haqida ogohlantirish chiqadi

**Dispetcher uchun API:**
```
GET  /api/korrupsiya           — barcha xabarlar
POST /api/korrupsiya/{id}/status  — holat: yangi / tekshirilmoqda / tasdiqlangan / asossiz
```

---

# DIZAYN YANGILANISHI (interfeys)

- **SOS endi asosiy menyuning bir qismi** — alohida katta qator sifatida, pastki "doimiy tugma"dan chiqarib, boshqa 3-4 bo'lim bilan bir joyda ko'rsatiladi
- Har bir ichki sahifada endi **ikkita** tugma: **◀️ Orqaga** (bir qadam orqaga) va **🏠 Bosh menyu** (to'g'ridan-to'g'ri boshiga)
- **Muhim texnik tuzatish:** `/start` xabari logotipli RASM ko'rinishida yuborilgani uchun, unga bog'langan tugmalarni "tahrirlash" usuli maxsus (`safe_edit` funksiyasi) orqali amalga oshiriladi — aks holda Telegram xatolik berardi

## Dispetcher paneli — "Boshqaruv markazi" (toolbar qayta dizayni)

Modullar ko'payishi bilan yuqoridagi tugmalar qatori (9 tagacha) tiqilinch bo'lib qolgan edi. Endi:

- Faqat **3 ta** doimiy element qoladi: 💧 Gidrant qo'shish (eng tez-tez ishlatiladigani), ☰ Boshqaruv, va 🚪 Chiqish
- **"☰ Boshqaruv"** tugmasi bosilganda, barcha bo'limlar (Tabiiy ofatlar, Bino sensorlari, Ogohlantirish, Topshiriqlar, Mashinalar, Xodimlar, Tasdiqlash) — tartibli, katta belgili **kartochkalar** shaklida ochiladi
- Xodimlar/Tasdiqlash kutayotgan ishlar soni endi **"☰ Boshqaruv"** tugmasining o'zida (yig'indi son sifatida) va har bir kartochkada alohida ko'rinadi — hech narsa yashirin qolmaydi

## Mobil ilova uchun tayyor backend (hozircha kod ishlatilmagan)

`server.py`da **`POST /api/mobile-sos`** endpoint tayyor — kelajakda Flutter/PWA mobil ilova qurilsa, shu orqali SOS xabarini yuborish mumkin (login talab qilinmaydi, bot bilan bir xil bazaga yozadi, dispetcher guruhiga ham xabar ketadi). Mobil ilovaning o'zi (Dart kodi) alohida `FVV_Mobile_Ilova.zip` faylida — hozircha ishga tushirilmagan, lekin tayyor turibdi.

---

# 4-BOSQICH — Mashina GPS kuzatuvi

Mashina/haydovchi yozuvini **dispetcher shtab veb panel orqali** yaratadi (haydovchi o'zi ro'yxatdan o'tmaydi). Haydovchi keyin faqat **telefon raqamini tasdiqlab**, shu yozuvga "bog'lanadi". Jonli joylashuv ikki yo'l bilan uzatilishi mumkin: Telegram Live Location (asosiy) yoki alohida veb-sahifa (Telegram ishlamay qolsa ham ishlaydigan zaxira).

## Qanday ishlaydi

1. **Dispetcher** panelda **"🚒 Mashinalar"** tugmasini bosadi → ochilgan oynada davlat raqami, haydovchi F.I.Sh, telefon va hududini (14 ta Surxondaryo tumani/shahridan biri) kiritib, mashinani yaratadi
2. **Haydovchi** botga `/haydovchi` yozadi → telefon raqamini tugma orqali tasdiqlaydi → tizim bu raqamni shtab kiritgan yozuv bilan solishtiradi → mos kelsa, avtomatik bog'lanadi (F.I.Sh yoki mashina raqamini qayta yozish shart emas)
3. Dispetcher signal kartochkasidagi **"🚒 Mashina biriktirish"** tugmasini bosadi → bo'sh mashinalar ro'yxatidan birini tanlaydi
4. Agar mashina botga bog'langan bo'lsa — haydovchiga Telegram orqali avtomatik xabar boradi
5. Haydovchi joylashuvni ulashadi — ikki usuldan biri bilan:
   - **A) Telegram (tavsiya etiladi):** 📎 → Location → **Share Live Location**
   - **B) Veb-sahifa (Telegram ishlamasa ham ishlaydi):** Dispetcher "Mashinalar" oynasida shu mashina qatoridagi **"🔗 Havola"** tugmasini bosib, havolani nusxalaydi va haydovchiga (SMS/boshqa messenjer orqali) yuboradi. Haydovchi shu havolani brauzerda ochib, "Kuzatuvni boshlash" tugmasini bosadi
6. Ikkala usulda ham joylashuv **bir xil bazaga** yoziladi — fuqaroning chatida (agar Telegram orqali bo'lsa) va dispetcher panelida bir xil ko'rinadi
7. Signal "Yakunlandi"/"Bekor qilindi" bo'lsa, mashina avtomatik "bo'sh" holatga qaytadi

## Zaxira veb-sahifa (`driver-track.html`) haqida

- Bu sahifa Telegram botdan **mustaqil** — faqat internet aloqasi kifoya
- Brauzerning o'z GPS xizmatidan (`navigator.geolocation`) foydalanadi
- Har bir mashina uchun **maxsus, taxmin qilib bo'lmaydigan havola** (`?token=...`) — parol o'rniga shu havolaning o'zi kirish huquqini beradi
- Dizayni mobil-birinchi, katta "Kuzatuvni boshlash/to'xtatish" tugmasi va jonli animatsiya bilan

## Tezkor test uchun

`seed_test_data.py` skriptidagi `test_drivers` ro'yxatini tahrirlab, `python seed_test_data.py` ishga tushiring — yoki to'g'ridan-to'g'ri "🚒 Mashinalar" oynasidan qo'lda qo'shing.

## Muhim eslatmalar

- **Bot va server BIR VAQTDA ishlab turishi shart** — chunki dispetcher panelidan haydovchiga Telegram xabar yuborish uchun `server.py` to'g'ridan-to'g'ri Telegram API'ga murojaat qiladi (`BOT_TOKEN` orqali)
- Telefon raqami solishtirishda mamlakat kodi va bo'sh joylar hisobga olinmaydi (masalan `+998901234567` va `998 90 123 45 67` bir xil deb topiladi)
- Agar haydovchi "Stop sharing location" qilsa (yoki brauzer sahifasini yopsa), oxirgi joylashuv saqlanib qoladi — xato bermaydi, shunchaki yangilanish to'xtaydi

---

# QO'SHIMCHA — Tabiiy ofatlar qatlami (sun'iy yo'ldosh + USGS)

Dispetcher panelida **"🌍 Tabiiy ofatlar"** tugmasi orqali xaritaga qo'shimcha 3 ta qatlamni yoqish/o'chirish mumkin.

## 🔥 Dala/o'rmon yong'inlari (NASA FIRMS)

- Manba: NASA FIRMS (Fire Information for Resource Management System) — sun'iy yo'ldosh issiqlik sensori
- **Faqat** dala, ekin maydoni, o'rmon kabi katta ochiq hududlar uchun mos — piksel aniqligi ~375m, kechikish ~12 soat bo'lgani uchun bino yong'inlarini aniqlay olmaydi
- **Kalit olish** (bepul, bir necha daqiqada):
  1. https://firms.modaps.eosdis.nasa.gov/api/map_key/ sahifasiga kiring
  2. Email manzilingizni kiriting — kalit shu email'ga yuboriladi
  3. `.env` fayldagi `NASA_FIRMS_API_KEY=` qatoriga yozing
- Kalit bo'lmasa, qatlam yoqilganda "Ma'lumot yo'q" deb ko'rsatadi — xato bermaydi

## 🌍 Zilzilalar (USGS)

- Manba: AQSh Geologik xizmati (USGS) — **to'liq bepul, API kalit shart emas**
- So'nggi 30 kunlik, 3.0+ magnitudali zilzilalarni Surxondaryo va atrofidagi mintaqada ko'rsatadi
- Doira o'lchami magnitudaga qarab o'zgaradi (kattaroq = kuchliroq zilzila)

## 🌊 Sel / suv toshqini (xodimlar xabarlari)

- Bu qatlam sun'iy yo'ldoshdan emas — **"Xodim" bo'limidagi "📸 Favqulodda hodisa xabari"** orqali yuborilgan, turi "sel" yoki "suv_toshqini" bo'lgan xabarlarni ko'rsatadi
- Chunki bu turdagi ofatlar uchun bepul, real-vaqt sun'iy yo'ldosh manbasi yo'q — odamlar orqali xabar berish eng amaliy yo'l

---

# QO'SHIMCHA — Inspektorlarni nazorat qilish (topshiriqlar + soxta hisobot aniqlash)

Bu modul rahbariyat tomonidan berilgan topshiriqlarni kuzatish va xodimlar tomonidan **eski/qayta ishlatilgan rasm yuborish orqali hisobot soxtalashtirish**ni avtomatik aniqlash uchun qurilgan.

## Qanday ishlaydi

1. **Dispetcher/rahbariyat** panelda **"📋 Topshiriqlar"** → **"+ Yangi topshiriq"** orqali xodimga vazifa beradi (mahalla, tavsif, muddat)
2. **Xodim** kun boshida botda "👷 Xodim" → jonli joylashuvni yoqadi (Telegram Live Location) — bu **kun davomida yo'l tarixini** saqlaydi (faqat oxirgi nuqta emas)
3. Ish joyida (mahallada) targ'ibot/vazifani bajaradi
4. Ish xonasiga qaytgach, botda **"📋 Mening topshiriqlarim"** → topshiriqni tanlaydi → hisobot matni yozadi → **rasm yuboradi (majburiy — /skip ishlamaydi)**
5. Tizim avtomatik ravishda:
   - Rasmning "barmoq izi"ni (perceptual hash) hisoblaydi va xodimning **barcha oldingi hisobotlari** bilan solishtiradi — agar bir xil/juda o'xshash rasm topilsa, hisobot **"shubhali"** deb belgilanadi
   - Agar xodim o'sha kuni **umuman jonli joylashuv ulashmagan bo'lsa** ham, hisobot "shubhali" deb belgilanadi
6. **Dispetcher panelida** ("📋 Topshiriqlar" → "📸 Hisobotlar" tabi): barcha hisobotlar ro'yxati, shubhali bo'lganlari **qizil ramka** bilan ajratiladi
7. **"📍 Kuzatuv"** tabida: xodim va sanani tanlab, o'sha kunning to'liq yo'l tarixini xaritada chiziq shaklida ko'rish mumkin (qachon qayerda bo'lgani)

## Rasm hash algoritmi haqida

`imagehash_util.py` — "average hash" (aHash) algoritmi, Pillow orqali. Rasm 8x8 kulrang ko'rinishga siqiladi, har bir piksel o'rtachadan yuqori/past ekaniga qarab 0/1 ga aylantiriladi. Bu 64 bitli "barmoq iz" beradi. Ikki rasm orasidagi farq (Hamming masofasi) 8 bitdan kam bo'lsa, "bir xil/juda o'xshash" deb topiladi — bu siqilgan yoki biroz o'zgartirilgan nusxalarni ham ushlaydi, mutlaqo boshqa rasmlarni esa farqlaydi.

**Muhim:** Bu tizim 100% aldashni oldini olmaydi (masalan, xodim ikkita haqiqiy, lekin turli kunlarda olingan rasm yubora oladi) — lekin eng oddiy va keng tarqalgan firibgarlik usulini (bir xil eski rasmni qayta-qayta yuborish) **avtomatik va ishonchli** tarzda ushlaydi.

## ⏱ Kuzatuv DAVOMIYLIGI tahlili (vaqt asosida nazorat)

Oddiy "bugun joylashuv ulashilganmi" tekshiruvi yetarli emas — xodim atigi 10-15 daqiqa kuzatuv yoqib, keyin o'chirib qo'yib, "kun bo'yi ishladim" deyishi mumkin. Shuning uchun tizim **sessiya asosida haqiqiy faol vaqtni** hisoblaydi:

- Nuqtalar orasida **20 daqiqadan ortiq** bo'shliq bo'lsa — bu "kuzatuv o'chirilgan" deb hisoblanadi va alohida sessiya sifatida ajratiladi
- Faqat **faol sessiyalar** yig'indisi hisobga olinadi (uzilish vaqti emas)
- Agar kunlik jami faol kuzatuv `.env` fayldagi `MIN_TRACKING_MINUTES` dan (standart: 120 daqiqa = 2 soat) kam bo'lsa, hisobot **avtomatik "shubhali"** deb belgilanadi, sababi bilan (masalan: "Bugun jami atigi 0.3 soat kuzatilgan")

**Dispetcher panelida** ("📋 Topshiriqlar" → "📍 Kuzatuv" tabi): xodim va sanani tanlab, o'sha kunning to'liq sessiyalar ro'yxati (necha soat, qaysi vaqt oralig'ida) va xaritadagi yo'l bir vaqtda ko'rsatiladi.

---

# QO'SHIMCHA TAKLIFLAR (Claude tomonidan taklif qilingan, barchasi amalga oshirildi)

## ⏰ 1) Dispetcher SLA taymeri (javobgarlik eslatmasi)

Xuddi inspektorlar nazorat qilingani kabi, **dispetcher tomoni ham** nazoratda:

- Bot fonda har daqiqada tekshirib turadi: "yangi" holatda `SLA_MINUTES` (standart 5) daqiqadan ortiq javobsiz qolgan signal bormi?
- Bo'lsa, dispetcher guruhiga **"⏰ ESKALATSIYA (N-marta)"** xabari avtomatik yuboriladi — signal qabul qilingunga qadar har `SLA_MINUTES` daqiqada takrorlanadi
- `.env` fayldagi `SLA_MINUTES=` orqali sozlanadi

## 🌬 2) Ob-havo integratsiyasi (yong'in tarqalish xavfi)

- Har bir yangi SOS signalida, `weather_util.py` orqali **Open-Meteo** (bepul, kalit shart emas) xizmatidan o'sha nuqtadagi shamol tezligi va yo'nalishi olinadi
- Dispetcher guruhiga yuboriladigan xabarga avtomatik qo'shiladi: masalan "🌬 Shamol: 35 km/soat, Sharqdan — ⚠️ O'rta xavf (yong'in tarqalishi)"
- Bu ayniqsa dala/o'rmon yong'inlarida taktik qaror qabul qilishga yordam beradi

## 📢 3) Ommaviy ogohlantirish

Tizim endi faqat "reaktiv" emas — dispetcher **proaktiv** ravishda xavf haqida ogohlantirishi mumkin:

- Panelda **"📢 Ogohlantirish"** tugmasi — tuman tanlanadi (yoki "Barcha foydalanuvchilar"), xabar matni yoziladi
- Botdan foydalangan har bir kishi (`/start` bosgan yoki SOS yuborgan) avtomatik ro'yxatga olinadi, va agar SOS orqali manzili aniqlangan bo'lsa, tumani ham saqlanadi
- Yuborilgach, "Jami: X • Yuborildi: Y • Xato: Z" statistikasi ko'rsatiladi

**Muhim cheklov:** Faqat botdan **kamida bir marta foydalangan** kishilarga yetadi (masalan `/start` bosib ko'rgan). Hali botni ochib ko'rmagan odamlarga yetkazish uchun boshqa kanal (mahalliy e'lon, SMS va h.k.) kerak bo'ladi.

## 💾 4) Avtomatik zaxiralash (backup)

- Bot ishga tushirilgan har safar fonda ishlaydi: **kuniga bir marta** `sos_signals.db` faylining nusxasi `backups/` papkasiga vaqt belgisi bilan saqlanadi
- Oxirgi 30 tadan ortiq zaxira avtomatik o'chiriladi (disk to'lib ketmasligi uchun)
- Agar kompyuter/fayl bilan muammo bo'lsa, `backups/` papkasidagi istalgan nusxani `sos_signals.db` nomiga o'zgartirib, tiklash mumkin

**Muhim:** Bu fon vazifalari ishlashi uchun `python -m pip install -r requirements.txt` orqali **job-queue** qo'shimchasi ham o'rnatilishi kerak (allaqachon `requirements.txt`ga qo'shilgan).

---

# ISHGA TAYYORLASH (login/parol + xavfsizlik)

Dispetcher paneli endi **login/parol talab qiladi** — URL'ni bilgan har kim kira olmaydi.

## Sozlash

1. `.env` fayldagi quyidagi qatorlarni **albatta o'zgartiring**:
```
ADMIN_USERNAME=admin
ADMIN_PASSWORD=kuchli_parolingiz
SESSION_SECRET=uzun_tasodifiy_matn
```

2. `SESSION_SECRET` uchun tasodifiy matn olish:
```
python -c "import secrets; print(secrets.token_hex(32))"
```
Chiqqan natijani `.env`dagi `SESSION_SECRET=` ga yozing.

3. Serverni ishga tushiring — endi `http://127.0.0.1:8000` ochilganda avtomatik `/login.html` ga yo'naltiriladi.

## Qanday ishlaydi

- To'g'ri login/parol kiritilgach, **sessiya** (8 soatlik) yaratiladi — brauzer yopilmasa, qayta login qilish shart emas
- Yuqori o'ngdagi **"🚪 Chiqish"** tugmasi orqali chiqish mumkin
- **Diqqat:** `driver-track.html` (haydovchilar uchun zaxira kuzatuv sahifasi) va unga tegishli API'lar bu login tizimidan **mustasno** — ular alohida, taxmin qilib bo'lmaydigan havola (token) orqali himoyalangan, chunki haydovchilar dispetcher emas

## HTTPS haqida

Hozirgi holatda tizim `http://` (shifrlanmagan) orqali ishlaydi. Bu **faqat shu kompyuterning o'zida** (`127.0.0.1`) ishlatilsa muammo emas — tarmoq orqali uzatilmaydi.

**Agar kelajakda boshqa kompyuterlardan (masalan idora tarmog'i orqali) kirish kerak bo'lsa**, HTTPS qo'shish tavsiya etiladi — bu alohida qadam, chunki haqiqiy domen va sertifikat (yoki reverse-proxy sozlamasi) talab qiladi. Hozircha faqat shu kompyuterda ishlatilayotgani uchun ustuvor emas, lekin rasmiy joylashtirishda (production) bu masalani alohida hal qilish kerak bo'ladi.

---

# QO'SHIMCHA — Ko'p qavatli uy IoT tutun/yong'in sensorlari

Bu modul **ikkita qismdan** iborat: **qurilma (apparat)** tomoni — bu loyihadan tashqarida (alohida xarid/montaj masalasi) — va **dasturiy** tomon, bu allaqachon tayyor va sinovdan o'tgan.

## Qanday ishlaydi

1. Dispetcher panelda **"🏢 Bino sensorlari"** → **"+ Yangi sensor"** orqali sensor ro'yxatga olinadi (bino manzili, padyezd, qavat)
2. Tizim shu sensor uchun **noyob token** yaratadi
3. Qurilma (yoki uni sozlovchi usta) shu tokenni oladi — sensor keyinchalik `POST /api/iot-alert/{token}` manziliga signal yuboradi (login/parol shart emas — token o'zi kalit)
4. Signal kelgach:
   - Dispetcher guruhiga **avtomatik** Telegram xabari boradi: "🏢🔥 KO'P QAVATLI UYDA YONG'IN SENSORI ISHGA TUSHDI!"
   - Dispetcher panelida xaritada **🏢 belgisi** bilan ko'rsatiladi
   - "So'nggi sensor signallari" ro'yxatida ko'rinadi

## Qurilma hali yo'q bo'lsa ham sinash mumkin

Har bir sensor qatorida **"🧪 Test signal"** tugmasi bor — buni bosib, xuddi haqiqiy sensor signal yuborgandek butun zanjirni (Telegram xabari + xarita belgisi) sinab ko'rish mumkin, apparat kutmasdan.

## Qurilma (apparat) tomoni haqida

Bu — alohida, texnik loyihadan tashqari masala:
- Tutun/issiqlik sensori (WiFi yoki GSM/SIM orqali internetga ulanadigan)
- Quvvat manbai (batareya yoki doimiy elektr)
- O'rnatish — zinapoya maydonchalarida, professional montaj
- FVV'ning o'z texnik standartlariga muvofiqlik

Qurilma tanlanganda, unga faqat **shu tokenli URL**ni sozlash kifoya — dasturiy tomon qayta yozilishi shart emas.

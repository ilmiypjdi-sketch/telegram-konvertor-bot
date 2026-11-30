# Fayl konvertor Telegram bot

Bot quyidagilarni qiladi:

| Yuborasiz | Olasiz |
|---|---|
| JPG / PNG rasm (bir yoki bir nechta) | Bitta PDF |
| Word fayl (.docx, .doc, .odt, .rtf) | PDF |
| PDF | Har bir sahifa JPG rasm (10 tadan ko'p bo'lsa ZIP) |
| PDF | Tahrirlanadigan Word (.docx) |

Bir nechta rasmni bitta PDF qilish uchun rasmlarni ketma-ket yuboring, so'ng **«📄 PDF yaratish»** tugmasini bosing. PDF yuborsangiz, bot «JPG» yoki «Word» tugmalarini chiqaradi.

> Cheklov: Telegram botlarga **20 MB** gacha fayl yuklab olishga ruxsat beradi.

## 1. Token olish (BotFather)

1. Telegramda **@BotFather** ni oching va `/newbot` yozing.
2. Botga nom bering (masalan, `Fayl Konvertor`), so'ng `bot` bilan tugaydigan username bering (masalan, `mening_konvertor_bot`).
3. BotFather `123456789:ABC...` ko'rinishidagi **token** beradi. Uni hech kimga bermang.

## 2. Kompyuterda ishga tushirish

**Kerak bo'ladi:** Python 3.10+ va LibreOffice (faqat Word → PDF uchun).

LibreOffice o'rnatish:
- **Windows / macOS:** https://www.libreoffice.org/download/ dan yuklab o'rnating.
- **Ubuntu / Debian:** `sudo apt install libreoffice-writer fonts-dejavu`

So'ng papkada:

```bash
python -m venv venv
# Windows:  venv\Scripts\activate
# Linux/macOS:  source venv/bin/activate
pip install -r requirements.txt

# .env.example ni .env deb nusxalang va BOT_TOKEN ga tokeningizni yozing
cp .env.example .env        # Windows: copy .env.example .env

python bot.py
```

Terminalda `Bot ishga tushdi` chiqsa, Telegramda botingizga `/start` yozing. Kompyuter o'chsa bot ham to'xtaydi, doimiy ishlashi uchun 3-bo'limga qarang.

## 3. Bepul serverga joylash

### A variant: Render.com (eng oson, bank kartasi so'ralmaydi)

Bepul tarifda server 15 daqiqa xabar kelmasa uxlab qoladi. Botga yangi xabar kelganda o'zi uyg'onadi, lekin **uxlagandan keyingi birinchi javob taxminan 1 daqiqa** kechikadi. Keyingi xabarlarga darhol javob beradi. Bepul tarifda xotira 512 MB, katta Word fayllar sekinroq ishlashi mumkin.

1. Bu papkani GitHub'dagi o'z repongizga yuklang (yopiq/private bo'lishi mumkin).
2. https://render.com ga GitHub akkaunt bilan kiring.
3. **New → Blueprint** ni tanlang va repongizni ulang. Render `render.yaml` faylni o'zi topadi.
4. `BOT_TOKEN` so'ralganda BotFather bergan tokenni yozing va **Apply** ni bosing.
5. Yig'ilish (build) 5–10 daqiqa davom etadi. Tugagach bot Telegram webhookni o'zi o'rnatadi, botga `/start` yozing.

Loglar Render panelidagi **Logs** bo'limida ko'rinadi. Kodni o'zgartirib GitHub'ga yuklasangiz, Render qayta yangilaydi.

### B variant: Oracle Cloud Always Free (doim ishlaydi, uxlamaydi)

Oracle doimiy bepul virtual server beradi (ro'yxatdan o'tishda bank kartasi tekshiriladi, lekin pul yechilmaydi). Ubuntu server ochib, SSH orqali kiring va:

```bash
sudo apt update && sudo apt install -y docker.io
# bot papkasini serverga ko'chiring (masalan, git clone yoki scp), so'ng:
cd telegram-konvertor-bot
sudo docker build -t konvertor-bot .
sudo docker run -d --name konvertor-bot --restart unless-stopped \
  -e BOT_TOKEN="sizning_tokeningiz" konvertor-bot
```

Bu rejimda (polling) port ochish yoki domen kerak emas. Loglar: `sudo docker logs -f konvertor-bot`.

> Bir botni bir vaqtda faqat bitta joyda ishlating. Kompyuterdagi `python bot.py` ni o'chirib qo'ying, aks holda ular bir-biriga xalaqit beradi.

## Bot logotipi

`assets/logo.png` (1024x1024) — botning profil rasmi. `assets/logo_imzo.png` — pastida "Matmurodov Akbarjon" yozuvi bor varianti.

O'rnatish: BotFather'da `/setuserpic` → botingizni tanlang → rasmni **fayl emas, rasm (photo)** sifatida yuboring.

## Fayllar

- `bot.py` — Telegram bot (aiogram 3)
- `converters.py` — konvertatsiya funksiyalari (Pillow, PyMuPDF, pdf2docx, LibreOffice)
- `requirements.txt`, `Dockerfile`, `render.yaml` (Render uchun), `.env.example`

## Eslatmalar

- PDF → Word skanerlangan (rasm ko'rinishidagi) PDFlarda matnni ajratmaydi, chunki bunga OCR kerak. Oddiy matnli PDFlarda yaxshi ishlaydi.
- Parol bilan himoyalangan PDFlar qo'llab-quvvatlanmaydi.
- 50 sahifadan katta PDF ni JPG ga aylantirish cheklangan (`converters.py` dagi `max_pages`).

Tuzuvchi: Matmurodov Akbarjon

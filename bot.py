"""
Fayl konvertor Telegram bot.

  JPG/PNG  -> PDF   (bir nechta rasmni bitta PDF ga yig'ish mumkin)
  Word     -> PDF   (DOCX, DOC, ODT, RTF; LibreOffice kerak)
  PDF      -> JPG   (har bir sahifa alohida rasm)
  PDF      -> Word  (DOCX)

Token BOT_TOKEN muhit o'zgaruvchisidan (yoki .env faylidan) olinadi.
"""
import asyncio
import logging
import os
import secrets
import shutil
import tempfile
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (CallbackQuery, FSInputFile, InlineKeyboardButton,
                           InputMediaDocument,
                           InlineKeyboardMarkup, Message)

import converters
from aiogram.client.default import DefaultBotProperties

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bot")


def load_env_file(path: str = ".env") -> None:
    """Oddiy .env o'quvchi (qo'shimcha kutubxonasiz)."""
    p = Path(__file__).with_name(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env_file()
TOKEN = os.getenv("BOT_TOKEN")
MAX_FILE_MB = 20  # Telegram Bot API botga 20 MB gacha fayl yuklab olishga ruxsat beradi
MAX_IMAGES = 50
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif"}
OFFICE_EXT = {".docx", ".doc", ".odt", ".rtf"}

dp = Dispatcher()

# Foydalanuvchi yuborgan rasmlar (PDF ga yig'ish uchun): user_id -> [file_id, ...]
pending_images: dict[int, list[str]] = {}
# Tugma bosilganda qaysi PDF ekanini bilish uchun: qisqa kalit -> (file_id, fayl nomi)
pending_pdfs: dict[str, tuple[str, str]] = {}
# Bir vaqtda og'ir konvertatsiyalar sonini cheklash
work_limit = asyncio.Semaphore(int(os.getenv("MAX_PARALLEL", "2")))

WELCOME = (
    "Assalomu alaykum! Men fayllarni konvertatsiya qilaman:\n\n"
    "🖼 <b>JPG/PNG → PDF</b> — rasm(lar) yuboring, keyin «PDF yaratish» tugmasini bosing\n"
    "📝 <b>Word → PDF</b> — .docx yoki .doc fayl yuboring\n"
    "📄 <b>PDF → JPG yoki Word</b> — PDF yuboring va formatni tanlang\n\n"
    f"Fayl hajmi {MAX_FILE_MB} MB dan oshmasligi kerak.\n\n"
    "👨‍💻 Tuzuvchi: <b>Matmurodov Akbarjon</b>"
)

ABOUT = (
    "🤖 <b>Fayl konvertor bot</b>\n"
    "JPG/PNG, Word va PDF fayllarni bir-biriga o'giradi.\n\n"
    "👨‍💻 Tuzuvchi: <b>Matmurodov Akbarjon</b>"
)


def images_keyboard(n: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"📄 PDF yaratish ({n} ta rasm)", callback_data="img:pdf"),
        InlineKeyboardButton(text="🗑 Tozalash", callback_data="img:clear"),
    ]])


async def download(bot: Bot, file_id: str, dest: Path) -> Path:
    await bot.download(file_id, destination=dest)
    return dest


def too_big(size: int | None) -> bool:
    return bool(size) and size > MAX_FILE_MB * 1024 * 1024


@dp.message(CommandStart())
@dp.message(Command("help"))
async def cmd_start(message: Message):
    await message.answer(WELCOME)


@dp.message(Command("about"))
async def cmd_about(message: Message):
    await message.answer(ABOUT)


@dp.message(Command("clear"))
async def cmd_clear(message: Message):
    pending_images.pop(message.from_user.id, None)
    await message.answer("Yig'ilgan rasmlar o'chirildi.")


async def add_image(message: Message, file_id: str):
    lst = pending_images.setdefault(message.from_user.id, [])
    if len(lst) >= MAX_IMAGES:
        await message.answer(f"Ko'pi bilan {MAX_IMAGES} ta rasm. «PDF yaratish» ni bosing.")
        return
    lst.append(file_id)
    await message.reply(f"✅ Rasm qabul qilindi ({len(lst)} ta). Yana yuborishingiz yoki PDF yaratishingiz mumkin.",
                        reply_markup=images_keyboard(len(lst)))


@dp.message(F.photo)
async def on_photo(message: Message):
    # Telegram siqilgan rasmni bir nechta o'lchamda beradi; eng kattasini olamiz
    await add_image(message, message.photo[-1].file_id)


@dp.message(F.document)
async def on_document(message: Message, bot: Bot):
    doc = message.document
    name = doc.file_name or "fayl"
    ext = Path(name).suffix.lower()
    if too_big(doc.file_size):
        await message.reply(f"❌ Fayl {MAX_FILE_MB} MB dan katta. Kichikroq fayl yuboring.")
        return

    if ext in IMAGE_EXT or (doc.mime_type or "").startswith("image/"):
        await add_image(message, doc.file_id)
    elif ext in OFFICE_EXT:
        await convert_office(message, bot, doc.file_id, name)
    elif ext == ".pdf" or doc.mime_type == "application/pdf":
        key = secrets.token_urlsafe(8)
        pending_pdfs[key] = (doc.file_id, name)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🖼 JPG rasmlar", callback_data=f"pdf:jpg:{key}"),
            InlineKeyboardButton(text="📝 Word (DOCX)", callback_data=f"pdf:docx:{key}"),
        ]])
        await message.reply("PDF ni nimaga aylantiray?", reply_markup=kb)
    else:
        await message.reply("Bu format qo'llab-quvvatlanmaydi. JPG, PNG, DOCX, DOC yoki PDF yuboring.")


async def convert_office(message: Message, bot: Bot, file_id: str, name: str):
    status = await message.reply("⏳ Word fayl PDF ga o'girilmoqda...")
    tmp = Path(tempfile.mkdtemp(prefix="conv_"))
    try:
        async with work_limit:
            src = await download(bot, file_id, tmp / f"input{Path(name).suffix.lower()}")
            pdf = await asyncio.to_thread(converters.office_to_pdf, src, tmp / "out")
        await message.reply_document(FSInputFile(pdf, filename=Path(name).stem + ".pdf"))
        await status.delete()
    except Exception:
        log.exception("Word->PDF xato")
        await status.edit_text("❌ Faylni o'girib bo'lmadi. Fayl buzilmaganini tekshiring.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@dp.callback_query(F.data == "img:clear")
async def cb_img_clear(cq: CallbackQuery):
    pending_images.pop(cq.from_user.id, None)
    await cq.message.edit_text("🗑 Rasmlar o'chirildi.")
    await cq.answer()


@dp.callback_query(F.data == "img:pdf")
async def cb_img_pdf(cq: CallbackQuery, bot: Bot):
    ids = pending_images.pop(cq.from_user.id, [])
    if not ids:
        await cq.answer("Avval rasm yuboring.", show_alert=True)
        return
    await cq.answer()
    await cq.message.edit_text(f"⏳ {len(ids)} ta rasmdan PDF yaratilmoqda...")
    tmp = Path(tempfile.mkdtemp(prefix="conv_"))
    try:
        async with work_limit:
            paths = [await download(bot, fid, tmp / f"img_{i:03d}") for i, fid in enumerate(ids)]
            pdf = await asyncio.to_thread(converters.images_to_pdf, paths, tmp / "rasmlar.pdf")
        await cq.message.answer_document(FSInputFile(pdf, filename="rasmlar.pdf"))
        await cq.message.delete()
    except Exception:
        log.exception("JPG->PDF xato")
        await cq.message.edit_text("❌ PDF yaratib bo'lmadi. Rasmlarni qayta yuboring.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@dp.callback_query(F.data.startswith("pdf:"))
async def cb_pdf(cq: CallbackQuery, bot: Bot):
    _, target, key = cq.data.split(":", 2)
    item = pending_pdfs.pop(key, None)
    if not item:
        await cq.answer("Bu tugma eskirgan. PDF ni qayta yuboring.", show_alert=True)
        return
    file_id, name = item
    stem = Path(name).stem
    await cq.answer()
    await cq.message.edit_text("⏳ Ishlanmoqda...")
    tmp = Path(tempfile.mkdtemp(prefix="conv_"))
    try:
        async with work_limit:
            src = await download(bot, file_id, tmp / "input.pdf")
            if target == "docx":
                out = await asyncio.to_thread(converters.pdf_to_docx, src, tmp / f"{stem}.docx")
                await cq.message.answer_document(FSInputFile(out, filename=f"{stem}.docx"))
            else:
                imgs = await asyncio.to_thread(converters.pdf_to_images, src, tmp / "pages")
                if len(imgs) <= 10:
                    if len(imgs) == 1:
                        await cq.message.answer_document(FSInputFile(imgs[0], filename=f"{stem}.jpg"))
                    else:
                        # Sifat yo'qolmasin deb fayl (document) sifatida yuboramiz
                        await cq.message.answer_media_group(
                            [InputMediaDocument(media=FSInputFile(p, filename=f"{stem}_{i}.jpg"))
                             for i, p in enumerate(imgs, 1)])
                else:
                    z = await asyncio.to_thread(converters.zip_files, imgs, tmp / f"{stem}_jpg.zip")
                    await cq.message.answer_document(
                        FSInputFile(z, filename=f"{stem}_jpg.zip"),
                        caption=f"{len(imgs)} ta sahifa ZIP arxivda")
        await cq.message.delete()
    except ValueError as e:
        await cq.message.edit_text(f"❌ {e}")
    except Exception:
        log.exception("PDF konvertatsiya xato")
        await cq.message.edit_text("❌ PDF ni o'girib bo'lmadi. Fayl parol bilan himoyalanmaganini tekshiring.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@dp.message()
async def fallback(message: Message):
    await message.answer("Menga rasm, Word yoki PDF fayl yuboring. Yordam: /help")


def make_bot() -> Bot:
    if not TOKEN:
        raise SystemExit("BOT_TOKEN topilmadi. .env fayl yarating yoki muhit o'zgaruvchisini o'rnating (README ga qarang).")
    return Bot(TOKEN, default=DefaultBotProperties(parse_mode="HTML"))


async def run_polling():
    """Oddiy rejim: kompyuter yoki VPS da ishlatish uchun."""
    bot = make_bot()
    await bot.delete_webhook(drop_pending_updates=False)  # webhook o'rnatilgan bo'lsa polling ishlamaydi
    log.info("Bot ishga tushdi (polling)")
    await dp.start_polling(bot)


def run_webhook():
    """Webhook rejimi: Render kabi uxlab qoladigan bepul hostinglar uchun."""
    from aiohttp import web
    from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

    bot = make_bot()
    secret = os.getenv("WEBHOOK_SECRET") or None
    # Tashqi manzil: WEBHOOK_URL yoki Render avtomatik beradigan RENDER_EXTERNAL_URL
    base_url = (os.getenv("WEBHOOK_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")

    async def on_startup(bot: Bot):
        if base_url:
            await bot.set_webhook(f"{base_url}/webhook", secret_token=secret,
                                  allowed_updates=["message", "callback_query"])
            log.info("Webhook o'rnatildi: %s/webhook", base_url)
        else:
            log.warning("WEBHOOK_URL berilmagan, webhook o'rnatilmadi")

    dp.startup.register(on_startup)
    app = web.Application()
    app.router.add_get("/health", lambda r: web.Response(text="ok"))
    SimpleRequestHandler(dispatcher=dp, bot=bot,
                         secret_token=secret).register(app, path="/webhook")
    setup_application(app, dp, bot=bot)
    port = int(os.getenv("PORT", "8080"))
    log.info("Bot ishga tushdi (webhook, port %s)", port)
    web.run_app(app, host="0.0.0.0", port=port, print=None)


if __name__ == "__main__":
    if os.getenv("MODE", "polling").lower() == "webhook":
        run_webhook()
    else:
        asyncio.run(run_polling())

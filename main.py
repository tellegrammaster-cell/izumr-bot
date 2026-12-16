import asyncio
import os
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery

from db import init_db, set_user_lang, get_user_lang
from keyboards import lang_kb, main_menu_kb
from texts import t
from vt_service import check_extension, scan_file, scan_url

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(t("ru", "choose_lang"), reply_markup=lang_kb())

@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(cb: CallbackQuery):
    lang = cb.data.split("_")[1]
    set_user_lang(cb.from_user.id, lang)
    await cb.message.edit_text(t(lang, "lang_saved"))
    await cb.message.answer(t(lang, "welcome"), reply_markup=main_menu_kb(lang))
    await cb.answer()

@dp.callback_query(F.data == "menu_av")
async def menu_av(cb: CallbackQuery):
    lang = get_user_lang(cb.from_user.id)
    await cb.message.answer(t(lang, "av_stub"))
    await cb.answer()

@dp.callback_query(F.data == "menu_file")
async def menu_file(cb: CallbackQuery):
    lang = get_user_lang(cb.from_user.id)
    await cb.message.answer(t(lang, "send_file"))
    await cb.answer()

@dp.callback_query(F.data == "menu_url")
async def menu_url(cb: CallbackQuery):
    lang = get_user_lang(cb.from_user.id)
    await cb.message.answer(t(lang, "send_url"))
    await cb.answer()

@dp.callback_query(F.data.startswith("menu_"))
async def menu_stub(cb: CallbackQuery):
    lang = get_user_lang(cb.from_user.id)
    await cb.message.answer(t(lang, "stub"))
    await cb.answer()

@dp.message(F.document)
async def handle_document(message: Message):
    lang = get_user_lang(message.from_user.id)
    doc = message.document
    fname = doc.file_name or "file"
    kind = check_extension(fname)

    if kind == "safe":
        await message.answer(t(lang, "file_safe_ignore"))
        return
    if kind == "double":
        await message.answer(t(lang, "file_double_block"))
        return
    if kind == "unknown":
        await message.answer(t(lang, "file_unknown"))
        return
    if doc.file_size and doc.file_size > 20 * 1024 * 1024:
        await message.answer(t(lang, "file_too_big"))
        return

    await message.answer(t(lang, "file_scanning"))
    file_obj = await bot.download(doc)
    data = file_obj.read()

    res = await scan_file(data, fname)
    if "error" in res:
        await message.answer(f"⚠️ {res['error']}")
        return
    if res.get("status") == "pending":
        await message.answer(f"⏳ {res['msg']}")
        return

    verdict = res["verdict"]
    stats_text = (
        f"🔴 Вредоносных: {res['malicious']}\n"
        f"🟡 Подозрительных: {res['suspicious']}\n"
        f"🟢 Безопасных: {res['harmless']}\n"
        f"⚪ Не определено: {res['undetected']}"
    )
    if verdict == "dangerous":
        await message.answer(t(lang, "file_dangerous") + "\n\n" + stats_text)
    elif verdict == "suspicious":
        await message.answer(t(lang, "file_suspicious") + "\n\n" + stats_text)
    else:
        await message.answer(t(lang, "file_clean") + "\n\n" + stats_text)

@dp.message(F.text.startswith("http://") | F.text.startswith("https://"))
async def handle_url(message: Message):
    lang = get_user_lang(message.from_user.id)
    url = message.text.strip()
    await message.answer(t(lang, "url_scanning"))
    res = await scan_url(url)
    if "error" in res:
        await message.answer(f"⚠️ {res['error']}")
        return
    if res.get("status") == "pending":
        await message.answer(f"⏳ {res['msg']}")
        return
    verdict = res["verdict"]
    stats_text = (
        f"🔴 Вредоносных: {res['malicious']}\n"
        f"🟡 Подозрительных: {res['suspicious']}\n"
        f"🟢 Безопасных: {res['harmless']}\n"
        f"⚪ Не определено: {res['undetected']}"
    )
    if verdict == "dangerous":
        await message.answer(t(lang, "url_dangerous") + "\n\n" + stats_text)
    elif verdict == "suspicious":
        await message.answer(t(lang, "url_suspicious") + "\n\n" + stats_text)
    else:
        await message.answer(t(lang, "url_clean") + "\n\n" + stats_text)

async def health(request):
    return web.Response(text="IZUMR OK")

async def start_web():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

async def main():
    init_db()
    asyncio.create_task(start_web())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

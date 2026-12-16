import asyncio
import os
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

from db import init_db, set_user_lang, get_user_lang
from keyboards import lang_kb
from texts import t
from vt_service import check_extension, scan_file, scan_url

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = "https://izumr-bot.onrender.com"

DRWEB_URL = "https://free.drweb.ru/download+cureit+free/"
KVRT_URL = "https://www.kaspersky.ru/downloads/free-virus-removal-tool"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

INDEX_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>ИЗУМР</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
  body {
    background: radial-gradient(circle at 50% 12%, #0b2a24 0%, #041310 55%, #010605 100%);
    color: #dff7ef; min-height: 100vh; padding: 20px 16px 32px;
  }
  .header { text-align: center; margin-bottom: 16px; }
  .title { font-size: 26px; font-weight: 800; letter-spacing: 3px; color: #56d6a5; text-shadow: 0 0 14px rgba(46, 190, 140, 0.35); }
  .gem { width: 110px; height: 110px; margin: 8px auto 10px; display: block; filter: drop-shadow(0 0 14px rgba(46, 190, 140, 0.45)); }
  .card {
    background: rgba(10, 30, 26, 0.88); border: 1px solid rgba(86, 214, 165, 0.2);
    border-radius: 18px; padding: 16px; margin-bottom: 14px; box-shadow: 0 8px 24px rgba(0,0,0,0.4);
  }
  .card h2 { font-size: 17px; color: #6ee0b4; margin-bottom: 10px; }
  .btn {
    display: block; width: 100%; text-align: center; padding: 14px; border-radius: 14px;
    background: linear-gradient(135deg, #1f9d71, #126b4d); color: #eafff7; font-weight: 700;
    text-decoration: none; border: 1px solid rgba(110, 224, 180, 0.35); font-size: 15px; margin-top: 8px; cursor: pointer;
  }
  .btn.secondary { background: rgba(86, 214, 165, 0.08); color: #9fe8cd; border: 1px solid rgba(86, 214, 165, 0.28); }
  input {
    width: 100%; padding: 12px 14px; border-radius: 12px; border: 1px solid rgba(86, 214, 165, 0.3);
    background: rgba(0,0,0,0.35); color: #fff; font-size: 14px; outline: none; margin-bottom: 8px;
  }
  .result { font-size: 14px; line-height: 1.5; margin-top: 10px; color: #c5f2e4; white-space: pre-line; }
  .muted { font-size: 12px; color: #83b8a6; margin-top: 8px; line-height: 1.4; }
</style>
</head>
<body>
  <div class="header">
    <svg class="gem" viewBox="0 0 200 160">
      <polygon points="40,20 160,20 190,65 100,150 10,65" fill="#0d4f38" stroke="#56d6a5" stroke-width="2"/>
      <polygon points="40,20 100,65 160,20" fill="#147a56"/>
      <polygon points="10,65 100,65 40,20" fill="#0b5e42"/>
      <polygon points="190,65 100,65 160,20" fill="#1b9469"/>
      <polygon points="10,65 100,150 100,65" fill="#084a34"/>
      <polygon points="190,65 100,150 100,65" fill="#0f6b4c"/>
      <polyline points="40,20 100,65 160,20 190,65 100,150 10,65 40,20" fill="none" stroke="#7ae3bb" stroke-width="1.5"/>
    </svg>
    <div class="title">ИЗУМР</div>
    <div class="muted" id="greet">Центр безопасности</div>
  </div>

  <div class="card">
    <h2>🔗 Проверить ссылку</h2>
    <input id="url" type="url" placeholder="https://example.com">
    <button class="btn" onclick="checkUrl()">Проверить в VirusTotal</button>
    <div class="result" id="res"></div>
  </div>

  <div class="card">
    <h2>🛡 Официальные антивирусы</h2>
    <a class="btn" href="https://free.drweb.ru/download+cureit+free/" target="_blank">Скачать Dr.Web CureIt!</a>
    <a class="btn secondary" href="https://www.kaspersky.ru/downloads/free-virus-removal-tool" target="_blank">Скачать Kaspersky KVRT</a>
    <div class="muted">Скачивайте только с официальных сайтов. Если вирус блокирует загрузку — скачайте на другом устройстве и перенесите через USB.</div>
  </div>

  <div class="card">
    <h2>🔍 Проверить файл</h2>
    <button class="btn secondary" onclick="openBot()">Отправить файл боту</button>
    <div class="muted">Файлы (exe, zip, js и др.) проверяются в чате с ботом @izumr_security_bot.</div>
  </div>

<script>
  const tg = window.Telegram.WebApp;
  tg.ready();
  tg.expand();
  try { tg.setHeaderColor('#041310'); } catch(e) {}
  const user = tg.initDataUnsafe && tg.initDataUnsafe.user;
  if (user && user.first_name) {
    document.getElementById('greet').textContent = 'Привет, ' + user.first_name + '! Твой центр безопасности';
  }
  function openBot() {
    tg.close();
  }
  async function checkUrl() {
    const url = document.getElementById('url').value.trim();
    const res = document.getElementById('res');
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      res.textContent = 'Введите ссылку, начинающуюся с http:// или https://';
      return;
    }
    res.textContent = '⏳ Проверяю в VirusTotal...';
    try {
      const r = await fetch('/api/check_url', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({url})
      });
      const data = await r.json();
      if (data.error) { res.textContent = '⚠️ ' + data.error; return; }
      if (data.status === 'pending') { res.textContent = '⏳ ' + data.msg; return; }
      const verdict = data.verdict === 'dangerous' ? '🚨 ОПАСНО' : (data.verdict === 'suspicious' ? '🟡 ПОДОЗРИТЕЛЬНО' : '✅ БЕЗОПАСНО');
      res.textContent = verdict + '\\n🔴 Вредоносных: ' + data.malicious + '\\n🟡 Подозрительных: ' + data.suspicious + '\\n🟢 Безопасных: ' + data.harmless + '\\n⚪ Не определено: ' + data.undetected;
    } catch(e) {
      res.textContent = '⚠️ Ошибка сети: ' + e.message;
    }
  }
</script>
</body>
</html>"""

def full_menu_kb(lang: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 Открыть ИЗУМР", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton(text=t(lang, "btn_file"), callback_data="menu_file")],
        [InlineKeyboardButton(text=t(lang, "btn_url"), callback_data="menu_url")],
        [InlineKeyboardButton(text=t(lang, "btn_osint"), callback_data="menu_osint")],
        [InlineKeyboardButton(text=t(lang, "btn_av"), callback_data="menu_av")],
        [InlineKeyboardButton(text=t(lang, "btn_games"), callback_data="menu_games")],
        [InlineKeyboardButton(text=t(lang, "btn_settings"), callback_data="menu_settings")]
    ])

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(t("ru", "choose_lang"), reply_markup=lang_kb())

@dp.message(Command("app"))
async def cmd_app(message: Message):
    await message.answer("💎 Нажми, чтобы открыть меню ИЗУМР:", reply_markup=InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Открыть ИЗУМР", web_app=WebAppInfo(url=WEBAPP_URL))]]
    ))

@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(cb: CallbackQuery):
    lang = cb.data.split("_")[1]
    set_user_lang(cb.from_user.id, lang)
    await cb.message.edit_text(t(lang, "lang_saved"))
    await cb.message.answer(t(lang, "welcome"), reply_markup=full_menu_kb(lang))
    await cb.answer()

@dp.callback_query(F.data == "menu_av")
async def menu_av(cb: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛡 Dr.Web CureIt!", url=DRWEB_URL)],
        [InlineKeyboardButton(text="🛡 Kaspersky KVRT", url=KVRT_URL)]
    ])
    await cb.message.answer(
        "🛡 Официальные антивирусы:\n"
        f"1) Dr.Web CureIt! — {DRWEB_URL}\n"
        f"2) Kaspersky KVRT — {KVRT_URL}\n\n"
        "Скачивайте только с официальных сайтов. Если вирус блокирует загрузку — используйте другое устройство и флешку.",
        reply_markup=kb
    )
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

async def index(request):
    return web.Response(text=INDEX_HTML, content_type="text/html")

async def health(request):
    return web.Response(text="IZUMR OK")

async def api_check_url(request):
    try:
        data = await request.json()
    except Exception:
        data = request.query
    url = (data.get("url") or "").strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return web.json_response({"error": "Некорректная ссылка"}, status=400)
    res = await scan_url(url)
    return web.json_response(res)

async def start_web():
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_post("/api/check_url", api_check_url)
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

import asyncio
import os
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

from db import (
    init_db, register_user, set_user_lang, get_user_lang,
    add_history, get_history_today
)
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
    background: radial-gradient(circle at 50% 10%, #0a2620 0%, #04120e 55%, #010504 100%);
    color: #e2fbf3; min-height: 100vh; padding: 18px 14px 34px;
  }
  .top { text-align: center; margin-bottom: 14px; }
  .gem { width: 86px; height: 86px; margin: 4px auto 6px; display: block; filter: drop-shadow(0 0 12px rgba(70, 200, 150, 0.45)); }
  .brand { font-size: 24px; font-weight: 800; letter-spacing: 3px; color: #5fdbb0; }
  .who { font-size: 12px; color: #8fc6b4; margin-top: 4px; }
  .card {
    background: rgba(11, 32, 26, 0.92); border: 1px solid rgba(95, 219, 176, 0.22);
    border-radius: 16px; padding: 14px; margin-bottom: 12px; box-shadow: 0 6px 20px rgba(0,0,0,0.35);
  }
  .card h2 { font-size: 16px; color: #74e3b9; margin-bottom: 10px; display: flex; align-items: center; gap: 6px; }
  .hint { font-size: 12px; color: #86b8a8; margin-bottom: 8px; line-height: 1.4; }
  input[type=url] {
    width: 100%; padding: 12px 13px; border-radius: 12px; border: 1px solid rgba(95, 219, 176, 0.3);
    background: rgba(0,0,0,0.35); color: #fff; font-size: 14px; outline: none; margin-bottom: 8px;
  }
  input[type=file] {
    width: 100%; margin-bottom: 8px; color: #cfece2; font-size: 13px;
  }
  .btn {
    display: block; width: 100%; text-align: center; padding: 13px; border-radius: 13px;
    background: linear-gradient(135deg, #1e956d, #12684c); color: #f0fff9; font-weight: 700;
    text-decoration: none; border: 1px solid rgba(115, 226, 184, 0.35); font-size: 14px; cursor: pointer;
  }
  .btn.secondary { background: rgba(95, 219, 176, 0.08); color: #a5ebd3; border: 1px solid rgba(95, 219, 176, 0.28); }
  .result { font-size: 13px; line-height: 1.5; margin-top: 10px; color: #c9f5e8; white-space: pre-line; }
  .hist-item { border-bottom: 1px dashed rgba(95,219,176,0.18); padding: 8px 0; font-size: 13px; }
  .hist-item:last-child { border-bottom: none; }
  .hist-type { color: #7fe0bd; font-weight: 700; }
  .hist-payload { color: #eafff7; word-break: break-all; }
  .hist-verdict { font-size: 12px; color: #9fd8c6; }
  .muted { font-size: 12px; color: #83b8a6; margin-top: 6px; line-height: 1.4; }
  .empty { font-size: 13px; color: #7fae9e; }
</style>
</head>
<body>
  <div class="top">
    <svg class="gem" viewBox="0 0 200 160">
      <polygon points="40,20 160,20 190,65 100,150 10,65" fill="#0d4f38" stroke="#5fdbb0" stroke-width="2"/>
      <polygon points="40,20 100,65 160,20" fill="#147a56"/>
      <polygon points="10,65 100,65 40,20" fill="#0b5e42"/>
      <polygon points="190,65 100,65 160,20" fill="#1b9469"/>
      <polygon points="10,65 100,150 100,65" fill="#084a34"/>
      <polygon points="190,65 100,150 100,65" fill="#0f6b4c"/>
      <polyline points="40,20 100,65 160,20 190,65 100,150 10,65 40,20" fill="none" stroke="#7ae3bb" stroke-width="1.5"/>
    </svg>
    <div class="brand">ИЗУМР</div>
    <div class="who" id="who">Загрузка профиля...</div>
  </div>

  <div class="card">
    <h2>🔗 Проверить ссылку</h2>
    <input id="url" type="url" placeholder="https://example.com">
    <button class="btn" onclick="checkUrl()">Проверить в VirusTotal</button>
    <div class="result" id="resUrl"></div>
  </div>

  <div class="card">
    <h2>📎 Проверить файл</h2>
    <div class="hint">Опасные форматы: exe, apk, zip, js, bat и др. Медиа (jpg, mp4) не проверяются.</div>
    <input id="file" type="file" accept=".exe,.apk,.msi,.bat,.cmd,.com,.scr,.dll,.js,.vbs,.ps1,.py,.sh,.docm,.xlsm,.pptm,.zip,.rar,.7z,.tar,.gz">
    <button class="btn" onclick="checkFile()">Проверить файл</button>
    <div class="result" id="resFile"></div>
  </div>

  <div class="card">
    <h2>🛡 Официальные антивирусы</h2>
    <a class="btn" href="https://free.drweb.ru/download+cureit+free/" target="_blank">Скачать Dr.Web CureIt!</a>
    <a class="btn secondary" style="margin-top:8px" href="https://www.kaspersky.ru/downloads/free-virus-removal-tool" target="_blank">Скачать Kaspersky KVRT</a>
    <div class="muted">Только официальные сайты. Если вирус блокирует загрузку — скачайте на другом устройстве и перенесите через USB.</div>
  </div>

  <div class="card">
    <h2>🕘 История за 24 часа</h2>
    <button class="btn secondary" onclick="loadHistory()">Обновить историю</button>
    <div id="hist" style="margin-top:10px"><div class="empty">Пока пусто.</div></div>
  </div>

<script>
  const tg = window.Telegram.WebApp;
  tg.ready(); tg.expand();
  try { tg.setHeaderColor('#04120e'); } catch(e) {}
  const user = (tg.initDataUnsafe && tg.initDataUnsafe.user) ? tg.initDataUnsafe.user : null;

  async function register() {
    if (!user) { document.getElementById('who').textContent = 'Откройте через Telegram'; return; }
    const name = (user.first_name || '') + (user.last_name ? ' ' + user.last_name : '');
    document.getElementById('who').textContent = 'ID ' + user.id + (user.username ? ' · @' + user.username : '') + (name ? ' · ' + name : '');
    try {
      await fetch('/api/register', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({user_id: user.id, username: user.username || null, first_name: name || null})
      });
    } catch(e) {}
  }

  async function loadHistory() {
    const box = document.getElementById('hist');
    if (!user) { box.innerHTML = '<div class="empty">Нужен Telegram-профиль.</div>'; return; }
    try {
      const r = await fetch('/api/history?user_id=' + user.id);
      const data = await r.json();
      if (!data.items || !data.items.length) {
        box.innerHTML = '<div class="empty">За последние 24 часа запросов нет.</div>';
        return;
      }
      box.innerHTML = data.items.map(it => {
        const icon = it.type === 'url' ? '🔗' : '📎';
        const v = it.verdict === 'dangerous' ? '🚨 опасно' : (it.verdict === 'suspicious' ? '🟡 подозрительно' : (it.verdict === 'clean' ? '✅ чисто' : (it.verdict || '—')));
        return '<div class="hist-item"><div><span class="hist-type">' + icon + ' ' + it.type + '</span> · <span class="hist-verdict">' + v + '</span></div><div class="hist-payload">' + escapeHtml(it.payload || '') + '</div><div class="hist-verdict">' + escapeHtml(it.created_at || '') + '</div></div>';
      }).join('');
    } catch(e) {
      box.innerHTML = '<div class="empty">Ошибка загрузки истории.</div>';
    }
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }

  function formatResult(data) {
    if (data.error) return '⚠️ ' + data.error;
    if (data.status === 'pending') return '⏳ ' + (data.msg || 'Анализ ещё идёт');
    const v = data.verdict === 'dangerous' ? '🚨 ОПАСНО' : (data.verdict === 'suspicious' ? '🟡 ПОДОЗРИТЕЛЬНО' : '✅ БЕЗОПАСНО');
    return v + '\\n🔴 Вредоносных: ' + data.malicious + '\\n🟡 Подозрительных: ' + data.suspicious + '\\n🟢 Безопасных: ' + data.harmless + '\\n⚪ Не определено: ' + data.undetected;
  }

  async function checkUrl() {
    const url = document.getElementById('url').value.trim();
    const out = document.getElementById('resUrl');
    if (!url.startsWith('http://') && !url.startsWith('https://')) { out.textContent = 'Введите ссылку с http:// или https://'; return; }
    out.textContent = '⏳ Проверяю в VirusTotal...';
    try {
      const r = await fetch('/api/check_url', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({url, user_id: user ? user.id : null})
      });
      const data = await r.json();
      out.textContent = formatResult(data);
      loadHistory();
    } catch(e) { out.textContent = '⚠️ Ошибка сети: ' + e.message; }
  }

  async function checkFile() {
    const inp = document.getElementById('file');
    const out = document.getElementById('resFile');
    if (!inp.files || !inp.files.length) { out.textContent = 'Выберите файл'; return; }
    const f = inp.files[0];
    if (f.size > 20 * 1024 * 1024) { out.textContent = '⚠️ Файл больше 20 МБ'; return; }
    const fd = new FormData();
    fd.append('user_id', user ? String(user.id) : '');
    fd.append('file', f, f.name);
    out.textContent = '⏳ Отправляю файл в VirusTotal...';
    try {
      const r = await fetch('/api/check_file', {method:'POST', body: fd});
      const data = await r.json();
      out.textContent = formatResult(data);
      loadHistory();
    } catch(e) { out.textContent = '⚠️ Ошибка сети: ' + e.message; }
  }

  register().then(loadHistory);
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
    register_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    await message.answer(t("ru", "choose_lang"), reply_markup=lang_kb())

@dp.message(Command("app"))
async def cmd_app(message: Message):
    register_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    await message.answer("💎 Нажми, чтобы открыть меню ИЗУМР:", reply_markup=InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Открыть ИЗУМР", web_app=WebAppInfo(url=WEBAPP_URL))]]
    ))

@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(cb: CallbackQuery):
    register_user(cb.from_user.id, cb.from_user.username, cb.from_user.first_name)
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
        "Только официальные сайты. Если вирус блокирует загрузку — используйте другое устройство и флешку.",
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
    register_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    lang = get_user_lang(message.from_user.id)
    doc = message.document
    fname = doc.file_name or "file"
    kind = check_extension(fname)

    if kind == "safe":
        await message.answer(t(lang, "file_safe_ignore"))
        return
    if kind == "double":
        add_history(message.from_user.id, "file", fname, "dangerous")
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
    add_history(message.from_user.id, "file", fname, verdict)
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
    register_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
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
    add_history(message.from_user.id, "url", url, verdict)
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

async def api_register(request):
    data = await request.json()
    uid = data.get("user_id")
    if uid:
        register_user(int(uid), data.get("username"), data.get("first_name"))
    return web.json_response({"ok": True})

async def api_check_url(request):
    try:
        data = await request.json()
    except Exception:
        data = request.query
    url = (data.get("url") or "").strip()
    uid = data.get("user_id")
    if not (url.startswith("http://") or url.startswith("https://")):
        return web.json_response({"error": "Некорректная ссылка"}, status=400)
    res = await scan_url(url)
    if uid and "verdict" in res:
        add_history(int(uid), "url", url, res["verdict"])
    return web.json_response(res)

async def api_check_file(request):
    reader = await request.multipart()
    uid = None
    filename = "file"
    file_bytes = None
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name == "user_id":
            try:
                uid = int((await part.text()).strip())
            except Exception:
                uid = None
        elif part.name == "file":
            filename = part.filename or "file"
            file_bytes = await part.read(decode=False)
    if not file_bytes:
        return web.json_response({"error": "Файл не получен"}, status=400)
    if len(file_bytes) > 20 * 1024 * 1024:
        return web.json_response({"error": "Файл больше 20 МБ"}, status=400)

    kind = check_extension(filename)
    if kind == "safe":
        return web.json_response({"error": "Медиафайлы не проверяются"})
    if kind == "double":
        if uid:
            add_history(uid, "file", filename, "dangerous")
        return web.json_response({"verdict": "dangerous", "malicious": 1, "suspicious": 0, "harmless": 0, "undetected": 0})
    if kind == "unknown":
        return web.json_response({"error": "Формат не в списке опасных"})

    res = await scan_file(file_bytes, filename)
    if uid and "verdict" in res:
        add_history(uid, "file", filename, res["verdict"])
    return web.json_response(res)

async def api_history(request):
    uid = request.query.get("user_id")
    if not uid:
        return web.json_response({"items": []})
    try:
        items = get_history_today(int(uid))
    except Exception:
        items = []
    return web.json_response({"items": items})

async def start_web():
    app = web.Application(client_max_size=25 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_post("/api/register", api_register)
    app.router.add_post("/api/check_url", api_check_url)
    app.router.add_post("/api/check_file", api_check_file)
    app.router.add_get("/api/history", api_history)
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

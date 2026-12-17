import asyncio
import os
import time
from urllib.parse import urlparse
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
)

from keyboards import lang_kb
from texts import t
from vt_service import check_extension, scan_file, scan_url
from db import (
    init_db, register_account, get_account,
    add_chat, get_chats, set_role, get_role, get_chat_roles,
    add_mod_case, get_mod_case, get_pending_cases, update_mod_case,
    add_blacklist, is_blacklisted
)

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
BOT_USERNAME = "izumr_security_bot"
WEBAPP_URL = "https://izumr-bot.onrender.com"

DRWEB_URL = "https://free.drweb.ru/download+cureit+free/"
KVRT_URL = "https://www.kaspersky.ru/downloads/free-virus-removal-tool"
INVITE_ADMIN_URL = f"https://t.me/{BOT_USERNAME}?startgroup=true&admin=delete_messages+ban_users+restrict_members"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

USER_LANGS = {}
ADMIN_CACHE = {}

def get_user_lang(user_id: int) -> str:
    return USER_LANGS.get(user_id, "ru")

def set_user_lang(user_id: int, lang: str):
    USER_LANGS[user_id] = lang

def member_status_str(st) -> str:
    return st.value if hasattr(st, "value") else str(st)

def is_trusted_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
        trusted = ("google.com", "youtube.com", "github.com", "t.me", "telegram.org", "wikipedia.org", "yandex.ru", "vk.com")
        return any(host == d or host.endswith("." + d) for d in trusted)
    except Exception:
        return False

async def is_chat_admin_cached(chat_id: int, user_id: int) -> bool:
    cache = ADMIN_CACHE.get(chat_id)
    if cache and (time.time() - cache["ts"] < 300):
        return user_id in cache["ids"]
    try:
        admins = await bot.get_chat_administrators(chat_id)
        ids = set()
        for a in admins:
            ids.add(a.user.id)
            st = member_status_str(a.status)
            if st == "creator":
                set_role(chat_id, a.user.id, "owner")
            elif st == "administrator":
                if get_role(chat_id, a.user.id) == "user":
                    set_role(chat_id, a.user.id, "admin")
        ADMIN_CACHE[chat_id] = {"ts": time.time(), "ids": ids}
        return user_id in ids
    except Exception:
        return False

async def check_mod(chat_id: int, tg_id: int) -> bool:
    role = get_role(chat_id, tg_id)
    if role in ("owner", "admin", "moderator"):
        return True
    if await is_chat_admin_cached(chat_id, tg_id):
        return True
    return False

async def check_owner(chat_id: int, tg_id: int) -> bool:
    if get_role(chat_id, tg_id) == "owner":
        return True
    try:
        m = await bot.get_chat_member(chat_id, tg_id)
        st = member_status_str(m.status)
        if st == "creator":
            set_role(chat_id, tg_id, "owner")
            return True
    except Exception:
        pass
    return False

async def is_mod_or_admin(chat_id: int, user_id: int) -> bool:
    role = get_role(chat_id, user_id)
    if role in ("owner", "admin", "moderator"):
        return True
    return await is_chat_admin_cached(chat_id, user_id)

def mod_card_kb(case_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Разрешить доступ", callback_data=f"mod_allow:{case_id}")],
        [InlineKeyboardButton(text="🚨 Удалить и забанить", callback_data=f"mod_ban:{case_id}")],
        [InlineKeyboardButton(text="🗑 Просто удалить", callback_data=f"mod_del:{case_id}")]
    ])

def mod_confirm_kb(action: str, case_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, подтверждаю", callback_data=f"mod_yes:{action}:{case_id}")],
        [InlineKeyboardButton(text="⬅️ Отмена", callback_data=f"mod_cancel:{case_id}")]
    ])

def card_text(title: str, detail: str, user_name: str, user_id: int, verdict: str):
    warn = ""
    if verdict == "big_file":
        warn = "⚠️ Файл больше 20 МБ — автоматическая проверка невозможна. Файл может быть опасен!\n"
    return (
        f"⚠️ <b>ИЗУМР: Обнаружена потенциальная угроза</b>\n\n"
        f"{title}\n"
        f"Отправитель: {user_name} (ID: {user_id})\n"
        f"{warn}{detail}\n\n"
        f"👮 Модератор, выберите действие:"
    )

async def send_mod_card(message: Message, title: str, detail: str, verdict: str):
    user_id = message.from_user.id if message.from_user else 0
    user_name = message.from_user.full_name if message.from_user else "неизвестно"
    content = title
    case_id = add_mod_case(message.chat.id, message.message_id, user_id, user_name, content, verdict)
    text = card_text(title, detail, user_name, user_id, verdict)
    try:
        await message.reply(text, reply_markup=mod_card_kb(case_id), parse_mode="HTML")
    except Exception:
        pass

async def apply_mod_action(case: dict, action: str, actor_id: int) -> str:
    chat_id = case["chat_id"]
    msg_id = case["message_id"]
    target_uid = case["user_id"]
    if action == "allow":
        update_mod_case(case["id"], "allowed")
        return "allowed"
    if action == "ban":
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass
        try:
            await bot.ban_chat_member(chat_id, target_uid)
        except Exception:
            pass
        add_blacklist(chat_id, target_uid, "mod_ban")
        update_mod_case(case["id"], "banned")
        try:
            await bot.send_message(chat_id, f"🚨 Сообщение удалено, пользователь {case['user_name']} (ID {target_uid}) забанен модератором (ID {actor_id}).")
        except Exception:
            pass
        return "banned"
    if action == "del":
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass
        update_mod_case(case["id"], "deleted")
        return "deleted"
    return "unknown"

async def process_group_doc(message: Message, fname: str):
    try:
        file_obj = await bot.download(message.document)
        data = file_obj.read()
        res = await scan_file(data, fname)
        if "error" in res or res.get("status") == "pending":
            return
        if res.get("verdict") in ("dangerous", "suspicious"):
            stats = f"🔴 Вредоносных: {res['malicious']}, 🟡 Подозрительных: {res['suspicious']}\n🟢 Безопасных: {res['harmless']}, ⚪ Не определено: {res['undetected']}"
            await send_mod_card(message, f"📎 Файл: {fname}", stats, res["verdict"])
    except Exception:
        pass

async def process_group_url(message: Message, url: str):
    try:
        res = await scan_url(url)
        if "error" in res or res.get("status") == "pending":
            return
        if res.get("verdict") in ("dangerous", "suspicious"):
            stats = f"🔗 Ссылка: {url}\n🔴 Вредоносных: {res['malicious']}, 🟡 Подозрительных: {res['suspicious']}"
            await send_mod_card(message, "🔗 Подозрительная ссылка", stats, res["verdict"])
    except Exception:
        pass

# ---------------- MINI APP HTML ----------------
INDEX_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>ИЗУМР</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; -webkit-tap-highlight-color: transparent; }
  body {
    background: radial-gradient(circle at 50% 8%, #0b2e25 0%, #041410 55%, #010504 100%);
    color: #e2fbf3; min-height: 100vh; padding: 18px 14px 40px; overflow-x: hidden;
  }
  @keyframes fadeInUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes floatGem { 0%,100% { transform: translateY(0) scale(1); } 50% { transform: translateY(-6px) scale(1.04); } }
  @keyframes glowPulse { 0%,100% { box-shadow: 0 0 8px rgba(95,219,176,0.18); } 50% { box-shadow: 0 0 20px rgba(95,219,176,0.45); } }
  @keyframes rippleAnim { to { transform: scale(4); opacity: 0; } }
  .top { position: relative; text-align: center; margin-bottom: 14px; animation: fadeInUp 0.5s ease both; }
  .music-btn {
    position: fixed; top: 12px; right: 12px; z-index: 50;
    background: rgba(10,35,28,0.9); color: #9ef2d2; border: 1px solid rgba(95,219,176,0.35);
    border-radius: 12px; padding: 8px 11px; font-size: 13px; cursor: pointer;
    transition: transform 0.15s ease, box-shadow 0.2s ease, background 0.2s;
  }
  .music-btn:hover { box-shadow: 0 0 12px rgba(95,219,176,0.4); }
  .music-btn:active { transform: scale(0.93); }
  .gem { width: 78px; height: 78px; margin: 4px auto 6px; display: block; filter: drop-shadow(0 0 12px rgba(70,200,150,0.45)); animation: floatGem 4s ease-in-out infinite; }
  .brand { font-size: 24px; font-weight: 800; letter-spacing: 3px; color: #5fdbb0; }
  .who { font-size: 12px; color: #8fc6b4; margin-top: 4px; }
  .tabs { display: flex; gap: 8px; margin-bottom: 14px; animation: fadeInUp 0.55s ease both; }
  .tab {
    flex: 1; text-align: center; padding: 10px 6px; border-radius: 12px;
    background: rgba(11,32,26,0.85); border: 1px solid rgba(95,219,176,0.22);
    color: #9fd8c6; font-size: 12px; font-weight: 600; cursor: pointer;
    transition: transform 0.15s ease, background 0.2s, box-shadow 0.2s, color 0.2s;
    position: relative; overflow: hidden;
  }
  .tab:hover { transform: translateY(-1px); box-shadow: 0 0 12px rgba(95,219,176,0.25); }
  .tab:active { transform: scale(0.97); }
  .tab.active { background: linear-gradient(135deg,#1e956d,#12684c); color: #f0fff9; border-color: rgba(115,226,184,0.5); animation: glowPulse 2.6s ease-in-out infinite; }
  .card {
    background: rgba(11,32,26,0.92); border: 1px solid rgba(95,219,176,0.22);
    border-radius: 16px; padding: 14px; margin-bottom: 12px; box-shadow: 0 6px 20px rgba(0,0,0,0.35);
    animation: fadeInUp 0.5s ease both; transition: border-color 0.25s ease, box-shadow 0.25s ease;
  }
  .card:hover { border-color: rgba(95,219,176,0.45); box-shadow: 0 8px 26px rgba(0,0,0,0.45), 0 0 14px rgba(95,219,176,0.12); }
  .card h2 { font-size: 16px; color: #74e3b9; margin-bottom: 10px; }
  .hint { font-size: 12px; color: #86b8a8; margin-bottom: 8px; line-height: 1.4; }
  input[type=url], input[type=email], input[type=password], input[type=text], input[type=number], select {
    width: 100%; padding: 12px 13px; border-radius: 12px; border: 1px solid rgba(95,219,176,0.3);
    background: rgba(0,0,0,0.35); color: #fff; font-size: 14px; outline: none; margin-bottom: 8px;
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  input:focus, select:focus { border-color: #5fdbb0; box-shadow: 0 0 0 2px rgba(95,219,176,0.18); }
  input[type=file] { width: 100%; margin-bottom: 8px; color: #cfece2; font-size: 13px; }
  .btn {
    position: relative; overflow: hidden; display: block; width: 100%; text-align: center;
    padding: 13px; border-radius: 13px; background: linear-gradient(135deg,#1e956d,#12684c);
    color: #f0fff9; font-weight: 700; text-decoration: none; border: 1px solid rgba(115,226,184,0.35);
    font-size: 14px; cursor: pointer; transition: transform 0.15s ease, box-shadow 0.25s ease, filter 0.2s ease;
  }
  .btn:hover { filter: brightness(1.1); transform: translateY(-2px) scale(1.01); box-shadow: 0 0 18px rgba(95,219,176,0.45); }
  .btn:active { transform: scale(0.95); filter: brightness(0.95); }
  .btn.secondary { background: rgba(95,219,176,0.08); color: #a5ebd3; border: 1px solid rgba(95,219,176,0.28); }
  .btn.small { padding: 9px 10px; font-size: 12px; border-radius: 10px; }
  .btn.danger { background: linear-gradient(135deg,#b33a3a,#7a1f1f); border-color: rgba(255,140,140,0.4); color:#fff; }
  .btn.warn { background: linear-gradient(135deg,#b38a2e,#7a5a17); border-color: rgba(255,220,140,0.4); color:#fff; }
  .ripple { position: absolute; border-radius: 50%; transform: scale(0); background: rgba(255,255,255,0.35); pointer-events: none; animation: rippleAnim 0.55s linear; }
  .result { font-size: 13px; line-height: 1.5; margin-top: 10px; color: #c9f5e8; white-space: pre-line; }
  .muted { font-size: 12px; color: #83b8a6; margin-top: 6px; line-height: 1.4; }
  .hidden { display: none; }
  .acc-info { font-size: 14px; line-height: 1.6; color: #d8fff2; }
  .acc-badge { display: inline-block; padding: 4px 10px; border-radius: 999px; background: rgba(95,219,176,0.15); color: #7ef0c7; font-size: 12px; margin-bottom: 8px; border: 1px solid rgba(95,219,176,0.3); }
  .site-footer { margin-top: 26px; padding-top: 18px; border-top: 1px solid rgba(95,219,176,0.15); text-align: center; animation: fadeInUp 0.6s ease both; }
  .footer-links { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px 14px; margin-bottom: 12px; }
  .footer-links a { color: #b9e8d7; text-decoration: none; font-size: 12px; font-weight: 600; transition: color 0.2s, text-shadow 0.2s; }
  .footer-links a:hover { color: #5fdbb0; text-shadow: 0 0 8px rgba(95,219,176,0.4); }
  .footer-copy { font-size: 11px; color: #6d9e8d; line-height: 1.5; }
  .footer-brand { color: #5fdbb0; font-weight: 700; }
  .chat-btn-row { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .role-badge { display: inline-block; padding: 2px 8px; border-radius: 8px; font-size: 11px; margin-left: 6px; background: rgba(95,219,176,0.18); color:#9ef2d2; }
  .case-item { border: 1px solid rgba(95,219,176,0.2); border-radius: 12px; padding: 10px; margin-bottom: 10px; background: rgba(0,0,0,0.2); }
  .case-title { font-size: 14px; font-weight: 700; color: #ffd7a1; word-break: break-all; }
  .case-meta { font-size: 12px; color: #9fd8c6; margin: 4px 0 8px; }
  .case-actions { display: flex; flex-direction: column; gap: 6px; }
  .roles-list { font-size: 12px; color: #bfeee0; line-height: 1.5; margin-top: 8px; }
</style>
</head>
<body>
  <button class="music-btn" id="musicBtn" onclick="toggleMusic()">🔇 Музыка</button>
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
    <div class="who" id="who">Центр безопасности</div>
  </div>

  <div class="tabs">
    <div class="tab active" id="tabMain" onclick="showTab('main')">🛡 Защита</div>
    <div class="tab" id="tabAcc" onclick="showTab('account')">👤 Аккаунт</div>
    <div class="tab" id="tabMod" onclick="showTab('mod')">🛡 Модератор</div>
  </div>

  <div id="sectionMain">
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
  </div>

  <div id="sectionAccount" class="hidden">
    <div class="card">
      <h2>👤 Аккаунт ИЗУМР</h2>
      <div id="accView" class="hidden">
        <div class="acc-badge">Аккаунт активен</div>
        <div class="acc-info" id="accInfo"></div>
        <button class="btn secondary" style="margin-top:10px" onclick="showRegForm()">Изменить данные</button>
      </div>
      <div id="accForm">
        <div class="hint">Придумайте данные для входа в личный кабинет ИЗУМР.</div>
        <input id="regUsername" type="text" placeholder="Имя пользователя">
        <input id="regEmail" type="email" placeholder="Email">
        <input id="regPassword" type="password" placeholder="Пароль (мин. 4 символа)">
        <button class="btn" onclick="doRegister()">Зарегистрироваться</button>
        <div class="result" id="regRes"></div>
      </div>
    </div>
  </div>

  <div id="sectionMod" class="hidden">
    <div class="card">
      <h2>🛡 Панель модератора</h2>
      <div class="hint" id="modHint">Загрузка...</div>
      <div id="modChats" class="chat-btn-row"></div>
      <div id="modCases"></div>
      <div id="modRolesBox" class="hidden" style="margin-top:12px;border-top:1px dashed rgba(95,219,176,0.25);padding-top:10px;">
        <div class="hint">Управление ролями ИЗУМР (для владельца чата). Введите ID пользователя (узнать можно через @userinfobot) и выберите роль:</div>
        <input id="roleTargetId" type="text" placeholder="ID пользователя (число)">
        <select id="roleSelect">
          <option value="moderator">Модератор</option>
          <option value="admin">Админ</option>
          <option value="user">Пользователь</option>
        </select>
        <button class="btn small" onclick="assignRole()">Назначить роль</button>
        <div id="rolesList" class="roles-list"></div>
      </div>
    </div>
  </div>

  <div class="card" style="margin-top:18px">
    <h2>🛡 Защита чатов и групп</h2>
    <div class="hint">Добавьте ИЗУМР администратором в ваш чат — он будет проверять файлы и ссылки, предупреждать о больших файлах (>20 МБ) и присылать карточки модератору.</div>
    <a class="btn" href="https://t.me/izumr_security_bot?startgroup=true&admin=delete_messages+ban_users+restrict_members" target="_blank">➕ Добавить ИЗУМР в чат модератором</a>
  </div>

  <div class="site-footer">
    <div class="footer-links">
      <a href="https://t.me/izumr_security_bot" target="_blank">Условия использования</a>
      <a href="https://t.me/izumr_security_bot" target="_blank">Политика конфиденциальности</a>
      <a href="https://t.me/izumr_security_bot" target="_blank">Правила модерации</a>
      <a href="https://t.me/izumr_security_bot" target="_blank">Служба поддержки</a>
    </div>
    <div class="footer-copy">© 2025–2026 <span class="footer-brand">ИЗУМР</span> · Центр безопасности Telegram</div>
  </div>

<script>
  const tg = window.Telegram.WebApp;
  tg.ready(); tg.expand();
  try { tg.setHeaderColor('#041410'); } catch(e) {}

  const tgUser = (tg.initDataUnsafe && tg.initDataUnsafe.user) ? tg.initDataUnsafe.user : null;
  let tgId = tgUser ? tgUser.id : null;
  if (!tgId) {
    let localId = localStorage.getItem('izumr_tg_id');
    if (!localId) {
      localId = String(Math.floor(100000000 + Math.random() * 899999999));
      localStorage.setItem('izumr_tg_id', localId);
    }
    tgId = parseInt(localId, 10);
  }
  if (tgUser && tgUser.first_name) {
    document.getElementById('who').textContent = 'Привет, ' + tgUser.first_name + '! Твой центр безопасности';
    document.getElementById('regUsername').value = tgUser.username || tgUser.first_name || '';
  }

  let audioCtx = null, musicTimer = null, musicPlaying = false, activeMusicNodes = [];

  function ensureAudio() {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    return audioCtx;
  }
  function playClickSound() {
    try {
      const ctx = ensureAudio(), now = ctx.currentTime;
      const osc = ctx.createOscillator(), gain = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(920, now);
      osc.frequency.exponentialRampToValueAtTime(420, now + 0.07);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.08);
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(now); osc.stop(now + 0.09);
    } catch(e) {}
    try { if (tg.HapticFeedback) tg.HapticFeedback.impactOccurred('light'); } catch(e) {}
  }
  function createRipple(ev, el) {
    const rect = el.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height);
    const ripple = document.createElement('span');
    ripple.className = 'ripple';
    const x = (ev.clientX || rect.left + rect.width/2) - rect.left - size/2;
    const y = (ev.clientY || rect.top + rect.height/2) - rect.top - size/2;
    ripple.style.width = ripple.style.height = size + 'px';
    ripple.style.left = x + 'px'; ripple.style.top = y + 'px';
    el.appendChild(ripple);
    setTimeout(() => ripple.remove(), 600);
  }
  document.addEventListener('pointerdown', (ev) => {
    const target = ev.target.closest('.btn, .tab, button');
    if (!target) return;
    playClickSound();
    createRipple(ev, target);
  });

  function showTab(tab) {
    const secs = {main: 'sectionMain', account: 'sectionAccount', mod: 'sectionMod'};
    const tabs = {main: 'tabMain', account: 'tabAcc', mod: 'tabMod'};
    for (const k in secs) {
      document.getElementById(secs[k]).classList.toggle('hidden', k !== tab);
      document.getElementById(tabs[k]).classList.toggle('active', k === tab);
    }
    if (tab === 'account') loadAccount();
    if (tab === 'mod') loadModPanel();
  }

  async function loadAccount() {
    try {
      const r = await fetch('/api/account?tg_id=' + encodeURIComponent(tgId));
      const data = await r.json();
      if (data && data.account) {
        document.getElementById('accView').classList.remove('hidden');
        document.getElementById('accForm').classList.add('hidden');
        const a = data.account;
        document.getElementById('accInfo').innerHTML =
          '<b>ID:</b> ' + tgId + '<br><b>Имя:</b> ' + escapeHtml(a.username || '—') +
          '<br><b>Email:</b> ' + escapeHtml(a.email || '—') + '<br><b>Создан:</b> ' + escapeHtml(a.created_at || '—');
      } else {
        document.getElementById('accView').classList.add('hidden');
        document.getElementById('accForm').classList.remove('hidden');
      }
    } catch(e) {}
  }
  function showRegForm() {
    document.getElementById('accView').classList.add('hidden');
    document.getElementById('accForm').classList.remove('hidden');
  }
  async function doRegister() {
    const username = document.getElementById('regUsername').value.trim();
    const email = document.getElementById('regEmail').value.trim();
    const password = document.getElementById('regPassword').value;
    const out = document.getElementById('regRes');
    if (!username || !email || password.length < 4) { out.textContent = '⚠️ Заполните имя, email и пароль (от 4 символов)'; return; }
    out.textContent = '⏳ Сохраняю...';
    try {
      const r = await fetch('/api/register', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({tg_id: tgId, username, email, password})});
      const data = await r.json();
      if (!data.ok) { out.textContent = '⚠️ ' + (data.error || 'Ошибка регистрации'); return; }
      out.textContent = '✅ Аккаунт сохранён!';
      loadAccount();
    } catch(e) { out.textContent = '⚠️ Ошибка сети: ' + e.message; }
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  function setResult(id, text) {
    const el = document.getElementById(id);
    el.textContent = text;
  }
  function formatResult(data) {
    if (data.error) return '⚠️ ' + data.error;
    if (data.status === 'pending') return '⏳ ' + (data.msg || 'Анализ ещё идёт');
    const v = data.verdict === 'dangerous' ? '🚨 ОПАСНО' : (data.verdict === 'suspicious' ? '🟡 ПОДОЗРИТЕЛЬНО' : '✅ БЕЗОПАСНО');
    return v + '\n🔴 Вредоносных: ' + data.malicious + '\n🟡 Подозрительных: ' + data.suspicious + '\n🟢 Безопасных: ' + data.harmless + '\n⚪ Не определено: ' + data.undetected;
  }
  async function checkUrl() {
    const url = document.getElementById('url').value.trim();
    if (!url.startsWith('http://') && !url.startsWith('https://')) { setResult('resUrl', 'Введите ссылку с http:// или https://'); return; }
    setResult('resUrl', '⏳ Проверяю в VirusTotal...');
    try {
      const r = await fetch('/api/check_url', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({url})});
      const data = await r.json();
      setResult('resUrl', formatResult(data));
    } catch(e) { setResult('resUrl', '⚠️ Ошибка сети: ' + e.message); }
  }
  async function checkFile() {
    const inp = document.getElementById('file');
    if (!inp.files || !inp.files.length) { setResult('resFile', 'Выберите файл'); return; }
    const f = inp.files[0];
    if (f.size > 20 * 1024 * 1024) { setResult('resFile', '⚠️ Файл больше 20 МБ'); return; }
    const fd = new FormData(); fd.append('file', f, f.name);
    setResult('resFile', '⏳ Отправляю файл в VirusTotal...');
    try {
      const r = await fetch('/api/check_file', {method:'POST', body: fd});
      const data = await r.json();
      setResult('resFile', formatResult(data));
    } catch(e) { setResult('resFile', '⚠️ Ошибка сети: ' + e.message); }
  }

  // Модератор
  let currentModChat = null;
  async function loadModPanel(chatId) {
    const hint = document.getElementById('modHint');
    hint.textContent = 'Загрузка...';
    try {
      const url = '/api/mod_panel?tg_id=' + encodeURIComponent(tgId) + (chatId ? '&chat_id=' + encodeURIComponent(chatId) : '');
      const r = await fetch(url);
      const data = await r.json();
      if (!data.ok || !data.chats || !data.chats.length) {
        hint.textContent = 'Вы пока не назначены модератором ни в одном чате с ИЗУМР. Добавьте бота в группу и назначьте роль.';
        document.getElementById('modChats').innerHTML = '';
        document.getElementById('modCases').innerHTML = '';
        document.getElementById('modRolesBox').classList.add('hidden');
        return;
      }
      hint.textContent = 'Выберите чат и обработайте заявки:';
      currentModChat = data.selected_chat;
      const chatsBox = document.getElementById('modChats');
      chatsBox.innerHTML = data.chats.map(c => {
        const active = c.chat_id === data.selected_chat ? '' : 'secondary';
        const roleLabel = {owner:'Владелец', admin:'Админ', moderator:'Модератор'}[c.role] || c.role;
        return '<button class="btn small ' + active + '" onclick="loadModPanel(' + c.chat_id + ')">' + escapeHtml(c.title) + ' <span class="role-badge">' + roleLabel + '</span></button>';
      }).join('');
      const casesBox = document.getElementById('modCases');
      if (!data.cases || !data.cases.length) {
        casesBox.innerHTML = '<div class="hint">Ожидающих заявок нет.</div>';
      } else {
        casesBox.innerHTML = data.cases.map(c => {
          const verdict = c.verdict === 'dangerous' ? '🚨 Опасно' : (c.verdict === 'suspicious' ? '🟡 Подозрительно' : (c.verdict === 'big_file' ? '⚠️ >20 МБ' : c.verdict));
          return '<div class="case-item">' +
            '<div class="case-title">' + escapeHtml(c.content) + '</div>' +
            '<div class="case-meta">От: ' + escapeHtml(c.user_name) + ' (ID ' + c.user_id + ') · ' + verdict + '</div>' +
            '<div class="case-actions">' +
            '<button class="btn small" onclick="modAction(' + c.id + ',\'allow\')">✅ Разрешить доступ</button>' +
            '<button class="btn small danger" onclick="modAction(' + c.id + ',\'ban\')">🚨 Удалить и забанить</button>' +
            '<button class="btn small warn" onclick="modAction(' + c.id + ',\'del\')">🗑 Удалить</button>' +
            '</div></div>';
        }).join('');
      }
      const rolesBox = document.getElementById('modRolesBox');
      if (data.current_role === 'owner') {
        rolesBox.classList.remove('hidden');
        const rl = document.getElementById('rolesList');
        if (data.roles && data.roles.length) {
          rl.innerHTML = 'Текущие роли:<br>' + data.roles.map(x => 'ID ' + x.user_id + ' — ' + x.role).join('<br>');
        } else {
          rl.innerHTML = 'Роли в ИЗУМР ещё не назначались.';
        }
      } else {
        rolesBox.classList.add('hidden');
      }
    } catch(e) {
      hint.textContent = 'Ошибка загрузки панели: ' + e.message;
    }
  }
  function askConfirm(text, cb) {
    if (tg.showConfirm) {
      tg.showConfirm(text, (ok) => { if (ok) cb(); });
    } else if (confirm(text)) cb();
  }
  function modAction(caseId, action) {
    askConfirm('Вы уверены?', async () => {
      try {
        const r = await fetch('/api/mod_action', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({tg_id: tgId, case_id: caseId, action})});
        const data = await r.json();
        if (!data.ok) alert('⚠️ ' + (data.error || 'Ошибка'));
        loadModPanel(currentModChat);
      } catch(e) { alert('Ошибка сети: ' + e.message); }
    });
  }
  async function assignRole() {
    const target = document.getElementById('roleTargetId').value.trim();
    const role = document.getElementById('roleSelect').value;
    if (!target || isNaN(Number(target))) { alert('Введите числовой ID пользователя'); return; }
    try {
      const r = await fetch('/api/set_role', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({tg_id: tgId, chat_id: currentModChat, target_id: Number(target), role})});
      const data = await r.json();
      if (!data.ok) { alert('⚠️ ' + (data.error || 'Ошибка')); return; }
      alert('✅ Роль назначена');
      loadModPanel(currentModChat);
    } catch(e) { alert('Ошибка сети: ' + e.message); }
  }

  function playMusicNote(ctx, freq, startTime, duration, gainVal) {
    const osc = ctx.createOscillator(), gain = ctx.createGain(), filter = ctx.createBiquadFilter();
    osc.type = 'sine'; osc.frequency.value = freq;
    filter.type = 'lowpass'; filter.frequency.value = 900;
    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.exponentialRampToValueAtTime(gainVal, startTime + 1.2);
    gain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);
    osc.connect(filter); filter.connect(gain); gain.connect(ctx.destination);
    activeMusicNodes.push(osc);
    osc.onended = () => { activeMusicNodes = activeMusicNodes.filter(n => n !== osc); };
    osc.start(startTime); osc.stop(startTime + duration + 0.2);
  }
  function scheduleAmbient() {
    if (!audioCtx || !musicPlaying) return;
    const now = audioCtx.currentTime;
    const notes = [220.0, 261.63, 329.63, 392.0, 440.0, 523.25];
    const base = notes[Math.floor(Math.random() * notes.length)];
    playMusicNote(audioCtx, base, now, 6, 0.035);
    playMusicNote(audioCtx, base * 1.5, now + 2.5, 6, 0.022);
    playMusicNote(audioCtx, base * 0.75, now + 4.5, 7, 0.025);
  }
  function stopMusic() {
    musicPlaying = false;
    if (musicTimer) { clearInterval(musicTimer); musicTimer = null; }
    activeMusicNodes.forEach(osc => { try { osc.stop(); osc.disconnect(); } catch(e) {} });
    activeMusicNodes = [];
    document.getElementById('musicBtn').textContent = '🔇 Музыка';
  }
  function toggleMusic() {
    if (!musicPlaying) {
      ensureAudio(); musicPlaying = true;
      document.getElementById('musicBtn').textContent = '🔊 Музыка';
      scheduleAmbient(); musicTimer = setInterval(scheduleAmbient, 7000);
    } else stopMusic();
  }

  if (location.search.includes('mod=1')) showTab('mod');
</script>
</body>
</html>"""

# ---------------- BOT HANDLERS ----------------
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

@dp.my_chat_member()
async def on_my_chat_member(event):
    try:
        st = member_status_str(event.new_chat_member.status)
        if st in ("administrator", "member", "creator"):
            add_chat(event.chat.id, event.chat.title or str(event.chat.id), event.from_user.id if event.from_user else 0)
            if event.from_user:
                try:
                    m = await bot.get_chat_member(event.chat.id, event.from_user.id)
                    mst = member_status_str(m.status)
                    if mst == "creator":
                        set_role(event.chat.id, event.from_user.id, "owner")
                    elif mst == "administrator":
                        if get_role(event.chat.id, event.from_user.id) == "user":
                            set_role(event.chat.id, event.from_user.id, "admin")
                except Exception:
                    pass
    except Exception:
        pass

@dp.message(F.new_chat_members)
async def on_new_chat_members(message: Message):
    if message.chat.type in ("group", "supergroup"):
        add_chat(message.chat.id, message.chat.title or str(message.chat.id))
        for member in message.new_chat_members:
            if member.is_bot:
                continue
            if is_blacklisted(message.chat.id, member.id):
                try:
                    await bot.ban_chat_member(message.chat.id, member.id)
                    await message.answer(f"🚨 Пользователь {member.full_name} (ID {member.id}) в чёрном списке ИЗУМР и был забанен.")
                except Exception:
                    pass

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(t("ru", "choose_lang"), reply_markup=lang_kb())

@dp.message(Command("app"))
async def cmd_app(message: Message):
    await message.answer("💎 Нажми, чтобы открыть меню ИЗУМР:", reply_markup=InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Открыть ИЗУМР", web_app=WebAppInfo(url=WEBAPP_URL))]]
    ))

@dp.message(Command("add"))
async def cmd_add_group(message: Message):
    await message.answer(
        "🛡 Чтобы сделать ИЗУМР модератором, нажми кнопку ниже и выбери свой чат:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить ИЗУМР в чат", url=INVITE_ADMIN_URL)]
        ])
    )

@dp.message(Command("mod"))
async def cmd_mod(message: Message):
    if message.chat.type in ("group", "supergroup"):
        await message.answer(
            "🛡 Панель модератора находится в личном чате с ботом: откройте @izumr_security_bot, нажмите кнопку «Открыть ИЗУМР» и выберите вкладку «Модератор».",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Открыть ИЗУМР", url=f"https://t.me/{BOT_USERNAME}")]
            ])
        )
    else:
        await message.answer(
            "🛡 Откройте панель модератора:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Открыть панель модератора", web_app=WebAppInfo(url=WEBAPP_URL + "?mod=1"))]
            ])
        )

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

@dp.callback_query(F.data.startswith("mod_"))
async def mod_callback(cb: CallbackQuery):
    parts = cb.data.split(":")
    act = parts[0]
    if act in ("mod_allow", "mod_ban", "mod_del"):
        case_id = int(parts[1])
        case = get_mod_case(case_id)
        if not case or case["status"] != "pending":
            await cb.answer("Заявка уже обработана", show_alert=True)
            return
        if not await check_mod(case["chat_id"], cb.from_user.id):
            await cb.answer("Только администратор/модератор чата может решать!", show_alert=True)
            return
        ask = {
            "mod_allow": "Вы уверены, что хотите РАЗРЕШИТЬ доступ этому файлу/ссылке?",
            "mod_ban": "Вы уверены, что хотите УДАЛИТЬ сообщение и ЗАБАНИТЬ отправителя?",
            "mod_del": "Вы уверены, что хотите просто УДАЛИТЬ сообщение?"
        }[act]
        short_act = act.replace("mod_", "")
        await cb.message.edit_text(ask, reply_markup=mod_confirm_kb(short_act, case_id))
        await cb.answer()
        return

    if act == "mod_cancel":
        case_id = int(parts[1])
        case = get_mod_case(case_id)
        if case and case["status"] == "pending":
            text = card_text(case["content"], f"Вердикт: {case['verdict']}", case["user_name"], case["user_id"], case["verdict"])
            await cb.message.edit_text(text, reply_markup=mod_card_kb(case_id), parse_mode="HTML")
        await cb.answer()
        return

    if act == "mod_yes":
        short_act = parts[1]
        case_id = int(parts[2])
        case = get_mod_case(case_id)
        if not case or case["status"] != "pending":
            await cb.answer("Заявка уже обработана", show_alert=True)
            return
        if not await check_mod(case["chat_id"], cb.from_user.id):
            await cb.answer("Только администратор/модератор чата может решать!", show_alert=True)
            return
        result = await apply_mod_action(case, short_act, cb.from_user.id)
        if result == "allowed":
            await cb.message.edit_text(f"✅ Модератор {cb.from_user.full_name} разрешил доступ. Файл/ссылка оставлены в чате.")
            await cb.answer("Разрешено")
        elif result == "banned":
            await cb.message.edit_text(f"🚨 Сообщение удалено, пользователь {case['user_name']} (ID {case['user_id']}) забанен модератором {cb.from_user.full_name}.")
            await cb.answer("Удалено и забанено")
        else:
            await cb.message.edit_text(f"🗑 Сообщение удалено модератором {cb.from_user.full_name}.")
            await cb.answer("Удалено")
        return

@dp.message(F.document)
async def handle_document(message: Message):
    if message.chat.type in ("group", "supergroup"):
        if not message.from_user or message.from_user.is_bot:
            return
        add_chat(message.chat.id, message.chat.title or str(message.chat.id))
        uid = message.from_user.id
        if is_blacklisted(message.chat.id, uid):
            try:
                await bot.delete_message(message.chat.id, message.message_id)
                await bot.ban_chat_member(message.chat.id, uid)
            except Exception:
                pass
            return
        if await is_mod_or_admin(message.chat.id, uid):
            return
        pending = get_pending_cases(message.chat.id)
        if sum(1 for c in pending if c["user_id"] == uid) >= 2:
            return
        doc = message.document
        fname = doc.file_name or "file"
        kind = check_extension(fname)
        if kind == "safe":
            return
        if kind == "double":
            await send_mod_card(message, f"📎 Двойное расширение: {fname}", "🚨 Попытка маскировки вируса!", "dangerous")
            return
        if kind == "unknown":
            return
        if doc.file_size and doc.file_size > 20 * 1024 * 1024:
            await send_mod_card(message, f"📎 Файл: {fname}", "Размер больше 20 МБ — автоматическая проверка невозможна.", "big_file")
            return
        asyncio.create_task(process_group_doc(message, fname))
        return

    # private
    lang = get_user_lang(message.from_user.id)
    doc = message.document
    fname = doc.file_name or "file"
    kind = check_extension(fname)
    if kind == "safe":
        await message.answer(t(lang, "file_safe_ignore")); return
    if kind == "double":
        await message.answer(t(lang, "file_double_block")); return
    if kind == "unknown":
        await message.answer(t(lang, "file_unknown")); return
    if doc.file_size and doc.file_size > 20 * 1024 * 1024:
        await message.answer(t(lang, "file_too_big")); return
    await message.answer(t(lang, "file_scanning"))
    file_obj = await bot.download(doc)
    data = file_obj.read()
    res = await scan_file(data, fname)
    if "error" in res:
        await message.answer(f"⚠️ {res['error']}"); return
    if res.get("status") == "pending":
        await message.answer(f"⏳ {res['msg']}"); return
    verdict = res["verdict"]
    stats_text = f"🔴 Вредоносных: {res['malicious']}\n🟡 Подозрительных: {res['suspicious']}\n🟢 Безопасных: {res['harmless']}\n⚪ Не определено: {res['undetected']}"
    if verdict == "dangerous":
        await message.answer(t(lang, "file_dangerous") + "\n\n" + stats_text)
    elif verdict == "suspicious":
        await message.answer(t(lang, "file_suspicious") + "\n\n" + stats_text)
    else:
        await message.answer(t(lang, "file_clean") + "\n\n" + stats_text)

@dp.message(F.text.startswith("http://") | F.text.startswith("https://"))
async def handle_url(message: Message):
    url = message.text.strip()
    if message.chat.type in ("group", "supergroup"):
        if not message.from_user or message.from_user.is_bot:
            return
        add_chat(message.chat.id, message.chat.title or str(message.chat.id))
        uid = message.from_user.id
        if is_blacklisted(message.chat.id, uid):
            try:
                await bot.delete_message(message.chat.id, message.message_id)
                await bot.ban_chat_member(message.chat.id, uid)
            except Exception:
                pass
            return
        if await is_mod_or_admin(message.chat.id, uid):
            return
        if is_trusted_url(url):
            return
        pending = get_pending_cases(message.chat.id)
        if sum(1 for c in pending if c["user_id"] == uid) >= 2:
            return
        asyncio.create_task(process_group_url(message, url))
        return

    lang = get_user_lang(message.from_user.id)
    await message.answer(t(lang, "url_scanning"))
    res = await scan_url(url)
    if "error" in res:
        await message.answer(f"⚠️ {res['error']}"); return
    if res.get("status") == "pending":
        await message.answer(f"⏳ {res['msg']}"); return
    verdict = res["verdict"]
    stats_text = f"🔴 Вредоносных: {res['malicious']}\n🟡 Подозрительных: {res['suspicious']}\n🟢 Безопасных: {res['harmless']}\n⚪ Не определено: {res['undetected']}"
    if verdict == "dangerous":
        await message.answer(t(lang, "url_dangerous") + "\n\n" + stats_text)
    elif verdict == "suspicious":
        await message.answer(t(lang, "url_suspicious") + "\n\n" + stats_text)
    else:
        await message.answer(t(lang, "url_clean") + "\n\n" + stats_text)

# ---------------- WEB API ----------------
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

async def api_check_file(request):
    reader = await request.multipart()
    filename = "file"
    file_bytes = None
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name == "file":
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
        return web.json_response({"verdict": "dangerous", "malicious": 1, "suspicious": 0, "harmless": 0, "undetected": 0})
    if kind == "unknown":
        return web.json_response({"error": "Формат не в списке опасных"})
    res = await scan_file(file_bytes, filename)
    return web.json_response(res)

async def api_register(request):
    data = await request.json()
    tg_id = data.get("tg_id")
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    if not tg_id or not username or not email or len(password) < 4:
        return web.json_response({"ok": False, "error": "Заполните все поля"})
    ok, err = register_account(int(tg_id), username, email, password)
    return web.json_response({"ok": ok, "error": err})

async def api_account(request):
    tg_id = request.query.get("tg_id")
    if not tg_id:
        return web.json_response({"account": None})
    acc = get_account(int(tg_id))
    return web.json_response({"account": acc})

async def api_mod_panel(request):
    tg_id_str = request.query.get("tg_id")
    selected_chat = request.query.get("chat_id")
    if not tg_id_str:
        return web.json_response({"ok": False, "chats": [], "cases": [], "roles": []})
    tg_id = int(tg_id_str)
    chats_db = get_chats()
    my_chats = []
    for c in chats_db:
        cid = c["chat_id"]
        role = get_role(cid, tg_id)
        if role == "user":
            try:
                m = await bot.get_chat_member(cid, tg_id)
                st = member_status_str(m.status)
                if st == "creator":
                    role = "owner"; set_role(cid, tg_id, "owner")
                elif st == "administrator":
                    role = "admin"; set_role(cid, tg_id, "admin")
            except Exception:
                pass
        if role in ("owner", "admin", "moderator"):
            my_chats.append({"chat_id": cid, "title": c["title"] or str(cid), "role": role})
    target_chat = int(selected_chat) if selected_chat and selected_chat.isdigit() else (my_chats[0]["chat_id"] if my_chats else None)
    current_role = "user"
    for mc in my_chats:
        if mc["chat_id"] == target_chat:
            current_role = mc["role"]; break
    cases = get_pending_cases(target_chat) if target_chat else []
    roles = get_chat_roles(target_chat) if (target_chat and current_role == "owner") else []
    return web.json_response({
        "ok": True, "chats": my_chats, "selected_chat": target_chat,
        "current_role": current_role, "cases": cases, "roles": roles
    })

async def api_mod_action(request):
    data = await request.json()
    tg_id = data.get("tg_id")
    case_id = data.get("case_id")
    action = data.get("action")
    if not tg_id or not case_id or action not in ("allow", "ban", "del"):
        return web.json_response({"ok": False, "error": "Неверные данные"})
    case = get_mod_case(int(case_id))
    if not case or case["status"] != "pending":
        return web.json_response({"ok": False, "error": "Заявка уже обработана"})
    if not await check_mod(case["chat_id"], int(tg_id)):
        return web.json_response({"ok": False, "error": "Нет прав модератора"})
    await apply_mod_action(case, action, int(tg_id))
    return web.json_response({"ok": True})

async def api_set_role(request):
    data = await request.json()
    tg_id = data.get("tg_id")
    chat_id = data.get("chat_id")
    target_id = data.get("target_id")
    role = data.get("role")
    if role not in ("owner", "admin", "moderator", "user"):
        return web.json_response({"ok": False, "error": "Неверная роль"})
    if not tg_id or not chat_id or not target_id:
        return web.json_response({"ok": False, "error": "Заполните поля"})
    if not await check_owner(int(chat_id), int(tg_id)):
        return web.json_response({"ok": False, "error": "Только владелец может менять роли"})
    set_role(int(chat_id), int(target_id), role, int(tg_id))
    return web.json_response({"ok": True})

async def start_web():
    app = web.Application(client_max_size=25 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_post("/api/check_url", api_check_url)
    app.router.add_post("/api/check_file", api_check_file)
    app.router.add_post("/api/register", api_register)
    app.router.add_get("/api/account", api_account)
    app.router.add_get("/api/mod_panel", api_mod_panel)
    app.router.add_post("/api/mod_action", api_mod_action)
    app.router.add_post("/api/set_role", api_set_role)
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

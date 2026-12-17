import asyncio
import os
from uuid import uuid4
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
from db import init_db, register_account, get_account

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
PENDING_MODS = {}

def get_user_lang(user_id: int) -> str:
    return USER_LANGS.get(user_id, "ru")

def set_user_lang(user_id: int, lang: str):
    USER_LANGS[user_id] = lang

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
    color: #e2fbf3; min-height: 100vh; padding: 18px 14px 40px;
    overflow-x: hidden;
  }
  @keyframes fadeInUp {
    from { opacity: 0; transform: translateY(16px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes floatGem {
    0%, 100% { transform: translateY(0) scale(1); }
    50% { transform: translateY(-6px) scale(1.04); }
  }
  @keyframes glowPulse {
    0%, 100% { box-shadow: 0 0 8px rgba(95, 219, 176, 0.18); }
    50% { box-shadow: 0 0 20px rgba(95, 219, 176, 0.45); }
  }
  @keyframes rippleAnim {
    to { transform: scale(4); opacity: 0; }
  }
  @keyframes popResult {
    from { opacity: 0; transform: scale(0.96); }
    to { opacity: 1; transform: scale(1); }
  }
  .top {
    position: relative; text-align: center; margin-bottom: 16px;
    animation: fadeInUp 0.5s ease both;
  }
  .music-btn {
    position: fixed; top: 12px; right: 12px; z-index: 50;
    background: rgba(10, 35, 28, 0.9); color: #9ef2d2;
    border: 1px solid rgba(95, 219, 176, 0.35); border-radius: 12px;
    padding: 8px 11px; font-size: 13px; cursor: pointer;
    transition: transform 0.15s ease, box-shadow 0.2s ease, background 0.2s;
  }
  .music-btn:hover { box-shadow: 0 0 12px rgba(95, 219, 176, 0.4); }
  .music-btn:active { transform: scale(0.93); }
  .gem {
    width: 86px; height: 86px; margin: 4px auto 6px; display: block;
    filter: drop-shadow(0 0 12px rgba(70, 200, 150, 0.45));
    animation: floatGem 4s ease-in-out infinite;
  }
  .brand { font-size: 24px; font-weight: 800; letter-spacing: 3px; color: #5fdbb0; }
  .who { font-size: 12px; color: #8fc6b4; margin-top: 4px; }
  .tabs {
    display: flex; gap: 8px; margin-bottom: 14px;
    animation: fadeInUp 0.55s ease both;
  }
  .tab {
    flex: 1; text-align: center; padding: 10px; border-radius: 12px;
    background: rgba(11, 32, 26, 0.85); border: 1px solid rgba(95, 219, 176, 0.22);
    color: #9fd8c6; font-size: 13px; font-weight: 600; cursor: pointer;
    transition: transform 0.15s ease, background 0.2s, box-shadow 0.2s, color 0.2s;
    position: relative; overflow: hidden;
  }
  .tab:hover { transform: translateY(-1px); box-shadow: 0 0 12px rgba(95, 219, 176, 0.25); }
  .tab:active { transform: scale(0.97); }
  .tab.active {
    background: linear-gradient(135deg, #1e956d, #12684c);
    color: #f0fff9; border-color: rgba(115, 226, 184, 0.5);
    animation: glowPulse 2.6s ease-in-out infinite;
  }
  .card {
    background: rgba(11, 32, 26, 0.92); border: 1px solid rgba(95, 219, 176, 0.22);
    border-radius: 16px; padding: 14px; margin-bottom: 12px;
    box-shadow: 0 6px 20px rgba(0,0,0,0.35);
    animation: fadeInUp 0.5s ease both;
    transition: border-color 0.25s ease, box-shadow 0.25s ease;
  }
  .card:hover {
    border-color: rgba(95, 219, 176, 0.45);
    box-shadow: 0 8px 26px rgba(0, 0, 0, 0.45), 0 0 14px rgba(95, 219, 176, 0.12);
  }
  .card h2 { font-size: 16px; color: #74e3b9; margin-bottom: 10px; }
  .hint { font-size: 12px; color: #86b8a8; margin-bottom: 8px; line-height: 1.4; }
  input[type=url], input[type=email], input[type=password], input[type=text] {
    width: 100%; padding: 12px 13px; border-radius: 12px; border: 1px solid rgba(95, 219, 176, 0.3);
    background: rgba(0,0,0,0.35); color: #fff; font-size: 14px; outline: none; margin-bottom: 8px;
    transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s;
  }
  input:focus { border-color: #5fdbb0; box-shadow: 0 0 0 2px rgba(95, 219, 176, 0.18); transform: translateY(-1px); }
  input[type=file] { width: 100%; margin-bottom: 8px; color: #cfece2; font-size: 13px; }
  .btn {
    position: relative; overflow: hidden;
    display: block; width: 100%; text-align: center; padding: 13px; border-radius: 13px;
    background: linear-gradient(135deg, #1e956d, #12684c); color: #f0fff9; font-weight: 700;
    text-decoration: none; border: 1px solid rgba(115, 226, 184, 0.35); font-size: 14px; cursor: pointer;
    transition: transform 0.15s ease, box-shadow 0.25s ease, filter 0.2s ease;
  }
  .btn:hover {
    filter: brightness(1.1);
    transform: translateY(-2px) scale(1.01);
    box-shadow: 0 0 18px rgba(95, 219, 176, 0.45), 0 4px 12px rgba(0,0,0,0.3);
  }
  .btn:active { transform: scale(0.95); filter: brightness(0.95); }
  .btn.secondary { background: rgba(95, 219, 176, 0.08); color: #a5ebd3; border: 1px solid rgba(95, 219, 176, 0.28); }
  .ripple {
    position: absolute; border-radius: 50%; transform: scale(0);
    background: rgba(255, 255, 255, 0.35); pointer-events: none;
    animation: rippleAnim 0.55s linear;
  }
  .result {
    font-size: 13px; line-height: 1.5; margin-top: 10px; color: #c9f5e8; white-space: pre-line;
  }
  .result.show { animation: popResult 0.25s ease both; }
  .muted { font-size: 12px; color: #83b8a6; margin-top: 6px; line-height: 1.4; }
  .hidden { display: none; }
  .acc-info { font-size: 14px; line-height: 1.6; color: #d8fff2; }
  .acc-badge {
    display: inline-block; padding: 4px 10px; border-radius: 999px;
    background: rgba(95, 219, 176, 0.15); color: #7ef0c7; font-size: 12px;
    margin-bottom: 8px; border: 1px solid rgba(95, 219, 176, 0.3);
  }
  .site-footer {
    margin-top: 26px; padding-top: 18px; border-top: 1px solid rgba(95, 219, 176, 0.15);
    text-align: center; animation: fadeInUp 0.6s ease both;
  }
  .footer-links {
    display: flex; flex-wrap: wrap; justify-content: center; gap: 8px 14px;
    margin-bottom: 12px;
  }
  .footer-links a {
    color: #b9e8d7; text-decoration: none; font-size: 12px; font-weight: 600;
    transition: color 0.2s, text-shadow 0.2s;
  }
  .footer-links a:hover { color: #5fdbb0; text-shadow: 0 0 8px rgba(95, 219, 176, 0.4); }
  .footer-copy { font-size: 11px; color: #6d9e8d; line-height: 1.5; }
  .footer-brand { color: #5fdbb0; font-weight: 700; }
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

  <div class="card" style="margin-top:18px">
    <h2>🛡 Защита чатов и групп</h2>
    <div class="hint">Добавьте ИЗУМР администратором в ваш чат — он будет проверять файлы и ссылки, банить нарушителей и присылать карточки модератору.</div>
    <a class="btn" href="https://t.me/izumr_security_bot?startgroup=true&admin=delete_messages+ban_users+restrict_members" target="_blank">➕ Добавить ИЗУМР в чат модератором</a>
  </div>

  <div class="site-footer">
    <div class="footer-links">
      <a href="https://t.me/izumr_security_bot" target="_blank">Условия использования</a>
      <a href="https://t.me/izumr_security_bot" target="_blank">Политика конфиденциальности</a>
      <a href="https://t.me/izumr_security_bot" target="_blank">Правила модерации</a>
      <a href="https://t.me/izumr_security_bot" target="_blank">Служба поддержки</a>
    </div>
    <div class="footer-copy">
      © 2025–2026 <span class="footer-brand">ИЗУМР</span> · Центр безопасности Telegram<br>
      Проект создан в образовательных и исследовательских целях
    </div>
  </div>

<script>
  const tg = window.Telegram.WebApp;
  tg.ready();
  tg.expand();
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

  let audioCtx = null;
  let musicTimer = null;
  let musicPlaying = false;
  let activeMusicNodes = [];

  function ensureAudio() {
    if (!audioCtx) {
      audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (audioCtx.state === 'suspended') audioCtx.resume();
    return audioCtx;
  }

  function playClickSound() {
    try {
      const ctx = ensureAudio();
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(920, now);
      osc.frequency.exponentialRampToValueAtTime(420, now + 0.07);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.08);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.09);
    } catch(e) {}
    try {
      if (tg.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
    } catch(e) {}
  }

  function createRipple(ev, el) {
    const rect = el.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height);
    const ripple = document.createElement('span');
    ripple.className = 'ripple';
    const x = (ev.clientX || rect.left + rect.width / 2) - rect.left - size / 2;
    const y = (ev.clientY || rect.top + rect.height / 2) - rect.top - size / 2;
    ripple.style.width = ripple.style.height = size + 'px';
    ripple.style.left = x + 'px';
    ripple.style.top = y + 'px';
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
    const main = document.getElementById('sectionMain');
    const acc = document.getElementById('sectionAccount');
    const tMain = document.getElementById('tabMain');
    const tAcc = document.getElementById('tabAcc');
    if (tab === 'account') {
      main.classList.add('hidden');
      acc.classList.remove('hidden');
      tMain.classList.remove('active');
      tAcc.classList.add('active');
      loadAccount();
    } else {
      acc.classList.add('hidden');
      main.classList.remove('hidden');
      tAcc.classList.remove('active');
      tMain.classList.add('active');
    }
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
          '<b>ID:</b> ' + tgId + '<br>' +
          '<b>Имя:</b> ' + escapeHtml(a.username || '—') + '<br>' +
          '<b>Email:</b> ' + escapeHtml(a.email || '—') + '<br>' +
          '<b>Создан:</b> ' + escapeHtml(a.created_at || '—');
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
    if (!username || !email || password.length < 4) {
      out.textContent = '⚠️ Заполните имя, email и пароль (от 4 символов)';
      out.classList.add('show');
      return;
    }
    out.textContent = '⏳ Сохраняю...';
    out.classList.add('show');
    try {
      const r = await fetch('/api/register', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({tg_id: tgId, username, email, password})
      });
      const data = await r.json();
      if (!data.ok) {
        out.textContent = '⚠️ ' + (data.error || 'Ошибка регистрации');
        return;
      }
      out.textContent = '✅ Аккаунт сохранён!';
      loadAccount();
    } catch(e) {
      out.textContent = '⚠️ Ошибка сети: ' + e.message;
    }
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }

  function setResult(id, text) {
    const el = document.getElementById(id);
    el.textContent = text;
    el.classList.remove('show');
    void el.offsetWidth;
    el.classList.add('show');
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
      const r = await fetch('/api/check_url', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({url})
      });
      const data = await r.json();
      setResult('resUrl', formatResult(data));
    } catch(e) { setResult('resUrl', '⚠️ Ошибка сети: ' + e.message); }
  }

  async function checkFile() {
    const inp = document.getElementById('file');
    if (!inp.files || !inp.files.length) { setResult('resFile', 'Выберите файл'); return; }
    const f = inp.files[0];
    if (f.size > 20 * 1024 * 1024) { setResult('resFile', '⚠️ Файл больше 20 МБ'); return; }
    const fd = new FormData();
    fd.append('file', f, f.name);
    setResult('resFile', '⏳ Отправляю файл в VirusTotal...');
    try {
      const r = await fetch('/api/check_file', {method:'POST', body: fd});
      const data = await r.json();
      setResult('resFile', formatResult(data));
    } catch(e) { setResult('resFile', '⚠️ Ошибка сети: ' + e.message); }
  }

  function playMusicNote(ctx, freq, startTime, duration, gainVal) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    const filter = ctx.createBiquadFilter();
    osc.type = 'sine';
    osc.frequency.value = freq;
    filter.type = 'lowpass';
    filter.frequency.value = 900;
    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.exponentialRampToValueAtTime(gainVal, startTime + 1.2);
    gain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);
    osc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    activeMusicNodes.push(osc);
    osc.onended = () => {
      activeMusicNodes = activeMusicNodes.filter(n => n !== osc);
    };
    osc.start(startTime);
    osc.stop(startTime + duration + 0.2);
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
    activeMusicNodes.forEach(osc => {
      try { osc.stop(); osc.disconnect(); } catch(e) {}
    });
    activeMusicNodes = [];
    document.getElementById('musicBtn').textContent = '🔇 Музыка';
  }

  function toggleMusic() {
    if (!musicPlaying) {
      ensureAudio();
      musicPlaying = true;
      document.getElementById('musicBtn').textContent = '🔊 Музыка';
      scheduleAmbient();
      musicTimer = setInterval(scheduleAmbient, 7000);
    } else {
      stopMusic();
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

async def is_chat_admin(chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("creator", "administrator")
    except Exception:
        return False

def mod_card_kb(mod_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Разрешить доступ файлу/ссылке", callback_data=f"mod_allow:{mod_id}")],
        [InlineKeyboardButton(text="🚨 Удалить и забанить", callback_data=f"mod_ban:{mod_id}")],
        [InlineKeyboardButton(text="🗑 Просто удалить", callback_data=f"mod_del:{mod_id}")]
    ])

def mod_confirm_kb(action: str, mod_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, подтверждаю", callback_data=f"mod_yes:{action}:{mod_id}")],
        [InlineKeyboardButton(text="⬅️ Отмена", callback_data=f"mod_cancel:{mod_id}")]
    ])

async def send_mod_card(message: Message, title: str, detail: str, verdict: str):
    mod_id = uuid4().hex[:10]
    PENDING_MODS[mod_id] = {
        "chat_id": message.chat.id,
        "message_id": message.message_id,
        "user_id": message.from_user.id if message.from_user else 0,
        "user_name": message.from_user.full_name if message.from_user else "неизвестно",
        "verdict": verdict,
        "action_done": False
    }
    text = (
        f"⚠️ <b>ИЗУМР: Обнаружена потенциальная угроза</b>\n\n"
        f"{title}\n"
        f"Отправитель: {message.from_user.full_name if message.from_user else 'неизвестно'} (ID: {message.from_user.id if message.from_user else 0})\n"
        f"{detail}\n\n"
        f"👮 Модератор, выберите действие:"
    )
    await message.reply(text, reply_markup=mod_card_kb(mod_id), parse_mode="HTML")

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
        mod_id = parts[1]
        if mod_id not in PENDING_MODS:
            await cb.answer("Заявка уже неактуальна", show_alert=True)
            return
        if not await is_chat_admin(cb.message.chat.id, cb.from_user.id):
            await cb.answer("Только администратор/модератор чата может решать!", show_alert=True)
            return
        ask = {
            "mod_allow": "Вы уверены, что хотите РАЗРЕШИТЬ доступ этому файлу/ссылке?",
            "mod_ban": "Вы уверены, что хотите УДАЛИТЬ сообщение и ЗАБАНИТЬ отправителя?",
            "mod_del": "Вы уверены, что хотите просто УДАЛИТЬ сообщение?"
        }[act]
        await cb.message.edit_text(ask, reply_markup=mod_confirm_kb(act.replace("mod_", ""), mod_id))
        await cb.answer()
        return

    if act == "mod_cancel":
        mod_id = parts[1]
        if mod_id in PENDING_MODS:
            data = PENDING_MODS[mod_id]
            await cb.message.edit_text(
                f"↩️ Действие отменено.\n\nОтправитель: {data['user_name']}\nВердикт: {data['verdict']}",
                reply_markup=mod_card_kb(mod_id)
            )
        await cb.answer()
        return

    if act == "mod_yes":
        action = parts[1]
        mod_id = parts[2]
        if mod_id not in PENDING_MODS:
            await cb.answer("Заявка уже обработана", show_alert=True)
            return
        if not await is_chat_admin(cb.message.chat.id, cb.from_user.id):
            await cb.answer("Только администратор/модератор чата может решать!", show_alert=True)
            return
        data = PENDING_MODS[mod_id]
        chat_id = data["chat_id"]
        msg_id = data["message_id"]
        target_uid = data["user_id"]

        if action == "allow":
            data["action_done"] = True
            await cb.message.edit_text(
                f"✅ Модератор {cb.from_user.full_name} разрешил доступ.\nФайл/ссылка оставлены в чате."
            )
            await cb.answer("Разрешено")
            return

        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass

        if action == "ban":
            try:
                await bot.ban_chat_member(chat_id, target_uid)
            except Exception:
                pass
            data["action_done"] = True
            await cb.message.edit_text(
                f"🚨 Сообщение удалено, пользователь {data['user_name']} (ID {target_uid}) забанен модератором {cb.from_user.full_name}."
            )
            await cb.answer("Удалено и забанено")
        else:
            data["action_done"] = True
            await cb.message.edit_text(
                f"🗑 Сообщение удалено модератором {cb.from_user.full_name}."
            )
            await cb.answer("Удалено")

@dp.message(F.document & F.chat.type.in_({"group", "supergroup"}))
async def group_document(message: Message):
    if not message.from_user or message.from_user.is_bot:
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
        await send_mod_card(message, f"📎 Файл: {fname}", "⚠️ Размер больше 20 МБ — проверка ограничена.", "suspicious")
        return

    file_obj = await bot.download(doc)
    data = file_obj.read()
    res = await scan_file(data, fname)
    if "error" in res:
        await send_mod_card(message, f"📎 Файл: {fname}", f"⚠️ Ошибка VT: {res['error']}", "suspicious")
        return
    if res.get("status") == "pending":
        return
    if res.get("verdict") in ("dangerous", "suspicious"):
        stats = f"🔴 Вредоносных: {res['malicious']}, 🟡 Подозрительных: {res['suspicious']}"
        await send_mod_card(message, f"📎 Файл: {fname}", stats, res["verdict"])

@dp.message(F.text.startswith("http://") | F.text.startswith("https://"))
async def handle_url(message: Message):
    url = message.text.strip()
    if message.chat.type in ("group", "supergroup"):
        if not message.from_user or message.from_user.is_bot:
            return
        res = await scan_url(url)
        if "error" in res or res.get("status") == "pending":
            return
        if res.get("verdict") in ("dangerous", "suspicious"):
            stats = f"🔗 Ссылка: {url}\n🔴 Вредоносных: {res['malicious']}, 🟡 Подозрительных: {res['suspicious']}"
            await send_mod_card(message, "🔗 Подозрительная ссылка", stats, res["verdict"])
        return

    lang = get_user_lang(message.from_user.id)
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

@dp.message(F.document & F.chat.type == "private")
async def private_document(message: Message):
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

async def start_web():
    app = web.Application(client_max_size=25 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_post("/api/check_url", api_check_url)
    app.router.add_post("/api/check_file", api_check_file)
    app.router.add_post("/api/register", api_register)
    app.router.add_get("/api/account", api_account)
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

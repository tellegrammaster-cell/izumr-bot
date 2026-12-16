import asyncio
import base64
import hashlib
import os
import aiohttp
from aiohttp_socks import ProxyConnector
from dotenv import load_dotenv

load_dotenv()
VT_KEY = (os.getenv("VT_API_KEY") or "").strip()
PROXY = "socks5://127.0.0.1:12334"
HEADERS = {"x-apikey": VT_KEY}

DANGEROUS_EXT = {
    ".exe", ".apk", ".msi", ".bat", ".cmd", ".com", ".scr", ".dll",
    ".js", ".vbs", ".ps1", ".py", ".sh",
    ".docm", ".xlsm", ".pptm",
    ".zip", ".rar", ".7z", ".tar", ".gz"
}
SAFE_MEDIA_EXT = {".jpg", ".jpeg", ".png", ".gif", ".mp4", ".mkv", ".mp3", ".webp"}

def check_extension(filename: str):
    lower = filename.lower()
    parts = lower.split(".")
    if len(parts) >= 3 and ("." + parts[-1]) in DANGEROUS_EXT and ("." + parts[-2]) in SAFE_MEDIA_EXT:
        return "double"
    ext = "." + parts[-1] if len(parts) > 1 else ""
    if ext in SAFE_MEDIA_EXT:
        return "safe"
    if ext in DANGEROUS_EXT:
        return "dangerous"
    return "unknown"

def calc_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _session():
    connector = ProxyConnector.from_url(PROXY)
    return aiohttp.ClientSession(connector=connector)

def _format_stats(stats: dict):
    malicious = stats.get("malicious", 0)
    suspicious = stats.get("suspicious", 0)
    harmless = stats.get("harmless", 0)
    undetected = stats.get("undetected", 0)
    if malicious > 0:
        verdict = "dangerous"
    elif suspicious > 0:
        verdict = "suspicious"
    else:
        verdict = "clean"
    return {
        "verdict": verdict,
        "malicious": malicious,
        "suspicious": suspicious,
        "harmless": harmless,
        "undetected": undetected
    }

async def scan_file(file_bytes: bytes, filename: str):
    if not VT_KEY:
        return {"error": "VT_API_KEY не найден в .env"}
    sha = calc_sha256(file_bytes)
    async with _session() as session:
        async with session.get(f"https://www.virustotal.com/api/v3/files/{sha}", headers=HEADERS) as r:
            if r.status == 200:
                j = await r.json()
                stats = j["data"]["attributes"]["last_analysis_stats"]
                return _format_stats(stats)
        form = aiohttp.FormData()
        form.add_field("file", file_bytes, filename=filename, content_type="application/octet-stream")
        async with session.post("https://www.virustotal.com/api/v3/files", headers=HEADERS, data=form) as r:
            if r.status not in (200, 201):
                text = await r.text()
                return {"error": f"Ошибка загрузки в VT: HTTP {r.status} {text[:120]}"}
            j = await r.json()
            analysis_id = j["data"]["id"]
        for _ in range(20):
            await asyncio.sleep(3)
            async with session.get(f"https://www.virustotal.com/api/v3/analyses/{analysis_id}", headers=HEADERS) as r:
                if r.status == 200:
                    j = await r.json()
                    attrs = j["data"]["attributes"]
                    if attrs.get("status") == "completed":
                        return _format_stats(attrs["stats"])
        return {"status": "pending", "msg": "Анализ файла ещё идёт. Отправьте файл повторно через минуту — результат уже будет в базе VT."}

async def scan_url(url: str):
    if not VT_KEY:
        return {"error": "VT_API_KEY не найден в .env"}
    url_id = base64.urlsafe_b64encode(url.encode()).decode().strip("=")
    async with _session() as session:
        async with session.get(f"https://www.virustotal.com/api/v3/urls/{url_id}", headers=HEADERS) as r:
            if r.status == 200:
                j = await r.json()
                stats = j["data"]["attributes"]["last_analysis_stats"]
                return _format_stats(stats)
        async with session.post("https://www.virustotal.com/api/v3/urls", headers=HEADERS, data={"url": url}) as r:
            if r.status not in (200, 201):
                text = await r.text()
                return {"error": f"Ошибка VT: HTTP {r.status} {text[:120]}"}
            j = await r.json()
            analysis_id = j["data"]["id"]
        for _ in range(20):
            await asyncio.sleep(3)
            async with session.get(f"https://www.virustotal.com/api/v3/analyses/{analysis_id}", headers=HEADERS) as r:
                if r.status == 200:
                    j = await r.json()
                    attrs = j["data"]["attributes"]
                    if attrs.get("status") == "completed":
                        return _format_stats(attrs["stats"])
        return {"status": "pending", "msg": "Анализ ссылки ещё идёт. Отправьте ссылку повторно через минуту — результат уже будет в базе VT."}
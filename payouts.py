# payouts.py — пополнение через xRocket (счёт-ссылка) и проверка настроек
import aiohttp
import config as _cfg

# ---------- Пополнение через xRocket (счёт-ссылка) ----------
XROCKET_API = "https://pay.xrocket.tg"

async def _xrocket_request(method, path, payload=None):
    key = getattr(_cfg, "XROCKET_API_KEY", None)
    if not key:
        raise RuntimeError("В config.py не найден XROCKET_API_KEY")
    async with aiohttp.ClientSession() as s:
        async with s.request(method, f"{XROCKET_API}{path}", json=payload,
                             headers={"Rocket-Pay-Key": key, "Content-Type": "application/json"},
                             timeout=aiohttp.ClientTimeout(total=20)) as r:
            try:
                data = await r.json(content_type=None)
            except Exception:
                raise RuntimeError(f"xRocket ответил не JSON (HTTP {r.status})")
    if not data.get("success"):
        err = data.get("message") or data.get("errors") or data
        raise RuntimeError(f"xRocket: {err}")
    return data.get("data") or {}

async def create_xrocket_invoice(amount, description="Пополнение FlashWin"):
    """Создаёт счёт и возвращает (id, ссылка для оплаты)."""
    d = await _xrocket_request("POST", "/tg-invoices", {
        "amount": round(float(amount), 2), "numPayments": 1, "currency": "USDT",
        "description": description[:100], "hiddenMessage": "Баланс пополнен!",
        "commentsEnabled": False, "expiredIn": 3600,
    })
    inv_id, link = d.get("id"), d.get("link")
    if not inv_id or not link:
        raise RuntimeError(f"xRocket не вернул счёт: {d}")
    return str(inv_id), link

async def get_xrocket_invoice(inv_id):
    """Возвращает (оплачен?, сумма, статус)."""
    d = await _xrocket_request("GET", f"/tg-invoices/{inv_id}")
    status = str(d.get("status", "")).lower()
    try:
        amount = round(float(d.get("amount") or 0), 2)
    except Exception:
        amount = 0.0
    return status == "paid", amount, status


async def xrocket_diagnose():
    """Проверка настроек xRocket: возвращает текст с результатом каждого шага."""
    lines = []
    key = getattr(_cfg, "XROCKET_API_KEY", None)
    if not key:
        return "❌ В config.py нет XROCKET_API_KEY"
    lines.append(f"🔑 Ключ найден (длина {len(str(key))}, начало {str(key)[:4]}…)")
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"{XROCKET_API}/version", timeout=aiohttp.ClientTimeout(total=15)) as r:
                lines.append(f"🌐 Сервер xRocket доступен (HTTP {r.status})")
    except Exception as e:
        return "\n".join(lines + [f"❌ Нет связи с pay.xrocket.tg: {e}"])
    try:
        inv_id, link = await create_xrocket_invoice(0.25, "Тест FlashWin")
        lines.append(f"✅ Счёт создаётся. Тестовая ссылка:\n{link}")
        lines.append("Если ссылка открылась в @xRocket — пополнение настроено верно.")
    except Exception as e:
        lines.append(f"❌ Создание счёта не удалось:\n{e}")
        lines.append("\nЧастые причины: ключ из тестового бота (@xrocket_testnet_bot) вместо @xRocket; "
                     "ключ скопирован не полностью; приложение не создано в Rocket Pay.")
    return "\n".join(lines)

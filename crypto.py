# crypto.py
import aiohttp, time
from config import CRYPTO_BOT_TOKEN, CRYPTO_BOT_API

HEADERS = {"Crypto-Pay-API-Token": CRYPTO_BOT_TOKEN}

async def create_invoice(amount, asset="USDT"):
    """Создает счет для пополнения"""
    url = f"{CRYPTO_BOT_API}/createInvoice"
    payload = {"asset": asset, "amount": str(amount),
               "description": "Пополнение FlashWin",
               "paid_btn_name": "callback", "paid_btn_url": "https://t.me/",
               "expires_in": 1800}
    async with aiohttp.ClientSession() as s:
        async with s.post(url, headers=HEADERS, json=payload) as r:
            d = await r.json()
            return d.get("result") if d.get("ok") else None

async def check_invoice(invoice_id):
    """Проверяет оплату"""
    url = f"{CRYPTO_BOT_API}/getInvoices"
    params = {"invoice_ids": str(invoice_id)}
    async with aiohttp.ClientSession() as s:
        async with s.get(url, headers=HEADERS, params=params) as r:
            d = await r.json()
            if d.get("ok") and d["result"]["items"]:
                inv = d["result"]["items"][0]
                return inv["status"] == "paid", inv
            return False, None

async def create_check(amount, asset="USDT"):
    """Создает чек для вывода. Юзер забирает чек в Crypto Bot."""
    url = f"{CRYPTO_BOT_API}/createCheck"
    payload = {"asset": asset, "amount": str(amount)}
    async with aiohttp.ClientSession() as s:
        async with s.post(url, headers=HEADERS, json=payload) as r:
            d = await r.json()
            return d.get("result") if d.get("ok") else None

async def transfer(user_id, amount, asset="USDT", comment=""):
    """Прямой перевод юзеру Crypto Bot (нужен его user_id)"""
    url = f"{CRYPTO_BOT_API}/transfer"
    payload = {"user_id": user_id, "asset": asset, "amount": str(amount),
               "spend_id": f"wd_{user_id}_{int(time.time())}", "comment": comment}
    async with aiohttp.ClientSession() as s:
        async with s.post(url, headers=HEADERS, json=payload) as r:
            return await r.json()

async def get_balance():
    url = f"{CRYPTO_BOT_API}/getBalance"
    async with aiohttp.ClientSession() as s:
        async with s.get(url, headers=HEADERS) as r:
            return await r.json()
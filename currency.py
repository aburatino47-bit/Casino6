# currency.py — игровая валюта FlashWin
#
#   1 FC = 1 ₽ (рубли нигде не показываются, игрок видит только FC)
#   Внутри базы все суммы хранятся в FC.
#   Доллар (USDT) нужен только на границе с Crypto Bot и xRocket: счета и выплаты там в USDT.
#
# Курс меняется одной цифрой ниже. После изменения курса уже лежащие на балансах FC
# не пересчитываются, меняется только то, сколько FC игрок получает за 1 USDT.
__all__ = ["MIN_DEPOSIT_FC", "MIN_BET_FC", "MIN_WITHDRAW_FC", "USD_RATE", "SYMBOL", "EMOJI", "GROUP_MIN_BET", "GROUP_MAX_BET", "fmt", "usd_to_fc", "fc_to_usd_ceil", "fc_to_usd", "rate_line", "migrate_to_fc"]

import math
import os
import shutil
import sqlite3
from datetime import datetime

USD_RATE = 80.0          # 1 USDT = 80 FC (ориентир: курс ЦБ ~80 ₽ за $ на конец октября 2026)
SYMBOL = "FC"
EMOJI = "🎰"

# ставки в игровом чате (в FC)
# Минимумы в FC (1 FC = 1 ₽). Менять можно здесь.
MIN_DEPOSIT_FC = 10      # пополнение от 10 FC
MIN_BET_FC = 10          # минимальная ставка в личке (как и в игровом чате)
MIN_WITHDRAW_FC = 150    # вывод от 150 FC
GROUP_MIN_BET = 10.0
GROUP_MAX_BET = 2500.0


def fmt(x):
    """Сумма в FC: 1 250 FC, 12.5 FC (неразрывные пробелы между разрядами)."""
    try:
        x = float(x or 0)
    except Exception:
        x = 0.0
    s = f"{x:,.2f}".replace(",", "\u00a0")
    if s.endswith(".00"):
        s = s[:-3]
    return f"{s}\u00a0{SYMBOL}"


def usd_to_fc(usd):
    return round(float(usd) * USD_RATE, 2)


def fc_to_usd_ceil(fc):
    """FC -> USDT для счёта: округляем вверх до цента, чтобы игрок получил не меньше заказанного."""
    return math.ceil(float(fc) / USD_RATE * 100 - 1e-9) / 100


def fc_to_usd(fc):
    return round(float(fc) / USD_RATE, 2)


def rate_line():
    return f"1 USDT = {USD_RATE:g} {SYMBOL}"


def migrate_to_fc(conn, c, db_path="flashwin.db"):
    """Один раз переводит все старые суммы из долларов в FC (умножает на курс).
    Перед этим делает копию базы. Повторный запуск ничего не меняет."""
    c.execute("SELECT value FROM settings WHERE key IN ('fc_migrated', 'currency_unit')")
    if c.fetchone():
        return False
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = f"{db_path}.before_fc_{stamp}"
    try:
        dst = sqlite3.connect(backup)
        conn.backup(dst)
        dst.close()
        print(f"💾 Копия базы перед переводом в FC: {backup}")
    except Exception as e:
        print(f"⚠️ Не удалось сделать копию базы ({e}). Перевод в FC отменён, чтобы не потерять данные.")
        return False
    r = USD_RATE
    steps = [
        "UPDATE users SET balance=ROUND(balance*?,2), ref_balance=ROUND(ref_balance*?,2), "
        "total_deposited=ROUND(total_deposited*?,2), total_withdrawn=ROUND(total_withdrawn*?,2), "
        "total_wagered=ROUND(total_wagered*?,2), total_won=ROUND(total_won*?,2)",
        "UPDATE bets SET bet=ROUND(bet*?,2), win=ROUND(win*?,2)",
        "UPDATE transactions SET amount=ROUND(amount*?,2)",
        "UPDATE ref_history SET deposit=ROUND(deposit*?,2), amount=ROUND(amount*?,2)",
        "UPDATE promos SET amount=ROUND(amount*?,2)",
    ]
    try:
        for q in steps:
            c.execute(q, tuple(r for _ in range(q.count("?"))))
        c.execute("REPLACE INTO settings (key, value) VALUES ('fc_migrated', ?)", (f"{r:g}",))
        c.execute("REPLACE INTO settings (key, value) VALUES ('currency_unit', 'FC')")
        conn.commit()
        print(f"✅ Все суммы переведены в {SYMBOL} по курсу 1 USDT = {r:g} {SYMBOL}")
        return True
    except Exception as e:
        conn.rollback()
        print(f"❌ Перевод в FC не удался, база не изменена: {e}")
        return False

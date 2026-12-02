# fix_double_fc.py — исправляет «двойной пересчёт» в FC (когда баланс получился в 80 раз больше нужного).
#
# Что делает: ОДИН раз делит все денежные суммы в базе на курс (отменяет лишнее умножение).
# Перед этим показывает, что было и что станет, и просит подтверждение. Делает копию базы.
#
# Как пользоваться (бот ОСТАНОВЛЕН):
#     python fix_double_fc.py            # база flashwin.db рядом со скриптом
#     python fix_double_fc.py путь.db     # или указать файл базы
#     python fix_double_fc.py --yes      # без вопроса (если уверен)
import os
import shutil
import sqlite3
import sys
from datetime import datetime

try:
    from currency import USD_RATE
except Exception:
    USD_RATE = 80.0

args = [a for a in sys.argv[1:] if not a.startswith("--")]
db = args[0] if args else "flashwin.db"
auto_yes = "--yes" in sys.argv
if not os.path.exists(db):
    sys.exit(f"❌ Не нашёл базу: {db}")

conn = sqlite3.connect(db)
c = conn.cursor()
c.execute("SELECT user_id, balance, total_withdrawn, total_deposited FROM users ORDER BY balance DESC LIMIT 5")
rows = c.fetchall()
c.execute("SELECT COALESCE(SUM(balance),0), COUNT(*) FROM users")
total, n = c.fetchone()
print(f"Курс: 1 USDT = {USD_RATE:g} FC. Игроков: {n}. Общий баланс сейчас: {total:,.2f} FC")
print("\nТоп-5 балансов (было → станет):")
for uid, bal, wd, dep in rows:
    print(f"  {uid}: {bal:,.2f} → {bal / USD_RATE:,.2f} FC")
print(f"\nОбщий баланс станет: {total / USD_RATE:,.2f} FC")

if not auto_yes:
    print("\n⚠️ Делай это ТОЛЬКО если суммы в базе в 80 раз больше нужных (например, было 0.15$, а показывает 960 FC).")
    if input("Исправить? Введи ДА: ").strip().upper() not in ("ДА", "YES", "Y"):
        sys.exit("Отменено, база не изменена.")

backup = f"{db}.before_fix_{datetime.now():%Y%m%d_%H%M%S}"
shutil.copyfile(db, backup)
print(f"💾 Копия базы: {backup}")

r = USD_RATE
steps = [
    ("users", "UPDATE users SET balance=ROUND(balance/?,2), ref_balance=ROUND(ref_balance/?,2), "
              "total_deposited=ROUND(total_deposited/?,2), total_withdrawn=ROUND(total_withdrawn/?,2), "
              "total_wagered=ROUND(total_wagered/?,2), total_won=ROUND(total_won/?,2)"),
    ("bets", "UPDATE bets SET bet=ROUND(bet/?,2), win=ROUND(win/?,2)"),
    ("transactions", "UPDATE transactions SET amount=ROUND(amount/?,2)"),
    ("ref_history", "UPDATE ref_history SET deposit=ROUND(deposit/?,2), amount=ROUND(amount/?,2)"),
    ("promos", "UPDATE promos SET amount=ROUND(amount/?,2)"),
]
try:
    for table, q in steps:
        c.execute(q, tuple(r for _ in range(q.count("?"))))
    c.execute("REPLACE INTO settings (key, value) VALUES ('fc_migrated', ?)", (f"{r:g}",))
    c.execute("REPLACE INTO settings (key, value) VALUES ('currency_unit', 'FC')")
    conn.commit()
except Exception as e:
    conn.rollback()
    sys.exit(f"❌ Не получилось, база не изменена: {e}")

c.execute("SELECT COALESCE(SUM(balance),0) FROM users")
print(f"✅ Готово. Общий баланс теперь: {c.fetchone()[0]:,.2f} FC. Запускай бота.")

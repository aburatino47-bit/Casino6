# database.py
import sqlite3
from datetime import datetime

conn = sqlite3.connect('flashwin.db', check_same_thread=False)
c = conn.cursor()

def init_db():
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY, username TEXT,
        balance REAL DEFAULT 0, ref_balance REAL DEFAULT 0,
        ref_id INTEGER DEFAULT 0, ref_count INTEGER DEFAULT 0,
        total_deposited REAL DEFAULT 0, total_withdrawn REAL DEFAULT 0,
        total_wagered REAL DEFAULT 0, total_won REAL DEFAULT 0,
        games_played INTEGER DEFAULT 0, games_won INTEGER DEFAULT 0,
        games_lost INTEGER DEFAULT 0, is_banned INTEGER DEFAULT 0,
        created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS bets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, game TEXT, bet REAL, win REAL,
        coef REAL, result TEXT, created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, type TEXT, amount REAL, currency TEXT,
        tx_hash TEXT, status TEXT, reason TEXT, created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS ref_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, from_user INTEGER, deposit REAL,
        amount REAL, created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, message TEXT, status TEXT,
        admin_reply TEXT, created_at TEXT, closed_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS promos (
        code TEXT PRIMARY KEY, amount REAL, uses INTEGER DEFAULT 0,
        max_uses INTEGER, created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS promo_uses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, code TEXT, created_at TEXT,
        UNIQUE(user_id, code))''')
    c.execute('''CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT, user_id INTEGER, admin_id INTEGER,
        data TEXT, created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY, value TEXT)''')
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('rig_mode', '70/30')")
    conn.commit()

# ========== RIG (ПОДКРУТКА) ==========
def get_rig_mode():
    c.execute("SELECT value FROM settings WHERE key='rig_mode'")
    row = c.fetchone()
    return row[0] if row else "70/30"

def set_rig_mode(mode):
    c.execute("REPLACE INTO settings (key, value) VALUES ('rig_mode', ?)", (mode,))
    conn.commit()

# ========== USERS ==========
def register_user(uid, username, ref_id=0):
    c.execute('''INSERT OR IGNORE INTO users (user_id, username, ref_id, created_at)
                 VALUES (?, ?, ?, ?)''', (uid, username, ref_id, datetime.now().isoformat()))
    if ref_id:
        c.execute("UPDATE users SET ref_count = ref_count + 1 WHERE user_id=?", (ref_id,))
    conn.commit()

def get_user(uid):
    c.execute("SELECT * FROM users WHERE user_id=?", (uid,)); return c.fetchone()

def get_user_by_username(username):
    c.execute("SELECT * FROM users WHERE username=?", (username.replace('@',''),)); return c.fetchone()

def update_balance(uid, amount):
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, uid)); conn.commit()

def set_balance(uid, amount):
    c.execute("UPDATE users SET balance = ? WHERE user_id=?", (amount, uid)); conn.commit()

def update_ref_balance(uid, amount):
    c.execute("UPDATE users SET ref_balance = ref_balance + ? WHERE user_id=?", (amount, uid)); conn.commit()

def ban_user(uid):
    c.execute("UPDATE users SET is_banned = 1 WHERE user_id=?", (uid,)); conn.commit()

def unban_user(uid):
    c.execute("UPDATE users SET is_banned = 0 WHERE user_id=?", (uid,)); conn.commit()

def add_bet(uid, game, bet, win, coef, result):
    c.execute('''INSERT INTO bets (user_id, game, bet, win, coef, result, created_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?)''',
              (uid, game, bet, win, coef, result, datetime.now().isoformat()))
    won = 1 if win > 0 else 0
    c.execute('''UPDATE users SET total_wagered = total_wagered + ?,
                 total_won = total_won + ?, games_played = games_played + 1,
                 games_won = games_won + ?, games_lost = games_lost + ?
                 WHERE user_id=?''', (bet, win, won, 1 - won, uid))
    conn.commit()

def add_transaction(uid, type_, amount, currency, tx_hash, status, reason=''):
    c.execute('''INSERT INTO transactions (user_id, type, amount, currency, tx_hash, status, reason, created_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (uid, type_, amount, currency, tx_hash, status, reason, datetime.now().isoformat()))
    conn.commit(); return c.lastrowid

def get_pending_withdrawals():
    c.execute('''SELECT id, user_id, amount, currency, created_at
                 FROM transactions WHERE type='withdraw' AND status='pending'
                 ORDER BY id DESC''')
    return c.fetchall()

def approve_withdrawal(tx_id):
    c.execute("UPDATE transactions SET status='confirmed' WHERE id=?", (tx_id,)); conn.commit()

def reject_withdrawal(tx_id, reason):
    c.execute("SELECT user_id, amount FROM transactions WHERE id=?", (tx_id,))
    row = c.fetchone()
    if row:
        update_balance(row[0], row[1])
        c.execute("UPDATE transactions SET status='rejected', reason=? WHERE id=?", (reason, tx_id))
        conn.commit()
    return row

def add_ref_earning(user_id, from_user, deposit, amount):
    c.execute('''INSERT INTO ref_history (user_id, from_user, deposit, amount, created_at)
                 VALUES (?, ?, ?, ?, ?)''',
              (user_id, from_user, deposit, amount, datetime.now().isoformat()))
    update_ref_balance(user_id, amount); conn.commit()

def create_ticket(uid, message):
    c.execute('''INSERT INTO tickets (user_id, message, status, created_at)
                 VALUES (?, ?, ?, ?)''', (uid, message, 'open', datetime.now().isoformat()))
    conn.commit(); return c.lastrowid

def get_user_tickets(uid):
    c.execute("SELECT id, message, status, admin_reply FROM tickets WHERE user_id=? ORDER BY id DESC", (uid,))
    return c.fetchall()

def get_open_tickets():
    c.execute("SELECT id, user_id, message, created_at FROM tickets WHERE status='open' ORDER BY id DESC")
    return c.fetchall()

def reply_ticket(tid, reply):
    c.execute('''UPDATE tickets SET admin_reply=?, status='answered', closed_at=?
                 WHERE id=?''', (reply, datetime.now().isoformat(), tid)); conn.commit()

def close_ticket(tid):
    c.execute("UPDATE tickets SET status='closed', closed_at=? WHERE id=?",
              (datetime.now().isoformat(), tid)); conn.commit()

# ========== PROMO (1 РАЗ НА ЧЕЛОВЕКА) ==========
def create_promo(code, amount, max_uses):
    c.execute('''INSERT OR REPLACE INTO promos (code, amount, uses, max_uses, created_at)
                 VALUES (?, ?, 0, ?, ?)''', (code, amount, max_uses, datetime.now().isoformat()))
    conn.commit()

def use_promo(code, uid):
    # Проверка: не использовал ли уже
    c.execute("SELECT 1 FROM promo_uses WHERE user_id=? AND code=?", (uid, code))
    if c.fetchone(): return "already_used"
    c.execute("SELECT amount, uses, max_uses FROM promos WHERE code=?", (code,))
    row = c.fetchone()
    if not row: return None
    amount, uses, max_uses = row
    if uses >= max_uses: return "expired"
    c.execute("UPDATE promos SET uses = uses + 1 WHERE code=?", (code,))
    c.execute("INSERT INTO promo_uses (user_id, code, created_at) VALUES (?, ?, ?)",
              (uid, code, datetime.now().isoformat()))
    update_balance(uid, amount); conn.commit()
    return amount

def get_all_promos():
    c.execute("SELECT code, amount, uses, max_uses, created_at FROM promos ORDER BY created_at DESC")
    return c.fetchall()

def delete_promo(code):
    c.execute("DELETE FROM promos WHERE code=?", (code,)); conn.commit()

def add_log(event_type, user_id=0, admin_id=0, data=""):
    c.execute('''INSERT INTO logs (event_type, user_id, admin_id, data, created_at)
                 VALUES (?, ?, ?, ?, ?)''',
              (event_type, user_id, admin_id, data, datetime.now().isoformat()))
    conn.commit()

def get_logs(limit=50, event_type=None):
    if event_type:
        c.execute('''SELECT id, event_type, user_id, admin_id, data, created_at
                     FROM logs WHERE event_type=? ORDER BY id DESC LIMIT ?''', (event_type, limit))
    else:
        c.execute('''SELECT id, event_type, user_id, admin_id, data, created_at
                     FROM logs ORDER BY id DESC LIMIT ?''', (limit,))
    return c.fetchall()

def get_all_users():
    c.execute("SELECT user_id, username FROM users"); return c.fetchall()

def get_users_paged(offset=0, limit=10):
    c.execute('''SELECT user_id, username, balance, is_banned, games_played
                 FROM users ORDER BY created_at DESC LIMIT ? OFFSET ?''', (limit, offset))
    return c.fetchall()

def get_users_count():
    c.execute("SELECT COUNT(*) FROM users"); return c.fetchone()[0]

def get_global_stats():
    c.execute("SELECT COUNT(*) FROM users"); users = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(balance),0) FROM users"); tb = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(bet),0), COALESCE(SUM(win),0) FROM bets")
    row = c.fetchone(); bs, ws = row
    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='deposit' AND status='confirmed'")
    dep = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='withdraw' AND status='confirmed'")
    wd = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM transactions WHERE type='withdraw' AND status='pending'")
    pending = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM tickets WHERE status='open'")
    tks = c.fetchone()[0]
    return {'users': users, 'total_balance': tb, 'bets': bs, 'wins': ws,
            'profit': bs - ws, 'deposits': dep, 'withdrawals': wd,
            'pending_wd': pending, 'tickets': tks}

init_db()
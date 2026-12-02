# logger.py
from database import add_log

def log_register(uid, username, ref_id):
    add_log("register", user_id=uid, data=f"@{username} | ref={ref_id}")

def log_deposit(uid, amount, currency, tx_hash):
    add_log("deposit", user_id=uid, data=f"${amount} {currency} | tx={tx_hash[:16]}")

def log_withdraw(uid, amount, currency, status, reason=""):
    add_log("withdraw", user_id=uid, data=f"${amount} {currency} | {status} | {reason}")

def log_bet(uid, game, bet, win, coef):
    add_log("bet", user_id=uid, data=f"{game} | bet=${bet} | win=${win} | x{coef}")

def log_rig_change(admin_id, old_mode, new_mode):
    add_log("rig", admin_id=admin_id, data=f"{old_mode} -> {new_mode}")

def log_ban(admin_id, uid, reason=""):
    add_log("ban", user_id=uid, admin_id=admin_id, data=reason)

def log_unban(admin_id, uid):
    add_log("unban", user_id=uid, admin_id=admin_id, data="")

def log_admin_balance(admin_id, uid, action, amount):
    add_log("admin_balance", user_id=uid, admin_id=admin_id, data=f"{action} ${amount}")

def log_ref_earning(user_id, from_user, deposit, amount):
    add_log("ref_earning", user_id=user_id, data=f"from={from_user} | dep=${deposit} | +${amount}")

def log_ticket(uid, text):
    add_log("ticket", user_id=uid, data=text[:100])

def log_promo(admin_id, code, amount, max_uses):
    add_log("promo", admin_id=admin_id, data=f"created {code} | ${amount} | max={max_uses}")

def log_promo_use(uid, code, amount):
    add_log("promo", user_id=uid, data=f"used {code} | +${amount}")
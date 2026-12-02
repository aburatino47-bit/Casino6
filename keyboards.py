# keyboards.py
from games import CHOICE_COEF
from currency import fmt
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def _chat_url():
    """Ссылка на игровой чат: из настроек бота (/setchat) или из config.py (GAME_CHAT_URL)."""
    try:
        from database import c
        c.execute("SELECT value FROM settings WHERE key='game_chat_url'")
        r = c.fetchone()
        if r and r[0]:
            return r[0]
    except Exception:
        pass
    try:
        import config
        return getattr(config, "GAME_CHAT_URL", "") or ""
    except Exception:
        return ""


def kb_main():
    rows = [
        [InlineKeyboardButton(text="🎮 PLAY & WIN", callback_data="open_games", style="success")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile", style="primary"), InlineKeyboardButton(text="👥 Рефералка", callback_data="ref", style="primary")],
    ]
    url = _chat_url()
    if url:
        rows.append([InlineKeyboardButton(text="💬 Игровой чат", url=url, style="success")])
    rows.append([InlineKeyboardButton(text="🆘 Поддержка", callback_data="support", style="danger")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_profile():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Пополнить", callback_data="deposit", style="primary"), InlineKeyboardButton(text="💸 Вывод", callback_data="withdraw", style="primary")],
        [InlineKeyboardButton(text="🎁 Промокоды", callback_data="promo", style="success")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")]])

def kb_games():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎰 Слоты", callback_data="game_slots", style="success")],
        [InlineKeyboardButton(text="🎲 Кубик", callback_data="game_dice", style="primary"), InlineKeyboardButton(text="✂️ КНБ", callback_data="game_rps", style="primary"), InlineKeyboardButton(text="🎯 Дартс", callback_data="game_darts", style="primary")],
        [InlineKeyboardButton(text="⚽ Футбол", callback_data="game_football", style="primary"), InlineKeyboardButton(text="🏀 Баскет", callback_data="game_basket", style="primary"), InlineKeyboardButton(text="🎳 Боулинг", callback_data="game_bowling", style="primary")],
        [InlineKeyboardButton(text="🟢 Плинко", callback_data="game_plinko", style="success"), InlineKeyboardButton(text="🃏 21", callback_data="game_blackjack", style="success"), InlineKeyboardButton(text="🪙 Монетка", callback_data="game_coinflip", style="success")],
        [InlineKeyboardButton(text="🎪 Колесо", callback_data="game_fortune", style="danger")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")]])

def kb_dice_choice():
    cf = CHOICE_COEF["dice"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"Чётное x{cf['even']}", callback_data="dice_ch_even"), InlineKeyboardButton(text=f"Нечётное x{cf['odd']}", callback_data="dice_ch_odd")],
        [InlineKeyboardButton(text=f"Меньше (1-3) x{cf['low']}", callback_data="dice_ch_low"), InlineKeyboardButton(text=f"Больше (4-6) x{cf['high']}", callback_data="dice_ch_high")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_darts_choice():
    cf = CHOICE_COEF["darts"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🔴 Красное x{cf['red']}", callback_data="dt_red"), InlineKeyboardButton(text=f"⚪ Белое x{cf['white']}", callback_data="dt_white")],
        [InlineKeyboardButton(text=f"❌ Мимо x{cf['miss']}", callback_data="dt_miss"), InlineKeyboardButton(text=f"🎯 Яблочко x{cf['center']}", callback_data="dt_center")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_bowling_choice():
    cf = CHOICE_COEF["bowling"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🤖 Дуэль с ботом x{cf['duel']}", callback_data="bw_duel")],
        [InlineKeyboardButton(text=f"Чётное x{cf['even']}", callback_data="bw_even"), InlineKeyboardButton(text=f"Нечётное x{cf['odd']}", callback_data="bw_odd")],
        [InlineKeyboardButton(text=f"🎳 Страйк x{cf['strike']}", callback_data="bw_strike")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_football_choice():
    cf = CHOICE_COEF["football"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⚽ Гол x{cf['goal']}", callback_data="fb_goal"), InlineKeyboardButton(text=f"🧤 Мимо x{cf['miss']}", callback_data="fb_miss")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_basket_choice():
    cf = CHOICE_COEF["basket"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🏀 Попадание x{cf['hit']}", callback_data="bk_hit"), InlineKeyboardButton(text=f"❌ Мимо x{cf['miss']}", callback_data="bk_miss")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_rps_choice():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🪨 Камень", callback_data="rps_rock"), InlineKeyboardButton(text="✂️ Ножницы", callback_data="rps_scissors"), InlineKeyboardButton(text="📄 Бумага", callback_data="rps_paper")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_coinflip_choice():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🦅 Орёл", callback_data="cf_heads"), InlineKeyboardButton(text="🪙 Решка", callback_data="cf_tails")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="open_games")]])

def kb_support():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Создать тикет", callback_data="ticket_new"), InlineKeyboardButton(text="📜 Мои тикеты", callback_data="ticket_my")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")]])

def kb_back(cb="back_main"):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data=cb)]])

# ========== АДМИНКА ==========
def kb_admin_main(stats):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"👥 Игроки ({stats['users']})", callback_data="adm_users_0")],
        [InlineKeyboardButton(text=f"💸 Заявки ({stats['pending_wd']})", callback_data="adm_wd_list"), InlineKeyboardButton(text=f"🆘 Тикеты ({stats['tickets']})", callback_data="adm_tickets")],
        [InlineKeyboardButton(text="🏆 Топ-10 игроков", callback_data="adm_tops_day")],
        [InlineKeyboardButton(text="⚙️ Подкрутка", callback_data="adm_rig"), InlineKeyboardButton(text="🎁 Промокоды", callback_data="adm_promos")],
        [InlineKeyboardButton(text="📋 Логи", callback_data="adm_logs"), InlineKeyboardButton(text="📢 Рассылка", callback_data="adm_broadcast")]])

def kb_admin_user(uid, is_banned):
    bt = "✅ Разбан" if is_banned else "🚫 Бан"
    bc = f"adm_unban_{uid}" if is_banned else f"adm_ban_{uid}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 + Пополнить", callback_data=f"adm_add_{uid}"), InlineKeyboardButton(text="💰 - Списать", callback_data=f"adm_sub_{uid}")],
        [InlineKeyboardButton(text="✏️ Установить", callback_data=f"adm_set_{uid}")],
        [InlineKeyboardButton(text="🎁 + Реф. баланс", callback_data=f"adm_ref_add_{uid}"), InlineKeyboardButton(text="🎁 - Реф. баланс", callback_data=f"adm_ref_sub_{uid}")],
        [InlineKeyboardButton(text="🎲 Индивид. подкрутка", callback_data=f"adm_custom_rig_{uid}")],
        [InlineKeyboardButton(text=bt, callback_data=bc)],
        [InlineKeyboardButton(text="📩 Написать", callback_data=f"adm_msg_{uid}")],
        [InlineKeyboardButton(text="⬅️ К игрокам", callback_data="adm_users_0")]])

def kb_admin_rig(mode):
    m60 = f"{'✅ ' if mode == '60/40' else ''}60/40"
    m70 = f"{'✅ ' if mode == '70/30' else ''}70/30"
    m80 = f"{'✅ ' if mode == '80/20' else ''}80/20"
    m85 = f"{'✅ ' if mode == '85/15' else ''}85/15"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=m60, callback_data="set_rig_60/40"), InlineKeyboardButton(text=m70, callback_data="set_rig_70/30")],
        [InlineKeyboardButton(text=m80, callback_data="set_rig_80/20"), InlineKeyboardButton(text=m85, callback_data="set_rig_85/15")],
        [InlineKeyboardButton(text="⬅️ В админку", callback_data="adm_main")]])

def kb_admin_wd(tx_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Одобрить", callback_data=f"adm_wd_ok_{tx_id}"), InlineKeyboardButton(text="❌ Отклонить", callback_data=f"adm_wd_no_{tx_id}")]])

def kb_admin_ticket(tid):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Ответить", callback_data=f"adm_tk_reply_{tid}"), InlineKeyboardButton(text="✅ Закрыть", callback_data=f"adm_tk_close_{tid}")]])

def kb_admin_logs():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Пополнения", callback_data="logs_deposit"), InlineKeyboardButton(text="💸 Выводы", callback_data="logs_withdraw")],
        [InlineKeyboardButton(text="🎰 Ставки", callback_data="logs_bet"), InlineKeyboardButton(text="👤 Регистрации", callback_data="logs_register")],
        [InlineKeyboardButton(text="🎁 Промокоды", callback_data="logs_promo"), InlineKeyboardButton(text="🆘 Тикеты", callback_data="logs_ticket")],
        [InlineKeyboardButton(text="🚫 Баны", callback_data="logs_ban"), InlineKeyboardButton(text="💰 Баланс (админ)", callback_data="logs_admin_balance")],
        [InlineKeyboardButton(text="👥 Реф. доходы", callback_data="logs_ref_earning")],
        [InlineKeyboardButton(text="⬅️ В админку", callback_data="adm_main")]])

def kb_admin_promos():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать промокод", callback_data="adm_promo_create")],
        [InlineKeyboardButton(text="📋 Список промокодов", callback_data="adm_promo_list")],
        [InlineKeyboardButton(text="🗑 Удалить промокод", callback_data="adm_promo_delete")],
        [InlineKeyboardButton(text="⬅️ В админку", callback_data="adm_main")]])

def kb_admin_promo_delete_list(promos):
    rows = [[InlineKeyboardButton(text=f"🗑 {p[0]} ({fmt(p[1])})", callback_data=f"adm_promo_del_{p[0]}")] for p in promos]
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_promos")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ================= ЦВЕТА КНОПОК (автоматически для всех кнопок) =================
# style: "success" — зелёный, "primary" — синий, "danger" — красный.
# Правила по тексту кнопки; кнопки, у которых style уже указан вручную, не меняются.
_DANGER_WORDS = ("назад", "отмена", "отменить", "отклонить", "бан", "удалить", "закрыть", "сдаться",
                 "поддержка", "мимо", "красное", "колесо", "стоп", "списать", "- ", "−")
_SUCCESS_WORDS = ("одобрить", "играть", "play", "пополнить", "оплатить", "оплатил", "выдать", "подтвердить",
                  "принять", "разбан", "создать", "начать", "промокод", "слоты", "плинко", "монетка", "21",
                  "гол", "попадание", "страйк", "яблочко", "дуэль", "забрать", "начислить", "+ ")

def _auto_style(text, callback_data=None):
    t = (text or "").lower()
    if any(w in t for w in _DANGER_WORDS):
        return "danger"
    if any(w in t for w in _SUCCESS_WORDS):
        return "success"
    return "primary"

def colorize(markup):
    """Возвращает копию клавиатуры, где каждой кнопке без цвета назначен цвет."""
    if not isinstance(markup, InlineKeyboardMarkup):
        return markup
    rows = []
    for row in markup.inline_keyboard:
        new_row = []
        for btn in row:
            if getattr(btn, "style", None):
                new_row.append(btn)
            else:
                new_row.append(btn.model_copy(update={"style": _auto_style(btn.text, btn.callback_data)}))
        rows.append(new_row)
    return InlineKeyboardMarkup(inline_keyboard=rows)

def _wrap_kb(fn):
    def wrapper(*args, **kwargs):
        return colorize(fn(*args, **kwargs))
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper

# все функции kb_* возвращают уже раскрашенные клавиатуры
for _name, _fn in list(globals().items()):
    if _name.startswith("kb_") and callable(_fn):
        globals()[_name] = _wrap_kb(_fn)

def install_auto_colors(bot):
    """(Необязательно) Красит ВСЕ остальные кнопки, которые создаются прямо в main.py
    (например «Оплатить», «Игры» после раунда). Вызвать один раз после создания bot."""
    try:
        from aiogram.client.session.middlewares.base import BaseRequestMiddleware

        class _ColorMiddleware(BaseRequestMiddleware):
            async def __call__(self, make_request, bot, method):
                try:
                    rm = getattr(method, "reply_markup", None)
                    if isinstance(rm, InlineKeyboardMarkup):
                        method.reply_markup = colorize(rm)
                except Exception:
                    pass
                return await make_request(bot, method)

        bot.session.middleware(_ColorMiddleware())
    except Exception as e:
        print(f"⚠️ Авто-цвета кнопок не подключены: {e}")

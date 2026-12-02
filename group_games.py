# group_games.py — игровой чат FlashWin (v2: новый дизайн)
#
# Подключение в main.py (3 строки):
#   import group_games
#   в async def main():  group_games.register_group(dp, bot, send_live)
#                        await group_games.setup(bot)
#
# Картинки лежат в папке banners/ рядом с main.py (gg_*.jpg) + win.jpg из корня.
# Ссылка на новостной канал: в config.py добавь NEWS_CHANNEL_URL = "https://t.me/твой_канал"
#
# Команды: /bal /pvp /dice /darts /football /basket /bowling /slots /coin /rps
#          /plinko /21 /wheel /top /games /rules
# Ставки $0.1–$30. Все результаты честные: бросок Telegram или SystemRandom.
import asyncio
import html
import os
import random
import time
import uuid
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import (BotCommand, BotCommandScopeAllGroupChats, FSInputFile,
                           InlineKeyboardButton, InlineKeyboardMarkup)

from database import add_bet, c, get_user, update_balance
from games import CHOICE_COEF, DARTS_RING, play_choice_game

try:
    from config import NEWS_CHANNEL_URL
except Exception:
    NEWS_CHANNEL_URL = ""

# ============================ НАСТРОЙКИ ============================
from currency import fmt, GROUP_MIN_BET, GROUP_MAX_BET
MIN_BET = GROUP_MIN_BET
MAX_BET = GROUP_MAX_BET
PVP_FEE = 0.05          # комиссия казино с банка PvP
PVP_TTL = 60            # сколько секунд висит вызов
PVP_MAX_ROUNDS = 3      # перебросы при ничьей
BJ_TTL = 90             # авто-«Хватит» в блэкджеке
CMD_COOLDOWN = 1.5      # пауза между командами одного игрока

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _img(name):
    for p in (os.path.join(BASE_DIR, "banners", name), os.path.join(BASE_DIR, name)):
        if os.path.exists(p):
            return p
    return None


BANNERS = {k: f"gg_{k}.jpg" for k in ("bal", "pvp", "top", "games", "21", "welcome")}
for _game in ("dice", "darts", "football", "basket", "bowling", "slots", "coin", "rps", "plinko", "wheel"):
    BANNERS[_game] = f"gg_{_game}.jpg"
BANNERS["blackjack"] = "gg_21.jpg"
BANNERS["win"] = "win.jpg"
BANNERS["lose"] = "lose.jpg"
_file_ids = {}          # кэш file_id, чтобы не загружать картинки каждый раз

ANIM = {"dice": 2.6, "darts": 2.3, "football": 3.0, "basket": 3.3, "bowling": 3.2, "slots": 2.0}
BOWLING_PINS = {1: 0, 2: 1, 3: 3, 4: 4, 5: 5, 6: 6}

SLOT_SYMS = {0: "BAR", 1: "🍇", 2: "🍋", 3: "7️⃣"}
SLOT_TRIPLE = {64: 25.0, 1: 8.0, 22: 8.0, 43: 8.0}
SLOT_TWO_SEVENS = 1.3
COIN_COEF = 1.9
RPS_COEF = 1.85
PLINKO_W = [1, 3, 8, 15, 23, 30, 23, 15, 8, 3, 1]
PLINKO_C = [7.5, 3.8, 2.2, 1.1, 0.3, 0.15, 0.3, 1.1, 2.2, 3.8, 7.5]
WHEEL = [("x0", 0, 41), ("x0.5", 0.5, 26), ("x1", 1, 16), ("x2", 2, 10), ("x5", 5, 5), ("x10", 10, 2)]
BJ_WIN, BJ_NATURAL = 2.0, 2.5

rng = random.SystemRandom()
router = Router()
router.message.filter(F.chat.type.in_({"group", "supergroup"}))
router.callback_query.filter(F.message.chat.type.in_({"group", "supergroup"}))

_bot = None
_send_live = None
_me = None
_last_cmd = {}
_busy = set()
_pvp = {}
_bj = {}
_used_sel = set()

GAMES = {
    "dice": ("🎲", "Кубик"), "darts": ("🎯", "Дартс"), "football": ("⚽️", "Футбол"),
    "basket": ("🏀", "Баскетбол"), "bowling": ("🎳", "Боулинг"), "slots": ("🎰", "Слоты"),
    "coin": ("🪙", "Монетка"), "rps": ("✂️", "Камень-ножницы-бумага"), "plinko": ("🔴", "Плинко"),
    "wheel": ("🎡", "Колесо удачи"), "blackjack": ("🃏", "Блэкджек"),
}
PVP_GAMES = ("dice", "darts", "bowling", "football", "basket")
DICE_EMOJI = {"dice": "🎲", "darts": "🎯", "football": "⚽️", "basket": "🏀", "bowling": "🎳", "slots": "🎰"}

CHOICES = {
    "dice": {"even": "Чётное", "odd": "Нечётное", "low": "Меньше (1-3)", "high": "Больше (4-6)"},
    "darts": {"red": "🔴 Красное", "white": "⚪ Белое", "miss": "❌ Мимо", "center": "🎯 Яблочко"},
    "football": {"goal": "⚽ Гол", "miss": "🧤 Мимо"},
    "basket": {"hit": "🏀 Попадание", "miss": "❌ Мимо"},
    "bowling": {"duel": "🤖 Дуэль с ботом", "even": "Чётное", "odd": "Нечётное", "strike": "🎳 Страйк"},
    "coin": {"heads": "🦅 Орёл", "tails": "🪙 Решка"},
    "rps": {"rock": "🪨 Камень", "scissors": "✂️ Ножницы", "paper": "📄 Бумага"},
}
ALIASES = {
    "dice": {"even": ("even", "чет", "чёт", "четное", "чётное"), "odd": ("odd", "нечет", "нечёт", "нечетное", "нечётное"),
             "low": ("low", "меньше", "м"), "high": ("high", "больше", "б")},
    "darts": {"red": ("red", "красное", "красный", "к"), "white": ("white", "белое", "белый", "б"),
              "miss": ("miss", "мимо"), "center": ("center", "центр", "яблочко", "bull")},
    "football": {"goal": ("goal", "гол"), "miss": ("miss", "мимо")},
    "basket": {"hit": ("hit", "попал", "попадание", "гол"), "miss": ("miss", "мимо")},
    "bowling": {"duel": ("duel", "дуэль", "бот", "bot"), "even": ("even", "чет", "чёт", "четное", "чётное"),
                "odd": ("odd", "нечет", "нечёт", "нечетное", "нечётное"), "strike": ("strike", "страйк")},
    "coin": {"heads": ("heads", "орел", "орёл", "о"), "tails": ("tails", "решка", "р")},
    "rps": {"rock": ("rock", "камень", "к"), "scissors": ("scissors", "ножницы", "н"), "paper": ("paper", "бумага", "б")},
}
PVP_ALIASES = {"dice": ("dice", "кубик", "кости", "кубики"), "darts": ("darts", "дартс"),
               "bowling": ("bowling", "боулинг"), "football": ("football", "футбол"),
               "basket": ("basket", "баскет", "баскетбол")}


def coef_of(game, choice):
    if game == "coin":
        return COIN_COEF
    if game == "rps":
        return RPS_COEF
    return CHOICE_COEF[game][choice]


# ============================ ДИЗАЙН ============================
LINE = "▰▰▰▰▰▰▰▰▰▰▰▰▰"
THIN = "┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈"


money = fmt


def bq(text):
    return f"<blockquote>{text}</blockquote>"


def bar(v, mx=6):
    v = max(0, min(mx, int(v)))
    return "▰" * v + "▱" * (mx - v)


def user_link(user):
    return f"<a href='tg://user?id={user.id}'>{html.escape(user.full_name or str(user.id))}</a>"


def result_card(user, game, won, lines, bet, win, coef, bal):
    emo, title = GAMES[game]
    if won:
        if coef >= 10:
            head = "💎✨ <b>МЕГА-ВЫИГРЫШ</b> ✨💎"
        elif coef >= 5:
            head = "🔥🎉 <b>КРУПНЫЙ ВЫИГРЫШ</b> 🎉🔥"
        else:
            head = "✨🎉 <b>ПОБЕДА</b> 🎉✨"
    else:
        head = "🔴 <b>ПРОИГРЫШ</b> 🔴"
    t = (f"{head}\n{LINE}\n{emo} <b>{title}</b>  ·  {user_link(user)}\n\n{bq(lines)}\n"
         f"💳 Ставка: <b>{money(bet)}</b>\n")
    if won:
        t += f"⚡ Коэффициент: <b>x{coef:g}</b>\n💰 Выигрыш: <b>+{money(win)}</b>\n"
    else:
        t += f"💸 Потеряно: <b>-{money(bet)}</b>\n"
    return t + f"{LINE}\n🎰 Баланс: <b>{money(bal)}</b>"


async def get_me():
    global _me
    if not _me:
        _me = await _bot.get_me()
    return _me


# ============================ ОТПРАВКА КАРТОЧЕК ============================
def _photo_arg(key):
    path = _img(BANNERS.get(key, "")) if key else None
    if not path:
        return None, None
    return (_file_ids.get(key) or FSInputFile(path)), key


def _remember(key, msg):
    if key and msg and getattr(msg, "photo", None) and key not in _file_ids:
        try:
            _file_ids[key] = msg.photo[-1].file_id
        except Exception:
            pass


async def say(chat_id, text, kb=None, photo=None):
    """Новая карточка в чат: с баннером, если он есть, иначе текстом."""
    arg, key = _photo_arg(photo)
    try:
        if arg:
            m = await _bot.send_photo(chat_id, arg, caption=text, reply_markup=kb, parse_mode="HTML")
            _remember(key, m)
            return m
    except Exception as e:
        print(f"⚠️ Баннер не отправился ({photo}): {e}")
    return await _bot.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)


async def reply_card(message, text, kb=None, photo=None):
    """Карточка ответом на команду игрока."""
    arg, key = _photo_arg(photo)
    try:
        if arg:
            m = await message.reply_photo(arg, caption=text, reply_markup=kb, parse_mode="HTML")
            _remember(key, m)
            return m
    except Exception as e:
        print(f"⚠️ Баннер не отправился ({photo}): {e}")
    return await message.reply(text, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)


async def edit_card(chat_id, msg_id, text, kb=None):
    """Правка карточки: подпись под баннером или обычный текст."""
    try:
        await _bot.edit_message_caption(chat_id=chat_id, message_id=msg_id, caption=text, reply_markup=kb, parse_mode="HTML")
        return
    except Exception as e:
        if "not modified" in str(e).lower():
            return
    try:
        await _bot.edit_message_text(text, chat_id=chat_id, message_id=msg_id, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


async def edit_cb_card(cb, text, kb=None):
    await edit_card(cb.message.chat.id, cb.message.message_id, text, kb)


# ============================ УТИЛИТЫ ============================
def parse_bet(text):
    try:
        v = round(float(str(text).replace(",", ".")), 2)
    except Exception:
        return None
    return v if MIN_BET <= v <= MAX_BET else False


def find_choice(game, word):
    word = (word or "").lower().strip()
    for code, names in ALIASES.get(game, {}).items():
        if word in names:
            return code
    return None


def B(text, data=None, style=None, url=None):
    kw = {"text": text}
    if data is not None:
        kw["callback_data"] = data
    if url is not None:
        kw["url"] = url
    if style:
        kw["style"] = style
    return InlineKeyboardButton(**kw)


def reserve(uid, amount):
    u = get_user(uid)
    if not u or (u[2] or 0) + 1e-9 < amount:
        return False
    update_balance(uid, -amount)
    return True


def balance_of(uid):
    u = get_user(uid)
    return (u[2] or 0) if u else 0


def too_fast(uid):
    now = time.monotonic()
    if now - _last_cmd.get(uid, 0) < CMD_COOLDOWN:
        return True
    _last_cmd[uid] = now
    return False


def pay_kb(owner, with_wd=True):
    """Кнопки «Пополнить / Вывод»: нажать может только их владелец."""
    row = [B("💰 Пополнить", f"gb|dep|{owner}", "success")]
    if with_wd:
        row.append(B("💸 Вывод", f"gb|wd|{owner}", "primary"))
    return InlineKeyboardMarkup(inline_keyboard=[row])


async def need_start(message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[B("🚀 Запустить бота", f"gb|start|{message.from_user.id}", "success")]])
    await reply_card(message, f"🔒 <b>Нужна регистрация</b>\n{LINE}\nТвой игровой счёт создаётся в личке с ботом.\n"
                              f"Запусти бота и возвращайся 👇", kb, "welcome")


async def check_player(message, user):
    u = get_user(user.id)
    if not u:
        await need_start(message)
        return None
    if u[13]:
        await message.reply("🚫 Ваш аккаунт заблокирован.")
        return None
    return u


async def not_enough(message, uid, bet):
    await message.reply(f"❌ <b>Недостаточно средств</b>\n{THIN}\n🎰 Баланс: <b>{money(balance_of(uid))}</b>\n💳 Нужно: <b>{money(bet)}</b>",
                        reply_markup=pay_kb(uid, with_wd=False), parse_mode="HTML")


def settle(uid, game, bet, win, coef):
    win = round(win, 2)
    if win > 0:
        update_balance(uid, win)
    add_bet(uid, game, bet, win, coef, "win" if win > 0 else "lose")
    u = get_user(uid)
    if _send_live and u:
        asyncio.create_task(_send_live(u[1], game, win, bet))
    return balance_of(uid)


async def throw(chat_id, emoji):
    m = await _bot.send_dice(chat_id, emoji=emoji)
    return m.dice.value


# ============================ КНОПКИ КОШЕЛЬКА (только владелец) ============================
@router.callback_query(F.data.startswith("gb|"))
async def cb_wallet(cb):
    _, action, owner = cb.data.split("|")
    if cb.from_user.id != int(owner):
        await cb.answer("🔒 Это кнопки другого игрока. Введи /bal сам.", show_alert=True)
        return
    me = await get_me()
    param = {"dep": "dep", "wd": "wd", "start": "group"}.get(action, "group")
    try:
        await cb.answer(url=f"https://t.me/{me.username}?start={param}")
    except Exception:
        await cb.answer("Открой бота в личке и нажми /start", show_alert=True)


# ============================ ПРИВЕТСТВИЕ И ПРАВИЛА ============================
def rules_text():
    return (f"📜 <b>ПРАВИЛА ЧАТА</b>\n{LINE}\n"
            f"1️⃣ Играй только на деньги, которые не жалко потерять. Участие с <b>18 лет</b>.\n"
            f"2️⃣ Ставки от <b>{money(MIN_BET)}</b> до <b>{money(MAX_BET)}</b>. В PvP комиссия <b>{int(PVP_FEE*100)}%</b> с банка.\n"
            f"3️⃣ Один человек — один аккаунт. Обман и мультиаккаунты — бан.\n"
            f"4️⃣ Без спама, рекламы и ссылок на сторонние проекты.\n"
            f"5️⃣ Уважай других игроков. Оскорбления — мут или бан.\n"
            f"6️⃣ Результаты определяют броски Telegram и честный генератор, споры решает администрация.")


def welcome_kb():
    me_name = _me.username if _me else ""
    rows = []
    row = []
    if NEWS_CHANNEL_URL:
        row.append(B("📢 Новости", url=NEWS_CHANNEL_URL, style="primary"))
    if me_name:
        row.append(B("🤖 Наш бот", url=f"https://t.me/{me_name}", style="success"))
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


@router.message(F.new_chat_members)
async def on_new_members(message):
    me = await get_me()
    members = [u for u in message.new_chat_members if not u.is_bot or u.id == me.id]
    if any(u.id == me.id for u in members):
        text = (f"👋 <b>Всем привет! Я бот FlashWin</b> 🎰\n{LINE}\n"
                f"Здесь можно играть прямо в чате: игры против бота и PvP-дуэли 1 на 1.\n\n"
                f"🚀 <b>Быстрый старт</b>\n▫️ /bal — кошелёк\n▫️ /games — все команды\n▫️ /pvp <code>100</code> — вызвать на дуэль\n\n{rules_text()}")
        await say(message.chat.id, text, welcome_kb(), "welcome")
        return
    if not members:
        return
    names = ", ".join(user_link(u) for u in members[:5])
    text = (f"👋 <b>Привет, {names}!</b>\nДобро пожаловать в игровой чат <b>FlashWin</b> 🎰\n{LINE}\n"
            f"Играй против бота и вызывай друзей на PvP-дуэли 1 на 1 — прямо здесь, в чате.\n\n"
            f"🚀 <b>С чего начать</b>\n▫️ /bal — твой кошелёк\n▫️ /games — все команды\n▫️ /pvp <code>100</code> — дуэль на 100 FC\n\n"
            f"{rules_text()}\n\n📢 Новости и бонусы — в нашем канале, игры и счёт — в боте 👇")
    await say(message.chat.id, text, welcome_kb(), "welcome")


@router.message(Command("rules"))
async def cmd_rules(message, command: CommandObject):
    if too_fast(message.from_user.id):
        return
    await get_me()
    await reply_card(message, rules_text(), welcome_kb(), "welcome")


# ============================ /bal ============================
@router.message(Command("bal", "balance"))
async def cmd_bal(message, command: CommandObject):
    uid = message.from_user.id
    if too_fast(uid):
        return
    u = await check_player(message, message.from_user)
    if not u:
        return
    played, wins = (u[10] or 0), (u[11] or 0)
    rate = int(round(wins / played * 100)) if played else 0
    stats = "\n".join([f"🎮 Игр: <b>{played}</b>", f"🏆 Побед: <b>{wins}</b>",
                       f"📈 Винрейт: <b>{rate}%</b> {bar(round(rate / 100 * 6))}"])
    text = (f"💼 <b>КОШЕЛЁК</b>\n{LINE}\n"
            f"👤 {user_link(message.from_user)}   🆔 <code>{html.escape(str(u[1]))}</code>\n\n"
            f"💵 <b>БАЛАНС</b>\n<b>{money(u[2] or 0)}</b>\n\n"
            f"{bq(stats)}\n"
            f"{LINE}\n🔒 <i>Кнопки доступны только тебе</i>")
    await reply_card(message, text, pay_kb(uid), "bal")


# ============================ /help /games ============================
def help_text():
    return (f"🎮 <b>ИГРОВОЙ ЧАТ FLASHWIN</b>\n{LINE}\n"
            f"💼 <b>Профиль</b>\n▫️ /bal — кошелёк, пополнение, вывод\n▫️ /top — лучшие за 24 часа\n▫️ /rules — правила\n\n"
            f"⚔️ <b>PvP 1 на 1</b>\n▫️ /pvp <code>100</code> — дуэль на кубиках\n"
            f"▫️ /pvp <code>200 дартс</code> · боулинг · футбол · баскет\n\n"
            f"🎲 <b>Игры против бота</b>\n"
            f"🎲 /dice · 🎯 /darts · ⚽️ /football\n🏀 /basket · 🎳 /bowling · 🎰 /slots\n"
            f"🪙 /coin · ✂️ /rps · 🔴 /plinko\n🃏 /21 · 🎡 /wheel\n\n"
            f"💡 Пример: <code>/darts 50</code> или сразу <code>/darts 50 красное</code>\n"
            f"✍️ Можно без «/»: <code>кубик 0.5</code> · <code>кубик все</code> · <code>дартс 1 красное</code>\n"
            f"<code>б</code> / <code>бал</code> — баланс · <code>деп</code> · <code>вывод</code> · <code>пвп 2 дартс</code> · <code>топ</code>\n{LINE}")


@router.message(Command("help", "games", "commands"))
async def cmd_help(message, command: CommandObject):
    if too_fast(message.from_user.id):
        return
    await reply_card(message, help_text(), None, "games")


# ============================ /top ============================
@router.message(Command("top"))
async def cmd_top(message, command: CommandObject):
    if too_fast(message.from_user.id):
        return
    since = (datetime.now() - timedelta(days=1)).isoformat()
    c.execute('''SELECT u.username, SUM(b.bet) t FROM bets b JOIN users u ON u.user_id=b.user_id
                 WHERE b.created_at > ? GROUP BY b.user_id ORDER BY t DESC LIMIT 5''', (since,))
    wager = c.fetchall()
    c.execute('''SELECT u.username, SUM(b.win) t FROM bets b JOIN users u ON u.user_id=b.user_id
                 WHERE b.created_at > ? GROUP BY b.user_id HAVING t > 0 ORDER BY t DESC LIMIT 5''', (since,))
    wins = c.fetchall()
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]

    def block(rows):
        if not rows:
            return "<i>пока пусто — стань первым!</i>"
        top = rows[0][1] or 1
        return "\n".join(f"{medals[i]} <code>{html.escape(str(r[0]))}</code>  <b>{money(r[1])}</b>\n      {bar(round(r[1] / top * 6))}"
                         for i, r in enumerate(rows))

    text = (f"🏆 <b>ТОП ИГРОКОВ · 24 ЧАСА</b>\n{LINE}\n\n🎰 <b>ПО ОБОРОТУ</b>\n{bq(block(wager))}\n"
            f"💰 <b>ПО ВЫИГРЫШАМ</b>\n{bq(block(wins))}\n{LINE}")
    await reply_card(message, text, None, "top")


# ============================ СОЛО-ИГРЫ ============================
def _choice_style(code):
    if code in ("red", "miss"):
        return "danger"
    if code in ("goal", "hit", "strike", "center", "duel"):
        return "success"
    return "primary"


def selection_kb(owner, game, bet):
    rows, row = [], []
    for code, label in CHOICES[game].items():
        row.append(B(f"{label} x{coef_of(game, code):g}", f"gs|{owner}|{game}|{bet}|{code}", _choice_style(code)))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([B("❌ Отмена", f"gx|{owner}", "danger")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def game_command(message, command, game):
    uid = message.from_user.id
    if too_fast(uid):
        return
    u = await check_player(message, message.from_user)
    if not u:
        return
    emo, title = GAMES[game]
    args = (command.args or "").split()
    if not args:
        await reply_card(message, f"{emo} <b>{title.upper()}</b>\n{THIN}\nУкажи ставку: <code>/{command.command} 50</code>\n"
                                  f"<i>от {money(MIN_BET)} до {money(MAX_BET)}</i>", None, game)
        return
    bet = parse_bet(args[0])
    if bet is None or bet is False:
        await message.reply(f"❌ Ставка от {money(MIN_BET)} до {money(MAX_BET)}.\nПример: <code>/{command.command} 50</code>", parse_mode="HTML")
        return
    if balance_of(uid) + 1e-9 < bet:
        await not_enough(message, uid, bet)
        return
    if uid in _busy:
        await message.reply("⏳ Дождись окончания текущей игры.")
        return

    if game in CHOICES:
        choice = find_choice(game, args[1]) if len(args) > 1 else None
        if len(args) > 1 and not choice:
            await message.reply("❓ Не понял выбор. Нажми кнопку ниже:")
        if not choice:
            text = (f"{emo} <b>{title.upper()}</b>\n{LINE}\n👤 {user_link(message.from_user)}\n"
                    f"💳 Ставка: <b>{money(bet)}</b>\n\n👇 <b>Выбери исход</b> <i>(на кнопке — коэффициент)</i>")
            await reply_card(message, text, selection_kb(uid, game, bet), game)
            return
        await run_solo(message.chat.id, message.from_user, game, bet, choice)
    else:
        await run_solo(message.chat.id, message.from_user, game, bet, None)


for _g in ("dice", "darts", "football", "basket", "bowling", "slots", "coin", "rps", "plinko", "wheel"):
    def _make(g):
        @router.message(Command(g))
        async def _handler(message, command: CommandObject):
            await game_command(message, command, g)
        return _handler
    _make(_g)


@router.message(Command("21", "bj", "blackjack"))
async def cmd_blackjack(message, command: CommandObject):
    uid = message.from_user.id
    if too_fast(uid):
        return
    if not await check_player(message, message.from_user):
        return
    args = (command.args or "").split()
    bet = parse_bet(args[0]) if args else None
    if bet is None or bet is False:
        await reply_card(message, f"🃏 <b>БЛЭКДЖЕК</b>\n{THIN}\nУкажи ставку: <code>/21 100</code>\n<i>от {money(MIN_BET)} до {money(MAX_BET)}</i>", None, "21")
        return
    if balance_of(uid) + 1e-9 < bet:
        await not_enough(message, uid, bet)
        return
    if uid in _busy:
        await message.reply("⏳ Дождись окончания текущей игры.")
        return
    await bj_start(message.chat.id, message.from_user, bet)


@router.callback_query(F.data.startswith("gx|"))
async def cb_cancel(cb):
    owner = int(cb.data.split("|")[1])
    if cb.from_user.id != owner:
        await cb.answer("🔒 Это не твоя игра", show_alert=True)
        return
    try:
        await cb.message.delete()
    except Exception:
        pass
    await cb.answer("Отменено")


@router.callback_query(F.data.startswith("gs|"))
async def cb_select(cb):
    _, owner, game, bet, choice = cb.data.split("|")
    owner, bet = int(owner), float(bet)
    if cb.from_user.id != owner:
        await cb.answer("🔒 Это не твоя игра", show_alert=True)
        return
    key = (cb.message.chat.id, cb.message.message_id)
    if key in _used_sel:
        await cb.answer()
        return
    _used_sel.add(key)
    if balance_of(owner) + 1e-9 < bet or owner in _busy:
        _used_sel.discard(key)
        await cb.answer("Недостаточно средств или игра уже идёт", show_alert=True)
        return
    await cb.answer("Погнали! 🚀")
    try:
        await cb.message.delete()
    except Exception:
        pass
    await run_solo(cb.message.chat.id, cb.from_user, game, bet, choice)


async def run_solo(chat_id, user, game, bet, choice):
    uid = user.id
    if uid in _busy:
        return
    if not reserve(uid, bet):
        await _bot.send_message(chat_id, "❌ Недостаточно средств.")
        return
    _busy.add(uid)
    settled = False
    try:
        win, coef, lines, push = await _play(chat_id, user, game, bet, choice)
        if push:
            update_balance(uid, bet)
            settled = True
            bal = balance_of(uid)
            emo, title = GAMES[game]
            await say(chat_id, f"🤝 <b>НИЧЬЯ</b> 🤝\n{LINE}\n{emo} <b>{title}</b>  ·  {user_link(user)}\n\n{bq(lines)}\n"
                               f"↩️ Ставка возвращена\n{LINE}\n🎰 Баланс: <b>{money(bal)}</b>", photo=game)
            return
        settled = True
        bal = settle(uid, game, bet, win, coef if win > 0 else 0)
        card = result_card(user, game, win > 0, lines, bet, win, coef, bal)
        await say(chat_id, card, photo="win" if win > 0 and coef >= 5 else game)
    except Exception as e:
        print(f"⚠️ Ошибка игры {game}: {e}")
        if not settled:
            update_balance(uid, bet)
            await _bot.send_message(chat_id, "⚠️ Что-то пошло не так, ставка возвращена.")
    finally:
        _busy.discard(uid)


async def _play(chat_id, user, game, bet, choice):
    """Возвращает (выигрыш, коэффициент, строки результата, ничья?)."""
    if game in ("dice", "darts", "football", "basket", "bowling"):
        emo = DICE_EMOJI[game]
        label = CHOICES[game][choice]
        pick = f"🎯 Ваш выбор: <b>{label}</b>"
        if game == "bowling" and choice == "duel":
            v = await throw(chat_id, emo)
            await asyncio.sleep(ANIM["bowling"])
            bv = await throw(chat_id, emo)
            await asyncio.sleep(ANIM["bowling"])
            lines = (f"👤 Вы: {bar(BOWLING_PINS[v])} <b>{BOWLING_PINS[v]}</b>\n"
                     f"🤖 Бот: {bar(BOWLING_PINS[bv])} <b>{BOWLING_PINS[bv]}</b>")
            if v == bv:
                return 0, 0, lines, True
            coef = coef_of("bowling", "duel")
            return (round(bet * coef, 2) if v > bv else 0), coef, lines + ("\n\n<b>Вы выбили больше!</b>" if v > bv else "\n\n<b>Бот выбил больше</b>"), False
        val = await throw(chat_id, emo)
        await asyncio.sleep(ANIM[game])
        won, coef = play_choice_game(bet, choice, game, val)
        if game == "dice":
            lines = f"🎲 Выпало: <b>{val}</b>  {bar(val)}\n{pick}"
        elif game == "darts":
            ring = DARTS_RING.get(val)
            names = {"red": "🔴 Красное кольцо", "white": "⚪ Белое кольцо", "miss": "❌ Мимо мишени", "center": "🎯 Яблочко"}
            lines = f"🎯 Дротик попал: <b>{names.get(ring, '?')}</b> (сектор {val})\n{pick}"
        elif game == "football":
            lines = f"⚽️ Результат: <b>{'ГОЛ!' if val >= 3 else 'Мимо'}</b> (сектор {val})\n{pick}"
        elif game == "basket":
            lines = f"🏀 Результат: <b>{'Попадание!' if val >= 4 else 'Мимо'}</b> (сектор {val})\n{pick}"
        else:
            lines = f"🎳 Сбито кеглей: <b>{'СТРАЙК! (6)' if val == 6 else BOWLING_PINS[val]}</b>  {bar(BOWLING_PINS[val])}\n{pick}"
        return (round(bet * coef, 2) if won else 0), coef, lines, False

    if game == "slots":
        val = await throw(chat_id, "🎰")
        await asyncio.sleep(ANIM["slots"])
        v = val - 1
        reels = (v % 4, (v // 4) % 4, (v // 16) % 4)
        coef = SLOT_TRIPLE.get(val) or (SLOT_TWO_SEVENS if sum(1 for r in reels if r == 3) == 2 else 0)
        shown = "  ┃  ".join(SLOT_SYMS[r] for r in reels)
        note = "\n<b>ДЖЕКПОТ 777!</b>" if val == 64 else ("\n<b>Выигрышная комбинация!</b>" if coef else "\nНе повезло, пробуй ещё!")
        return (round(bet * coef, 2) if coef else 0), coef, f"🎰  {shown}{note}", False

    if game == "coin":
        pick = choice
        res = rng.choice(["heads", "tails"])
        side = {"heads": "🦅 Орёл", "tails": "🪙 Решка"}
        m = await _bot.send_message(chat_id, "🪙 Подбрасываем монетку…")
        await asyncio.sleep(1.5)
        try:
            await m.delete()
        except Exception:
            pass
        lines = f"🪙 Выпало: <b>{side[res]}</b>\n🎯 Ваш выбор: <b>{side[pick]}</b>"
        return (round(bet * COIN_COEF, 2) if res == pick else 0), COIN_COEF, lines, False

    if game == "rps":
        beats = {"rock": "scissors", "scissors": "paper", "paper": "rock"}
        names = CHOICES["rps"]
        bot_pick = rng.choice(list(beats))
        lines = f"👤 Вы: <b>{names[choice]}</b>\n🤖 Бот: <b>{names[bot_pick]}</b>"
        if choice == bot_pick:
            return 0, 0, lines, True
        won = beats[choice] == bot_pick
        return (round(bet * RPS_COEF, 2) if won else 0), RPS_COEF, lines + ("\n\n<b>Вы победили!</b>" if won else "\n\n<b>Бот победил</b>"), False

    if game == "plinko":
        idx = rng.choices(range(11), weights=PLINKO_W)[0]
        coef = PLINKO_C[idx]
        board = "".join("🟢" if i == idx else "⚪" for i in range(11))
        m = await _bot.send_message(chat_id, "🔴 Шарик падает…")
        await asyncio.sleep(1.6)
        try:
            await m.delete()
        except Exception:
            pass
        lines = f"{board}\n🔴 Корзина <b>{idx + 1}</b> из 11 · <b>x{coef:g}</b>"
        return round(bet * coef, 2), coef, lines, False

    if game == "wheel":
        label, coef, _w = rng.choices(WHEEL, weights=[w[2] for w in WHEEL])[0]
        m = await _bot.send_message(chat_id, "🎡 Колесо крутится…")
        await asyncio.sleep(1.8)
        try:
            await m.delete()
        except Exception:
            pass
        lines = "  ".join(f"<b>[{w[0]}]</b>" if w[0] == label else w[0] for w in WHEEL) + f"\n\n🎡 Выпало: <b>{label}</b>"
        return round(bet * coef, 2), coef, lines, False

    raise ValueError(game)


# ============================ БЛЭКДЖЕК ============================
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
SUITS = ["♠️", "♥️", "♦️", "♣️"]


def bj_draw():
    return (rng.choice(RANKS), rng.choice(SUITS))


def bj_val(rank):
    return 11 if rank == "A" else (10 if rank in ("J", "Q", "K") else int(rank))


def bj_total(cards):
    t = sum(bj_val(r) for r, _ in cards)
    aces = sum(1 for r, _ in cards if r == "A")
    while t > 21 and aces:
        t -= 10
        aces -= 1
    return t


def bj_fmt(cards, hide_second=False):
    if hide_second:
        return f"<code>{cards[0][0]}{cards[0][1]}</code> <code>🂠</code>"
    return " ".join(f"<code>{r}{s}</code>" for r, s in cards)


def bj_kb(gid):
    return InlineKeyboardMarkup(inline_keyboard=[[B("🃏 Взять карту", f"bj|hit|{gid}", "success"), B("✋ Хватит", f"bj|std|{gid}", "danger")]])


def bj_text(g, reveal=False, footer=""):
    pt = bj_total(g["player"])
    me_line = f"🧑 <b>Ты:</b> {bj_fmt(g['player'])}  →  <b>{pt}</b>"
    dealer_total = f"  →  <b>{bj_total(g['dealer'])}</b>" if reveal else ""
    dealer_line = f"🎩 <b>Дилер:</b> {bj_fmt(g['dealer'], hide_second=not reveal)}{dealer_total}"
    return (f"🃏 <b>БЛЭКДЖЕК</b> 🃏\n{LINE}\n👤 {user_link(g['user'])}  ·  💳 <b>{money(g['bet'])}</b>\n\n"
            f"{bq(me_line + chr(10) + dealer_line)}\n{LINE}\n{footer}")


async def bj_start(chat_id, user, bet):
    uid = user.id
    if not reserve(uid, bet):
        await _bot.send_message(chat_id, "❌ Недостаточно средств.")
        return
    _busy.add(uid)
    gid = uuid.uuid4().hex[:8]
    g = {"user": user, "bet": bet, "player": [bj_draw(), bj_draw()], "dealer": [bj_draw(), bj_draw()],
         "done": False, "chat": chat_id, "msg": None}
    _bj[gid] = g
    if bj_total(g["player"]) == 21:
        m = await say(chat_id, "🃏 Раздаём карты…", photo="21")
        g["msg"] = m.message_id
        await bj_finish(gid)
        return
    m = await say(chat_id, bj_text(g, footer="👇 Берёшь карту или хватит?"), kb=bj_kb(gid), photo="21")
    g["msg"] = m.message_id
    asyncio.create_task(_bj_timeout(gid))


async def _bj_timeout(gid):
    await asyncio.sleep(BJ_TTL)
    g = _bj.get(gid)
    if g and not g["done"]:
        await bj_finish(gid)


@router.callback_query(F.data.startswith("bj|"))
async def cb_bj(cb):
    _, action, gid = cb.data.split("|")
    g = _bj.get(gid)
    if not g or g["done"]:
        await cb.answer("Игра уже завершена", show_alert=True)
        return
    if cb.from_user.id != g["user"].id:
        await cb.answer("🔒 Это не твоя игра", show_alert=True)
        return
    if action == "hit":
        g["player"].append(bj_draw())
        if bj_total(g["player"]) >= 21:
            await cb.answer()
            await bj_finish(gid)
            return
        await cb.answer()
        await edit_cb_card(cb, bj_text(g, footer="👇 Берёшь карту или хватит?"), bj_kb(gid))
        return
    await cb.answer()
    await bj_finish(gid)


async def bj_finish(gid):
    g = _bj.get(gid)
    if not g or g["done"]:
        return
    g["done"] = True
    user, bet = g["user"], g["bet"]
    uid = user.id
    try:
        p_total = bj_total(g["player"])
        natural = len(g["player"]) == 2 and p_total == 21
        if p_total <= 21:
            while bj_total(g["dealer"]) < 17:
                g["dealer"].append(bj_draw())
        d_total = bj_total(g["dealer"])
        dealer_natural = len(g["dealer"]) == 2 and d_total == 21
        if p_total > 21:
            win, coef, note = 0, 0, "💥 Перебор. Дилер выиграл."
        elif natural and not dealer_natural:
            win, coef, note = bet * BJ_NATURAL, BJ_NATURAL, "🎉 БЛЭКДЖЕК!"
        elif d_total > 21:
            win, coef, note = bet * BJ_WIN, BJ_WIN, "🎩 У дилера перебор. Ты выиграл!"
        elif p_total > d_total:
            win, coef, note = bet * BJ_WIN, BJ_WIN, f"🏆 Ты выиграл ({p_total} против {d_total})!"
        elif p_total == d_total:
            win, coef, note = bet, 1, f"🤝 Ничья ({p_total}). Ставка возвращена."
        else:
            win, coef, note = 0, 0, f"Дилер выиграл ({d_total} против {p_total})."
        push = p_total == d_total and p_total <= 21 and (not natural or dealer_natural)
        if push:
            update_balance(uid, bet)
            footer = f"{note}\n🎰 Баланс: <b>{money(balance_of(uid))}</b>"
        else:
            bal = settle(uid, "blackjack", bet, win, coef if win > 0 else 0)
            footer = (f"{note}\n💰 Выигрыш: <b>+{money(win)}</b>  <i>(x{coef:g})</i>\n🎰 Баланс: <b>{money(bal)}</b>" if win > 0
                      else f"{note}\n💸 Потеряно: <b>-{money(bet)}</b>\n🎰 Баланс: <b>{money(bal)}</b>")
        await edit_card(g["chat"], g["msg"], bj_text(g, reveal=True, footer=footer))
    except Exception as e:
        print(f"⚠️ Ошибка блэкджека: {e}")
        update_balance(uid, bet)
    finally:
        _busy.discard(uid)
        _bj.pop(gid, None)


# ============================ PVP ============================
def pvp_card(ch, status="open", extra=""):
    emo, title = GAMES[ch["game"]]
    bet = ch["bet"]
    bank = round(bet * 2, 2)
    prize = round(bank * (1 - PVP_FEE), 2)
    head = {"open": "⚔️ <b>PVP ДУЭЛЬ</b> ⚔️", "playing": "🔥 <b>БОЙ НАЧАЛСЯ</b> 🔥",
            "expired": "⌛ <b>ВЫЗОВ ИСТЁК</b>", "cancel": "🚫 <b>ВЫЗОВ ОТМЕНЁН</b>"}[status]
    foe = ch.get("b_link") or "<i>ждём соперника…</i>"
    info = "\n".join([f"💳 Ставка: <b>{money(bet)}</b> с каждого",
                      f"🏆 Победитель получит: <b>{money(prize)}</b>",
                      f"🏦 Банк {money(bank)} − комиссия {int(PVP_FEE * 100)}%"])
    t = (f"{head}\n{LINE}\n{emo} <b>{title}</b>\n\n"
         f"🔵 {ch['a_link']}\n        🆚\n⚪ {foe}\n\n{bq(info)}\n")
    return t + (f"{LINE}\n{extra}" if extra else LINE)


@router.message(Command("pvp"))
async def cmd_pvp(message, command: CommandObject):
    uid = message.from_user.id
    if too_fast(uid):
        return
    if not await check_player(message, message.from_user):
        return
    args = (command.args or "").split()
    bet = parse_bet(args[0]) if args else None
    if bet is None:
        await message.reply(f"⚔️ <b>PVP ДУЭЛЬ</b>\n{THIN}\nПример: <code>/pvp 100</code> или <code>/pvp 200 дартс</code>\n"
                            f"Игры: кубик, дартс, боулинг, футбол, баскет\n<i>ставка от {money(MIN_BET)} до {money(MAX_BET)}</i>", parse_mode="HTML")
        return
    if bet is False:
        await message.reply(f"❌ Ставка от {money(MIN_BET)} до {money(MAX_BET)}.")
        return
    game = "dice"
    if len(args) > 1:
        word = args[1].lower()
        game = next((g for g, names in PVP_ALIASES.items() if word in names), None)
        if not game:
            await message.reply("❓ Такой игры для PvP нет. Доступно: кубик, дартс, боулинг, футбол, баскет.")
            return
    if any(ch["a_id"] == uid and ch["status"] == "open" for ch in _pvp.values()):
        await message.reply("⏳ У тебя уже есть открытый вызов. Дождись соперника или отмени его.")
        return
    if uid in _busy:
        await message.reply("⏳ Дождись окончания текущей игры.")
        return
    if not reserve(uid, bet):
        await not_enough(message, uid, bet)
        return
    _busy.add(uid)
    pid = uuid.uuid4().hex[:8]
    ch = {"id": pid, "chat": message.chat.id, "a_id": uid, "a_link": user_link(message.from_user), "a_user": message.from_user,
          "bet": bet, "game": game, "status": "open", "msg": None}
    _pvp[pid] = ch
    kb = InlineKeyboardMarkup(inline_keyboard=[[B(f"⚔️ Принять вызов {money(bet)}", f"pv|acc|{pid}", "success"),
                                                B("❌ Отмена", f"pv|can|{pid}", "danger")]])
    m = await reply_card(message, pvp_card(ch, extra=f"⏳ Вызов действует {PVP_TTL} сек."), kb, "pvp")
    ch["msg"] = m.message_id
    asyncio.create_task(_pvp_expire(pid))


async def _pvp_expire(pid):
    await asyncio.sleep(PVP_TTL)
    ch = _pvp.get(pid)
    if ch and ch["status"] == "open":
        ch["status"] = "expired"
        _busy.discard(ch["a_id"])
        update_balance(ch["a_id"], ch["bet"])
        await edit_card(ch["chat"], ch["msg"], pvp_card(ch, "expired", "↩️ Ставка возвращена."))
        _pvp.pop(pid, None)


@router.callback_query(F.data.startswith("pv|can|"))
async def cb_pvp_cancel(cb):
    pid = cb.data.split("|")[2]
    ch = _pvp.get(pid)
    if not ch or ch["status"] != "open":
        await cb.answer("Вызов уже недоступен", show_alert=True)
        return
    if cb.from_user.id != ch["a_id"]:
        await cb.answer("🔒 Отменить может только автор вызова", show_alert=True)
        return
    ch["status"] = "cancel"
    _busy.discard(ch["a_id"])
    update_balance(ch["a_id"], ch["bet"])
    await cb.answer("Вызов отменён")
    await edit_cb_card(cb, pvp_card(ch, "cancel", "↩️ Ставка возвращена."))
    _pvp.pop(pid, None)


def pvp_score(game, val):
    if game == "football":
        return 1 if val >= 3 else 0
    if game == "basket":
        return 1 if val >= 4 else 0
    return val


def pvp_show(game, val):
    if game == "football":
        return "ГОЛ ⚽️" if val >= 3 else "мимо"
    if game == "basket":
        return "попал 🏀" if val >= 4 else "мимо"
    if game == "bowling":
        return f"{BOWLING_PINS[val]} кегл. {bar(BOWLING_PINS[val])}"
    if game == "darts":
        return {1: "мимо", 6: "яблочко 🎯"}.get(val, f"сектор {val}") + f" {bar(val)}"
    return f"{val} {bar(val)}"


@router.callback_query(F.data.startswith("pv|acc|"))
async def cb_pvp_accept(cb):
    pid = cb.data.split("|")[2]
    ch = _pvp.get(pid)
    if not ch or ch["status"] != "open":
        await cb.answer("Вызов уже недоступен", show_alert=True)
        return
    b = cb.from_user
    if b.id == ch["a_id"]:
        await cb.answer("Нельзя принять свой вызов", show_alert=True)
        return
    ub = get_user(b.id)
    if not ub:
        await cb.answer("Сначала запусти бота в личке", show_alert=True)
        return
    if ub[13]:
        await cb.answer("Аккаунт заблокирован", show_alert=True)
        return
    if b.id in _busy:
        await cb.answer("Дождись окончания своей игры", show_alert=True)
        return
    if not reserve(b.id, ch["bet"]):
        await cb.answer("Недостаточно средств", show_alert=True)
        return
    ch["status"] = "playing"
    ch["b_id"], ch["b_link"], ch["b_user"] = b.id, user_link(b), b
    _busy.update({ch["a_id"], b.id})
    await cb.answer("Бой начался! ⚔️")
    try:
        await _pvp_play(ch)
    except Exception as e:
        print(f"⚠️ Ошибка PvP: {e}")
        update_balance(ch["a_id"], ch["bet"])
        update_balance(ch["b_id"], ch["bet"])
        await _bot.send_message(ch["chat"], "⚠️ Что-то пошло не так, ставки возвращены.")
    finally:
        _busy.discard(ch["a_id"])
        _busy.discard(ch["b_id"])
        _pvp.pop(pid, None)


async def _pvp_play(ch):
    chat, game, bet = ch["chat"], ch["game"], ch["bet"]
    emo, title = GAMES[game]
    rows = []
    winner = None
    for rnd in range(1, PVP_MAX_ROUNDS + 1):
        scores = {}
        for who in ("a", "b"):
            link = ch[f"{who}_link"]
            status = "\n".join(rows) + (("\n" if rows else "") + f"{emo} Бросает {link}…")
            await edit_card(chat, ch["msg"], pvp_card(ch, "playing", status))
            val = await throw(chat, DICE_EMOJI[game])
            await asyncio.sleep(ANIM[game])
            scores[who] = (val, pvp_score(game, val))
            rows.append(f"{emo} {link}: <b>{pvp_show(game, val)}</b>")
        if scores["a"][1] != scores["b"][1]:
            winner = "a" if scores["a"][1] > scores["b"][1] else "b"
            break
        rows.append("🤝 Ничья! Перебрасываем…" if rnd < PVP_MAX_ROUNDS else "🤝 Снова ничья.")
    bank = round(bet * 2, 2)
    a_id, b_id = ch["a_id"], ch["b_id"]
    body = "\n".join(rows)
    if winner is None:
        update_balance(a_id, bet)
        update_balance(b_id, bet)
        await edit_card(chat, ch["msg"], pvp_card(ch, "playing", body + f"\n\n↩️ Ничья после {PVP_MAX_ROUNDS} раундов, ставки возвращены."))
        return
    prize = round(bank * (1 - PVP_FEE), 2)
    w_id, l_id = (a_id, b_id) if winner == "a" else (b_id, a_id)
    w_link = ch[f"{winner}_link"]
    settle(w_id, f"pvp_{game}", bet, prize, round(prize / bet, 2))
    settle(l_id, f"pvp_{game}", bet, 0, 0)
    text = (f"👑 <b>ПОБЕДИТЕЛЬ</b> 👑\n{LINE}\n🏆 {w_link} забирает <b>+{money(prize)}</b>\n\n"
            f"{emo} <b>{title}</b>  ·  {ch['a_link']} ⚔️ {ch['b_link']}\n\n{bq(body)}\n"
            f"{LINE}\n🏦 Комиссия: {money(bank - prize)}")
    try:
        await _bot.delete_message(chat, ch["msg"])
    except Exception:
        pass
    await say(chat, text, photo="win")


# ============================ ТЕКСТОВЫЕ КОМАНДЫ БЕЗ "/" ============================
# Примеры: «кубик 0.5», «кубик все», «дартс 1 красное», «21 5», «пвп 2 дартс»,
#          «б» / «бал» / «баланс», «деп 0.05», «вывод», «топ», «игры», «правила»
TEXT_GAMES = {
    "кубик": "dice", "кубики": "dice", "кости": "dice", "dice": "dice",
    "дартс": "darts", "darts": "darts",
    "футбол": "football", "football": "football",
    "баскет": "basket", "баскетбол": "basket", "basket": "basket",
    "боулинг": "bowling", "bowling": "bowling",
    "слоты": "slots", "слот": "slots", "slots": "slots",
    "монетка": "coin", "монета": "coin", "coin": "coin",
    "кнб": "rps", "кнм": "rps", "rps": "rps",
    "плинко": "plinko", "plinko": "plinko",
    "колесо": "wheel", "wheel": "wheel",
    "21": "21", "очко": "21", "бж": "21", "блэкджек": "21", "bj": "21",
}
TEXT_BAL = {"б", "бал", "баланс", "balance", "bal", "кошелек", "кошелёк"}
TEXT_DEP = {"деп", "депозит", "пополнить", "пополнение", "dep"}
TEXT_WD = {"вывод", "вывести", "withdraw"}
TEXT_SIMPLE = {"топ": "top", "top": "top", "игры": "help", "команды": "help", "help": "help",
               "правила": "rules", "rules": "rules"}
ALL_WORDS = {"все", "всё", "all", "allin", "вабанк"}


def _all_in(uid):
    """«Все» = весь баланс, но не больше максимальной ставки."""
    bal = balance_of(uid)
    return str(int(min(bal, MAX_BET) * 100 + 1e-9) / 100)


def _parse_text(message):
    text = (message.text or "").strip()
    if not text or text[0] in "/!":
        return False
    parts = text.lower().split()
    word = parts[0].strip(".!?:;")
    rest = parts[1:]
    if message.from_user is None or message.from_user.is_bot:
        return False
    if len(parts) == 1:
        if word in TEXT_BAL:
            return {"tcmd": ("bal", [])}
        if word in TEXT_SIMPLE:
            return {"tcmd": (TEXT_SIMPLE[word], [])}
        if word in TEXT_DEP:
            return {"tcmd": ("dep", [])}
        if word in TEXT_WD:
            return {"tcmd": ("wd", [])}
        return False
    if word in TEXT_DEP:
        return {"tcmd": ("dep", rest)}
    if word in TEXT_WD:
        return {"tcmd": ("wd", rest)}
    if word == "пвп" or word == "pvp":
        return {"tcmd": ("pvp", rest)}
    if word in TEXT_GAMES:
        first = rest[0].replace(",", ".")
        if first in ALL_WORDS:
            return {"tcmd": (TEXT_GAMES[word], ["__all__"] + rest[1:])}
        try:
            float(first)
        except ValueError:
            return False      # «кубик сегодня упал» — обычная болтовня, не трогаем
        return {"tcmd": (TEXT_GAMES[word], [first] + rest[1:])}
    return False


@router.message(F.text, _parse_text)
async def on_text_command(message, tcmd):
    name, args = tcmd
    uid = message.from_user.id
    if args and args[0] == "__all__":
        args = [_all_in(uid)] + args[1:]
    if args and name not in ("dep", "wd") and args[0] in ALL_WORDS:
        args = [_all_in(uid)] + args[1:]
    cmd_args = " ".join(args) if args else None

    def co(cmd):
        return CommandObject(prefix="/", command=cmd, args=cmd_args)

    if name == "bal":
        await cmd_bal(message, co("bal"))
    elif name == "top":
        await cmd_top(message, co("top"))
    elif name == "help":
        await cmd_help(message, co("help"))
    elif name == "rules":
        await cmd_rules(message, co("rules"))
    elif name == "pvp":
        await cmd_pvp(message, co("pvp"))
    elif name == "21":
        await cmd_blackjack(message, co("21"))
    elif name in GAMES:
        await game_command(message, co(name), name)
    elif name == "dep":
        await group_deposit(message, args[0] if args else None)
    elif name == "wd":
        if too_fast(uid):
            return
        if not await check_player(message, message.from_user):
            return
        kb = InlineKeyboardMarkup(inline_keyboard=[[B("💸 Вывод", f"gb|wd|{uid}", "primary")]])
        await reply_card(message, f"💸 <b>ВЫВОД</b>\n{LINE}\nНажми кнопку — откроется бот с выводом 👇", kb, "bal")


# ============================ ПОПОЛНЕНИЕ ПРЯМО В ЧАТЕ (Crypto Bot) ============================
# «деп 10» → бот сразу выставляет счёт в Crypto Bot, игрок платит и жмёт «Я оплатил».
# Логика зачисления такая же, как в main.py (dep_check_crypto): тот же дедуп по tx_hash,
# те же реф-бонусы и пост в Live. Кнопка «Я оплатил» хранит id счёта в callback_data,
# поэтому работает и после перезапуска бота.
import config as _cfg
import currency as _cur
from crypto import create_invoice, check_invoice
from database import add_transaction, add_ref_earning, conn

try:
    from logger import log_deposit, log_ref_earning
except Exception:
    def log_deposit(*a, **k): pass
    def log_ref_earning(*a, **k): pass

_dep_checking = set()


def _cv(name, default=None):
    return getattr(_cur, name, getattr(_cfg, name, default))


async def group_deposit(message, amount_text):
    uid = message.from_user.id
    if too_fast(uid):
        return
    if not await check_player(message, message.from_user):
        return
    min_dep = _cv("MIN_DEPOSIT_FC", 10)
    try:
        amount = round(float(str(amount_text).replace(",", ".")), 2) if amount_text else None
    except ValueError:
        amount = None
    if amount is None:
        await reply_card(message, f"💰 <b>ПОПОЛНЕНИЕ</b>\n{LINE}\nУкажи сумму: <code>деп {min_dep:g}</code>\n"
                                  f"📥 Минимум: <b>{money(min_dep)}</b>\n💎 Оплата через Crypto Bot", pay_kb(uid, with_wd=False), "bal")
        return
    if amount < min_dep:
        await message.reply(f"❌ Минимальное пополнение: {money(min_dep)}")
        return
    usd = _cur.fc_to_usd_ceil(amount)
    credited = _cur.usd_to_fc(usd)
    asset = _cv("DEFAULT_CURRENCY", "USDT")
    try:
        inv = await create_invoice(usd, asset)
    except Exception as e:
        print(f"⚠️ Crypto Bot (счёт из чата): {e}")
        inv = None
    if not inv:
        await message.reply("❌ Не удалось создать счёт. Попробуй позже или пополни через бота в личке.")
        return
    url = inv.get("bot_invoice_url") or inv.get("pay_url")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [B("💎 Оплатить в Crypto Bot", url=url, style="success")],
        [B("✅ Я оплатил", f"gd|{uid}|{inv['invoice_id']}", "primary")]])
    info = f"💳 К оплате: <b>{usd:.2f} {asset}</b>\n🎰 Получишь: <b>{money(credited)}</b>"
    text = (f"🧾 <b>СЧЁТ CRYPTO BOT</b>\n{LINE}\n👤 {user_link(message.from_user)}\n\n{bq(info)}\n"
            f"⏳ Счёт действует 30 минут\n{LINE}\n👇 Оплати и нажми «Я оплатил»")
    await reply_card(message, text, kb, "bal")


@router.message(Command("dep", "deposit"))
async def cmd_dep(message, command: CommandObject):
    args = (command.args or "").split()
    await group_deposit(message, args[0] if args else None)


@router.callback_query(F.data.startswith("gd|"))
async def cb_deposit_check(cb):
    _, owner, inv_id = cb.data.split("|")
    uid = int(owner)
    if cb.from_user.id != uid:
        await cb.answer("🔒 Это счёт другого игрока", show_alert=True)
        return
    if inv_id in _dep_checking:
        await cb.answer("Проверяю…")
        return
    _dep_checking.add(inv_id)
    try:
        try:
            paid, inv = await check_invoice(inv_id)
        except Exception as e:
            print(f"⚠️ Crypto Bot (проверка из чата): {e}")
            await cb.answer("Ошибка проверки, попробуй через минуту", show_alert=True)
            return
        if not paid:
            if inv and inv.get("status") == "expired":
                await cb.answer("⌛ Счёт истёк. Создай новый: деп <сумма>", show_alert=True)
            else:
                await cb.answer("⏳ Оплата ещё не поступила", show_alert=True)
            return
        # --- без await между проверкой и зачислением: двойное зачисление невозможно ---
        c.execute("SELECT 1 FROM transactions WHERE type='deposit' AND tx_hash=?", (str(inv_id),))
        if c.fetchone():
            await cb.answer("Этот счёт уже зачислен", show_alert=True)
            return
        amount = _cur.usd_to_fc(float(inv["amount"]))
        symbol = _cv("SYMBOL", "FC")
        update_balance(uid, amount)
        add_transaction(uid, "deposit", amount, symbol, str(inv_id), "confirmed")
        c.execute("UPDATE users SET total_deposited = ROUND(total_deposited + ?, 2) WHERE user_id=?", (amount, uid))
        conn.commit()
        # --- дальше можно await ---
        try:
            log_deposit(uid, amount, symbol, str(inv_id))
        except Exception:
            pass
        u = get_user(uid)
        if _send_live_tx and u:
            asyncio.create_task(_send_live_tx(u[1], amount, "deposit"))
        if u and u[4]:
            try:
                ref_bonus = round(amount * (_cv("REF_PERCENT", 30) / 100), 2)
                add_ref_earning(u[4], uid, amount, ref_bonus)
                log_ref_earning(u[4], uid, amount, ref_bonus)
                await _bot.send_message(u[4], f"💸 Реф. бонус!\n\nТвой реферал пополнил баланс на {money(amount)}.\nТвой бонус: +{money(ref_bonus)}")
            except Exception as e:
                print(f"⚠️ Реф-бонус: {e}")
        await cb.answer("Зачислено! ✅")
        await edit_cb_card(cb, f"✅ <b>БАЛАНС ПОПОЛНЕН</b>\n{LINE}\n👤 {user_link(cb.from_user)}\n"
                               f"💰 Зачислено: <b>+{money(amount)}</b>\n🎰 Баланс: <b>{money(balance_of(uid))}</b>")
    finally:
        _dep_checking.discard(inv_id)


# ============================ ПОДКЛЮЧЕНИЕ ============================
_send_live_tx = None


def register_group(dp, bot, send_live=None, send_live_tx=None):
    global _bot, _send_live, _send_live_tx
    _bot, _send_live, _send_live_tx = bot, send_live, send_live_tx
    dp.include_router(router)
    print("✅ Игровой чат подключён")


async def setup(bot):
    try:
        await get_me()
    except Exception as e:
        print(f"⚠️ get_me не удался: {e}")
    try:
        await bot.set_my_commands([
            BotCommand(command="bal", description="💼 Кошелёк, пополнение, вывод"),
            BotCommand(command="pvp", description="⚔️ Дуэль 1 на 1: /pvp 1"),
            BotCommand(command="dice", description="🎲 Кубик"), BotCommand(command="darts", description="🎯 Дартс"),
            BotCommand(command="football", description="⚽️ Футбол"), BotCommand(command="basket", description="🏀 Баскетбол"),
            BotCommand(command="bowling", description="🎳 Боулинг (есть дуэль с ботом)"),
            BotCommand(command="slots", description="🎰 Слоты"), BotCommand(command="coin", description="🪙 Монетка"),
            BotCommand(command="rps", description="✂️ Камень-ножницы-бумага"), BotCommand(command="plinko", description="🔴 Плинко"),
            BotCommand(command="21", description="🃏 Блэкджек"), BotCommand(command="wheel", description="🎡 Колесо удачи"),
            BotCommand(command="top", description="🏆 Топ игроков"), BotCommand(command="rules", description="📜 Правила чата"),
            BotCommand(command="games", description="📖 Все команды"),
        ], scope=BotCommandScopeAllGroupChats())
    except Exception as e:
        print(f"⚠️ Меню команд для групп не установлено: {e}")

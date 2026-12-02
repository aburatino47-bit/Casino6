# main.py
import asyncio
import random
import os
import aiohttp
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, InputMediaPhoto
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

from config import *
from database import *
from games import *
from crypto import create_invoice, check_invoice
from keyboards import *
from logger import *
import admin
import group_games
import math
from currency import *
# минимумы в FC заданы в currency.py (пополнение от 10, ставка от 10, вывод от 150)
MIN_DEPOSIT = MIN_DEPOSIT_FC
MIN_BET = MIN_BET_FC
MIN_WD_CRYPTO = MIN_WITHDRAW_FC
MIN_WD_XROCKET = MIN_WITHDRAW_FC

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

class S(StatesGroup):
    dep_amount = State()
    wd_amount = State()
    bet_amount = State()
    ticket_msg = State()
    promo_code = State()

# ========== ФОТО ДЛЯ LIVE ==========
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WIN_PHOTO = os.path.join(BASE_DIR, "win.jpg")
LOSE_PHOTO = os.path.join(BASE_DIR, "lose.jpg")

async def live_post(text, kb, photo_path):
    text = text + "\n\n⚡️ <i>FlashWin Live</i>"
    try:
        if photo_path and os.path.exists(photo_path):
            await bot.send_photo(LIVE_CHANNEL_ID, photo=FSInputFile(photo_path),
                                 caption=text, reply_markup=kb, parse_mode="HTML")
            return
    except Exception as e:
        print(f"⚠️ Фото не отправилось, шлю только текст: {e}")
    await bot.send_message(LIVE_CHANNEL_ID, text, reply_markup=kb,
                           disable_web_page_preview=True, parse_mode="HTML")

# ========== БАННЕРЫ МЕНЮ ==========
PROFILE_PHOTO = os.path.join(BASE_DIR, "profile.jpg")
REF_PHOTO = os.path.join(BASE_DIR, "ref.jpg")
PLAY_PHOTO = os.path.join(BASE_DIR, "play.jpg")
PHOTO_IDS = {}

async def edit_screen(message, text, photo=None, **kw):
    has_photo = bool(message.photo)
    markup = kw.get("reply_markup")
    pm = kw.get("parse_mode")

    if photo and os.path.exists(photo):
        media = PHOTO_IDS.get(photo) or FSInputFile(photo)
        if has_photo:
            try:
                await message.edit_media(
                    InputMediaPhoto(media=media, caption=text or None, parse_mode=pm),
                    reply_markup=markup)
                return
            except TelegramBadRequest as e:
                if "not modified" in str(e):
                    return
        try: await message.delete()
        except Exception: pass
        sent = await message.answer_photo(media, caption=text or None, reply_markup=markup, parse_mode=pm)
        if sent.photo:
            PHOTO_IDS[photo] = sent.photo[-1].file_id
        return

    if has_photo:
        try: await message.delete()
        except Exception: pass
        await message.answer(text, **kw)
        return
    try:
        await message.edit_text(text, **kw)
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            raise

MAIN_TEXT = "👇 Выбирай действие и начинай зарабатывать:"

async def send_main(message):
    if os.path.exists(PLAY_PHOTO):
        media = PHOTO_IDS.get(PLAY_PHOTO) or FSInputFile(PLAY_PHOTO)
        sent = await message.answer_photo(media, caption=MAIN_TEXT, reply_markup=kb_main())
        if sent.photo:
            PHOTO_IDS[PLAY_PHOTO] = sent.photo[-1].file_id
    else:
        await message.answer(MAIN_TEXT, reply_markup=kb_main())

# ========== LIVE КАНАЛ (СТАВКИ) ==========
async def send_live(player_id, game, win, bet):
    if not LIVE_CHANNEL_ID: return
    try:
        game_name = game.upper()
        game_titles = {
            "MINES": "МИНЫ", "TOWER": "TOWER RUSH", "SLOTS": "СЛОТЫ",
            "DICE": "КУБИК", "RPS": "КНБ", "COINFLIP": "МОНЕТКА",
            "DARTS": "ДАРТС", "PLINKO": "ПЛИНКО", "BLACKJACK": "21 (БЛЭКДЖЕК)", "FORTUNE": "КОЛЕСО",
            "FOOTBALL": "ФУТБОЛ", "BASKET": "БАСКЕТБОЛ", "BOWLING": "БОУЛИНГ"
        }
        display_name = game_titles.get(game_name, game_name)
        player_id = f"#{str(player_id).lstrip('#')}"

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎲 Сделать ставку", url=f"https://t.me/{(await bot.get_me()).username}")]
        ])
        
        coef = round(win / bet, 2) if bet > 0 and win > 0 else 0
        
        if win >= 30.0 and bet >= 25.0:
            text = (
                "🔥🔥🔥 <b>МЕГА ВЫИГРЫШ!</b> 🔥🔥🔥\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👑 <b>Счастливчик:</b> {player_id}\n"
                f"🎮 <b>Игра:</b> {display_name}\n"
                f"💵 <b>Ставка:</b> {fmt(bet)}\n"
                f"📈 <b>Коэффициент:</b> x{coef}\n"
                f"💎 <b>Забрал:</b> +{fmt(win)}\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "🏆 <b>Невероятная удача!</b> Игрок сорвал куш в нашей игре.\n"
                "Хочешь так же? Испытай свою удачу прямо сейчас! 👇"
            )
            photo_file = WIN_PHOTO
        elif win > 0:
            text = (
                "🎉 <b>ВЫИГРЫШ!</b> 🎉\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 <b>Игрок:</b> {player_id}\n"
                f"🎮 <b>Игра:</b> {display_name}\n"
                f"💵 <b>Ставка:</b> {fmt(bet)}\n"
                f"📈 <b>Коэффициент:</b> x{coef}\n"
                f"💰 <b>Выигрыш:</b> +{fmt(win)}\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "🚀 <b>Отличный результат!</b>\n"
                "Испытай свою удачу прямо сейчас! 👇"
            )
            photo_file = WIN_PHOTO
        else:
            text = (
                "🔴 <b>ПРОИГРЫШ</b> 🔴\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 <b>Игрок:</b> {player_id}\n"
                f"🎮 <b>Игра:</b> {display_name}\n"
                f"💸 <b>Потерял:</b> {fmt(bet)}\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "😎 <b>Не расстраивайся!</b>\n"
                "В следующий раз точно повезет. Попробуй отыграться! 👇"
            )
            photo_file = LOSE_PHOTO

        await live_post(text, kb, photo_file)

    except Exception as e:
        print(f"❌ Ошибка отправки в Live: {e}")

# ========== LIVE КАНАЛ (ТРАНЗАКЦИИ) ==========
async def send_live_transaction(player_id, amount, tx_type):
    if not LIVE_CHANNEL_ID: return
    try:
        me = await bot.get_me()
        player_id = f"#{str(player_id).lstrip('#')}"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Начать играть", url=f"https://t.me/{me.username}")]
        ])
        
        if tx_type == "deposit":
            text = (
                "💳 <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 <b>Игрок:</b> {player_id}\n"
                f"📥 <b>Сумма:</b> +{fmt(amount)}\n"
                f"⚡️ <b>Статус:</b> Успешно зачислено\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "💰 Игрок уже готов сорвать куш!\n"
                "Заходи и покажи, на что способен ты! 👇"
            )
            photo_file = WIN_PHOTO
        else:
            text = (
                "💸 <b>УСПЕШНЫЙ ВЫВОД</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 <b>Игрок:</b> {player_id}\n"
                f"📤 <b>Сумма:</b> {fmt(amount)}\n"
                f"⚡️ <b>Статус:</b> Мгновенно выплачено\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "✅ Мы честно платим!\n"
                "Хочешь так же вывести свои деньги? Жми кнопку ниже! 👇"
            )
            photo_file = WIN_PHOTO
            
        await live_post(text, kb, photo_file)

    except Exception as e:
        print(f"❌ Ошибка отправки транзакции в Live: {e}")

# ========== СТАРТ ==========
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    args = message.text.split()
    ref_id = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
    
    u = get_user(message.from_user.id)
    if not u:
        if ref_id:
            ref_u = get_user(ref_id)
            if ref_id == message.from_user.id or not ref_u or ref_u[13]: ref_id = 0
        register_user(message.from_user.id, message.from_user.username or "no_user", ref_id)
        log_register(message.from_user.id, message.from_user.username or "no_user", ref_id)
        u = get_user(message.from_user.id)
        player_id = f"#{random.randint(10000, 99999)}"
        c.execute("UPDATE users SET username=? WHERE user_id=?", (player_id, message.from_user.id))
        conn.commit()
        u = get_user(message.from_user.id)
    else:
        if not u[1].startswith("#"):
            player_id = f"#{random.randint(10000, 99999)}"
            c.execute("UPDATE users SET username=? WHERE user_id=?", (player_id, message.from_user.id))
            conn.commit()
            u = get_user(message.from_user.id)

    if u and u[13]:
        await message.answer("🚫 Вы забанены")
        return
    if len(args) > 1 and args[1] in ("dep", "wd"):
        await message.answer("💼 Выбери действие:", reply_markup=kb_profile())
        return
    await send_main(message)

@dp.callback_query(F.data == "back_main")
async def back_main(cb: types.CallbackQuery):
    await edit_screen(cb.message, MAIN_TEXT, photo=PLAY_PHOTO, reply_markup=kb_main())

# ========== ПРОФИЛЬ ==========
@dp.callback_query(F.data == "profile")
async def profile(cb: types.CallbackQuery):
    u = get_user(cb.from_user.id)
    if not u:
        await cb.answer("Нажмите /start", show_alert=True)
        return
    played, won, lost = u[10] or 0, u[11] or 0, u[12] or 0
    wr = (won / played * 100) if played > 0 else 0
    profit = (u[9] or 0.0) - (u[8] or 0.0)
    try: days = (datetime.now() - datetime.fromisoformat(u[14])).days
    except: days = 0
    text = (
        f"👤 <b>ПРОФИЛЬ</b> {u[1]}\n" "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🆔 ID: <code>{u[0]}</code>\n" f"❤️ С нами: {days} дней\n\n"
        f"📊 WinRate: {wr:.0f}% / {won} / {lost}\n\n"
        "📈 Твоя доходность:\n" f"💰 Профит: {fmt(profit)}\n"
        f"📥 Депозит: {fmt((u[6] or 0.0))}\n" f"📤 Вывод: {fmt((u[7] or 0.0))}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n" f"🎰 Баланс: <b>{fmt((u[2] or 0.0))}</b>\n"
        f"🎁 Реф. баланс: <b>{fmt((u[3] or 0.0))}</b>"
    )
    await edit_screen(cb.message, text, photo=PROFILE_PHOTO, reply_markup=kb_profile(), parse_mode="HTML")

# ========== ПРОМО ==========
@dp.callback_query(F.data == "promo")
async def promo(cb: types.CallbackQuery, state: FSMContext):
    text = (
        "🎁 <b>АКТИВАЦИЯ ПРОМОКОДА</b>\n" "━━━━━━━━━━━━━━━━━━━━\n\n"
        "У тебя есть промокод? Отлично!\n" "Введи его в чат ниже и получи бонус на баланс.\n\n" "👇 Жду твой код:"
    )
    await edit_screen(cb.message, text, reply_markup=kb_back("profile"), parse_mode="HTML")
    await state.set_state(S.promo_code)

@dp.message(S.promo_code)
async def promo_input(msg: types.Message, state: FSMContext):
    if msg.text.startswith("/"): await state.clear(); return
    code = msg.text.strip().upper()
    res = use_promo(code, msg.from_user.id)
    if res is None: await msg.answer("❌ Промокод не найден.")
    elif res == "expired": await msg.answer("❌ Промокод исчерпан.")
    elif res == "already_used": await msg.answer("❌ Уже активирован.")
    else:
        log_promo_use(msg.from_user.id, code, res)
        await msg.answer(f"✅ Успешно!\n💰 Бонус: +{fmt(res)}")
    await state.clear()

# ========== ПОПОЛНЕНИЕ ==========
@dp.callback_query(F.data == "deposit")
async def deposit(cb: types.CallbackQuery):
    text = ("💳 <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n" "━━━━━━━━━━━━━━━━━━━━\n\n" f"📥 Минимум: {fmt(MIN_DEPOSIT)}\n" f"💱 Курс: {rate_line()}\n" "⚡️ Мгновенно\n\n" "👇 Выберите способ:")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 Crypto Bot", callback_data="dep_crypto")],
        [InlineKeyboardButton(text="🚀 XRocket", callback_data="dep_xrocket")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="profile")]])
    await edit_screen(cb.message, text, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "dep_crypto")
async def dep_crypto(cb: types.CallbackQuery, state: FSMContext):
    await edit_screen(cb.message, f"💎 Введите сумму в {SYMBOL} (Crypto Bot).\n📥 Минимум: {fmt(MIN_DEPOSIT)}\n💱 Курс: {rate_line()}", reply_markup=kb_back("deposit"))
    await state.update_data(dep_method="crypto")
    await state.set_state(S.dep_amount)

@dp.callback_query(F.data == "dep_xrocket")
async def dep_xrocket(cb: types.CallbackQuery, state: FSMContext):
    await edit_screen(cb.message, f"🚀 Введите сумму в {SYMBOL} (XRocket).\n📥 Минимум: {fmt(MIN_DEPOSIT)}\n💱 Курс: {rate_line()}", reply_markup=kb_back("deposit"))
    await state.update_data(dep_method="xrocket")
    await state.set_state(S.dep_amount)

@dp.message(S.dep_amount)
async def dep_amount(msg: types.Message, state: FSMContext):
    if msg.text.startswith("/"): await state.clear(); return
    try:
        amount = round(float(msg.text.replace(',', '.')), 2)
        if amount < MIN_DEPOSIT: await msg.answer(f"❌ Минимум {fmt(MIN_DEPOSIT)}"); return
    except: await msg.answer("❌ Введите число"); return
    d = await state.get_data()
    method = d.get('dep_method', 'crypto')
    usd = fc_to_usd_ceil(amount)      # счёт в USDT, округляем вверх до цента
    credited = usd_to_fc(usd)         # столько FC получит игрок
    if method == "crypto":
        inv = await create_invoice(usd, DEFAULT_CURRENCY)
        if not inv: await msg.answer("❌ Ошибка"); await state.clear(); return
        await state.update_data(invoice_id=inv['invoice_id'])
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💳 Оплатить", url=inv['pay_url'])],
            [InlineKeyboardButton(text="✅ Я оплатил", callback_data="dep_check_crypto")],
            [InlineKeyboardButton(text="⬅️ Отмена", callback_data="profile")]])
        await msg.answer(f"🧾 Счёт Crypto Bot\n💳 К оплате: {usd:.2f} {DEFAULT_CURRENCY}\n🎰 Вы получите: {fmt(credited)}\n💱 Курс: {rate_line()}\n\n👇 Оплатите и нажмите «Я оплатил».", reply_markup=kb)
    elif method == "xrocket":
        try:
            import payouts
            inv_id, link = await payouts.create_xrocket_invoice(usd, f"Пополнение FlashWin: {credited:g} FC")
            await state.update_data(invoice_id=inv_id, invoice_amount=usd)
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🚀 Оплатить через XRocket", url=link)],
                [InlineKeyboardButton(text="✅ Я оплатил", callback_data="dep_check_xrocket")],
                [InlineKeyboardButton(text="⬅️ Отмена", callback_data="profile")]])
            await msg.answer(f"🧾 Счёт xRocket\n💳 К оплате: {usd:.2f} USDT\n🎰 Вы получите: {fmt(credited)}\n💱 Курс: {rate_line()}\n\n🔗 Ссылка для оплаты:\n{link}\n\n👇 Оплатите и нажмите «Я оплатил».", reply_markup=kb, disable_web_page_preview=True)
        except Exception as e:
            print(f"Ошибка xRocket (создание счёта): {e}")
            await msg.answer("❌ Не удалось создать счёт xRocket. Попробуйте позже или выберите Crypto Bot.")
            for aid in ADMIN_IDS:
                try: await bot.send_message(aid, f"⚠️ Ошибка пополнения xRocket: {e}")
                except Exception: pass
            await state.clear()

@dp.callback_query(F.data == "dep_check_crypto")
async def dep_check_crypto(cb: types.CallbackQuery, state: FSMContext):
    async with game_lock(("dep", cb.from_user.id)): await _dep_check_crypto(cb, state)

async def _dep_check_crypto(cb: types.CallbackQuery, state: FSMContext):
    d = await state.get_data()
    inv_id = d.get('invoice_id')
    if not inv_id: await cb.answer("Нет счета"); return
    paid, inv = await check_invoice(inv_id)
    if paid:
        c.execute("SELECT 1 FROM transactions WHERE type='deposit' AND tx_hash=?", (str(inv_id),))
        if c.fetchone(): await state.clear(); await cb.answer("Этот счёт уже зачислен", show_alert=True); return
        amount = usd_to_fc(float(inv['amount']))
        update_balance(cb.from_user.id, amount)
        add_transaction(cb.from_user.id, 'deposit', amount, SYMBOL, str(inv_id), 'confirmed')
        c.execute("UPDATE users SET total_deposited = ROUND(total_deposited + ?, 2) WHERE user_id=?", (amount, cb.from_user.id)); conn.commit()
        log_deposit(cb.from_user.id, amount, SYMBOL, str(inv_id))
        u = get_user(cb.from_user.id)
        if u: await send_live_transaction(u[1], amount, "deposit")
        if u and u[4]:
            ref_bonus = round(amount * (REF_PERCENT / 100), 2)
            add_ref_earning(u[4], cb.from_user.id, amount, ref_bonus)
            log_ref_earning(u[4], cb.from_user.id, amount, ref_bonus)
            try: await bot.send_message(u[4], f"💸 Реф. бонус!\n\nТвой реферал пополнил баланс на {fmt(amount)}.\nТвой бонус: +{fmt(ref_bonus)}")
            except: pass
        await edit_screen(cb.message, f"✅ Баланс пополнен на {fmt(amount)}!", reply_markup=kb_main())
        await state.clear()
    else: await cb.answer("⏳ Не оплачено", show_alert=True)

@dp.callback_query(F.data == "dep_check_xrocket")
async def dep_check_xrocket(cb: types.CallbackQuery, state: FSMContext):
    async with game_lock(("dep", cb.from_user.id)): await _dep_check_xrocket(cb, state)

async def _dep_check_xrocket(cb: types.CallbackQuery, state: FSMContext):
    d = await state.get_data()
    inv_id = d.get('invoice_id')
    if not inv_id: await cb.answer("Нет счета"); return
    try:
        import payouts
        paid, amount, status = await payouts.get_xrocket_invoice(inv_id)
    except Exception as e:
        print(f"Ошибка xRocket (проверка): {e}")
        await cb.answer("Ошибка проверки, попробуйте через минуту", show_alert=True); return
    if status == "expired":
        await state.clear()
        await cb.answer("⌛ Счёт истёк. Создайте новый.", show_alert=True); return
    if not paid:
        await cb.answer("⏳ Оплата ещё не поступила", show_alert=True); return

    c.execute("SELECT 1 FROM transactions WHERE type='deposit' AND tx_hash=?", (str(inv_id),))
    if c.fetchone(): await state.clear(); await cb.answer("Этот счёт уже зачислен", show_alert=True); return
    amount = amount or d.get('invoice_amount', 0)
    if amount <= 0: await cb.answer("Ошибка суммы счёта", show_alert=True); return
    amount = usd_to_fc(amount)
    update_balance(cb.from_user.id, amount)
    add_transaction(cb.from_user.id, 'deposit', amount, SYMBOL, str(inv_id), 'confirmed')
    c.execute("UPDATE users SET total_deposited = ROUND(total_deposited + ?, 2) WHERE user_id=?", (amount, cb.from_user.id)); conn.commit()
    log_deposit(cb.from_user.id, amount, SYMBOL, str(inv_id))
    u = get_user(cb.from_user.id)
    if u: await send_live_transaction(u[1], amount, "deposit")
    if u and u[4]:
        ref_bonus = round(amount * (REF_PERCENT / 100), 2)
        add_ref_earning(u[4], cb.from_user.id, amount, ref_bonus)
        log_ref_earning(u[4], cb.from_user.id, amount, ref_bonus)
        try: await bot.send_message(u[4], f"💸 Реф. бонус!\n\nТвой реферал пополнил баланс на {fmt(amount)}.\nТвой бонус: +{fmt(ref_bonus)}")
        except Exception: pass
    await edit_screen(cb.message, f"✅ Баланс пополнен на {fmt(amount)}!", reply_markup=kb_main())
    await state.clear()

# ========== ВЫВОД ==========
@dp.callback_query(F.data == "withdraw")
async def withdraw(cb: types.CallbackQuery):
    u = get_user(cb.from_user.id)
    bal = u[2] if u else 0
    text = (f"💸 <b>ВЫВОД СРЕДСТВ</b>\n" "━━━━━━━━━━━━━━━━━━━━\n\n" f"🎰 Баланс: {fmt(bal)}\n" "👇 Способ вывода:\n" f"🔹 Crypto Bot (от {fmt(MIN_WD_CRYPTO)})\n" f"🔹 XRocket (от {fmt(MIN_WD_XROCKET)})")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 Crypto Bot", callback_data="wd_crypto")],
        [InlineKeyboardButton(text="🚀 XRocket", callback_data="wd_xrocket")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="profile")]])
    await edit_screen(cb.message, text, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "wd_crypto")
async def wd_crypto(cb: types.CallbackQuery, state: FSMContext):
    u = get_user(cb.from_user.id); bal = u[2] if u else 0
    await edit_screen(cb.message, f"💎 ВЫВОД CRYPTO BOT\n\n🎰 Доступно: {fmt(bal)}\n📤 Минимум: {fmt(MIN_WD_CRYPTO)}\n\nВведи сумму:", reply_markup=kb_back("withdraw"))
    await state.update_data(wd_method="crypto")
    await state.set_state(S.wd_amount)

@dp.callback_query(F.data == "wd_xrocket")
async def wd_xrocket(cb: types.CallbackQuery, state: FSMContext):
    u = get_user(cb.from_user.id); bal = u[2] if u else 0
    await edit_screen(cb.message, f"🚀 ВЫВОД XROCKET\n\n🎰 Доступно: {fmt(bal)}\n📤 Минимум: {fmt(MIN_WD_XROCKET)}\n\nВведи сумму:", reply_markup=kb_back("withdraw"))
    await state.update_data(wd_method="xrocket")
    await state.set_state(S.wd_amount)

@dp.message(S.wd_amount)
async def wd_amount(msg: types.Message, state: FSMContext):
    if msg.text.startswith("/"): await state.clear(); return
    d = await state.get_data()
    method = d.get('wd_method', 'crypto')
    min_wd = MIN_WD_CRYPTO if method == "crypto" else MIN_WD_XROCKET
    try:
        amount = round(float(msg.text.replace(',', '.')), 2)
        u = get_user(msg.from_user.id); bal = u[2] if u else 0
        if amount < min_wd: await msg.answer(f"❌ Минимум {fmt(min_wd)}"); return
        if amount > bal + 0.001: await msg.answer(f"❌ Недостаточно. Баланс: {fmt(bal)}"); return
    except: await msg.answer("❌ Число"); return
    update_balance(msg.from_user.id, -amount)
    tx_id = add_transaction(msg.from_user.id, 'withdraw', amount, SYMBOL, method, 'pending')
    c.execute("UPDATE users SET total_withdrawn = ROUND(total_withdrawn + ?, 2) WHERE user_id=?", (amount, msg.from_user.id)); conn.commit()
    log_withdraw(msg.from_user.id, amount, SYMBOL, "pending_admin")
    for aid in ADMIN_IDS:
        try: await bot.send_message(aid, (f"💸 ЗАЯВКА НА ВЫВОД\n\n👤 Игрок: {u[1]}\n"
                                           f"🔗 Юз: {'@' + msg.from_user.username if msg.from_user.username else 'нет юзернейма'}\n"
                                           f"🆔 TG ID: {msg.from_user.id}\n"
                                           f"💰 Сумма: {fmt(amount)} (≈ {fc_to_usd(amount):.2f} USDT)\nСпособ: {method.upper()}\n\nОдобрить: /admin"))
        except: pass
    text = ("✅ ЗАЯВКА НА ВЫВОД СОЗДАНА\n" "━━━━━━━━━━━━━━━━━━━━\n\n" f"💰 Сумма: {fmt(amount)}\n" "⚡️ Статус: В обработке\n\n" "━━━━━━━━━━━━━━━━━━━━\n" "⏳ Ожидайте подтверждения администратора.\n" "Обычно не более 24 часов.\n" "Уведомление придет, а пост появится в Live!")
    await msg.answer(text, parse_mode="HTML")
    await state.clear()

# ========== РЕФЕРАЛКА ==========
@dp.callback_query(F.data == "ref")
async def ref(cb: types.CallbackQuery):
    u = get_user(cb.from_user.id)
    ref_count = u[5] if u else 0
    ref_bal = u[3] if u else 0
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start={cb.from_user.id}"
    text = (f"👥 РЕФЕРАЛЬНАЯ ПРОГРАММА\n" "━━━━━━━━━━━━━━━━━━━━\n\n" "💵 Приглашай друзей и получай 30%!\n\n" "📊 СТАТИСТИКА:\n" f"🏆 Приглашено: {ref_count} 👥\n" f"💰 Заработано: {fmt(ref_bal)}\n\n" "━━━━━━━━━━━━━━━━━━━━\n" "🔗 Твоя ссылка:\n" f"{link}\n\n" "👇 Отправь её друзьям!")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Поделиться", url=f"https://t.me/share/url?url={link}&text=Играй в FlashWin!")],
        [InlineKeyboardButton(text="💸 Вывести реф-баланс", callback_data="ref_wd")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")]])
    await edit_screen(cb.message, text, photo=REF_PHOTO, reply_markup=kb, disable_web_page_preview=True, parse_mode="HTML")

@dp.callback_query(F.data == "ref_wd")
async def ref_wd(cb: types.CallbackQuery):
    u = get_user(cb.from_user.id)
    ref_bal = u[3] if u else 0
    if ref_bal < 0.01: await cb.answer("❌ Нет средств", show_alert=True); return
    if datetime.now().weekday() != 4: await cb.answer("❌ Вывод реф-баланса доступен только по пятницам!", show_alert=True); return
    c.execute("UPDATE users SET balance = ROUND(balance + ?, 2), ref_balance = 0 WHERE user_id=?", (ref_bal, cb.from_user.id)); conn.commit()
    await cb.answer(f"✅ Переведено: {fmt(ref_bal)}", show_alert=True)

# ========== ИГРЫ ==========
@dp.callback_query(F.data == "open_games")
async def open_games(cb: types.CallbackQuery):
    await edit_screen(cb.message, "", photo=PLAY_PHOTO, reply_markup=kb_games())

@dp.callback_query(F.data == "game_dice")
async def game_dice(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="dice")
    text = "🎲 ИГРА КУБИК\n━━━━━━━━━━━━━━━━━━━━\n\nВыбери исход!\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_dice_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("dice_ch_"))
async def dice_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="dice", choice=cb.data.replace("dice_ch_", ""))
    text = f"🎲 Ставка принята!\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data == "game_rps")
async def game_rps(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="rps")
    text = "✂️ ИГРА КНБ\n━━━━━━━━━━━━━━━━━━━━\n\nКамень бьет ножницы, ножницы бьют бумагу.\nКоэф: x2\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_rps_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("rps_"))
async def rps_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="rps", choice=cb.data.replace("rps_", ""))
    text = f"✂️ Твой выбор: {cb.data.replace('rps_','')}\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data == "game_coinflip")
async def game_coinflip(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="coinflip")
    text = "🪙 ИГРА МОНЕТКА\n━━━━━━━━━━━━━━━━━━━━\n\nОрел или решка? Коэф: x2\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_coinflip_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("cf_"))
async def cf_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="coinflip", choice=cb.data.replace("cf_", ""))
    text = f"🪙 Твой выбор: {cb.data.replace('cf_','')}\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data == "game_football")
async def game_football(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="football")
    text = "⚽ ФУТБОЛ\n━━━━━━━━━━━━━━━━━━━━\n\nВыбери исход:\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_football_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("fb_"))
async def fb_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="football", choice=cb.data.replace("fb_", ""))
    text = f"⚽ Ставка принята!\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data == "game_basket")
async def game_basket(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="basket")
    text = "🏀 БАСКЕТБОЛ\n━━━━━━━━━━━━━━━━━━━━\n\nВыбери исход:\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_basket_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("bk_"))
async def bk_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="basket", choice=cb.data.replace("bk_", ""))
    text = f"🏀 Ставка принята!\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data == "game_bowling")
async def game_bowling(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="bowling")
    text = "🎳 БОУЛИНГ\n━━━━━━━━━━━━━━━━━━━━\n\n🤖 Дуэль: ты и бот бросаете по шару, у кого больше — тот и победил. Ничья — ставка возвращается.\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_bowling_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("bw_"))
async def bw_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="bowling", choice=cb.data.replace("bw_", ""))
    text = f"🎳 Ставка принята!\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data == "game_darts")
async def game_darts(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="darts")
    text = "🎯 ДАРТС\n━━━━━━━━━━━━━━━━━━━━\n\nНа какой цвет попадёт дротик?\n🔴 красное · ⚪ белое · ❌ мимо · 🎯 яблочко\n\n👇 Твой выбор:"
    await edit_screen(cb.message, text, reply_markup=kb_darts_choice(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("dt_"))
async def dt_ch(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(game="darts", choice=cb.data.replace("dt_", ""))
    text = f"🎯 Ставка принята!\n━━━━━━━━━━━━━━━━━━━━\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, parse_mode="HTML")
    await state.set_state(S.bet_amount)

@dp.callback_query(F.data.in_({"game_slots","game_plinko","game_blackjack","game_fortune"}))
async def game_simple(cb: types.CallbackQuery, state: FSMContext):
    game = cb.data.replace("game_", "")
    emo = {"slots":"🎰","plinko":"🟢","blackjack":"🃏","fortune":"🎪"}[game]
    names = {"slots":"СЛОТЫ","plinko":"ПЛИНКО","blackjack":"21","fortune":"КОЛЕСО"}
    desc = {"slots": "Крути автомат! 777 x25, три x8, две семёрки x1.3", "plinko": "Шарик падает вниз, в какую лунку попадет?", "blackjack": "Набери 21 очко и обыграй дилера!", "fortune": "Испытай судьбу, вращая колесо!"}
    await state.update_data(game=game)
    text = f"{emo} ИГРА {names[game]}\n━━━━━━━━━━━━━━━━━━━━\n\n{desc[game]}\n\nВведи сумму в чат:\n📥 Минимум: {fmt(MIN_BET)}"
    await edit_screen(cb.message, text, reply_markup=kb_back("open_games"), parse_mode="HTML")
    await state.set_state(S.bet_amount)

# ========== СЛОТЫ ==========
SLOT_SYMS = {0: "BAR", 1: "🍇", 2: "🍋", 3: "7️⃣"}
SLOT_TRIPLE_COEF = {64: 25.0, 1: 8.0, 22: 8.0, 43: 8.0}
SLOT_TWO_SEVENS_COEF = 1.3
def slot_result(value):
    v = value - 1
    reels = (v % 4, (v // 4) % 4, (v // 16) % 4)
    if value in SLOT_TRIPLE_COEF: return reels, SLOT_TRIPLE_COEF[value]
    if sum(1 for r in reels if r == 3) == 2: return reels, SLOT_TWO_SEVENS_COEF
    return reels, 0

# ========== ИГРЫ С БРОСКОМ ==========
ANIM_DELAY = {"dice": 2.6, "darts": 2.3, "football": 3.0, "basket": 3.3, "bowling": 3.2, "slots": 2.0}
BOWLING_PINS = {1: 0, 2: 1, 3: 3, 4: 4, 5: 5, 6: 6}
DICE_GAMES = {"dice", "darts", "football", "basket", "bowling"}
DICE_COEF = {"dice": 1.8, "darts": 1.8, "football": 1.5, "basket": 2.25, "bowling": 1.8}

@dp.message(S.bet_amount)
async def process_bet(msg: types.Message, state: FSMContext):
    if msg.text.startswith("/"): await state.clear(); return
    try:
        bet = round(float(msg.text.replace(',', '.')), 2)
        if bet < MIN_BET: await msg.answer(f"❌ Мин {fmt(MIN_BET)}"); return
    except: await msg.answer("❌ Число"); return
    u = get_user(msg.from_user.id)
    if not u: await msg.answer("Ошибка"); await state.clear(); return
    if u[13]: await msg.answer("🚫 Бан"); await state.clear(); return
    current_bal = u[2] or 0
    if current_bal + 0.001 < bet: await msg.answer(f"❌ Недостаточно. Баланс: {fmt(current_bal)}"); return
    d = await state.get_data()
    game = d.get('game')
    is_win = None
    if game in {"slots", "plinko", "blackjack", "fortune"}:
        c.execute("SELECT value FROM settings WHERE key=?", (f"custom_rig_{msg.from_user.id}",))
        custom = c.fetchone()
        chance = float(custom[0]) if custom else (0.40 if get_rig_mode() == "60/40" else (0.30 if get_rig_mode() == "70/30" else (0.20 if get_rig_mode() == "80/20" else 0.15)))
        is_win = random.random() < chance
    update_balance(msg.from_user.id, -bet)
    player_id = u[1]

    def finish(win, coef, text, emoji=""):
        win = round(win, 2)
        if win > 0: update_balance(msg.from_user.id, win)
        asyncio.create_task(send_live(player_id, game, win, bet))
        add_bet(msg.from_user.id, game, bet, win, coef, "win" if win > 0 else "lose")
        bal = get_user(msg.from_user.id)[2] or 0
        if win > 0:
            return (f"{emoji} <b>ПОБЕДА!</b> {emoji}\n" "━━━━━━━━━━━━━━━━━━━━\n\n" f"{text}\n\n" "━━━━━━━━━━━━━━━━━━━━\n" f"💰 Выигрыш: <b>+{fmt(win)}</b>\n" f"🎰 Баланс: <b>{fmt(bal)}</b>")
        else:
            return (f"{emoji} <b>ПРОИГРЫШ</b> {emoji}\n" "━━━━━━━━━━━━━━━━━━━━\n\n" f"{text}\n\n" "━━━━━━━━━━━━━━━━━━━━\n" f"💸 Потеряно: <b>-{fmt(bet)}</b>\n" f"🎰 Баланс: <b>{fmt(bal)}</b>")

    if game in DICE_GAMES:
        emo = {"dice": "🎲", "darts": "🎯", "football": "⚽️", "basket": "🏀", "bowling": "🎳"}[game]
        choice = d.get('choice')
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        LABEL = {"even": "Чётное", "odd": "Нечётное", "high": "Больше (4-6)", "low": "Меньше (1-3)",
                 "red": "🔴 Красное", "white": "⚪ Белое", "miss": "❌ Мимо", "center": "🎯 Яблочко",
                 "goal": "⚽ Гол", "hit": "🏀 Попадание", "strike": "🎳 Страйк", "duel": "🤖 Дуэль с ботом"}
        pick = f"Ваша ставка: <b>{LABEL.get(choice, choice)}</b>"

        m = await msg.answer_dice(emoji=emo)
        val = m.dice.value

        if game == "bowling" and choice in ("duel", "duel_win"):
            await asyncio.sleep(ANIM_DELAY["bowling"])
            bot_m = await msg.answer_dice(emoji="🎳")
            bot_val = bot_m.dice.value
            await asyncio.sleep(ANIM_DELAY["bowling"])
            res_text = f"🎳 Вы сбили: <b>{BOWLING_PINS[val]}</b>\n🤖 Бот сбил: <b>{BOWLING_PINS[bot_val]}</b>\n\n"
            if val == bot_val:
                update_balance(msg.from_user.id, bet)
                bal = get_user(msg.from_user.id)[2] or 0
                await msg.answer(
                    f"🎳 <b>НИЧЬЯ</b> 🎳\n━━━━━━━━━━━━━━━━━━━━\n\n{res_text}🤝 Ставка возвращена\n\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n🎰 Баланс: <b>{fmt(bal)}</b>", reply_markup=kb, parse_mode="HTML")
                await state.clear()
                return
            won = val > bot_val
            coef = CHOICE_COEF["bowling"]["duel"]
            res_text += "<b>Вы выбили больше!</b>" if won else "<b>Бот выбил больше.</b>"
        else:
            await asyncio.sleep(ANIM_DELAY[game])
            won, coef = play_choice_game(bet, choice, game, val)
            if game == "dice":
                res_text = f"🎲 Выпало: <b>{val}</b>\n{pick}"
            elif game == "darts":
                ring = DARTS_RING.get(val)
                names = {"red": "🔴 Красное кольцо", "white": "⚪ Белое кольцо", "miss": "❌ Мимо мишени", "center": "🎯 Яблочко (центр)"}
                res_text = f"🎯 Дротик попал: <b>{names.get(ring, '?')}</b> (сектор {val})\n{pick}"
            elif game == "football":
                res_text = f"⚽️ Результат: <b>{'ГОЛ!' if val >= 3 else 'Мимо'}</b> (сектор {val})\n{pick}"
            elif game == "basket":
                res_text = f"🏀 Результат: <b>{'Попадание!' if val >= 4 else 'Мимо'}</b> (сектор {val})\n{pick}"
            else:
                res_text = f"🎳 Сбито кеглей: <b>{'СТРАЙК! (6)' if val == 6 else BOWLING_PINS[val]}</b>\n{pick}"

        if won:
            await msg.answer(finish(bet * coef, coef, res_text, emo), reply_markup=kb, parse_mode="HTML")
        else:
            await msg.answer(finish(0, 0, res_text, emo), reply_markup=kb, parse_mode="HTML")

    elif game == "slots":
        m = await msg.answer_dice(emoji="🎰")
        reels, coef = slot_result(m.dice.value)
        await asyncio.sleep(ANIM_DELAY["slots"])
        shown = " | ".join(SLOT_SYMS[r] for r in reels)
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        if coef > 0:
            title = "ДЖЕКПОТ 777!" if m.dice.value == 64 else "Выигрышная комбинация!"
            await msg.answer(finish(bet * coef, coef, f"🎰 {shown}\n<b>{title}</b>", "🎰"), reply_markup=kb, parse_mode="HTML")
        else:
            await msg.answer(finish(0, 0, f"🎰 {shown}\nНе повезло, пробуй ещё!", "🎰"), reply_markup=kb, parse_mode="HTML")
        
    elif game == "rps":
        bot_c, res, win, coef = rps(bet, d.get('choice', 'rock'), is_win)
        await asyncio.sleep(1.0)
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        await msg.answer(finish(win, coef, f"✂️ Бот выбрал: <b>{bot_c}</b>\n{res}", "✂️"), reply_markup=kb, parse_mode="HTML")
        
    elif game == "coinflip":
        res, win, coef = coinflip(bet, d.get('choice', 'heads'), is_win)
        await asyncio.sleep(1.0)
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        await msg.answer(finish(win, coef, f"🪙 Выпало: <b>{res}</b>", "🪙"), reply_markup=kb, parse_mode="HTML")
        
    elif game == "plinko":
        idx, coef, win = plinko(bet, is_win)
        await asyncio.sleep(1.0)
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        await msg.answer(finish(win, coef, f"🟢 Шарик упал в лунку <b>№{idx}</b>\nКоэф: x{coef}", "🟢"), reply_markup=kb, parse_mode="HTML")
        
    elif game == "blackjack":
        p, dl, res, win, coef = blackjack(bet, is_win)
        await asyncio.sleep(1.0)
        text = f"🃏 Ваши карты: <b>{p}</b> (Сумма: {count_cards(p)})\n🃏 Карты дилера: <b>{dl}</b> (Сумма: {count_cards(dl)})\n\n<b>{res}</b>"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        await msg.answer(finish(win, coef, text, "🃏"), reply_markup=kb, parse_mode="HTML")
        
    elif game == "fortune":
        label, coef, win = fortune_wheel(bet, is_win)
        await asyncio.sleep(1.0)
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 Игры", callback_data="open_games")]])
        await msg.answer(finish(win, coef, f"🎪 Колесо остановилось на секторе: <b>{label}</b>", "🎪"), reply_markup=kb, parse_mode="HTML")

    await state.clear()

# ========== ЗАЩИТА ОТ ДВОЙНЫХ НАЖАТИЙ ==========
_GAME_LOCKS = {}
def game_lock(uid):
    if uid not in _GAME_LOCKS: _GAME_LOCKS[uid] = asyncio.Lock()
    return _GAME_LOCKS[uid]

# ========== ПОДДЕРЖКА ==========
@dp.callback_query(F.data == "support")
async def support(cb: types.CallbackQuery):
    text = ("🆘 ПОДДЕРЖКА\n" "━━━━━━━━━━━━━━━━━━━━\n\n" "Возникли вопросы?\n" "Мы на связи 24/7!\n\n" "👇 Выбери действие:")
    await edit_screen(cb.message, text, reply_markup=kb_support(), parse_mode="HTML")

@dp.callback_query(F.data == "ticket_new")
async def ticket_new(cb: types.CallbackQuery, state: FSMContext):
    text = ("✍️ СОЗДАНИЕ ТИКЕТА\n" "━━━━━━━━━━━━━━━━━━━━\n\n" "Опиши проблему одним сообщением в чат ниже.\n" "Мы ответим в ближайшее время!")
    await edit_screen(cb.message, text, reply_markup=kb_back("support"), parse_mode="HTML")
    await state.set_state(S.ticket_msg)

@dp.message(S.ticket_msg)
async def ticket_msg(msg: types.Message, state: FSMContext):
    if msg.text.startswith("/"): await state.clear(); return
    tid = create_ticket(msg.from_user.id, msg.text)
    log_ticket(msg.from_user.id, msg.text)
    for aid in ADMIN_IDS:
        try: await bot.send_message(aid, f"🆘 ТИКЕТ #{tid}\n\n👤 Игрок: {get_user(msg.from_user.id)[1]}\n💬 {msg.text}\n\n/admin")
        except: pass
    await msg.answer(f"✅ Тикет #{tid} создан. Ожидайте ответа!")
    await state.clear()

@dp.callback_query(F.data == "ticket_my")
async def ticket_my(cb: types.CallbackQuery):
    tks = get_user_tickets(cb.from_user.id)
    text = "📜 МОИ ТИКЕТЫ\n━━━━━━━━━━━━━━━━━━━━\n\n"
    if not tks: text += "У тебя пока нет созданных тикетов."
    for t in tks:
        text += f"#{t[0]} | Статус: {t[2]}\n{t[1][:50]}\n"
        if t[3]: text += f"↩️ Ответ: {t[3][:50]}\n"
        text += "\n"
    await edit_screen(cb.message, text, reply_markup=kb_back("support"), parse_mode="HTML")

# ========== ПРОВЕРКА XROCKET (только админы) ==========
@dp.message(Command("xrtest"))
async def xrtest(msg: types.Message):
    if msg.from_user.id not in ADMIN_IDS: return
    await msg.answer("⏳ Проверяю xRocket…")
    import payouts
    await msg.answer(await payouts.xrocket_diagnose(), disable_web_page_preview=True)

# ========== АДМИН КОМАНДА ==========
@dp.message(Command("admin"))
async def admin_cmd(msg: types.Message):
    if msg.from_user.id not in ADMIN_IDS: return
    s = get_global_stats()
    text = (f"🔧 АДМИН FlashWin\n\n👥 {s['users']}\n💰 {fmt(s['total_balance'])}\n" f"🎰 {fmt(s['bets'])}\n🏆 {fmt(s['wins'])}\n💵 {fmt(s['profit'])}\n" f"⏳ {s['pending_wd']}\n🆘 {s['tickets']}")
    await msg.answer(text, reply_markup=kb_admin_main(s))

# ========== ССЫЛКА НА ИГРОВОЙ ЧАТ (только админы) ==========
@dp.message(Command("setchat"))
async def setchat_cmd(msg: types.Message):
    if msg.from_user.id not in ADMIN_IDS: return
    parts = (msg.text or "").split(maxsplit=1)
    c.execute("SELECT value FROM settings WHERE key='game_chat_url'")
    row = c.fetchone()
    cur = row[0] if row and row[0] else "не задана"
    if len(parts) < 2:
        await msg.answer(f"💬 Ссылка на игровой чат: {cur}\n\nЗадать: /setchat https://t.me/твой_чат\nУбрать кнопку: /setchat off", disable_web_page_preview=True)
        return
    url = parts[1].strip()
    if url.lower() in ("off", "нет", "удалить"):
        c.execute("DELETE FROM settings WHERE key='game_chat_url'"); conn.commit()
        await msg.answer("✅ Кнопка «Игровой чат» убрана из меню.")
        return
    if not (url.startswith("https://t.me/") or url.startswith("http://t.me/") or url.startswith("tg://")):
        await msg.answer("❌ Ссылка должна начинаться с https://t.me/")
        return
    c.execute("REPLACE INTO settings (key, value) VALUES ('game_chat_url', ?)", (url,)); conn.commit()
    await msg.answer(f"✅ Готово. Кнопка «💬 Игровой чат» теперь в главном меню:\n{url}", disable_web_page_preview=True)

# ========== ЗАПУСК ==========
async def main():
    migrate_to_fc(conn, c)   # один раз переводит старые $-суммы в FC (с копией базы)
    c.execute("DELETE FROM settings WHERE key LIKE 'promo_rig_games_%'")
    conn.commit()
    admin.register_admin(dp, bot, send_live_transaction)
    group_games.register_group(dp, bot, send_live, send_live_transaction)
    await group_games.setup(bot)
    print("⚡ FlashWin ЗАПУЩЕН")
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())
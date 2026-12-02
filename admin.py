# admin.py
from aiogram import types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from datetime import datetime, timedelta
import html
from currency import fmt, fc_to_usd, SYMBOL
import asyncio

from config import ADMIN_IDS
from database import *
from keyboards import *
import logger

def is_admin(uid): return uid in ADMIN_IDS

class A(StatesGroup):
    give_amount = State()
    take_amount = State()
    set_amount = State()
    msg_text = State()
    search_query = State()
    wd_reason = State()
    ticket_reply = State()
    broadcast_text = State()
    promo_code = State()
    promo_amount = State()
    promo_max = State()
    ref_give_amount = State()
    ref_take_amount = State()

def _wd_method(tx_id):
    c.execute("SELECT tx_hash FROM transactions WHERE id=?", (tx_id,))
    r = c.fetchone()
    m = (r[0] if r and r[0] else "").lower()
    return {"crypto": "Crypto Bot", "xrocket": "xRocket"}.get(m, "не указан")

async def tg_user_line(bot, uid):
    """Строка с @юзернеймом игрока и ссылкой на профиль."""
    link = f"<a href='tg://user?id={uid}'>профиль</a>"
    try:
        chat = await bot.get_chat(uid)
        if chat.username:
            return f"@{html.escape(chat.username)} · {link}"
        name = html.escape(chat.full_name or "") if hasattr(chat, "full_name") else ""
        return f"нет юзернейма{(' (' + name + ')') if name else ''} · {link}"
    except Exception:
        return f"не удалось получить · {link}"

def register_admin(dp, bot, send_live_transaction):

    # ========== ГЛАВНОЕ МЕНЮ ==========
    @dp.callback_query(F.data == "adm_main")
    async def adm_main(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        s = get_global_stats()
        text = (
            "🔧 <b>АДМИН-ПАНЕЛЬ FLASHWIN</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👥 <b>Юзеров:</b> {s['users']}\n"
            f"💰 <b>Общий баланс:</b> {fmt(s['total_balance'])}\n"
            f"🎰 <b>Оборот ставок:</b> {fmt(s['bets'])}\n"
            f"🏆 <b>Выплачено:</b> {fmt(s['wins'])}\n"
            f"💵 <b>Профит казино:</b> {s['profit']:.2f}\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"📥 <b>Депозитов:</b> {fmt(s['deposits'])}\n"
            f"📤 <b>Выводов:</b> {fmt(s['withdrawals'])}\n"
            f"⏳ <b>Заявок на вывод:</b> {s['pending_wd']}\n"
            f"🆘 <b>Открытых тикетов:</b> {s['tickets']}"
        )
        await cb.message.edit_text(text, reply_markup=kb_admin_main(s), parse_mode="HTML")

    # ========== ПОДКРУТКА ==========
    @dp.callback_query(F.data == "adm_rig")
    async def adm_rig(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        mode = get_rig_mode()
        text = (
            "⚙️ <b>ГЛОБАЛЬНАЯ ПОДКРУТКА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"Текущий режим: <b>{mode}</b>\n\n"
            "🔹 60/40 — юзер выигрывает 40%\n"
            "🔹 70/30 — юзер выигрывает 30%\n"
            "🔹 80/20 — юзер выигрывает 20%\n"
            "🔹 85/15 — юзер выигрывает 15%\n\n"
            "👇 Выберите режим:"
        )
        await cb.message.edit_text(text, reply_markup=kb_admin_rig(mode), parse_mode="HTML")

    @dp.callback_query(F.data.startswith("set_rig_"))
    async def set_rig(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        mode = cb.data.replace("set_rig_", "")
        if mode in ["60/40", "70/30", "80/20", "85/15"]:
            set_rig_mode(mode); logger.log_rig_change(cb.from_user.id, "", mode)
            await cb.answer(f"✅ Установлен режим {mode}", show_alert=True)
            await adm_rig(cb)

    # ========== ТОПЫ ==========
    @dp.callback_query(F.data.startswith("adm_tops_"))
    async def adm_tops(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        period = cb.data.replace("adm_tops_", "")
        
        if period == "day": 
            t = (datetime.now() - timedelta(days=1)).isoformat()
            title = "ЗА 24 ЧАСА"
        elif period == "week": 
            t = (datetime.now() - timedelta(days=7)).isoformat()
            title = "ЗА НЕДЕЛЮ"
        else: 
            t = "2000-01-01"
            title = "ЗА ВСЁ ВРЕМЯ"

        def nm(row_name, row_id):
            return html.escape(str(row_name)) if row_name else f"ID {row_id}"

        c.execute('''SELECT u.username, b.user_id, SUM(b.bet) AS total FROM bets b
                     LEFT JOIN users u ON b.user_id = u.user_id
                     WHERE b.created_at > ? GROUP BY b.user_id ORDER BY total DESC LIMIT 10''', (t,))
        top_wager = c.fetchall()

        c.execute('''SELECT u.username, b.user_id, SUM(b.win) AS total FROM bets b
                     LEFT JOIN users u ON b.user_id = u.user_id
                     WHERE b.created_at > ? GROUP BY b.user_id HAVING total > 0
                     ORDER BY total DESC LIMIT 10''', (t,))
        top_wins = c.fetchall()

        c.execute("SELECT username, user_id, balance FROM users ORDER BY balance DESC LIMIT 10")
        top_bal = c.fetchall()

        text = f"🏆 <b>ТОП-10 ИГРОКОВ ({title})</b>\n━━━━━━━━━━━━━━━━━━━━\n\n"
        text += "🎰 <b>По обороту:</b>\n"
        if not top_wager: text += "Нет данных\n"
        for i, u in enumerate(top_wager, 1):
            text += f"{i}. {nm(u[0], u[1])} — {fmt(u[2])}\n"

        text += "\n💰 <b>По выигрышам:</b>\n"
        if not top_wins: text += "Нет данных\n"
        for i, u in enumerate(top_wins, 1):
            text += f"{i}. {nm(u[0], u[1])} — {fmt(u[2])}\n"

        text += "\n💵 <b>По балансу (сейчас):</b>\n"
        if not top_bal: text += "Нет данных\n"
        for i, u in enumerate(top_bal, 1):
            text += f"{i}. {nm(u[0], u[1])} — {fmt((u[2] or 0))}\n"

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📅 За день", callback_data="adm_tops_day"), 
             InlineKeyboardButton(text="📅 За неделю", callback_data="adm_tops_week")],
            [InlineKeyboardButton(text="📅 За всё время", callback_data="adm_tops_all")],
            [InlineKeyboardButton(text="⬅️ Назад в админку", callback_data="adm_main")]
        ])
        try:
            await cb.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        except Exception:
            await cb.answer("Без изменений")

    # ========== СПИСОК ИГРОКОВ ==========
    @dp.callback_query(F.data.startswith("adm_users_"))
    async def adm_users(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        offset = int(cb.data.replace("adm_users_", ""))
        users = get_users_paged(offset, 10)
        total = get_users_count()
        
        text = f"👥 <b>СПИСОК ИГРОКОВ</b> ({offset+1}-{min(offset+10, total)} из {total})\n━━━━━━━━━━━━━━━━━━━━\n\n"
        kb_rows = []
        for u in users:
            bm = "🚫 " if u[3] else ""
            uname = u[1] or f"ID {u[0]}"
            # Показываем и ник, и реальный ТГ ID
            text += f"{bm}{uname} | {fmt((u[2] or 0))} | TG: <code>{u[0]}</code>\n"
            kb_rows.append([InlineKeyboardButton(
                text=f"{bm}{uname} ({fmt((u[2] or 0))})", 
                callback_data=f"adm_user_{u[0]}")
            ])
            
        nav = []
        if offset > 0: nav.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"adm_users_{offset-10}"))
        if offset + 10 < total: nav.append(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"adm_users_{offset+10}"))
        if nav: kb_rows.append(nav)
        
        kb_rows.append([InlineKeyboardButton(text="🔍 Поиск по ID/юзу", callback_data="adm_search")])
        kb_rows.append([InlineKeyboardButton(text="⬅️ В админку", callback_data="adm_main")])
        
        await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows), parse_mode="HTML")

    @dp.callback_query(F.data == "adm_search")
    async def adm_search(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await cb.message.edit_text("🔍 Введите ID (цифры) или @username для поиска:", reply_markup=kb_back("adm_users_0"))
        await state.set_state(A.search_query)

    @dp.message(A.search_query)
    async def adm_search_do(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        query = msg.text.strip()
        u = None
        
        if query.isdigit():
            u = get_user(int(query))
        else:
            username = query.lstrip("@").lstrip("#")
            c.execute("SELECT user_id FROM users WHERE username LIKE ? LIMIT 1", (f"%{username}%",))
            row = c.fetchone()
            if row:
                u = get_user(row[0])
        
        await state.clear()
        
        if not u:
            await msg.answer("❌ Игрок не найден")
            return
        
        uid = u[0]
        c.execute("SELECT value FROM settings WHERE key=?", (f"custom_rig_{uid}",))
        rig = c.fetchone()
        c_rig = rig[0] if rig else "Глобальная"
        
        tg_link = f"<a href='tg://user?id={uid}'>Открыть профиль</a>"
        
        text = (
            f"👤 <b>КАРТОЧКА ИГРОКА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🏷 Юзер: <b>{u[1]}</b>\n"
            f"🆔 TG ID: <code>{u[0]}</code>\n"
            f"🔗 Профиль: {tg_link}\n\n"
            f"💰 Баланс: <b>{fmt(u[2])}</b>\n"
            f"🎁 Реф. баланс: {fmt(u[3])}\n"
            f"👥 Рефералов: {u[5]}\n\n"
            "📊 <b>Статистика:</b>\n"
            f"🎮 Игр: {u[10]} ({u[11]}W / {u[12]}L)\n"
            f"📥 Депозит: {fmt(u[6])}\n"
            f"📤 Вывод: {fmt(u[7])}\n\n"
            "⚙️ <b>Статус:</b>\n"
            f"🚫 Бан: {'ДА' if u[13] else 'НЕТ'}\n"
            f"🎲 Подкрутка: <b>{c_rig}</b>"
        )
        await msg.answer(text, reply_markup=kb_admin_user(uid, u[13]), parse_mode="HTML")

    # ========== КАРТОЧКА ИГРОКА ==========
    async def show_user_card(cb, uid):
        u = get_user(uid)
        if not u:
            await cb.answer("Игрок не найден", show_alert=True); return

        c.execute("SELECT value FROM settings WHERE key=?", (f"custom_rig_{uid}",))
        rig = c.fetchone()
        c_rig = rig[0] if rig else "Глобальная"
        
        tg_link = f"<a href='tg://user?id={uid}'>Открыть профиль</a>"

        text = (
            f"👤 <b>КАРТОЧКА ИГРОКА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🏷 Юзер: <b>{u[1]}</b>\n"
            f"🆔 TG ID: <code>{u[0]}</code>\n"
            f"🔗 Профиль: {tg_link}\n\n"
            f"💰 Баланс: <b>{fmt((u[2] or 0))}</b>\n"
            f"🎁 Реф. баланс: {fmt((u[3] or 0))}\n"
            f"👥 Рефералов: {u[5]}\n\n"
            "📊 <b>Статистика:</b>\n"
            f"🎮 Игр: {u[10]} ({u[11]}W / {u[12]}L)\n"
            f"📥 Депозит: {fmt((u[6] or 0))}\n"
            f"📤 Вывод: {fmt((u[7] or 0))}\n\n"
            "⚙️ <b>Статус:</b>\n"
            f"🚫 Бан: {'ДА' if u[13] else 'НЕТ'}\n"
            f"🎲 Подкрутка: <b>{c_rig}</b>"
        )
        try:
            await cb.message.edit_text(text, reply_markup=kb_admin_user(uid, u[13]), parse_mode="HTML")
        except Exception:
            await cb.message.answer(text, reply_markup=kb_admin_user(uid, u[13]), parse_mode="HTML")

    @dp.callback_query(F.data.startswith("adm_user_"))
    async def adm_user_card(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        await show_user_card(cb, int(cb.data.replace("adm_user_", "")))

    # ========== ИНДИВИДУАЛЬНАЯ ПОДКРУТКА ==========
    @dp.callback_query(F.data.startswith("adm_custom_rig_"))
    async def adm_custom_rig(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        uid = int(cb.data.replace("adm_custom_rig_", ""))
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="10% (1 из 10)", callback_data=f"set_crig_{uid}_0.10"),
             InlineKeyboardButton(text="20% (2 из 10)", callback_data=f"set_crig_{uid}_0.20"),
             InlineKeyboardButton(text="30% (3 из 10)", callback_data=f"set_crig_{uid}_0.30")],
            [InlineKeyboardButton(text="❌ Сбросить (глобальная)", callback_data=f"set_crig_{uid}_reset")],
            [InlineKeyboardButton(text="⬅️ Назад в профиль", callback_data=f"adm_user_{uid}")]
        ])
        await cb.message.edit_text(
            f"🎲 <b>ИНДИВИДУАЛЬНАЯ ПОДКРУТКА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"Выберите шанс выигрыша для игрока <code>{uid}</code>:",
            reply_markup=kb, parse_mode="HTML"
        )

    @dp.callback_query(F.data.startswith("set_crig_"))
    async def set_custom_rig(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        p = cb.data.replace("set_crig_", "").split("_")
        uid, val = int(p[0]), p[1]
        
        if val == "reset":
            c.execute("DELETE FROM settings WHERE key=?", (f"custom_rig_{uid}",))
            await cb.answer("✅ Подкрутка сброшена на глобальную", show_alert=True)
        else:
            c.execute("REPLACE INTO settings (key, value) VALUES (?, ?)", (f"custom_rig_{uid}", val))
            await cb.answer(f"✅ Установлен шанс выигрыша {float(val)*100:.0f}%", show_alert=True)
            
        conn.commit()
        await show_user_card(cb, uid)

    # ========== УПРАВЛЕНИЕ БАЛАНСОМ ==========
    @dp.callback_query(F.data.startswith("adm_add_"))
    async def adm_add_card(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await state.update_data(target_uid=int(cb.data.replace("adm_add_", "")))
        await cb.message.answer("💰 Введите сумму для начисления:")
        await state.set_state(A.give_amount)

    @dp.message(A.give_amount)
    async def adm_give_amount(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data(); uid = d['target_uid']
        try: 
            amt = float(msg.text.replace(',', '.'))
        except: 
            await msg.answer("❌ Введите число"); return
            
        update_balance(uid, amt)
        add_transaction(uid, 'admin_add', amt, 'USD', '', 'confirmed')
        logger.log_admin_balance(msg.from_user.id, uid, "give", amt)
        
        await msg.answer(f"✅ Начислено <b>{fmt(amt)}</b> юзеру <code>{uid}</code>", parse_mode="HTML")
        try: await bot.send_message(uid, f"💰 Вам начислено <b>{fmt(amt)}</b>", parse_mode="HTML")
        except: pass
        await state.clear()

    @dp.callback_query(F.data.startswith("adm_sub_"))
    async def adm_sub_card(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await state.update_data(target_uid=int(cb.data.replace("adm_sub_", "")))
        await cb.message.answer("💸 Введите сумму для списания:")
        await state.set_state(A.take_amount)

    @dp.message(A.take_amount)
    async def adm_take_amount(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data(); uid = d['target_uid']
        try: 
            amt = float(msg.text.replace(',', '.'))
        except: 
            await msg.answer("❌ Введите число"); return
            
        update_balance(uid, -amt)
        add_transaction(uid, 'admin_sub', amt, 'USD', '', 'confirmed')
        logger.log_admin_balance(msg.from_user.id, uid, "take", amt)
        
        await msg.answer(f"✅ Списано <b>{fmt(amt)}</b> у юзера <code>{uid}</code>", parse_mode="HTML")
        await state.clear()

    # ========== РЕФ. БАЛАНС (из карточки игрока) ==========
    @dp.callback_query(F.data.startswith("adm_ref_add_"))
    async def adm_ref_add_card(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        uid = int(cb.data.replace("adm_ref_add_", ""))
        u = get_user(uid)
        if not u:
            await cb.answer("Игрок не найден", show_alert=True); return
        await state.update_data(target_uid=uid)
        await cb.message.answer(f"🎁 Реф. баланс игрока сейчас: <b>{fmt((u[3] or 0))}</b>\nВведите сумму для <b>начисления</b>:", parse_mode="HTML")
        await state.set_state(A.ref_give_amount)
        await cb.answer()

    @dp.message(A.ref_give_amount)
    async def adm_ref_give_amount(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data(); uid = d.get('target_uid')
        try:
            amt = round(float((msg.text or "").replace(",", ".")), 2)
            if amt <= 0: raise ValueError
        except Exception:
            await msg.answer("❌ Введите положительное число"); return
        if not uid or not get_user(uid):
            await msg.answer("❌ Игрок не найден"); await state.clear(); return
        update_ref_balance(uid, amt)
        logger.log_admin_balance(msg.from_user.id, uid, "ref_add", amt)
        u = get_user(uid)
        await msg.answer(f"✅ Начислено <b>{fmt(amt)}</b> на реф. баланс <code>{uid}</code>\n🎁 Теперь: <b>{fmt((u[3] or 0))}</b>", parse_mode="HTML")
        await state.clear()

    @dp.callback_query(F.data.startswith("adm_ref_sub_"))
    async def adm_ref_sub_card(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        uid = int(cb.data.replace("adm_ref_sub_", ""))
        u = get_user(uid)
        if not u:
            await cb.answer("Игрок не найден", show_alert=True); return
        await state.update_data(target_uid=uid)
        await cb.message.answer(f"🎁 Реф. баланс игрока сейчас: <b>{fmt((u[3] or 0))}</b>\nВведите сумму для <b>списания</b>:", parse_mode="HTML")
        await state.set_state(A.ref_take_amount)
        await cb.answer()

    @dp.message(A.ref_take_amount)
    async def adm_ref_take_do(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data(); uid = d.get('target_uid')
        try:
            amt = round(float((msg.text or "").replace(",", ".")), 2)
            if amt <= 0: raise ValueError
        except Exception:
            await msg.answer("❌ Введите положительное число"); return
        u = get_user(uid) if uid else None
        if not u:
            await msg.answer("❌ Игрок не найден"); await state.clear(); return
        cur = u[3] or 0
        if amt > cur + 0.001:
            await msg.answer(f"❌ На реф. балансе только {fmt(cur)}. Введите сумму не больше."); return
        update_ref_balance(uid, -amt)
        logger.log_admin_balance(msg.from_user.id, uid, "ref_sub", amt)
        u = get_user(uid)
        await msg.answer(f"✅ Списано <b>{fmt(amt)}</b> с реф. баланса <code>{uid}</code>\n🎁 Теперь: <b>{fmt((u[3] or 0))}</b>", parse_mode="HTML")
        await state.clear()

    # ========== БАН/РАЗБАН ==========
    @dp.callback_query(F.data.startswith("adm_ban_"))
    async def adm_ban(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        uid = int(cb.data.replace("adm_ban_", ""))
        ban_user(uid); logger.log_ban(cb.from_user.id, uid)
        await cb.answer("🚫 Пользователь забанен", show_alert=True)
        await show_user_card(cb, uid)

    @dp.callback_query(F.data.startswith("adm_unban_"))
    async def adm_unban(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        uid = int(cb.data.replace("adm_unban_", ""))
        unban_user(uid); logger.log_unban(cb.from_user.id, uid)
        await cb.answer("✅ Пользователь разбанен", show_alert=True)
        await show_user_card(cb, uid)

    # ========== СООБЩЕНИЕ ЮЗЕРУ ==========
    @dp.callback_query(F.data.startswith("adm_msg_"))
    async def adm_msg_card(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await state.update_data(target_uid=int(cb.data.replace("adm_msg_", "")))
        await cb.message.answer("📩 Введите текст сообщения для юзера:")
        await state.set_state(A.msg_text)

    @dp.message(A.msg_text)
    async def adm_msg_do(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data()
        if 'target_uid' not in d: 
            await state.clear()
            return
        
        try: 
            await bot.send_message(d['target_uid'], f"📩 <b>Сообщение от админа:</b>\n\n{msg.text}", parse_mode="HTML")
            await msg.answer("✅ Сообщение отправлено")
        except: 
            await msg.answer("❌ Ошибка отправки (возможно, юзер заблокировал бота)")
        await state.clear()

    # ========== ЗАЯВКИ НА ВЫВОД ==========
    @dp.callback_query(F.data == "adm_wd_list")
    async def adm_wd_list(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        wds = get_pending_withdrawals()
        if not wds: 
            await cb.answer("Нет активных заявок", show_alert=True); return
            
        for w in wds[:10]:
            u = get_user(w[1])
            uname = u[1] if u else "?"
            tg_line = await tg_user_line(bot, w[1])
            text = (
                f"💸 <b>ЗАЯВКА НА ВЫВОД #{w[0]}</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 Игрок: <b>{uname}</b> (TG ID: <code>{w[1]}</code>)\n"
                f"🔗 Юз: {tg_line}\n"
                f"💰 Сумма: <b>{fmt(w[2])}</b> (≈ {fc_to_usd(w[2]):.2f} USDT)\n"
                f"🪙 Способ: <b>{_wd_method(w[0])}</b>\n"
                f"📅 Дата: {w[4][:16]}"
            )
            await cb.message.answer(text, reply_markup=kb_admin_wd(w[0]), parse_mode="HTML")

    @dp.callback_query(F.data.startswith("adm_wd_ok_"))
    async def adm_wd_ok(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        tx = int(cb.data.replace("adm_wd_ok_", ""))
        c.execute("SELECT user_id, amount, status FROM transactions WHERE id=? AND type='withdraw'", (tx,))
        row = c.fetchone()
        if not row:
            await cb.answer("Заявка не найдена", show_alert=True); return
        if row[2] != "pending":
            await cb.answer("Эта заявка уже обработана", show_alert=True)
            try: await cb.message.edit_reply_markup(reply_markup=None)
            except Exception: pass
            return

        approve_withdrawal(tx)
        logger.log_withdraw(row[0], row[1], SYMBOL, "approved")

        u = get_user(row[0])
        if u: await send_live_transaction(u[1] or u[0], row[1], "withdraw")

        try:
            await bot.send_message(row[0], f"✅ <b>Вывод одобрен!</b>\n\n💰 Сумма: {fmt(row[1])}\n\nСредства отправлены на ваш кошелек.", parse_mode="HTML")
        except Exception: pass

        text = (
            "✅ <b>ВЫВОД УСПЕШНО ОДОБРЕН</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 Игрок: {html.escape(str(u[1])) if u and u[1] else row[0]}\n"
            f"🔗 Юз: {await tg_user_line(bot, row[0])}\n"
            f"💰 Сумма: {fmt(row[1])}\n"
            "⚡ Статус: Выплачено\n\n"
            "📢 Информация опубликована в Live-канале."
        )
        await cb.message.edit_text(text, parse_mode="HTML")

    @dp.callback_query(F.data.startswith("adm_wd_no_"))
    async def adm_wd_no(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await state.update_data(tx_id=int(cb.data.replace("adm_wd_no_", "")))
        await cb.message.answer("📝 Введите причину отклонения:")
        await state.set_state(A.wd_reason)

    @dp.message(A.wd_reason)
    async def adm_wd_reason(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data()
        tx = d.get('tx_id')
        reason = (msg.text or "").strip()

        c.execute("SELECT status FROM transactions WHERE id=? AND type='withdraw'", (tx,))
        st = c.fetchone()
        if not st or st[0] != "pending":
            await msg.answer("⚠️ Эта заявка уже обработана или не найдена.")
            await state.clear(); return

        row = reject_withdrawal(tx, reason)
        if row:
            c.execute("UPDATE users SET total_withdrawn = MAX(0, ROUND(total_withdrawn - ?, 2)) WHERE user_id=?", (row[1], row[0]))
            conn.commit()
            logger.log_withdraw(row[0], row[1], SYMBOL, "rejected", reason)
            try:
                await bot.send_message(row[0],
                    f"❌ <b>Заявка на вывод отклонена</b>\n\n💰 {fmt(row[1])}\n📝 Причина: {html.escape(reason)}\n\nСредства возвращены на баланс.", parse_mode="HTML")
            except Exception: pass

        await msg.answer("✅ Отклонено, причина отправлена юзеру, средства возвращены")
        await state.clear()

    # ========== ТИКЕТЫ ==========
    @dp.callback_query(F.data == "adm_tickets")
    async def adm_tickets(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        tks = get_open_tickets()
        if not tks: 
            await cb.answer("Нет открытых тикетов", show_alert=True); return
            
        for t in tks[:10]:
            u = get_user(t[1])
            uname = u[1] if u else "?"
            text = (
                f"🆘 <b>ТИКЕТ #{t[0]}</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 От: {uname} (TG ID: <code>{t[1]}</code>)\n"
                f"💬 Текст: {t[2]}\n"
                f"📅 Создан: {t[3][:16]}"
            )
            await cb.message.answer(text, reply_markup=kb_admin_ticket(t[0]), parse_mode="HTML")

    @dp.callback_query(F.data.startswith("adm_tk_reply_"))
    async def adm_tk_reply(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await state.update_data(tid=int(cb.data.replace("adm_tk_reply_", "")))
        await cb.message.answer("💬 Введите ответ на тикет:")
        await state.set_state(A.ticket_reply)

    @dp.message(A.ticket_reply)
    async def adm_tk_reply_do(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        d = await state.get_data(); tid = d.get('tid')
        if not tid:
            await state.clear()
            return
        reply_ticket(tid, msg.text)
        
        c.execute("SELECT user_id FROM tickets WHERE id=?", (tid,))
        row = c.fetchone()
        if row:
            try: await bot.send_message(row[0], f"📬 <b>Ответ по тикету #{tid}:</b>\n\n{msg.text}", parse_mode="HTML")
            except: pass
            
        await msg.answer("✅ Ответ отправлен пользователю")
        await state.clear()

    @dp.callback_query(F.data.startswith("adm_tk_close_"))
    async def adm_tk_close(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        tid = int(cb.data.replace("adm_tk_close_", ""))
        close_ticket(tid)
        await cb.message.edit_text(f"✅ Тикет #{tid} закрыт")

    # ========== ЛОГИ ==========
    @dp.callback_query(F.data == "adm_logs")
    async def adm_logs(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        await cb.message.edit_text(
            "📋 <b>ЛОГИ СИСТЕМЫ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "Выберите категорию для просмотра:",
            reply_markup=kb_admin_logs(), parse_mode="HTML"
        )

    @dp.callback_query(F.data.startswith("logs_"))
    async def adm_logs_type(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        etype = cb.data.replace("logs_", "")
        logs = get_logs(limit=30, event_type=etype)
        
        if not logs: 
            await cb.answer("Пусто", show_alert=True); return
            
        head = f"📋 <b>ЛОГИ: {html.escape(etype.upper())}</b>\n━━━━━━━━━━━━━━━━━━━━\n\n"
        chunk = head
        for l in logs:
            _, ev, uid, aid, data, ts = l
            item = f"🕐 {ts[:16]}\n"
            if uid: item += f"👤 {uid}\n"
            if aid: item += f"🔧 {aid}\n"
            item += f"📝 {html.escape(str(data))}\n\n"
            if len(chunk) + len(item) > 3800:
                await cb.message.answer(chunk, parse_mode="HTML")
                chunk = ""
            chunk += item
        if chunk.strip():
            await cb.message.answer(chunk, parse_mode="HTML")
        await cb.answer()

    # ========== ПРОМОКОДЫ ==========
    @dp.callback_query(F.data == "adm_promos")
    async def adm_promos(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        await cb.message.edit_text(
            "🎁 <b>УПРАВЛЕНИЕ ПРОМОКОДАМИ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "Выберите действие:",
            reply_markup=kb_admin_promos(), parse_mode="HTML"
        )

    @dp.callback_query(F.data == "adm_promo_create")
    async def adm_promo_create(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await cb.message.answer("➕ <b>НОВЫЙ ПРОМОКОД</b>\n\nВведите код (латиница/цифры, например <code>NEW66</code>):", parse_mode="HTML")
        await state.set_state(A.promo_code)
        await cb.answer()

    @dp.message(A.promo_code)
    async def adm_promo_code(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        code = (msg.text or "").strip().upper().replace(" ", "")
        if not code or len(code) > 32 or code.startswith("/"):
            await msg.answer("❌ Некорректный код. Введите ещё раз (до 32 символов, без пробелов):"); return
        await state.update_data(promo_code=code)
        await msg.answer(f"Код: <b>{html.escape(code)}</b>\n\n💰 Введите сумму бонуса в FC (например <code>100</code>):", parse_mode="HTML")
        await state.set_state(A.promo_amount)

    @dp.message(A.promo_amount)
    async def adm_promo_amount(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        try:
            amt = round(float((msg.text or "").replace(",", ".")), 2)
            if amt <= 0: raise ValueError
        except Exception:
            await msg.answer("❌ Введите положительное число, например 0.1"); return
        await state.update_data(promo_amount=amt)
        await msg.answer("👥 Сколько раз можно активировать код? (целое число, например <code>100</code>):", parse_mode="HTML")
        await state.set_state(A.promo_max)

    @dp.message(A.promo_max)
    async def adm_promo_max(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        try:
            mx = int((msg.text or "").strip())
            if mx <= 0: raise ValueError
        except Exception:
            await msg.answer("❌ Введите целое число больше нуля"); return
        d = await state.get_data()
        code, amt = d["promo_code"], d["promo_amount"]
        create_promo(code, amt, mx)
        logger.log_promo(msg.from_user.id, code, amt, mx)
        await state.clear()
        await msg.answer(
            f"✅ <b>Промокод создан</b>\n\n🎁 Код: <code>{html.escape(code)}</code>\n💰 Бонус: {fmt(amt)}\n👥 Активаций: {mx}",
            reply_markup=kb_admin_promos(), parse_mode="HTML")

    @dp.callback_query(F.data == "adm_promo_list")
    async def adm_promo_list(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        promos = get_all_promos()
        if not promos:
            await cb.answer("Промокодов пока нет", show_alert=True); return
        text = "📋 <b>ПРОМОКОДЫ</b>\n━━━━━━━━━━━━━━━━━━━━\n\n"
        for p in promos:
            left = max(0, (p[3] or 0) - (p[2] or 0))
            text += f"🎁 <code>{html.escape(str(p[0]))}</code> — {fmt(p[1])} | {p[2]}/{p[3]} (осталось {left})\n"
        await cb.message.edit_text(text[:4000], reply_markup=kb_back("adm_promos"), parse_mode="HTML")

    @dp.callback_query(F.data == "adm_promo_delete")
    async def adm_promo_delete(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        promos = get_all_promos()
        if not promos:
            await cb.answer("Нечего удалять", show_alert=True); return
        await cb.message.edit_text("🗑 Выберите промокод для удаления:",
                                   reply_markup=kb_admin_promo_delete_list(promos[:30]))

    @dp.callback_query(F.data.startswith("adm_promo_del_"))
    async def adm_promo_del(cb: types.CallbackQuery):
        if not is_admin(cb.from_user.id): return
        code = cb.data.replace("adm_promo_del_", "")
        delete_promo(code)
        add_log("promo", admin_id=cb.from_user.id, data=f"deleted {code}")
        await cb.answer(f"🗑 Промокод {code} удалён", show_alert=True)
        promos = get_all_promos()
        if promos:
            await cb.message.edit_text("🗑 Выберите промокод для удаления:",
                                       reply_markup=kb_admin_promo_delete_list(promos[:30]))
        else:
            await cb.message.edit_text("🎁 <b>УПРАВЛЕНИЕ ПРОМОКОДАМИ</b>\n\nПромокодов больше нет.",
                                       reply_markup=kb_admin_promos(), parse_mode="HTML")

    # ========== РАССЫЛКА ==========
    @dp.callback_query(F.data == "adm_broadcast")
    async def adm_bc(cb: types.CallbackQuery, state: FSMContext):
        if not is_admin(cb.from_user.id): return
        await cb.message.answer("📢 Введите текст для рассылки всем юзерам:")
        await state.set_state(A.broadcast_text)

    @dp.message(A.broadcast_text)
    async def adm_bc_do(msg: types.Message, state: FSMContext):
        if not is_admin(msg.from_user.id): return
        users = get_all_users()
        ok = 0
        for u in users:
            try: 
                await bot.send_message(u[0], msg.text)
                ok += 1
            except Exception: pass
            await asyncio.sleep(0.05)
        await msg.answer(f"✅ Рассылка завершена.\nОтправлено: <b>{ok}</b> из {len(users)}", parse_mode="HTML")
        await state.clear()

    print("✅ Админ-хендлеры зарегистрированы")
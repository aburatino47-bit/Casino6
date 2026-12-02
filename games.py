# games.py
import random
from database import get_rig_mode

def user_wins():
    mode = get_rig_mode()
    chance = 0.40 if mode == "60/40" else (0.30 if mode == "70/30" else (0.20 if mode == "80/20" else 0.15))
    return random.random() < chance

MINES_FIELDS = {"3x3": {"cells": 9, "mines": [1, 2, 3]}, "5x5": {"cells": 25, "mines": [1, 3, 5, 10, 15, 20]}, "7x7": {"cells": 49, "mines": [1, 5, 10, 15, 24, 35]}}

def mines_coef(cells, mines, opened):
    if opened <= 0: return 1.0
    safe = cells - mines
    coef = 1.0
    for i in range(opened): coef *= (cells - i) / (safe - i) if (safe - i) > 0 else 1.0
    return round(coef * 0.97, 2)

TOWER_RUSH_COEFS = [1.21, 1.51, 1.88, 2.36, 2.94, 3.68, 4.6, 5.75, 7.19, 8.99]
TOWER_RUSH_FLOORS = 10
TOWER_RUSH_COLS = 5

def tower_gen_mine_col(): return random.randint(0, TOWER_RUSH_COLS - 1)
def tower_current_coef(floor): return TOWER_RUSH_COEFS[min(floor - 1, len(TOWER_RUSH_COEFS) - 1)] if floor > 0 else 1.0

SLOT_SYMBOLS = ["🍒", "🍋", "🍊", "🍇", "💎", "7️⃣"]
SLOT_COEFS = {"7️⃣": 50, "💎": 20, "🍇": 10, "🍊": 5, "🍋": 3, "🍒": 2}

def slots(bet, is_win):
    if not is_win:
        r = [random.choice(SLOT_SYMBOLS) for _ in range(3)]
        while r[0] == r[1] == r[2]: r = [random.choice(SLOT_SYMBOLS) for _ in range(3)]
        return r, 0, 0
    sym = random.choices(SLOT_SYMBOLS, weights=[30,25,20,15,7,3])[0]
    return [sym,sym,sym], bet*SLOT_COEFS[sym], SLOT_COEFS[sym]

RPS_BEATS = {"rock":"scissors","scissors":"paper","paper":"rock"}
def rps(bet, user_choice, is_win):
    if not is_win: return random.choice([k for k,v in RPS_BEATS.items() if v == user_choice]), "Проигрыш", 0, 0
    return RPS_BEATS[user_choice], "Победа", bet*2, 2

# ЛОГИКА ДЛЯ ИГР С КНОПКАМИ (исход берётся из самого броска Telegram)

# Дартс: у мишени Telegram 4 кольца и центр. 1 — мимо мишени, 6 — яблочко (центр, красный),
# 2-5 — кольца от внешнего к внутреннему. Цвета колец чередуются от красного центра:
# 5 — белое, 4 — красное, 3 — белое, 2 — красное. Если на анимации цвет не совпадает
# с сектором из сообщения «Сектор: N», просто поменяйте цвета в этом словаре.
DARTS_RING = {1: "miss", 2: "red", 3: "white", 4: "red", 5: "white", 6: "center"}

# Коэффициенты считаются от шанса выигрыша (запас казино ~5-10%)
CHOICE_COEF = {
    "dice":     {"even": 1.8, "odd": 1.8, "high": 1.8, "low": 1.8},
    "darts":    {"red": 2.85, "white": 2.85, "miss": 5.7, "center": 5.7},
    "football": {"goal": 1.5, "miss": 2.25},
    "basket":   {"hit": 2.25, "miss": 1.5},
    "bowling":  {"even": 2.85, "odd": 1.9, "strike": 5.7, "duel": 1.88},
}

def play_choice_game(bet, choice, game_type, val):
    coef = CHOICE_COEF.get(game_type, {}).get(choice, 0)
    if game_type == "dice":
        win = (choice == "even" and val % 2 == 0) or (choice == "odd" and val % 2 != 0) or \
              (choice == "high" and val >= 4) or (choice == "low" and val <= 3)
    elif game_type == "darts":
        win = (choice == DARTS_RING.get(val))
    elif game_type == "football":
        goal = val >= 3
        win = (choice == "goal" and goal) or (choice == "miss" and not goal)
    elif game_type == "basket":
        hit = val >= 4
        win = (choice == "hit" and hit) or (choice == "miss" and not hit)
    elif game_type == "bowling":
        if choice == "even": win = val in (2, 4)
        elif choice == "odd": win = val in (1, 3, 5)
        elif choice == "strike": win = (val == 6)
        else: win = False
    else:
        return False, 0
    return win, coef

PLINKO_COEFS = [10,5,3,1.5,0.5,0.2,0.5,1.5,3,5,10]
PLINKO_WEIGHTS = [1,3,8,15,23,30,23,15,8,3,1]

def plinko(bet, is_win):
    if not is_win: idx = 5
    else:
        idx = random.choices(range(11), weights=PLINKO_WEIGHTS)[0]
        if idx == 5: idx = 3
    return idx, PLINKO_COEFS[idx], bet*PLINKO_COEFS[idx]

def draw_card(): return random.choice([2,3,4,5,6,7,8,9,10,10,10,10,11])

def count_cards(cards):
    total = sum(cards); aces = cards.count(11)
    while total > 21 and aces: total -= 10; aces -= 1
    return total

def blackjack(bet, is_win):
    player = [draw_card(), draw_card()]
    dealer = [draw_card(), draw_card()]
    while count_cards(player) < 17: player.append(draw_card())
    p_score = count_cards(player)
    if not is_win:
        if p_score <= 21:
            while count_cards(dealer) <= p_score and count_cards(dealer) < 21:
                dealer.append(draw_card())
            if count_cards(dealer) > 21: dealer = [10, 11]
    else:
        if p_score > 21: player = [10, 10]; p_score = 20
        while count_cards(dealer) < 17: dealer.append(draw_card())
        d_score = count_cards(dealer)
        if d_score > 21 or d_score >= p_score:
            if p_score > 18: dealer = [10, random.randint(2, 7)]
            else: dealer = [10, 8]
    p_score = count_cards(player)
    d_score = count_cards(dealer)
    if p_score > 21: return player, dealer, f"Вы перебрали ({p_score}). Дилер выиграл", 0, 0
    elif d_score > 21: return player, dealer, f"Дилер перебрал ({d_score}). Вы выиграли!", bet*2, 2
    elif p_score > d_score: return player, dealer, f"Вы выиграли ({p_score} против {d_score})!", bet*2, 2
    elif p_score == d_score: return player, dealer, f"Ничья ({p_score} против {d_score}). Ставка возвращена.", bet, 1
    else: return player, dealer, f"Дилер выиграл ({d_score} против {p_score})", 0, 0

def coinflip(bet, choice, is_win):
    result = choice if is_win else ('tails' if choice == 'heads' else 'heads')
    win = bet*2 if result == choice else 0
    return result, win, 2 if win > 0 else 0

WHEEL_SECTORS = [{"label":"x0","coef":0,"weight":40},{"label":"x0.5","coef":0.5,"weight":25},{"label":"x1","coef":1,"weight":15},{"label":"x2","coef":2,"weight":10},{"label":"x5","coef":5,"weight":7},{"label":"x10","coef":10,"weight":3}]
def fortune_wheel(bet, is_win):
    if not is_win: sector = random.choices(WHEEL_SECTORS[:2], weights=[40,25])[0]
    else: sector = random.choices(WHEEL_SECTORS[2:], weights=[15,10,7,3])[0]
    return sector["label"], sector["coef"], bet*sector["coef"]
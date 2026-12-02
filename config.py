# config.py

BOT_TOKEN = "8204173849:AAGnbAKYDRjIidjoyfBi7hCLdLfg09IPkO0"
BOT_NAME = "FlashWin"

ADMIN_IDS = [5250882663, 6257134196]  # твой ID + другие

# ========== ВАЛЮТА ==========
CURRENCY_NAME = "FC"
CURRENCY_EMOJI = "🎰"
RUB_TO_FC = 1          # 1 ₽ = 1 FC
USD_RATE = 80          # 1 $ (USDT) = 80 ₽ = 80 FC  <- меняй вручную по курсу

# ========== СБП ==========
SBP_CARD = "0000 0000 0000 0000"   # <- сюда номер карты для пополнений

# ========== ЛИМИТЫ (всё в FC; 1 ₽ = 1 FC) ==========
MIN_BET = 10
MAX_BET = 2500
MIN_DEPOSIT = 25        # от 25 ₽
MIN_WITHDRAW = 300      # от 300 ₽
WITHDRAW_COMMISSION = 0

# Рефералка
REF_PERCENT = 30  # 30% от депа

# Подкрутка
USER_WIN_CHANCE = 0.30
RIGGED_MODE = "70/30"

# Crypto Bot
CRYPTO_BOT_TOKEN = "558333:AAWxCPLvNIHiRukmBnIt716JkqanSVQiN4I"
CRYPTO_BOT_API = "https://pay.crypt.bot/api"

# Валюта по умолчанию
DEFAULT_CURRENCY = "USDT"

# В самом низу config.py
LIVE_CHANNEL_ID = -1004346496499 # Сюда вставь ID своего канала

# ========== XROCKET PAY ==========
# Токен берется в боте @xRocket: Настройки -> Настройки биржи -> API-токен
XROCKET_API_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhcHBJZCI6IjMwNjYyOCIsImp0aSI6ImFwcDozMDY2Mjg6Y2Y0MzlhMTAtMjNhYi00NTMyLWEzMDUtNzllYzI4OGRmOWI3IiwiaWF0IjoxNzkzMTczNjY4fQ.TFr2KL3RE18FAMuwM8H1iBK7psPVX_eaI2BkEqu9HAk"

# ИГРЫ: соответствие game_type -> game_short_name для Telegram Gaming Platform
# ВАЖНО: зарегистрируйте эти short_name у @BotFather для вашего бота.
GAME_SHORT_NAMES = {
    'slots': 'casino_slots',
    'darts': 'casino_darts',
    'dice': 'casino_dice',
    'blackjack': 'casino_blackjack',
}

GAME_SHORT_NAME_TO_TYPE = {short_name: game_type for game_type, short_name in GAME_SHORT_NAMES.items()}

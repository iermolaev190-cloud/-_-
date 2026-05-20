# КЛАВИАТУРЫ: построение inline-клавиатур для различных команд и состояний бота

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def get_main_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: главное меню с основными опциями
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='🎮 Игры', callback_data='games'),
                InlineKeyboardButton(text='💳 Пополнить', callback_data='deposit'),
            ],
            [
                InlineKeyboardButton(text='👤 Профиль', callback_data='profile'),
                InlineKeyboardButton(text='🎁 Рефералы', callback_data='referral'),
            ],
            [
                InlineKeyboardButton(text='🌐 Язык', callback_data='switch_lang'),
            ],
        ]
    )
    return keyboard


def get_language_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: выбор языка интерфейса
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                # # ТЕКСТ: кнопка Русский
                InlineKeyboardButton(text='🇷🇺 Русский', callback_data='lang:ru'),
                # # ТЕКСТ: кнопка English
                InlineKeyboardButton(text='🇺🇸 English', callback_data='lang:en'),
            ],
            [
                # # ТЕКСТ: кнопка Назад
                InlineKeyboardButton(text='⬅️ Назад', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_profile_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню профиля с опциями
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                # # ТЕКСТ: кнопка Пополнить из профиля
                InlineKeyboardButton(text='💰 Пополнить', callback_data='deposit'),
                # # ТЕКСТ: кнопка Рефералы из профиля
                InlineKeyboardButton(text='🎁 Рефералы', callback_data='referral'),
            ],
            [
                # # ТЕКСТ: кнопка Назад в главное меню
                InlineKeyboardButton(text='⬅️ Меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_deposit_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню пополнения баланса
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='💳 Crypto Pay', callback_data='deposit:crypto'),
                InlineKeyboardButton(text='🎟️ Промокод', callback_data='deposit:promo'),
            ],
            [
                InlineKeyboardButton(text='📸 Ручное пополнение', callback_data='deposit:manual'),
            ],
            [
                InlineKeyboardButton(text='◀️ Главное меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_games_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню выбора игр
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='🎰 Слоты', callback_data='select_game:slots'),
                InlineKeyboardButton(text='🎲 Кости', callback_data='select_game:dice'),
            ],
            [
                InlineKeyboardButton(text='🎯 Дартс', callback_data='select_game:darts'),
                InlineKeyboardButton(text='♠️ Блэкджек', callback_data='select_game:blackjack'),
            ],
            [
                InlineKeyboardButton(text='◀️ Главное меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_bet_amount_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: быстрые кнопки для выбора суммы ставки
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='10$', callback_data='bet_amount:10'),
                InlineKeyboardButton(text='25$', callback_data='bet_amount:25'),
            ],
            [
                InlineKeyboardButton(text='50$', callback_data='bet_amount:50'),
                InlineKeyboardButton(text='100$', callback_data='bet_amount:100'),
            ],
            [
                InlineKeyboardButton(text='◀️ Главное меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_referral_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню реферальной системы
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='📤 Пригласить', callback_data='referral:invite'),
                InlineKeyboardButton(text='📊 Статистика', callback_data='referral:stats'),
            ],
            [
                InlineKeyboardButton(text='🔗 Копировать ссылку', callback_data='referral:copy'),
            ],
            [
                InlineKeyboardButton(text='◀️ Главное меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_back_button() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: простая кнопка назад в главное меню
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='◀️ Главное меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_admin_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: главное админ-меню
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='📊 Статистика', callback_data='admin:stats')],
            [InlineKeyboardButton(text='💳 Платежи', callback_data='admin:payments')],
            [InlineKeyboardButton(text='🎰 Управление RTP', callback_data='admin:rtp')],
            [InlineKeyboardButton(text='🎁 Промокоды', callback_data='admin:promo')],
            [InlineKeyboardButton(text='📢 Рассылка', callback_data='admin:broadcast')],
            [InlineKeyboardButton(text='❌ Закрыть', callback_data='admin:close')],
        ]
    )
    return keyboard


def get_admin_back_menu() -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: кнопка "Назад" для админки
    """
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='⬅️ Назад', callback_data='admin:menu')],
        ]
    )
    return keyboard


def get_admin_payments_menu(payments: list) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: список действий с ожидющими платежами
    """
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for payment in payments:
        amount = payment.amount or 0
        if amount == 0:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text='Указать сумму', callback_data=f'admin:set_amount:{payment.id}'),
                InlineKeyboardButton(text='❌ Отклонить', callback_data=f'admin:reject_pay:{payment.id}'),
            ])
        else:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text='✅ Подтвердить', callback_data=f'admin:confirm_pay:{payment.id}:{amount}'),
                InlineKeyboardButton(text='❌ Отклонить', callback_data=f'admin:reject_pay:{payment.id}'),
            ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text='⬅️ Назад', callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_rtp_menu(rtp_map: dict) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню управления RTP для каждой игры
    """
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for game_type, rtp in rtp_map.items():
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=f'{game_type} ({rtp:.2f})', callback_data='admin:menu'),
            InlineKeyboardButton(text='Изменить', callback_data=f'admin:set_rtp:{game_type}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text='⬅️ Назад', callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_promo_menu(promos: list) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню управления промокодами
    """
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text='Создать новый', callback_data='admin:create_promo'),
    ])
    for promo in promos:
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=f'{promo.code} ({promo.amount})', callback_data='admin:menu'),
            InlineKeyboardButton(text='Удалить', callback_data=f'admin:delete_promo:{promo.id}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text='⬅️ Назад', callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_payment_actions(payment_id: int, amount: float = 0) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: кнопки для админов под пересланным скриншотом платежа
    """
    callback_amount = str(amount) if amount else '0'
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='ℹ️ Инструкция', callback_data=f'admin:info:{payment_id}'),
                InlineKeyboardButton(text='✅ Подтвердить', callback_data=f'admin:confirm_pay:{payment_id}:{callback_amount}'),
                InlineKeyboardButton(text='❌ Отклонить', callback_data=f'admin:reject_pay:{payment_id}'),
            ]
        ]
    )
    return keyboard

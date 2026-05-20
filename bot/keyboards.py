# КЛАВИАТУРЫ: построение inline-клавиатур для различных команд и состояний бота
# ВАЖНО: все функции теперь принимают _ (функцию локализации) для поддержки динамического язык

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def get_main_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: главное меню с основными опциями
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=_('btn_games') or '🎮 Игры', callback_data='games')],
            [InlineKeyboardButton(text=_('btn_deposit') or '💰 Пополнить', callback_data='deposit')],
            [InlineKeyboardButton(text=_('btn_profile') or '👤 Профиль', callback_data='profile')],
            [InlineKeyboardButton(text=_('btn_referrals') or '👥 Рефералы', callback_data='referral')],
            [InlineKeyboardButton(text=_('btn_language') or '🌐 Сменить язык', callback_data='switch_lang')],
        ]
    )
    return keyboard


def get_language_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: выбор языка интерфейса
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='🇷🇺 Русский', callback_data='lang:ru'),
                InlineKeyboardButton(text='🇺🇸 English', callback_data='lang:en'),
            ],
            [
                InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_profile_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню профиля с опциями
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=_('btn_deposit') or '💰 Пополнить', callback_data='deposit')],
            [InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu')],
        ]
    )
    return keyboard


def get_deposit_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню пополнения баланса
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=_('btn_crypto_pay') or '💳 Crypto Pay', callback_data='deposit:crypto')],
            [InlineKeyboardButton(text=_('btn_promo') or '🎟️ Промокод', callback_data='deposit:promo')],
            [InlineKeyboardButton(text=_('btn_manual_transfer') or '📨 Перевод (ручная проверка)', callback_data='deposit:manual')],
            [InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu')],
        ]
    )
    return keyboard


def get_games_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню выбора игр
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=_('game_slots') or '🎰 Слоты', callback_data='select_game:slots'),
                InlineKeyboardButton(text=_('game_dice') or '🎲 Кости', callback_data='select_game:dice'),
            ],
            [
                InlineKeyboardButton(text=_('game_darts') or '🎯 Дартс', callback_data='select_game:darts'),
                InlineKeyboardButton(text=_('game_blackjack') or '🃏 Блэкджек', callback_data='select_game:blackjack'),
            ],
            [
                InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_bet_amount_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: быстрые кнопки для выбора суммы ставки
    """
    if not _:
        _ = lambda x: x
    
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
                InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_referral_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню реферальной системы
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=_('btn_invite') or '📤 Пригласить', callback_data='referral:invite'),
                InlineKeyboardButton(text=_('btn_stats') or '📊 Статистика', callback_data='referral:stats'),
            ],
            [
                InlineKeyboardButton(text=_('btn_copy_link') or '🔗 Копировать ссылку', callback_data='referral:copy'),
            ],
            [
                InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_back_button(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: простая кнопка назад в главное меню
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_game_result_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: кнопки после результата игры
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=_('btn_play_again') or '🔄 Играть ещё', callback_data='games'),
                InlineKeyboardButton(text=_('btn_other_games') or '🎮 Другие игры', callback_data='games'),
            ],
            [
                InlineKeyboardButton(text=_('btn_back_menu') or '🔙 В меню', callback_data='back_to_menu'),
            ],
        ]
    )
    return keyboard


def get_admin_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: главное админ-меню
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=_('btn_admin_stats') or '📊 Статистика', callback_data='admin:stats')],
            [InlineKeyboardButton(text=_('btn_admin_payments') or '💳 Платежи', callback_data='admin:payments')],
            [InlineKeyboardButton(text=_('btn_admin_rtp') or '🎰 Управление RTP', callback_data='admin:rtp')],
            [InlineKeyboardButton(text=_('btn_admin_promo') or '🎁 Промокоды', callback_data='admin:promo')],
            [InlineKeyboardButton(text=_('btn_admin_broadcast') or '📢 Рассылка', callback_data='admin:broadcast')],
            [InlineKeyboardButton(text=_('btn_close') or '❌ Закрыть', callback_data='admin:close')],
        ]
    )
    return keyboard


def get_admin_back_menu(_=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: кнопка "Назад" для админки
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='admin:menu')],
        ]
    )
    return keyboard


def get_admin_payments_menu(payments: list, _=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: список действий с ожидающими платежами
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for payment in payments:
        amount = payment.amount or 0
        if amount == 0:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text=_('btn_set_amount') or 'Указать сумму', callback_data=f'admin:set_amount:{payment.id}'),
                InlineKeyboardButton(text=_('btn_reject') or '❌ Отклонить', callback_data=f'admin:reject_pay:{payment.id}'),
            ])
        else:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text=_('btn_confirm') or '✅ Подтвердить', callback_data=f'admin:confirm_pay:{payment.id}:{amount}'),
                InlineKeyboardButton(text=_('btn_reject') or '❌ Отклонить', callback_data=f'admin:reject_pay:{payment.id}'),
            ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_rtp_menu(rtp_map: dict, _=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню управления RTP для каждой игры
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for game_type, rtp in rtp_map.items():
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=f'{game_type} ({rtp:.2f})', callback_data='admin:menu'),
            InlineKeyboardButton(text=_('btn_change') or 'Изменить', callback_data=f'admin:set_rtp:{game_type}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_promo_menu(promos: list, _=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: меню управления промокодами
    """
    if not _:
        _ = lambda x: x
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('btn_create_promo') or 'Создать новый', callback_data='admin:create_promo'),
    ])
    for promo in promos:
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=f'{promo.code} ({promo.amount})', callback_data='admin:menu'),
            InlineKeyboardButton(text=_('btn_delete') or 'Удалить', callback_data=f'admin:delete_promo:{promo.id}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('btn_back') or '⬅️ Назад', callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_payment_actions(payment_id: int, amount: float = 0, _=None) -> InlineKeyboardMarkup:
    """
    # КЛАВИАТУРЫ: кнопки для админов под пересланным скриншотом платежа
    """
    if not _:
        _ = lambda x: x
    
    callback_amount = str(amount) if amount else '0'
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=_('btn_info') or 'ℹ️ Инструкция', callback_data=f'admin:info:{payment_id}'),
                InlineKeyboardButton(text=_('btn_confirm') or '✅ Подтвердить', callback_data=f'admin:confirm_pay:{payment_id}:{callback_amount}'),
            ],
            [
                InlineKeyboardButton(text=_('btn_reject') or '❌ Отклонить', callback_data=f'admin:reject_pay:{payment_id}'),
            ],
        ]
    )
    return keyboard

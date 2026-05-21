from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def get_main_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('🎰 Играть сейчас'), callback_data='games')],
        [InlineKeyboardButton(text=_('💰 Пополнить баланс'), callback_data='deposit')],
        [InlineKeyboardButton(text=_('👤 Мой профиль'), callback_data='profile')],
        [InlineKeyboardButton(text=_('👥 Пригласить друзей'), callback_data='referral')],
        [InlineKeyboardButton(text=_('🌐 Сменить язык'), callback_data='switch_lang')],
    ])


def get_language_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('🇷🇺 Русский'), callback_data='lang:ru')],
        [InlineKeyboardButton(text=_('🇺🇸 English'), callback_data='lang:en')],
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_profile_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('💰 Пополнить баланс'), callback_data='deposit')],
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_deposit_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('💳 Crypto Pay'), callback_data='deposit:crypto')],
        [InlineKeyboardButton(text=_('🎟️ Промокод'), callback_data='deposit:promo')],
        [InlineKeyboardButton(text=_('📨 Ручная проверка'), callback_data='deposit:manual')],
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_games_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('🎰 Слоты'), callback_data='select_game:slots')],
        [InlineKeyboardButton(text=_('🎲 Кости'), callback_data='select_game:dice')],
        [InlineKeyboardButton(text=_('🎯 Дартс'), callback_data='select_game:darts')],
        [InlineKeyboardButton(text=_('🃏 Блэкджек'), callback_data='select_game:blackjack')],
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_bet_amount_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('💵 Ставка 10'), callback_data='bet_amount:10')],
        [InlineKeyboardButton(text=_('💵 Ставка 25'), callback_data='bet_amount:25')],
        [InlineKeyboardButton(text=_('💵 Ставка 50'), callback_data='bet_amount:50')],
        [InlineKeyboardButton(text=_('💵 Ставка 100'), callback_data='bet_amount:100')],
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_referral_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('📤 Пригласить друзей'), callback_data='referral:invite')],
        [InlineKeyboardButton(text=_('📊 Моя статистика'), callback_data='referral:stats')],
        [InlineKeyboardButton(text=_('🔗 Ссылка на приглашение'), callback_data='referral:copy')],
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_back_button(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('⬅️ Назад в меню'), callback_data='back_to_menu')],
    ])


def get_game_result_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('🔄 Играть ещё'), callback_data='games')],
        [InlineKeyboardButton(text=_('🎮 Другие игры'), callback_data='games')],
        [InlineKeyboardButton(text=_('🔙 В главное меню'), callback_data='back_to_menu')],
    ])


def get_admin_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('📊 Админ статистика'), callback_data='admin:stats')],
        [InlineKeyboardButton(text=_('💳 Платежи'), callback_data='admin:payments')],
        [InlineKeyboardButton(text=_('🎰 Управление RTP'), callback_data='admin:rtp')],
        [InlineKeyboardButton(text=_('🎁 Промокоды'), callback_data='admin:promo')],
        [InlineKeyboardButton(text=_('📢 Рассылка'), callback_data='admin:broadcast')],
        [InlineKeyboardButton(text=_('❌ Закрыть админку'), callback_data='admin:close')],
    ])


def get_admin_back_menu(_=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('⬅️ Назад в админ меню'), callback_data='admin:menu')],
    ])


def get_admin_payments_menu(payments: list, _=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for payment in payments:
        if getattr(payment, 'amount', 0) == 0:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text=_('💳 Указать сумму'), callback_data=f'admin:set_amount:{payment.id}'),
            ])
        else:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(text=_('✅ Подтвердить платеж'), callback_data=f'admin:confirm_pay:{payment.id}'),
            ])
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=_('❌ Отклонить платеж'), callback_data=f'admin:reject_pay:{payment.id}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('⬅️ Назад в админ меню'), callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_rtp_menu(rtp_map: dict, _=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    game_names = {
        'slots': 'Слоты',
        'dice': 'Кости',
        'darts': 'Дартс',
        'blackjack': 'Блэкджек',
    }

    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for game_type, rtp in rtp_map.items():
        game_name = game_names.get(game_type, game_type.capitalize())
        button_text = _(
            '🎰 {game_name} — RTP {rtp:.2f}%'
        ).format(game_name=game_name, rtp=rtp)
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=button_text, callback_data=f'admin:set_rtp:{game_type}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('⬅️ Назад в админ меню'), callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_promo_menu(promos: list, _=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('🎁 Создать промокод'), callback_data='admin:create_promo')],
    ])
    for promo in promos:
        promo_text = _(
            '🎟️ {code} — {amount} бонус'
        ).format(code=promo.code, amount=promo.amount)
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=promo_text, callback_data=f'admin:delete_promo:{promo.id}'),
        ])
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text=_('⬅️ Назад в админ меню'), callback_data='admin:menu'),
    ])
    return keyboard


def get_admin_payment_actions(payment_id: int, _=None) -> InlineKeyboardMarkup:
    if _ is None:
        _ = lambda x: x

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=_('ℹ️ Инструкция по оплате'), callback_data=f'admin:info:{payment_id}')],
        [InlineKeyboardButton(text=_('✅ Подтвердить платеж'), callback_data=f'admin:confirm_pay:{payment_id}')],
        [InlineKeyboardButton(text=_('❌ Отклонить платеж'), callback_data=f'admin:reject_pay:{payment_id}')],
    ])

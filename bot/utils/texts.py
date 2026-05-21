def get_welcome_text(_, username, balance, vip_status) -> str:
    return _(
        "<b>🎰 HIT CASINO</b>\n"
        "<code>──────────────────</code>\n"
        "👋 Добро пожаловать, @{username}!\n"
        "💼 Ваш баланс: <code>{balance}</code>\n"
        "👑 VIP статус: <b>{vip_status}</b>\n"
        "<code>──────────────────</code>\n"
        "🎯 Используйте меню ниже для игры, пополнения и реферальных бонусов."
    ).format(username=username, balance=balance, vip_status=vip_status)


def get_profile_text(_, username, balance, vip_status, games_played, win_rate) -> str:
    return _(
        "<b>👤 ПРОФИЛЬ ИГРОКА</b>\n"
        "<code>──────────────────</code>\n"
        "🎰 Пользователь: <b>@{username}</b>\n"
        "💰 Баланс: <code>{balance}</code>\n"
        "👑 VIP статус: <b>{vip_status}</b>\n"
        "<code>──────────────────</code>\n"
        "📊 Игр сыграно: <b>{games_played}</b>\n"
        "🏆 Процент побед: <b>{win_rate}%</b>"
    ).format(username=username, balance=balance, vip_status=vip_status, games_played=games_played, win_rate=win_rate)


def get_deposit_text(_, balance, deposit_link) -> str:
    return _(
        "<b>💳 ПОПОЛНЕНИЕ БАЛАНСА</b>\n"
        "<code>──────────────────</code>\n"
        "💰 Текущий баланс: <code>{balance}</code>\n"
        "🔗 Ссылка для пополнения:\n{deposit_link}\n"
        "<code>──────────────────</code>\n"
        "⚡ После оплаты ожидайте подтверждения от администрации."
    ).format(balance=balance, deposit_link=deposit_link)


def get_referral_text(_, invite_link, invited_count, reward) -> str:
    return _(
        "<b>👥 РЕФЕРАЛЬНАЯ ПРОГРАММА</b>\n"
        "<code>──────────────────</code>\n"
        "🔗 Ваша ссылка: <code>{invite_link}</code>\n"
        "🎁 Приглашено друзей: <b>{invited_count}</b>\n"
        "💎 Текущий бонус: <b>{reward}</b>\n"
        "<code>──────────────────</code>\n"
        "🚀 Приглашайте больше — разблокируйте новые VIP преимущества."
    ).format(invite_link=invite_link, invited_count=invited_count, reward=reward)


def get_game_result_text(_, result, bet_amount, profit, balance) -> str:
    return _(
        "<b>🎲 РЕЗУЛЬТАТ ИГРЫ</b>\n"
        "<code>──────────────────</code>\n"
        "🎰 Исход: <b>{result}</b>\n"
        "💵 Ставка: <code>{bet_amount}</code>\n"
        "💸 Выигрыш: <code>{profit}</code>\n"
        "💼 Баланс после игры: <code>{balance}</code>\n"
        "<code>──────────────────</code>\n"
        "🔄 Нажмите на кнопку ниже, чтобы сыграть снова или выбрать другую игру."
    ).format(result=result, bet_amount=bet_amount, profit=profit, balance=balance)


def get_payment_review_text(_, payment_id, amount, status) -> str:
    return _(
        "<b>💳 ПОДТВЕРЖДЕНИЕ ПЛАТЕЖА</b>\n"
        "<code>──────────────────</code>\n"
        "🧾 ID платежа: <code>{payment_id}</code>\n"
        "💰 Сумма: <code>{amount}</code>\n"
        "✅ Статус: <b>{status}</b>\n"
        "<code>──────────────────</code>\n"
        "📌 Убедитесь, что данные совпадают с записью в системе перед подтверждением."
    ).format(payment_id=payment_id, amount=amount, status=status)


def get_error_text(_, reason) -> str:
    return _(
        "<b>⚠️ ОШИБКА</b>\n"
        "<code>──────────────────</code>\n"
        "❗ {reason}\n"
        "<code>──────────────────</code>\n"
        "🔧 Попробуйте повторить операцию через минуту или обратитесь в поддержку."
    ).format(reason=reason)


def get_admin_overview_text(_, active_users, pending_payments, active_promos) -> str:
    return _(
        "<b>🛠️ АДМИН ПАНЕЛЬ</b>\n"
        "<code>──────────────────</code>\n"
        "👥 Активных игроков: <b>{active_users}</b>\n"
        "💳 Платежей в ожидании: <b>{pending_payments}</b>\n"
        "🎟️ Активных промокодов: <b>{active_promos}</b>\n"
        "<code>──────────────────</code>\n"
        "⚡ Нажмите нужную кнопку ниже для управления системой."
    ).format(active_users=active_users, pending_payments=pending_payments, active_promos=active_promos)

# АДМИН: админ-панель с управлением платежами, RTP, промокодами и рассылкой
import asyncio
from decimal import Decimal, InvalidOperation
from typing import Callable
from loguru import logger

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from sqlalchemy import select, func

from bot.config import settings
from bot.database import async_session
from bot.keyboards import (
    get_admin_menu,
    get_admin_back_menu,
    get_admin_payments_menu,
    get_admin_rtp_menu,
    get_admin_promo_menu,
)
from bot.models import User, Payment, PromoCode, RTPConfig, GameSession
from bot.services.payment_service import confirm_deposit, reject_deposit
from bot.services.game_service import get_rtp, update_rtp

admin_router = Router()


class AdminState(StatesGroup):
    waiting_amount = State()
    waiting_rtp = State()
    waiting_promo_code = State()
    waiting_promo_amount = State()
    waiting_broadcast = State()


def _is_admin(user_id: int) -> bool:
    return user_id in settings.ADMIN_IDS


@admin_router.message(Command('admin'))
async def handle_admin_command(message: Message, _: Callable[[str], str], **kwargs):
    user_id = message.from_user.id
    if not _is_admin(user_id):
        logger.warning(f'# АДМИН: Неавторизованный доступ {user_id}')
        await message.answer(_('❌ У вас нет прав администратора'))
        return

    admin_text = _(
        '🛡 <b>Админ-панель HIT Casino</b>\n'
        '<code>──────────────────</code>\n\n'
        'Управление системой казино'
    )

    await message.answer(
        admin_text,
        parse_mode='HTML',
        reply_markup=get_admin_menu(_),
    )
    logger.info(f'# АДМИН: Открыта админ-панель {user_id}')


@admin_router.callback_query(F.data == 'admin:menu')
async def handle_admin_menu(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        admin_text = _(
            '🛡 <b>Админ-панель HIT Casino</b>\n'
            '<code>──────────────────</code>\n\n'
            'Управление системой казино'
        )

        await query.message.edit_text(
            admin_text,
            parse_mode='HTML',
            reply_markup=get_admin_menu(_),
        )
        await query.answer()

    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка меню {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка меню {user_id}: {e}')


@admin_router.callback_query(F.data == 'admin:stats')
async def handle_admin_stats(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        async with async_session() as session:
            total_users_result = await session.execute(select(func.count(User.id)))
            total_users = total_users_result.scalar() or 0

            total_games_result = await session.execute(select(func.count(GameSession.id)))
            total_games = total_games_result.scalar() or 0

            total_deposits_result = await session.execute(
                select(func.sum(Payment.amount)).where(Payment.status == 'confirmed')
            )
            total_deposits = total_deposits_result.scalar() or Decimal('0.00')

            pending_payments_result = await session.execute(
                select(func.count(Payment.id)).where(Payment.status == 'pending')
            )
            pending_payments = pending_payments_result.scalar() or 0

            total_balance_result = await session.execute(select(func.sum(User.balance)))
            total_balance = total_balance_result.scalar() or Decimal('0.00')

        stats_text = _(
            '📊 <b>Статистика казино</b>\n'
            '<code>──────────────────</code>\n\n'
            '👥 <b>Всего пользователей:</b> <code>({total_users})</code>\n'
            '🎮 <b>Всего игр сыграно:</b> <code>({total_games})</code>\n'
            '💵 <b>Всего пополнено:</b> <code>{total_deposits}</code>\n'
            '💰 <b>Баланс пользователей:</b> <code>{total_balance}</code>\n'
            '⏳ <b>Ожидающих платежей:</b> <code>({pending_payments})</code>'
        ).format(
            total_users=total_users,
            total_games=total_games,
            total_deposits=f'${total_deposits:,.2f}',
            total_balance=f'${total_balance:,.2f}',
            pending_payments=pending_payments,
        )

        await query.message.edit_text(
            stats_text,
            parse_mode='HTML',
            reply_markup=get_admin_back_menu(_),
        )
        await query.answer()
        logger.info(f'# АДМИН: Показана статистика {user_id}')

    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка статистики {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка статистики {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data == 'admin:payments')
async def handle_admin_payments(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        async with async_session() as session:
            stmt = select(Payment).where(Payment.status == 'pending')
            result = await session.execute(stmt)
            payments = result.scalars().all()

        if not payments:
            no_payments_text = _(
                '✅ <b>Платежи</b>\n'
                '<code>──────────────────</code>\n\n'
                'Нет ожидающих платежей'
            )
            await query.message.edit_text(
                no_payments_text,
                parse_mode='HTML',
                reply_markup=get_admin_back_menu(_),
            )
            await query.answer()
            return

        payment_count = len(payments)
        payments_text = _(
            '💳 <b>Ожидающие платежи</b> <code>({payment_count})</code>\n'
            '<code>──────────────────</code>\n\n'
        ).format(payment_count=payment_count)

        for p in payments[:5]:
            amount = p.amount or Decimal('0.00')
            payments_text += _(
                '💰 <code>ID:{payment_id}</code> <code>${amount}</code>\n'
            ).format(payment_id=p.id, amount=f'{amount:,.2f}')

        if payment_count > 5:
            payments_text += _('\n… и ещё <code>({remaining})</code>').format(remaining=payment_count - 5)

        await query.message.edit_text(
            payments_text,
            parse_mode='HTML',
            reply_markup=get_admin_payments_menu(payments[:5], _),
        )
        await query.answer()
        logger.info(f'# АДМИН: Показаны платежи {user_id}')

    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка платежей {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка платежей {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data.startswith('admin:confirm_pay:'))
async def handle_confirm_payment(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        data_parts = query.data.split(':')
        if len(data_parts) != 3:
            await query.answer(_('❌ Неверные параметры'), show_alert=True)
            return

        payment_id = int(data_parts[2])
        from bot.database import async_session

        async with async_session() as session:
            result = await confirm_deposit(session, payment_id, user_id)

        if result.get('success'):
            await query.answer(_('✅ Платеж подтверждён'), show_alert=False)
            await handle_admin_payments(query, _, **kwargs)
            logger.info(f'# АДМИН: {user_id} подтвердил платеж {payment_id}')
        else:
            error = result.get('error', _('Ошибка'))
            await query.answer(f'❌ {error}', show_alert=True)
            logger.error(f'# АДМИН: Ошибка подтверждения платежа {payment_id}: {error}')

    except ValueError as e:
        logger.error(f'# АДМИН: Ошибка парсинга платежа: {e}')
        await query.answer(_('❌ Ошибка парсинга'), show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка подтверждения {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка подтверждения {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data.startswith('admin:reject_pay:'))
async def handle_reject_payment(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        payment_id = int(query.data.split(':')[2])
        from bot.database import async_session

        async with async_session() as session:
            result = await reject_deposit(session, payment_id, user_id)

        if result.get('success'):
            await query.answer(_('✅ Платеж отклонён'), show_alert=False)
            await handle_admin_payments(query, _, **kwargs)
            logger.info(f'# АДМИН: {user_id} отклонил платеж {payment_id}')
        else:
            await query.answer(f"❌ {result.get('error', _('Ошибка'))}", show_alert=True)

    except (ValueError, IndexError):
        await query.answer(_('❌ Ошибка парсинга'), show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка отклонения {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка отклонения {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data == 'admin:rtp')
async def handle_admin_rtp(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        from bot.database import async_session

        async with async_session() as session:
            rtp_map = {
                'slots': await get_rtp(session, 'slots'),
                'dice': await get_rtp(session, 'dice'),
                'darts': await get_rtp(session, 'darts'),
                'blackjack': await get_rtp(session, 'blackjack'),
            }

        rtp_text = _(
            '🎰 <b>Управление RTP</b>\n'
            '<code>──────────────────</code>\n\n'
            'Return To Player коэффициенты:'
        )

        for game_type, rtp in rtp_map.items():
            rtp_text += _('\n{game_type}: <code>{rtp:.2f}%</code>').format(game_type=game_type, rtp=rtp)

        await query.message.edit_text(
            rtp_text,
            parse_mode='HTML',
            reply_markup=get_admin_rtp_menu(rtp_map, _),
        )
        await query.answer()
        logger.info(f'# АДМИН: Показано управление RTP {user_id}')

    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка RTP {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка RTP {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data.startswith('admin:set_rtp:'))
async def handle_set_rtp(query: CallbackQuery, state: FSMContext, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    game_type = query.data.split(':')[2]
    await state.set_state(AdminState.waiting_rtp)
    await state.update_data(game_type=game_type)

    prompt_text = _(
        '🎰 <b>Установить RTP для {game_type}</b>\n'
        '<code>──────────────────</code>\n\n'
        'Введи процент (например: 95.5):'
    ).format(game_type=game_type)

    await query.message.answer(prompt_text, parse_mode='HTML')
    await query.answer()


@admin_router.message(AdminState.waiting_rtp)
async def handle_rtp_input(message: Message, state: FSMContext, _: Callable[[str], str], **kwargs):
    user_id = message.from_user.id
    try:
        rtp_value = float(message.text.strip())
        if not (50.0 <= rtp_value <= 99.9):
            await message.answer(_('❌ RTP должен быть от 50 до 99.9%'), parse_mode='HTML')
            return

        data = await state.get_data()
        game_type = data.get('game_type')
        if not game_type:
            await message.answer(_('❌ Ошибка типа игры'), parse_mode='HTML')
            await state.clear()
            return

        from bot.database import async_session

        async with async_session() as session:
            await update_rtp(session, game_type, rtp_value)

        success_text = _(
            '✅ <b>RTP обновлён</b>\n'
            '<code>──────────────────</code>\n\n'
            'Игра: {game_type}\n'
            'RTP: <code>{rtp_value:.2f}%</code>'
        ).format(game_type=game_type, rtp_value=rtp_value)

        await message.answer(success_text, parse_mode='HTML', reply_markup=get_admin_back_menu(_))
        await state.clear()
        logger.info(f'# АДМИН: {user_id} установил RTP {game_type} = {rtp_value}%')

    except ValueError:
        await message.answer(_('❌ Введи число (например: 95.5)'), parse_mode='HTML')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка ввода RTP {user_id}: {e}')
        await message.answer(_('❌ Ошибка'), parse_mode='HTML')


@admin_router.callback_query(F.data == 'admin:promo')
async def handle_admin_promo(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        async with async_session() as session:
            stmt = select(PromoCode)
            result = await session.execute(stmt)
            promos = result.scalars().all()

        promo_text = _(
            '🎁 <b>Промокоды</b> <code>({count})</code>\n'
            '<code>──────────────────</code>\n\n'
        ).format(count=len(promos))

        for p in promos[:5]:
            promo_text += _(
                '🎟️ <code>{code}</code> <code>${amount}</code> <code>({uses_left})</code>\n'
            ).format(code=p.code, amount=f'{p.amount:,.2f}', uses_left=p.uses_left)

        if len(promos) > 5:
            promo_text += _('\n… и ещё <code>({remaining})</code>').format(remaining=len(promos) - 5)

        await query.message.edit_text(
            promo_text,
            parse_mode='HTML',
            reply_markup=get_admin_promo_menu(promos[:5], _),
        )
        await query.answer()
        logger.info(f'# АДМИН: Показаны промокоды {user_id}')

    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка промокодов {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка промокодов {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data == 'admin:create_promo')
async def handle_create_promo(query: CallbackQuery, state: FSMContext, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    await state.set_state(AdminState.waiting_promo_code)
    prompt = _(
        '🎁 <b>Создать промокод</b>\n'
        '<code>──────────────────</code>\n\n'
        'Введи код (например: HITCASINO50):'
    )
    await query.message.answer(prompt, parse_mode='HTML')
    await query.answer()


@admin_router.message(AdminState.waiting_promo_code)
async def handle_promo_code_input(message: Message, state: FSMContext, _: Callable[[str], str], **kwargs):
    code = message.text.strip().upper()
    if len(code) < 3 or len(code) > 20:
        await message.answer(_('❌ Код должен быть от 3 до 20 символов'), parse_mode='HTML')
        return

    await state.update_data(promo_code=code)
    await state.set_state(AdminState.waiting_promo_amount)
    prompt = _(
        '🎁 <b>Сумма бонуса</b>\n'
        '<code>──────────────────</code>\n\n'
        'Введи сумму в $ (например: 50.00):'
    )
    await message.answer(prompt, parse_mode='HTML')


@admin_router.message(AdminState.waiting_promo_amount)
async def handle_promo_amount_input(message: Message, state: FSMContext, _: Callable[[str], str], **kwargs):
    user_id = message.from_user.id
    try:
        amount = Decimal(message.text.strip())
        if amount <= 0:
            await message.answer(_('❌ Сумма должна быть больше 0'), parse_mode='HTML')
            return

        data = await state.get_data()
        promo_code = data.get('promo_code')
        if not promo_code:
            await message.answer(_('❌ Ошибка промокода'), parse_mode='HTML')
            await state.clear()
            return

        async with async_session() as session:
            new_promo = PromoCode(
                code=promo_code,
                amount=amount,
                max_uses=100,
                uses_left=100,
                created_by_admin=user_id,
            )
            session.add(new_promo)
            await session.commit()

        success_text = _(
            '✅ <b>Промокод создан</b>\n'
            '<code>──────────────────</code>\n\n'
            'Код: <code>{promo_code}</code>\n'
            'Бонус: <code>${amount}</code>'
        ).format(promo_code=promo_code, amount=f'{amount:,.2f}')

        await message.answer(success_text, parse_mode='HTML', reply_markup=get_admin_back_menu(_))
        await state.clear()
        logger.info(f'# АДМИН: {user_id} создал промокод {promo_code} ${amount}')

    except (ValueError, InvalidOperation):
        await message.answer(_('❌ Введи число (например: 50.00)'), parse_mode='HTML')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка создания промокода {user_id}: {e}')
        await message.answer(_('❌ Ошибка'), parse_mode='HTML')


@admin_router.callback_query(F.data.startswith('admin:delete_promo:'))
async def handle_delete_promo(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    try:
        promo_id = int(query.data.split(':')[2])
        async with async_session() as session:
            stmt = select(PromoCode).where(PromoCode.id == promo_id)
            result = await session.execute(stmt)
            promo = result.scalar_one_or_none()
            if promo:
                await session.delete(promo)
                await session.commit()
                await query.answer(_('✅ Промокод удалён'), show_alert=False)
                logger.info(f'# АДМИН: {user_id} удалил промокод {promo.code}')
            else:
                await query.answer(_('❌ Промокод не найден'), show_alert=True)

    except (ValueError, IndexError):
        await query.answer(_('❌ Ошибка парсинга'), show_alert=True)
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка удаления промокода {user_id}: {e}')
        await query.answer(_('❌ Ошибка'), show_alert=True)


@admin_router.callback_query(F.data == 'admin:broadcast')
async def handle_admin_broadcast(query: CallbackQuery, state: FSMContext, _: Callable[[str], str], **kwargs):
    user_id = query.from_user.id
    if not _is_admin(user_id):
        await query.answer(_('❌ Нет прав'), show_alert=True)
        return

    await state.set_state(AdminState.waiting_broadcast)
    prompt = _(
        '📢 <b>Рассылка сообщения</b>\n'
        '<code>──────────────────</code>\n\n'
        'Введи сообщение для всех пользователей:'
    )
    await query.message.answer(prompt, parse_mode='HTML')
    await query.answer()


async def deactivate_user(user_id: int) -> None:
    try:
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            if user:
                user.is_active = False
                await session.commit()
                logger.info(f'# АДМИН_БАН: Пользователь {user_id} помечен как неактивный')
    except Exception as e:
        logger.error(f'# АДМИН_БАН: Не удалось пометить {user_id} неактивным: {e}')


@admin_router.message(AdminState.waiting_broadcast)
async def handle_broadcast_input(message: Message, state: FSMContext, _: Callable[[str], str], **kwargs):
    user_id = message.from_user.id
    broadcast_text = message.text.strip()
    if not broadcast_text:
        await message.answer(_('❌ Текст рассылки не может быть пустым'), parse_mode='HTML')
        return

    try:
        async with async_session() as session:
            stmt = select(User.user_id).where(User.is_active == True)
            result = await session.execute(stmt)
            user_ids = result.scalars().all()

        sent_count = 0
        failed_count = 0

        async def send_to_user(bot, uid):
            nonlocal sent_count, failed_count
            try:
                await bot.send_message(uid, broadcast_text, parse_mode='HTML')
                sent_count += 1
            except TelegramForbiddenError as e:
                failed_count += 1
                logger.warning(f'# АДМИН_БАН: Пользователь {uid} заблокировал бота: {e}')
                await deactivate_user(uid)
            except Exception as e:
                failed_count += 1
                logger.error(f'# АДМИН: Ошибка при рассылке пользователю {uid}: {e}')

        tasks = [send_to_user(message.bot, uid) for uid in user_ids]
        for i in range(0, len(tasks), 20):
            batch = tasks[i : i + 20]
            await asyncio.gather(*batch)
            await asyncio.sleep(0.5)

        result_text = _(
            '✅ <b>Рассылка завершена</b>\n'
            '<code>──────────────────</code>\n\n'
            '✓ Отправлено: <code>({sent_count})</code>\n'
            '✗ Ошибок: <code>({failed_count})</code>'
        ).format(sent_count=sent_count, failed_count=failed_count)

        await message.answer(result_text, parse_mode='HTML', reply_markup=get_admin_back_menu(_))
        await state.clear()
        logger.info(f'# АДМИН: {user_id} провёл рассылку {sent_count} пользователям')

    except Exception as e:
        logger.error(f'# АДМИН: Ошибка рассылки {user_id}: {e}')
        await message.answer(_('❌ Ошибка при рассылке'), parse_mode='HTML')
        await state.clear()


@admin_router.callback_query(F.data == 'admin:close')
async def handle_admin_close(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    await query.message.delete()
    await query.answer(_('✅ Админ-панель закрыта'))


@admin_router.callback_query(F.data.startswith('admin:'))
async def handle_admin_fallback(query: CallbackQuery, _: Callable[[str], str], **kwargs):
    logger.warning(f'# АДМИН: Неизвестная команда {query.data}')
    await query.answer(_('❌ Неизвестная команда'), show_alert=True)

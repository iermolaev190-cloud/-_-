# АДМИН: админ-панель с управлением платежами, RTP, промокодами, рассылкой
# ВАЖНО: все числа в скобках, все текстовые значения через локализацию

import asyncio
from decimal import Decimal
from typing import Optional
from loguru import logger

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import select, func

from bot.config import settings
from bot.database import get_async_session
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
    """
    # АДМИН: проверка прав администратора
    """
    return user_id in settings.ADMIN_IDS


@admin_router.message(Command('admin'))
async def handle_admin_command(message: Message, _: callable, **kwargs):
    """
    # АДМИН: команда /admin – главное админ-меню
    """
    user_id = message.from_user.id
    
    if not _is_admin(user_id):
        logger.warning(f'# АДМИН: Неавторизованный доступ {user_id}')
        await message.answer('❌ У вас нет прав администратора')
        return
    
    admin_text = (
        f'🛡 <b>Админ-панель HIT Casino</b>\n'
        f'<code>──────────────────</code>\n\n'
        f'Управление системой казино'
    )
    
    await message.answer(
        admin_text,
        parse_mode='HTML',
        reply_markup=get_admin_menu(_)
    )
    logger.info(f'# АДМИН: Открыта админ-панель {user_id}')


@admin_router.callback_query(F.data == 'admin:menu')
async def handle_admin_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: главное меню администратора
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        admin_text = (
            f'🛡 <b>Админ-панель HIT Casino</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Управление системой казино'
        )
        
        await query.message.edit_text(
            admin_text,
            parse_mode='HTML',
            reply_markup=get_admin_menu(_)
        )
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка меню {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка меню {user_id}: {e}')


@admin_router.callback_query(F.data == 'admin:stats')
async def handle_admin_stats(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: статистика казино
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        async for session in get_async_session():
            # # АДМИН: подсчитываем статистику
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
            
            # # ТЕКСТ: статистика с числами в коде
            total_deposits_fmt = f'<code>${total_deposits:,.2f}</code>'
            total_balance_fmt = f'<code>${total_balance:,.2f}</code>'
            
            stats_text = (
                f'📊 <b>Статистика казино</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'👥 <b>Всего пользователей:</b> <code>({total_users})</code>\n'
                f'🎮 <b>Всего игр сыграно:</b> <code>({total_games})</code>\n'
                f'💵 <b>Всего пополнено:</b> {total_deposits_fmt}\n'
                f'💰 <b>Баланс пользователей:</b> {total_balance_fmt}\n'
                f'⏳ <b>Ожидающих платежей:</b> <code>({pending_payments})</code>'
            )
            
            await query.message.edit_text(
                stats_text,
                parse_mode='HTML',
                reply_markup=get_admin_back_menu(_)
            )
            await query.answer()
            logger.info(f'# АДМИН: Показана статистика {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка статистики {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка статистики {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data == 'admin:payments')
async def handle_admin_payments(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: список ожидающих платежей
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        async for session in get_async_session():
            stmt = select(Payment).where(Payment.status == 'pending')
            result = await session.execute(stmt)
            payments = result.scalars().all()
            
            if not payments:
                no_payments_text = (
                    f'✅ <b>Платежи</b>\n'
                    f'<code>──────────────────</code>\n\n'
                    f'Нет ожидающих платежей'
                )
                await query.message.edit_text(
                    no_payments_text,
                    parse_mode='HTML',
                    reply_markup=get_admin_back_menu(_)
                )
                await query.answer()
                return
            
            # # АДМИН: список платежей с кнопками
            payment_count = len(payments)
            payments_text = (
                f'💳 <b>Ожидающие платежи</b> <code>({payment_count})</code>\n'
                f'<code>──────────────────</code>\n\n'
            )
            
            for p in payments[:5]:  # # АДМИН: показываем первые 5 платежей
                amount = p.amount or Decimal('0.00')
                amount_fmt = f'<code>${amount:,.2f}</code>'
                payments_text += f'💰 <code>ID:{p.id}</code> {amount_fmt}\n'
            
            if payment_count > 5:
                payments_text += f'\n… и ещё <code>({payment_count - 5})</code>'
            
            await query.message.edit_text(
                payments_text,
                parse_mode='HTML',
                reply_markup=get_admin_payments_menu(payments[:5], _)
            )
            await query.answer()
            logger.info(f'# АДМИН: Показаны платежи {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка платежей {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка платежей {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data.startswith('admin:confirm_pay:'))
async def handle_confirm_payment(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: подтверждение платежа
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        data_parts = query.data.split(':')
        if len(data_parts) < 4:
            await query.answer('❌ Неверные параметры', show_alert=True)
            return
        
        payment_id = int(data_parts[2])
        amount = Decimal(data_parts[3])
        
        result = await confirm_deposit(payment_id, user_id, amount)
        
        if result.get('success'):
            await query.answer('✅ Платеж подтверждён', show_alert=False)
            # # АДМИН: обновляем список платежей
            await handle_admin_payments(query, _, **kwargs)
            logger.info(f'# АДМИН: {user_id} подтвердил платеж {payment_id}')
        else:
            error = result.get('error', 'Ошибка')
            await query.answer(f'❌ {error}', show_alert=True)
            logger.error(f'# АДМИН: Ошибка подтверждения платежа {payment_id}: {error}')
            
    except ValueError as e:
        logger.error(f'# АДМИН: Ошибка парсинга платежа: {e}')
        await query.answer('❌ Ошибка парсинга', show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка подтверждения {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка подтверждения {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data.startswith('admin:reject_pay:'))
async def handle_reject_payment(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: отклонение платежа
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        payment_id = int(query.data.split(':')[2])
        
        result = await reject_deposit(payment_id)
        
        if result.get('success'):
            await query.answer('✅ Платеж отклонён', show_alert=False)
            await handle_admin_payments(query, _, **kwargs)
            logger.info(f'# АДМИН: {user_id} отклонил платеж {payment_id}')
        else:
            await query.answer(f"❌ {result.get('error', 'Ошибка')}", show_alert=True)
            
    except (ValueError, IndexError):
        await query.answer('❌ Ошибка парсинга', show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка отклонения {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка отклонения {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data == 'admin:rtp')
async def handle_admin_rtp(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: меню управления RTP
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        rtp_map = {
            'slots': await get_rtp('slots'),
            'dice': await get_rtp('dice'),
            'darts': await get_rtp('darts'),
            'blackjack': await get_rtp('blackjack'),
        }
        
        rtp_text = (
            f'🎰 <b>Управление RTP</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Return To Player коэффициенты:'
        )
        
        for game_type, rtp in rtp_map.items():
            rtp_text += f'\n{game_type}: <code>{rtp:.2f}%</code>'
        
        await query.message.edit_text(
            rtp_text,
            parse_mode='HTML',
            reply_markup=get_admin_rtp_menu(rtp_map, _)
        )
        await query.answer()
        logger.info(f'# АДМИН: Показано управление RTP {user_id}')
        
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка RTP {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка RTP {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data.startswith('admin:set_rtp:'))
async def handle_set_rtp(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: установка RTP для игры
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    game_type = query.data.split(':')[2]
    
    await state.set_state(AdminState.waiting_rtp)
    await state.update_data(game_type=game_type)
    
    prompt_text = (
        f'🎰 <b>Установить RTP для {game_type}</b>\n'
        f'<code>──────────────────</code>\n\n'
        f'Введи процент (например: 95.5):'
    )
    
    await query.message.answer(prompt_text, parse_mode='HTML')
    await query.answer()


@admin_router.message(AdminState.waiting_rtp)
async def handle_rtp_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: ввод нового значения RTP
    """
    user_id = message.from_user.id
    
    try:
        rtp_value = float(message.text.strip())
        if not (50.0 <= rtp_value <= 99.9):
            await message.answer('❌ RTP должен быть от 50 до 99.9%', parse_mode='HTML')
            return
        
        data = await state.get_data()
        game_type = data.get('game_type')
        
        if not game_type:
            await message.answer('❌ Ошибка типа игры', parse_mode='HTML')
            await state.clear()
            return
        
        await update_rtp(game_type, rtp_value)
        
        success_text = (
            f'✅ <b>RTP обновлён</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Игра: {game_type}\n'
            f'RTP: <code>{rtp_value:.2f}%</code>'
        )
        
        await message.answer(success_text, parse_mode='HTML', reply_markup=get_admin_back_menu(_))
        await state.clear()
        logger.info(f'# АДМИН: {user_id} установил RTP {game_type} = {rtp_value}%')
        
    except ValueError:
        await message.answer('❌ Введи число (например: 95.5)', parse_mode='HTML')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка ввода RTP {user_id}: {e}')
        await message.answer('❌ Ошибка', parse_mode='HTML')


@admin_router.callback_query(F.data == 'admin:promo')
async def handle_admin_promo(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: меню управления промокодами
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        async for session in get_async_session():
            stmt = select(PromoCode)
            result = await session.execute(stmt)
            promos = result.scalars().all()
            
            promo_text = (
                f'🎁 <b>Промокоды</b> <code>({len(promos)})</code>\n'
                f'<code>──────────────────</code>\n\n'
            )
            
            for p in promos[:5]:
                promo_text += f'🎟️ <code>{p.code}</code> ${p.amount:,.2f} <code>({p.uses_left})</code>\n'
            
            if len(promos) > 5:
                promo_text += f'\n… и ещё <code>({len(promos) - 5})</code>'
            
            await query.message.edit_text(
                promo_text,
                parse_mode='HTML',
                reply_markup=get_admin_promo_menu(promos[:5], _)
            )
            await query.answer()
            logger.info(f'# АДМИН: Показаны промокоды {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# АДМИН: Telegram API ошибка промокодов {user_id}: {e}')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка промокодов {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data == 'admin:create_promo')
async def handle_create_promo(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: начало создания промокода
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    await state.set_state(AdminState.waiting_promo_code)
    
    prompt = (
        f'🎁 <b>Создать промокод</b>\n'
        f'<code>──────────────────</code>\n\n'
        f'Введи код (например: HITCASINO50):'
    )
    
    await query.message.answer(prompt, parse_mode='HTML')
    await query.answer()


@admin_router.message(AdminState.waiting_promo_code)
async def handle_promo_code_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: ввод кода промокода
    """
    code = message.text.strip().upper()
    
    if len(code) < 3 or len(code) > 20:
        await message.answer('❌ Код должен быть от 3 до 20 символов', parse_mode='HTML')
        return
    
    await state.update_data(promo_code=code)
    await state.set_state(AdminState.waiting_promo_amount)
    
    prompt = (
        f'🎁 <b>Сумма бонуса</b>\n'
        f'<code>──────────────────</code>\n\n'
        f'Введи сумму в $ (например: 50.00):'
    )
    
    await message.answer(prompt, parse_mode='HTML')


@admin_router.message(AdminState.waiting_promo_amount)
async def handle_promo_amount_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: ввод суммы промокода
    """
    user_id = message.from_user.id
    
    try:
        amount = Decimal(message.text.strip())
        if amount <= 0:
            await message.answer('❌ Сумма должна быть больше 0', parse_mode='HTML')
            return
        
        data = await state.get_data()
        promo_code = data.get('promo_code')
        
        # # АДМИН: создаём промокод в БД
        async for session in get_async_session():
            new_promo = PromoCode(
                code=promo_code,
                amount=amount,
                uses_left=100,  # # АДМИН: по умолчанию 100 использований
            )
            session.add(new_promo)
            await session.commit()
        
        success_text = (
            f'✅ <b>Промокод создан</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Код: <code>{promo_code}</code>\n'
            f'Бонус: <code>${amount:,.2f}</code>'
        )
        
        await message.answer(success_text, parse_mode='HTML', reply_markup=get_admin_back_menu(_))
        await state.clear()
        logger.info(f'# АДМИН: {user_id} создал промокод {promo_code} ${amount}')
        
    except (ValueError, InvalidOperation):
        await message.answer('❌ Введи число (например: 50.00)', parse_mode='HTML')
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка создания промокода {user_id}: {e}')
        await message.answer('❌ Ошибка', parse_mode='HTML')


@admin_router.callback_query(F.data.startswith('admin:delete_promo:'))
async def handle_delete_promo(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: удаление промокода
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    try:
        promo_id = int(query.data.split(':')[2])
        
        async for session in get_async_session():
            stmt = select(PromoCode).where(PromoCode.id == promo_id)
            result = await session.execute(stmt)
            promo = result.scalar_one_or_none()
            
            if promo:
                await session.delete(promo)
                await session.commit()
                await query.answer('✅ Промокод удалён', show_alert=False)
                logger.info(f'# АДМИН: {user_id} удалил промокод {promo.code}')
            else:
                await query.answer('❌ Промокод не найден', show_alert=True)
                
    except (ValueError, IndexError):
        await query.answer('❌ Ошибка парсинга', show_alert=True)
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка удаления промокода {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@admin_router.callback_query(F.data == 'admin:broadcast')
async def handle_admin_broadcast(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: начало рассылки сообщения всем пользователям
    """
    user_id = query.from_user.id
    
    if not _is_admin(user_id):
        await query.answer('❌ Нет прав', show_alert=True)
        return
    
    await state.set_state(AdminState.waiting_broadcast)
    
    prompt = (
        f'📢 <b>Рассылка сообщения</b>\n'
        f'<code>──────────────────</code>\n\n'
        f'Введи сообщение для всех пользователей:'
    )
    
    await query.message.answer(prompt, parse_mode='HTML')
    await query.answer()


@admin_router.message(AdminState.waiting_broadcast)
async def handle_broadcast_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # АДМИН: отправка рассылки
    """
    user_id = message.from_user.id
    broadcast_text = message.text
    
    try:
        # # АДМИН: получаем всех пользователей
        async for session in get_async_session():
            stmt = select(User.user_id)
            result = await session.execute(stmt)
            user_ids = result.scalars().all()
        
        # # АДМИН: отправляем рассылку с лимитом одновременных сообщений
        sent_count = 0
        failed_count = 0
        
        async def send_to_user(bot, uid):
            nonlocal sent_count, failed_count
            try:
                await bot.send_message(uid, broadcast_text, parse_mode='HTML')
                sent_count += 1
            except Exception:
                failed_count += 1
        
        # # АДМИН: лимитируем скорость отправки
        tasks = [send_to_user(message.bot, uid) for uid in user_ids]
        
        for i in range(0, len(tasks), 20):
            batch = tasks[i:i+20]
            await asyncio.gather(*batch)
            await asyncio.sleep(0.5)
        
        result_text = (
            f'✅ <b>Рассылка завершена</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'✓ Отправлено: <code>({sent_count})</code>\n'
            f'✗ Ошибок: <code>({failed_count})</code>'
        )
        
        await message.answer(result_text, parse_mode='HTML', reply_markup=get_admin_back_menu(_))
        await state.clear()
        logger.info(f'# АДМИН: {user_id} провёл рассылку {sent_count} пользователям')
        
    except Exception as e:
        logger.error(f'# АДМИН: Ошибка рассылки {user_id}: {e}')
        await message.answer('❌ Ошибка при рассылке', parse_mode='HTML')
        await state.clear()


@admin_router.callback_query(F.data == 'admin:close')
async def handle_admin_close(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: закрытие админ-панели
    """
    await query.message.delete()
    await query.answer('✅ Админ-панель закрыта')


# # АДМИН: fallback для неизвестных команд
@admin_router.callback_query(F.data.startswith('admin:'))
async def handle_admin_fallback(query: CallbackQuery, _: callable, **kwargs):
    """
    # АДМИН: обработка неизвестных админ-команд
    """
    logger.warning(f'# АДМИН: Неизвестная команда {query.data}')
    await query.answer('❌ Неизвестная команда', show_alert=True)


from decimal import InvalidOperation

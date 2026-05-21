# ПЛАТЕЖИ: обработчики для Crypto Pay, промокодов, ручного пополнения
# ВАЖНО: все текстовые сообщения локализированы и используют премиум-стиль

from decimal import Decimal, InvalidOperation
from loguru import logger

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import select
from bot.keyboards import (
    get_deposit_menu,
    get_back_button,
    get_main_menu,
)
from bot.config import settings
from bot.services.payment_service import (
    create_invoice,
    confirm_deposit,
    reject_deposit,
    apply_promo_code,
)
from bot.states import PaymentState
from bot.models import User, Payment

payments_router = Router()


@payments_router.callback_query(F.data == 'deposit')
async def handle_deposit_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: показать меню пополнения баланса
    """
    try:
        deposit_text = (
            f'💰 <b>Пополнить баланс</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Выбери способ пополнения:'
        )
        
        await query.message.edit_text(
            deposit_text,
            parse_mode='HTML',
            reply_markup=get_deposit_menu(_)
        )
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка меню {query.from_user.id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка меню {query.from_user.id}: {e}')


@payments_router.callback_query(F.data == 'deposit:crypto')
async def handle_deposit_crypto(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: начало процесса пополнения через Crypto Pay
    """
    user_id = query.from_user.id
    
    try:
        await state.set_state(PaymentState.waiting_crypto_amount)
        
        prompt_text = (
            f'💳 <b>Crypto Pay</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Введи сумму в USD (от $1 до $10,000):\n'
            f'<i>Например: 50</i>'
        )
        
        await query.message.answer(prompt_text, parse_mode='HTML', reply_markup=get_back_button(_))
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка Crypto Pay {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка Crypto Pay {user_id}: {e}')


@payments_router.message(PaymentState.waiting_crypto_amount, F.text)
async def handle_crypto_amount_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: обработка введённой суммы для Crypto Pay
    """
    user_id = message.from_user.id
    
    try:
        amount_text = message.text.strip().replace('$', '').replace(',', '')
        amount = Decimal(amount_text)
        
        if amount < Decimal('1.00') or amount > Decimal('10000.00'):
            await message.answer(
                f'❌ Сумма должна быть от <code>$1.00</code> до <code>$10,000.00</code>',
                parse_mode='HTML'
            )
            return
        
        # # ПЛАТЕЖИ: создаём инвойс
        from bot.database import async_session

        async with async_session() as session:
            invoice_result = await create_invoice(session, user_id, float(amount), 'USD', use_crypto=True)
        if not invoice_result.get('success'):
            error = invoice_result.get('error', 'Ошибка создания платежа')
            await message.answer(f'❌ {error}', parse_mode='HTML')
            await state.clear()
            return
        
        payment_link = invoice_result.get('link')
        amount_fmt = f'<code>${amount:,.2f}</code>'
        
        # # ТЕКСТ: отправляем ссылку на оплату
        crypto_text = (
            f'💳 <b>Оплата Crypto Pay</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Сумма: {amount_fmt}\n'
            f'Статус: Ожидание платежа\n\n'
            f'<code>──────────────────</code>\n\n'
            f'<a href="{payment_link}">💳 Перейти к оплате</a>\n\n'
            f'Платеж будет автоматически зачислен на ваш баланс.'
        )
        
        await message.answer(crypto_text, parse_mode='HTML', reply_markup=get_main_menu(_))
        await state.clear()
        logger.info(f'# ПЛАТЕЖИ: Создан инвойс для {user_id} сумма {amount}')
        
    except (ValueError, InvalidOperation):
        await message.answer('❌ Введи число (например: 50)', parse_mode='HTML')
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка ввода суммы {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка ввода суммы {user_id}: {e}')
        await message.answer('❌ Ошибка при обработке', parse_mode='HTML')
        await state.clear()


@payments_router.callback_query(F.data == 'deposit:promo')
async def handle_deposit_promo(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: начало процесса активации промокода
    """
    user_id = query.from_user.id
    
    try:
        await state.set_state(PaymentState.waiting_promo_code)
        
        prompt_text = (
            f'🎟️ <b>Активировать промокод</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Введи код промокода (UPPERCASE):\n'
            f'<i>Например: HITCASINO50</i>'
        )
        
        await query.message.answer(prompt_text, parse_mode='HTML', reply_markup=get_back_button(_))
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка промокода {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка промокода {user_id}: {e}')


@payments_router.message(PaymentState.waiting_promo_code, F.text)
async def handle_promo_code_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: обработка введённого промокода
    """
    user_id = message.from_user.id
    
    try:
        promo_code = message.text.strip().upper()
        
        # # ПЛАТЕЖИ: применяем промокод
        from bot.database import async_session

        async with async_session() as session:
            promo_result = await apply_promo_code(session, user_id, promo_code)

        if not promo_result.get('success'):
            error = promo_result.get('error', 'Ошибка')
            error_messages = {
                'not_found': '❌ Промокод не найден',
                'no_uses_left': '❌ Лимит использований исчерпан',
                'already_used': '❌ Вы уже использовали этот код',
            }
            error_text = error_messages.get(error, f'❌ {error}')
            
            await message.answer(error_text, parse_mode='HTML')
            return
        
        bonus_amount = promo_result.get('amount', Decimal('0.00'))
        bonus_fmt = f'<code>${bonus_amount:,.2f}</code>'
        new_balance = promo_result.get('balance', Decimal('0.00'))
        balance_fmt = f'<code>${new_balance:,.2f}</code>'
        
        # # ТЕКСТ: успешная активация
        success_text = (
            f'✅ <b>Промокод активирован!</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'🎟️ Код: <code>{promo_code}</code>\n'
            f'💰 Бонус: {bonus_fmt}\n'
            f'💵 Новый баланс: {balance_fmt}\n\n'
            f'<code>──────────────────</code>'
        )
        
        await message.answer(success_text, parse_mode='HTML', reply_markup=get_main_menu(_))
        await state.clear()
        logger.info(f'# ПЛАТЕЖИ: {user_id} активировал промокод {promo_code} +{bonus_amount}')
        
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка ввода промокода {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка ввода промокода {user_id}: {e}')
        await message.answer('❌ Ошибка при обработке', parse_mode='HTML')
        await state.clear()


@payments_router.callback_query(F.data == 'deposit:manual')
async def handle_deposit_manual(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: начало процесса ручного пополнения (перевод с проверкой)
    """
    user_id = query.from_user.id
    
    try:
        await state.set_state(PaymentState.waiting_manual_amount)
        
        prompt_text = (
            f'📨 <b>Ручной перевод</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Введи сумму в USD (от $1 до $10,000):\n'
            f'<i>Например: 50</i>'
        )
        
        await query.message.answer(prompt_text, parse_mode='HTML', reply_markup=get_back_button(_))
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка ручного пополнения {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка ручного пополнения {user_id}: {e}')


@payments_router.message(PaymentState.waiting_manual_amount, F.text)
async def handle_manual_amount_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # ПЛАТЕЖИ: обработка суммы для ручного пополнения
    """
    user_id = message.from_user.id
    
    try:
        amount_text = message.text.strip().replace('$', '').replace(',', '')
        amount = Decimal(amount_text)
        
        if amount < Decimal('1.00') or amount > Decimal('10000.00'):
            await message.answer(
                f'❌ Сумма должна быть от <code>$1.00</code> до <code>$10,000.00</code>',
                parse_mode='HTML'
            )
            return
        
        # # ПЛАТЕЖИ: создаём платеж в статусе pending (ждёт проверки админом)
        from bot.database import async_session

        async with async_session() as session:
            payment_result = await create_invoice(session, user_id, float(amount), 'USD', use_crypto=False)
        if not payment_result.get('success'):
            await message.answer('❌ Ошибка при создании платежа', parse_mode='HTML')
            await state.clear()
            return
        
        payment_id = payment_result.get('payment_id')
        amount_fmt = f'<code>${amount:,.2f}</code>'
        
        # # ТЕКСТ: инструкция по ручному пополнению
        manual_text = (
            f'📨 <b>Ручной перевод</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Сумма: {amount_fmt}\n'
            f'ID платежа: <code>{payment_id}</code>\n'
            f'Статус: Ожидание проверки\n\n'
            f'<code>──────────────────</code>\n\n'
            f'1️⃣ Перечисли деньги по реквизитам\n'
            f'2️⃣ Скриншот подтверждения отправь админу\n'
            f'3️⃣ Админ проверит и зачислит баланс\n\n'
            f'<code>──────────────────</code>\n\n'
            f'Время обработки: 5-30 минут'
        )
        
        await message.answer(manual_text, parse_mode='HTML', reply_markup=get_main_menu(_))
        await state.clear()
        logger.info(f'# ПЛАТЕЖИ: Создана заявка на ручное пополнение {user_id} ID:{payment_id} {amount}')
        
    except (ValueError, InvalidOperation):
        await message.answer('❌ Введи число (например: 50)', parse_mode='HTML')
    except TelegramAPIError as e:
        logger.error(f'# ПЛАТЕЖИ: Telegram API ошибка ввода суммы {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка ввода суммы {user_id}: {e}')
        await message.answer('❌ Ошибка при обработке', parse_mode='HTML')
        await state.clear()

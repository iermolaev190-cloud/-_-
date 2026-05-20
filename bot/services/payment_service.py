from decimal import Decimal
from datetime import datetime
from urllib.parse import quote
from loguru import logger

from aiohttp import web
from sqlalchemy import select

from bot.config import settings
from bot.database import get_async_session
from bot.models import Payment, User, PromoCode, PaymentStatus


async def create_invoice(user_id: int, amount: float, currency: str = 'USD') -> dict:
    """
    # ПЛАТЕЖИ: создаёт платеж в статусе pending и возвращает ссылку на оплату
    # Платёжный ID используется как invoice_id для вебхука Crypto Pay.
    """
    amt = Decimal(str(amount)).quantize(Decimal('0.01'))
    async for session in get_async_session():
        stmt = select(User).where(User.user_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            logger.error(f'# ПЛАТЕЖИ: Пользователь {user_id} не найден при создании инвойса')
            return {'success': False, 'error': 'user_not_found'}

        payment = Payment(
            user_id=user.id,
            amount=amt,
            currency=currency,
            status=PaymentStatus.PENDING.value,
        )
        session.add(payment)
        await session.commit()

        invoice_id = str(payment.id)
        comment = quote('Пополнение баланса в HIT Casino')
        link = (
            f'https://pay.crypto.bot?amount={amt}&currency={currency}'
            f'&invoice_id={invoice_id}&comment={comment}'
        )
        logger.info(f'# ПЛАТЕЖИ: Создан инвойс {payment.id} для пользователя {user_id} сумма {amt} {currency}')
        return {
            'success': True,
            'payment_id': payment.id,
            'invoice_id': invoice_id,
            'link': link,
        }


async def confirm_deposit(payment_id: int, admin_id: int | None, amount: Decimal | None = None) -> dict:
    """
    # ПЛАТЕЖИ: подтверждение платежа админом или системой — начисление баланса, бонуса при первом депозите,
    # и вызов реферальной логики.
    # ВАЖНО: выполняется в транзакции с SELECT FOR UPDATE на строке пользователя.
    """
    async for session in get_async_session():
        try:
            stmt = select(Payment).where(Payment.id == payment_id)
            result = await session.execute(stmt)
            payment = result.scalar_one_or_none()

            if not payment:
                return {'success': False, 'error': 'payment_not_found'}

            if payment.status != 'pending':
                return {'success': False, 'error': 'invalid_status'}

            # если админ передал сумму (например для ручного перевода), обновляем
            if amount is not None and (payment.amount is None or payment.amount == Decimal('0')):
                payment.amount = Decimal(str(amount))

            # получаем пользователя и блокируем строку
            user_stmt = select(User).where(User.id == payment.user_id).with_for_update()
            user_res = await session.execute(user_stmt)
            user = user_res.scalar_one_or_none()

            if not user:
                await session.rollback()
                return {'success': False, 'error': 'user_not_found'}

            prev_total = Decimal(user.total_deposits or Decimal('0.00'))
            deposit_amount = Decimal(payment.amount or Decimal('0.00'))

            bonus = Decimal('0.00')
            if prev_total == Decimal('0.00') and deposit_amount > 0:
                # первый депозит — бонус +10%
                bonus = (deposit_amount * Decimal('0.10')).quantize(Decimal('0.01'))

            # обновляем баланс и total_deposits
            user.balance = (Decimal(user.balance or Decimal('0.00')) + deposit_amount + bonus).quantize(Decimal('0.01'))
            user.total_deposits = (Decimal(user.total_deposits or Decimal('0.00')) + deposit_amount).quantize(Decimal('0.01'))

            # обновляем запись платежа
            payment.status = 'confirmed'
            payment.admin_id = admin_id
            payment.confirmed_at = datetime.utcnow()

            await session.commit()

            logger.info(f'# ПЛАТЕЖИ: Платёж {payment_id} подтверждён администратором {admin_id}. Сумма {deposit_amount}, бонус {bonus}')

            # VIP: обновляем уровень VIP пользователя после подтверждённого депозита
            try:
                from bot.services.vip_service import update_user_vip
                await update_user_vip(user.user_id)
            except Exception as e:
                logger.error(f'# VIP: Ошибка при обновлении VIP уровня пользователя {user.user_id}: {e}')

            # вызов реферальной логики — импорт внутри функции чтобы избежать циклов
            try:
                from bot.services.referral_service import process_referral_reward

                await process_referral_reward(user.user_id, float(deposit_amount))
            except Exception as e:
                logger.error(f'# ПЛАТЕЖИ: Ошибка при начислении реферальных вознаграждений: {e}')

            return {'success': True, 'payment_id': payment.id, 'amount': str(deposit_amount), 'bonus': str(bonus)}

        except Exception as e:
            await session.rollback()
            logger.error(f'# ПЛАТЕЖИ: Ошибка при подтверждении платежа {payment_id}: {e}')
            return {'success': False, 'error': 'exception'}


async def handle_crypto_pay_webhook(request: web.Request) -> web.Response:
    """
    # ПЛАТЕЖИ: webhook Crypto Pay для автоматического подтверждения платежа.
    # Ожидаемые поля: invoice_id, status, amount, currency.
    """
    auth_header = request.headers.get('Authorization', '')
    expected = f'Bearer {settings.CRYPTO_PAY_TOKEN}'
    if auth_header != expected:
        logger.warning('# ПЛАТЕЖИ: Неавторизованный webhook Crypto Pay')
        return web.json_response({'success': False, 'error': 'unauthorized'}, status=401)

    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Невозможно прочитать JSON webhook Crypto Pay: {e}')
        return web.json_response({'success': False, 'error': 'invalid_json'}, status=400)

    invoice_id = payload.get('invoice_id') or payload.get('payment_id')
    if not invoice_id:
        return web.json_response({'success': False, 'error': 'missing_invoice_id'}, status=400)

    try:
        payment_id = int(str(invoice_id))
    except ValueError:
        logger.error(f'# ПЛАТЕЖИ: Неверный invoice_id в webhook: {invoice_id}')
        return web.json_response({'success': False, 'error': 'invalid_invoice_id'}, status=400)

    status = payload.get('status')
    if status != 'confirmed':
        logger.info(f'# ПЛАТЕЖИ: Webhook Crypto Pay получил статус {status} для invoice_id={invoice_id}')
        return web.json_response({'success': True, 'message': 'ignored'})

    amount = payload.get('amount')
    try:
        amount_decimal = Decimal(str(amount)) if amount is not None else None
    except Exception:
        amount_decimal = None

    res = await confirm_deposit(payment_id, admin_id=None, amount=amount_decimal)
    if not res.get('success'):
        return web.json_response({'success': False, 'error': res.get('error', 'failed')}, status=400)

    logger.info(f'# ПЛАТЕЖИ: Webhook Crypto Pay подтвердил платёж invoice_id={invoice_id}')
    return web.json_response({'success': True, 'payment_id': payment_id})


async def reject_deposit(payment_id: int, admin_id: int) -> dict:
    """
    # ПЛАТЕЖИ: отклонение платежа админом
    """
    async for session in get_async_session():
        try:
            stmt = select(Payment).where(Payment.id == payment_id)
            result = await session.execute(stmt)
            payment = result.scalar_one_or_none()

            if not payment:
                return {'success': False, 'error': 'payment_not_found'}

            payment.status = 'rejected'
            payment.admin_id = admin_id
            payment.confirmed_at = datetime.utcnow()
            await session.commit()

            logger.info(f'# ПЛАТЕЖИ: Платёж {payment_id} отклонён админом {admin_id}')
            return {'success': True}

        except Exception as e:
            await session.rollback()
            logger.error(f'# ПЛАТЕЖИ: Ошибка при отклонении платежа {payment_id}: {e}')
            return {'success': False, 'error': 'exception'}


async def apply_promo_code(user_id: int, promo_code: str) -> dict:
    """
    # ПРОМОКОДЫ: применение промокода пользователем
    # ВАЖНО: уменьшает uses_left, начисляет сумму на баланс и создаёт запись Payment со статусом confirmed
    """
    async for session in get_async_session():
        try:
            stmt = select(PromoCode).where(PromoCode.code == promo_code)
            res = await session.execute(stmt)
            promo = res.scalar_one_or_none()

            if not promo:
                return {'success': False, 'error': 'not_found'}

            if promo.uses_left <= 0:
                return {'success': False, 'error': 'no_uses_left'}

            # находим пользователя
            user_stmt = select(User).where(User.user_id == user_id).with_for_update()
            user_res = await session.execute(user_stmt)
            user = user_res.scalar_one_or_none()

            if not user:
                await session.rollback()
                return {'success': False, 'error': 'user_not_found'}

            # начисляем бонус
            amount = Decimal(promo.amount or Decimal('0.00'))
            user.balance = (Decimal(user.balance or Decimal('0.00')) + amount).quantize(Decimal('0.01'))

            # уменьшаем uses_left
            promo.uses_left = promo.uses_left - 1

            # создаём запись платежа типа promo
            payment = Payment(
                user_id=user.id,
                amount=amount,
                currency='USD',
                status='confirmed',
                proof_image_id=f'promo:{promo.code}',
                admin_id=None
            )
            session.add(payment)

            await session.commit()
            logger.info(f'# ПРОМОКОДЫ: Промокод {promo.code} применён пользователем {user_id}, сумма {amount}')
            return {'success': True, 'amount': str(amount)}

        except Exception as e:
            await session.rollback()
            logger.error(f'# ПРОМОКОДЫ: Ошибка при применении промокода {promo_code} для {user_id}: {e}')
            return {'success': False, 'error': 'exception'}

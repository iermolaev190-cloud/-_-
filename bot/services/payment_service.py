import aiohttp
import hmac
import hashlib
import json
from decimal import Decimal, InvalidOperation
from datetime import datetime
from loguru import logger

from aiohttp import web
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import async_session
from bot.models import Payment, User, PromoCode, PaymentStatus


CRYPTO_PAY_ENDPOINT = 'https://pay.crypt.bot/api/createInvoice'


def _get_crypto_bot_token() -> str:
    return getattr(settings, 'CRYPTO_BOT_TOKEN', settings.CRYPTO_PAY_TOKEN)


async def create_invoice(
    session: AsyncSession,
    user_id: int,
    amount: float,
    currency: str = 'USD',
    use_crypto: bool = True,
) -> dict:
    try:
        amt = Decimal(str(amount)).quantize(Decimal('0.01'))
        async with session.begin():
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()

            if not user:
                logger.error(f'# ПЛАТЕЖИ: Пользователь {user_id} не найден при создании инвойса')
                return {'success': False, 'error': 'user_not_found'}

            payment = Payment(
                user_id=user.id,
                amount=amt,
                currency=currency.upper(),
                status=PaymentStatus.PENDING.value,
            )
            session.add(payment)
            await session.flush()

            pay_url = None
            invoice_id = None
            if use_crypto:
                paid_btn_url = (
                    f'https://t.me/{settings.BOT_USERNAME}' if settings.BOT_USERNAME else 'https://t.me/'
                )
                payload = {
                    'asset': currency.upper(),
                    'amount': str(amt),
                    'invoice_id': str(payment.id),
                    'description': 'Пополнение баланса в HIT Casino',
                    'paid_btn_name': 'openBot',
                    'paid_btn_url': paid_btn_url,
                }
                headers = {
                    'Crypto-Pay-API-Token': _get_crypto_bot_token(),
                }

                async with aiohttp.ClientSession() as client:
                    async with client.post(
                        CRYPTO_PAY_ENDPOINT,
                        json=payload,
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=30),
                    ) as response:
                        if response.status != 200:
                            body = await response.text()
                            logger.error(f'# ПЛАТЕЖИ: Crypto Pay API вернул {response.status}: {body}')
                            return {'success': False, 'error': 'crypto_pay_api_error'}

                        data = await response.json()

                result = data.get('result', data)
                pay_url = result.get('pay_url') or result.get('url')
                invoice_id = str(result.get('invoice_id') or result.get('id') or payment.id)

                if not pay_url:
                    logger.error(f'# ПЛАТЕЖИ: Crypto Pay API ответ не содержит pay_url: {data}')
                    return {'success': False, 'error': 'missing_pay_url'}

                payment.invoice_id = invoice_id
            else:
                invoice_id = str(payment.id)

        logger.info(f'# ПЛАТЕЖИ: Создан платёж {payment.id} для пользователя {user_id} сумма {amt} {currency.upper()}')
        return {
            'success': True,
            'payment_id': payment.id,
            'invoice_id': invoice_id,
            'link': pay_url,
        }
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка создания инвойса для {user_id}: {e}')
        return {'success': False, 'error': 'exception'}


async def confirm_deposit(
    session: AsyncSession,
    payment_id: int,
    admin_id: int | None = None,
    amount: Decimal | None = None,
) -> dict:
    try:
        async with session.begin():
            stmt = select(Payment).where(Payment.id == payment_id)
            result = await session.execute(stmt)
            payment = result.scalar_one_or_none()

            if not payment:
                return {'success': False, 'error': 'payment_not_found'}

            if payment.status != PaymentStatus.PENDING.value:
                return {'success': False, 'error': 'invalid_status'}

            if amount is not None and amount > Decimal('0.00') and (payment.amount is None or payment.amount == Decimal('0.00')):
                payment.amount = amount.quantize(Decimal('0.01'))

            user_stmt = select(User).where(User.id == payment.user_id).with_for_update()
            user_res = await session.execute(user_stmt)
            user = user_res.scalar_one_or_none()

            if not user:
                return {'success': False, 'error': 'user_not_found'}

            deposit_amount = Decimal(payment.amount or Decimal('0.00'))
            bonus = Decimal('0.00')
            if Decimal(user.total_deposits or Decimal('0.00')) == Decimal('0.00') and deposit_amount > 0:
                bonus = (deposit_amount * Decimal('0.10')).quantize(Decimal('0.01'))

            user.balance = (Decimal(user.balance or Decimal('0.00')) + deposit_amount + bonus).quantize(Decimal('0.01'))
            user.total_deposits = (Decimal(user.total_deposits or Decimal('0.00')) + deposit_amount).quantize(Decimal('0.01'))

            payment.status = PaymentStatus.CONFIRMED.value
            payment.admin_id = admin_id
            payment.confirmed_at = datetime.utcnow()

            try:
                from bot.services.referral_service import process_referral_reward
                await process_referral_reward(session, user.user_id, deposit_amount)
            except Exception as e:
                logger.error(f'# ПЛАТЕЖИ: Ошибка при начислении реферальных вознаграждений: {e}')

        logger.info(f'# ПЛАТЕЖИ: Платёж {payment_id} подтверждён администратором {admin_id}. Сумма {deposit_amount}, бонус {bonus}')

        try:
            from bot.services.vip_service import update_user_vip
            await update_user_vip(session, user.user_id)
        except Exception as e:
            logger.error(f'# VIP: Ошибка при обновлении VIP уровня пользователя {user.user_id}: {e}')

        return {
            'success': True,
            'payment_id': payment.id,
            'amount': str(deposit_amount),
            'bonus': str(bonus),
        }
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка при подтверждении платежа {payment_id}: {e}')
        return {'success': False, 'error': 'exception'}


async def handle_crypto_pay_webhook(request: web.Request) -> web.Response:
    raw_body = await request.read()
    signature = request.headers.get('Crypto-Pay-API-Signature', '')
    expected = hmac.new(
        _get_crypto_bot_token().encode('utf-8'),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    if not signature or not hmac.compare_digest(signature, expected):
        logger.warning('# ПЛАТЕЖИ: Неверная подпись Crypto Pay webhook')
        return web.json_response({'success': False, 'error': 'invalid_signature'}, status=401)

    try:
        payload = json.loads(raw_body.decode('utf-8'))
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
    amount_decimal = None
    if amount is not None:
        try:
            amount_decimal = Decimal(str(amount)).quantize(Decimal('0.01'))
        except Exception:
            amount_decimal = None

    async with async_session() as session:
        res = await confirm_deposit(session, payment_id, admin_id=None, amount=amount_decimal)

    if not res.get('success'):
        return web.json_response({'success': False, 'error': res.get('error', 'failed')}, status=400)

    logger.info(f'# ПЛАТЕЖИ: Webhook Crypto Pay подтвердил платёж invoice_id={invoice_id}')
    return web.json_response({'success': True, 'payment_id': payment_id})


async def reject_deposit(session: AsyncSession, payment_id: int, admin_id: int) -> dict:
    try:
        async with session.begin():
            stmt = select(Payment).where(Payment.id == payment_id)
            result = await session.execute(stmt)
            payment = result.scalar_one_or_none()

            if not payment:
                return {'success': False, 'error': 'payment_not_found'}

            payment.status = PaymentStatus.REJECTED.value
            payment.admin_id = admin_id
            payment.confirmed_at = datetime.utcnow()

        logger.info(f'# ПЛАТЕЖИ: Платёж {payment_id} отклонён админом {admin_id}')
        return {'success': True}
    except Exception as e:
        logger.error(f'# ПЛАТЕЖИ: Ошибка при отклонении платежа {payment_id}: {e}')
        return {'success': False, 'error': 'exception'}


async def apply_promo_code(session: AsyncSession, user_id: int, promo_code: str) -> dict:
    try:
        async with session.begin():
            stmt = select(PromoCode).where(PromoCode.code == promo_code)
            res = await session.execute(stmt)
            promo = res.scalar_one_or_none()

            if not promo:
                return {'success': False, 'error': 'not_found'}

            if promo.uses_left <= 0:
                return {'success': False, 'error': 'no_uses_left'}

            user_stmt = select(User).where(User.user_id == user_id).with_for_update()
            user_res = await session.execute(user_stmt)
            user = user_res.scalar_one_or_none()

            if not user:
                return {'success': False, 'error': 'user_not_found'}

            amount = Decimal(promo.amount or Decimal('0.00'))
            user.balance = (Decimal(user.balance or Decimal('0.00')) + amount).quantize(Decimal('0.01'))
            promo.uses_left = promo.uses_left - 1

            payment = Payment(
                user_id=user.id,
                amount=amount,
                currency='USD',
                status=PaymentStatus.CONFIRMED.value,
                proof_image_id=f'promo:{promo.code}',
                admin_id=None,
            )
            session.add(payment)

        logger.info(f'# ПРОМОКОДЫ: Промокод {promo.code} применён пользователем {user_id}, сумма {amount}')
        return {'success': True, 'amount': str(amount)}
    except Exception as e:
        logger.error(f'# ПРОМОКОДЫ: Ошибка при применении промокода {promo_code} для {user_id}: {e}')
        return {'success': False, 'error': 'exception'}

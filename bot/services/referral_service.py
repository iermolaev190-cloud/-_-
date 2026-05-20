# РЕФЕРАЛЫ: сервис для обработки вознаграждений по реферальной системе
"""
# РЕФЕРАЛЫ: процессинг начисления вознаграждений при пополнении баланса рефералом.
Поддерживает многоуровневую структуру (до 5 уровней) с разными процентами на каждом уровне.
"""

from decimal import Decimal
from typing import Optional

from loguru import logger
from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError

from bot.database import get_async_session
from bot.models import User, ReferralReward

# # РЕФЕРАЛЫ: процессы вознаграждения по уровням (от 5% на уровне 1 до 0.5% на уровне 5)
REFERRAL_COMMISSIONS = {
    1: Decimal('5'),      # # РЕФЕРАЛЫ: уровень 1 – 5%
    2: Decimal('3'),      # # РЕФЕРАЛЫ: уровень 2 – 3%
    3: Decimal('2'),      # # РЕФЕРАЛЫ: уровень 3 – 2%
    4: Decimal('1'),      # # РЕФЕРАЛЫ: уровень 4 – 1%
    5: Decimal('0.5'),    # # РЕФЕРАЛЫ: уровень 5 – 0.5%
}

# # РЕФЕРАЛЫ: максимальная глубина реферальной цепи
MAX_REFERRAL_DEPTH = 5


async def process_referral_reward(user_id: int, deposit_amount: Decimal) -> None:
    """
    # РЕФЕРАЛЫ: основная функция обработки вознаграждений при пополнении баланса.
    
    Алгоритм:
    1. Находим цепочку рефералов от текущего пользователя до корня (до 5 уровней).
    2. Для каждого реферера начисляем процент от суммы пополнения.
    3. Записываем каждое начисление в таблицу ReferralReward.
    4. Обновляем баланс реферера в БД (с блокировкой строки для атомарности).
    5. Логируем все операции.
    
    Параметры:
    - user_id: ID пользователя, который пополнил баланс
    - deposit_amount: сумма пополнения в фишках (Decimal)
    """
    if not deposit_amount or deposit_amount <= 0:
        logger.warning(f'# РЕФЕРАЛЫ: Некорректная сумма пополнения {deposit_amount} для пользователя {user_id}')
        return
    
    try:
        async for session in get_async_session():
            try:
                # # РЕФЕРАЛЫ: получаем текущего пользователя
                stmt = select(User).where(User.user_id == user_id)
                result = await session.execute(stmt)
                user = result.scalar_one_or_none()
                
                if not user:
                    logger.error(f'# РЕФЕРАЛЫ: Пользователь {user_id} не найден при обработке рефбонуса')
                    return
                
                # # РЕФЕРАЛЫ: начинаем построение цепочки рефералов
                referrer_id = user.referred_by
                current_level = 1
                
                # # РЕФЕРАЛЫ: проходим по цепочке рефералов до 5 уровней
                while referrer_id and current_level <= MAX_REFERRAL_DEPTH:
                    # # РЕФЕРАЛЫ: ищем реферера (пользователя, который пригласил)
                    referrer_stmt = select(User).where(User.id == referrer_id)
                    referrer_result = await session.execute(referrer_stmt)
                    referrer = referrer_result.scalar_one_or_none()
                    
                    if not referrer:
                        logger.warning(f'# РЕФЕРАЛЫ: Реферер с ID {referrer_id} не найден в цепочке уровень {current_level}')
                        break
                    
                    # # РЕФЕРАЛЫ: получаем процент для этого уровня
                    commission_percent = REFERRAL_COMMISSIONS.get(current_level, Decimal('0'))
                    
                    if commission_percent > 0:
                        # # РЕФЕРАЛЫ: вычисляем сумму вознаграждения
                        reward_amount = (deposit_amount * commission_percent / 100).quantize(Decimal('0.01'))
                        
                        # # РЕФЕРАЛЫ: обновляем баланс реферера (с пессимистической блокировкой для атомарности)
                        try:
                            # # ВАЖНО: SELECT FOR UPDATE – блокируем строку пользователя для безопасной работы
                            locked_referrer_stmt = select(User).where(User.id == referrer.id).with_for_update()
                            locked_result = await session.execute(locked_referrer_stmt)
                            locked_referrer = locked_result.scalar_one()
                            
                            # # РЕФЕРАЛЫ: увеличиваем баланс реферера
                            locked_referrer.balance = locked_referrer.balance + reward_amount
                            
                            await session.flush()  # # ВАЖНО: flush перед созданием записи о вознаграждении
                        
                        except SQLAlchemyError as e:
                            logger.error(f'# РЕФЕРАЛЫ: Ошибка при обновлении баланса реферера {referrer.id}: {e}')
                            raise
                        
                        # # РЕФЕРАЛЫ: создаём запись о начислении вознаграждения
                        reward_record = ReferralReward(
                            referrer_id=referrer.id,
                            referred_id=user.id,
                            amount=reward_amount,
                            level=current_level,
                        )
                        session.add(reward_record)
                        
                        logger.info(
                            f'# РЕФЕРАЛЫ: Начислено вознаграждение: '
                            f'реферер {referrer.user_id} получил {reward_amount} фишек '
                            f'(уровень {current_level}, {commission_percent}% от {deposit_amount})'
                        )
                    
                    # # РЕФЕРАЛЫ: переходим на следующий уровень
                    referrer_id = referrer.referred_by
                    current_level += 1
                
                # # РЕФЕРАЛЫ: фиксируем все изменения в БД
                await session.commit()
                logger.info(f'# РЕФЕРАЛЫ: Обработка рефбонусов для пополнения {user_id} на сумму {deposit_amount} завершена')
            
            except Exception as e:
                await session.rollback()
                logger.error(f'# РЕФЕРАЛЫ: Критическая ошибка при обработке рефбонусов: {e}')
                raise
    
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка сеанса при обработке рефбонусов для {user_id}: {e}')


async def get_referral_stats(user_id: int) -> dict:
    """
    # РЕФЕРАЛЫ: получить статистику реферальной программы пользователя.
    
    Возвращает словарь с:
    - referral_code: уникальный код пользователя
    - total_referrals: всего приглашено рефералов
    - level_counts: количество рефералов по уровням (dict)
    - total_earnings: сумма всех полученных вознаграждений
    """
    try:
        async for session in get_async_session():
            try:
                # # РЕФЕРАЛЫ: получаем пользователя
                stmt = select(User).where(User.user_id == user_id)
                result = await session.execute(stmt)
                user = result.scalar_one_or_none()
                
                if not user:
                    logger.error(f'# РЕФЕРАЛЫ: Пользователь {user_id} не найден для получения статистики')
                    return {}
                
                # # РЕФЕРАЛЫ: подсчитываем прямых рефералов (уровень 1)
                direct_referrals_stmt = select(func.count(User.id)).where(User.referred_by == user.id)
                direct_count_result = await session.execute(direct_referrals_stmt)
                direct_count = direct_count_result.scalar() or 0
                
                # # РЕФЕРАЛЫ: подсчитываем рефералов по уровням (1-5)
                level_counts = {}
                total_referrals = 0
                
                for level in range(1, MAX_REFERRAL_DEPTH + 1):
                    # # РЕФЕРАЛЫ: подсчитываем вознаграждения для этого уровня
                    level_stmt = select(func.count(ReferralReward.id)).where(
                        (ReferralReward.referrer_id == user.id) & 
                        (ReferralReward.level == level)
                    )
                    level_result = await session.execute(level_stmt)
                    count = level_result.scalar() or 0
                    
                    if count > 0:
                        level_counts[level] = count
                        total_referrals += count
                
                # # РЕФЕРАЛЫ: подсчитываем общий заработок от рефералов
                earnings_stmt = select(func.sum(ReferralReward.amount)).where(
                    ReferralReward.referrer_id == user.id
                )
                earnings_result = await session.execute(earnings_stmt)
                total_earnings = earnings_result.scalar() or Decimal('0.00')
                
                return {
                    'referral_code': user.referral_code,
                    'total_referrals': total_referrals,
                    'direct_referrals': direct_count,
                    'level_counts': level_counts,
                    'total_earnings': total_earnings,
                }
            
            except Exception as e:
                logger.error(f'# РЕФЕРАЛЫ: Ошибка при получении статистики для {user_id}: {e}')
                return {}
    
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка сеанса при получении статистики для {user_id}: {e}')
        return {}


# # ПЛАТЕЖИ: ВАЖНО – эта функция должна быть вызвана из payment_service.py
# когда платёж подтверждается (Payment.status == 'confirmed').
# Используй:
#
#     from bot.services.referral_service import process_referral_reward
#     await process_referral_reward(user_id, deposit_amount)
#
# Это происходит в момент, когда админ подтверждает ручной платёж или
# когда приходит вебхук от Crypto Pay API.

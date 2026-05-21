# РЕФЕРАЛЫ: сервис для обработки вознаграждений по реферальной системе
from decimal import Decimal
from loguru import logger
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models import User, ReferralReward

REFERRAL_COMMISSIONS = {
    1: Decimal('5'),
    2: Decimal('3'),
    3: Decimal('2'),
    4: Decimal('1'),
    5: Decimal('0.5'),
}
MAX_REFERRAL_DEPTH = 5


async def process_referral_reward(session: AsyncSession, user_id: int, deposit_amount: Decimal) -> None:
    if not deposit_amount or deposit_amount <= Decimal('0.00'):
        logger.warning(f'# РЕФЕРАЛЫ: Некорректная сумма пополнения {deposit_amount} для пользователя {user_id}')
        return

    try:
        async with session.begin():
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()

            if not user:
                logger.error(f'# РЕФЕРАЛЫ: Пользователь {user_id} не найден при обработке рефбонуса')
                return

            referrer_id = user.referrer_id
            current_level = 1

            while referrer_id and current_level <= MAX_REFERRAL_DEPTH:
                referrer_stmt = select(User).where(User.id == referrer_id)
                referrer_result = await session.execute(referrer_stmt)
                referrer = referrer_result.scalar_one_or_none()

                if not referrer:
                    logger.warning(f'# РЕФЕРАЛЫ: Реферер с ID {referrer_id} не найден уровень {current_level}')
                    break

                commission_percent = REFERRAL_COMMISSIONS.get(current_level, Decimal('0'))
                if commission_percent > Decimal('0'):
                    reward_amount = (deposit_amount * commission_percent / Decimal('100')).quantize(Decimal('0.01'))

                    locked_referrer_stmt = select(User).where(User.id == referrer.id).with_for_update()
                    locked_result = await session.execute(locked_referrer_stmt)
                    locked_referrer = locked_result.scalar_one_or_none()

                    if not locked_referrer:
                        logger.error(f'# РЕФЕРАЛЫ: Не удалось заблокировать реферера {referrer.id}')
                        break

                    locked_referrer.balance = (
                        Decimal(locked_referrer.balance or Decimal('0.00')) + reward_amount
                    ).quantize(Decimal('0.01'))

                    reward_record = ReferralReward(
                        referrer_id=referrer.id,
                        referred_id=user.id,
                        amount=reward_amount,
                        level=current_level,
                    )
                    session.add(reward_record)

                    logger.info(
                        f'# РЕФЕРАЛЫ: Начислено вознаграждение: реферер {referrer.user_id} получил {reward_amount} фишек '
                        f'(уровень {current_level}, {commission_percent}% от {deposit_amount})'
                    )

                referrer_id = referrer.referrer_id
                current_level += 1

        logger.info(f'# РЕФЕРАЛЫ: Обработка рефбонусов для {user_id} на сумму {deposit_amount} завершена')
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка при обработке рефбонусов для {user_id}: {e}')


async def get_referral_stats(session: AsyncSession, user_id: int) -> dict:
    try:
        stmt = select(User).where(User.user_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        if not user:
            return {
                'total_referrals': 0,
                'total_earnings': Decimal('0.00'),
                'by_level': {},
            }

        total_stmt = select(func.sum(ReferralReward.amount)).where(ReferralReward.referrer_id == user.id)
        total_result = await session.execute(total_stmt)
        total_earnings = total_result.scalar() or Decimal('0.00')

        level_data = {}
        for level in range(1, MAX_REFERRAL_DEPTH + 1):
            count_stmt = select(func.count(ReferralReward.id)).where(
                (ReferralReward.referrer_id == user.id) & (ReferralReward.level == level)
            )
            count_result = await session.execute(count_stmt)
            count = count_result.scalar() or 0

            earn_stmt = select(func.sum(ReferralReward.amount)).where(
                (ReferralReward.referrer_id == user.id) & (ReferralReward.level == level)
            )
            earn_result = await session.execute(earn_stmt)
            earn = earn_result.scalar() or Decimal('0.00')

            level_data[level] = {'count': count, 'earn': earn}

        total_referrals = sum(info['count'] for info in level_data.values())
        return {
            'total_referrals': total_referrals,
            'total_earnings': total_earnings,
            'by_level': level_data,
        }
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка загрузки статистики для пользователя {user_id}: {e}')
        return {
            'total_referrals': 0,
            'total_earnings': Decimal('0.00'),
            'by_level': {},
        }

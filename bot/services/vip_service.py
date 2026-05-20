from decimal import Decimal
from loguru import logger
from sqlalchemy import select

from bot.database import get_async_session
from bot.models import User

# # VIP: пороги VIP уровней
SILVER_THRESHOLD = Decimal('100')
GOLD_THRESHOLD = Decimal('500')
PLATINUM_THRESHOLD = Decimal('2000')


def calculate_vip_level(total_deposits: Decimal) -> int:
    """# VIP: вычисляет уровень VIP по сумме пополнений."""
    try:
        total = Decimal(total_deposits or Decimal('0.00'))
    except Exception:
        total = Decimal('0.00')

    if total >= PLATINUM_THRESHOLD:
        return 3
    if total >= GOLD_THRESHOLD:
        return 2
    if total >= SILVER_THRESHOLD:
        return 1
    return 0


def get_vip_name(level: int) -> str:
    """# VIP: возвращает название VIP уровня."""
    return {
        0: 'Нет',
        1: 'Silver',
        2: 'Gold',
        3: 'Platinum',
    }.get(level, 'Нет')


def get_cashback_percent(level: int) -> Decimal:
    """# VIP: процент кэшбэка при проигрыше."""
    return {
        0: Decimal('0'),
        1: Decimal('1'),
        2: Decimal('2'),
        3: Decimal('3'),
    }.get(level, Decimal('0'))


def get_draw_bonus_percent(level: int) -> Decimal:
    """# VIP: процент возврата при ничьей."""
    base = Decimal('2')
    bonus = {
        0: Decimal('0.0'),
        1: Decimal('0.5'),
        2: Decimal('1.0'),
        3: Decimal('2.0'),
    }.get(level, Decimal('0.0'))
    return (base + bonus).quantize(Decimal('0.1'))


def get_vip_progress(total_deposits: Decimal) -> tuple[str, Decimal]:
    """# VIP: возвращает имя следующего уровня и оставшуюся сумму до него."""
    try:
        total = Decimal(total_deposits or Decimal('0.00'))
    except Exception:
        total = Decimal('0.00')

    current = calculate_vip_level(total)
    if current == 3:
        return get_vip_name(current), Decimal('0.00')

    thresholds = {
        0: SILVER_THRESHOLD,
        1: GOLD_THRESHOLD,
        2: PLATINUM_THRESHOLD,
    }
    next_threshold = thresholds.get(current, PLATINUM_THRESHOLD)
    remaining = max(Decimal('0.00'), next_threshold - total)
    return get_vip_name(current + 1), remaining.quantize(Decimal('0.01'))


async def update_user_vip(user_id: int) -> int:
    """# VIP: пересчитывает и сохраняет уровень VIP пользователя."""
    async for session in get_async_session():
        try:
            stmt = select(User).where(User.user_id == user_id)
            res = await session.execute(stmt)
            user = res.scalar_one_or_none()
            if not user:
                logger.warning(f'# VIP: Пользователь {user_id} не найден для обновления VIP')
                return 0

            new_level = calculate_vip_level(user.total_deposits or Decimal('0.00'))
            if user.vip_level != new_level:
                old_level = user.vip_level
                user.vip_level = new_level
                await session.commit()
                logger.info(f'# VIP: Уровень пользователя {user_id} изменён {old_level} -> {new_level}')
            return new_level
        except Exception as e:
            await session.rollback()
            logger.error(f'# VIP: Ошибка при обновлении VIP пользователя {user_id}: {e}')
            return 0

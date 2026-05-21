import random
from decimal import Decimal
from dataclasses import dataclass
from typing import Optional
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import get_redis
from bot.models import GameSession, RTPConfig, User, GameResult
from bot.services.vip_service import get_cashback_percent, get_draw_bonus_percent
from bot.config import settings


DEFAULT_MIN_COEFF = Decimal('1.10')
DEFAULT_MAX_COEFF = Decimal('5.00')
LOCK_EXPIRE_SECONDS = 5


def _quantize_amount(value: Decimal) -> Decimal:
    return value.quantize(Decimal('0.01'))


async def get_rtp(session: AsyncSession, game_type: str) -> float:
    """
    # RTP: получаем значение из Redis-кэша или из БД
    """
    redis = await get_redis()
    key = f'rtp:{game_type}'
    cached = await redis.get(key)
    if cached:
        try:
            return float(cached)
        except Exception:
            pass

    stmt = select(RTPConfig).where(RTPConfig.game_type == game_type)
    res = await session.execute(stmt)
    cfg = res.scalar_one_or_none()
    if cfg:
        rtp_value = float(cfg.rtp)
        if rtp_value <= 1.0:
            rtp_value *= 100.0
        await redis.set(key, str(rtp_value), ex=60)
        return rtp_value

    return float(settings.RTP_DEFAULT)


async def update_rtp(session: AsyncSession, game_type: str, new_rtp: float) -> None:
    """
    # RTP: обновляем значение в БД и сбрасываем кэш
    """
    stmt = select(RTPConfig).where(RTPConfig.game_type == game_type)
    res = await session.execute(stmt)
    cfg = res.scalar_one_or_none()
    if cfg:
        cfg.rtp = float(new_rtp)
    else:
        cfg = RTPConfig(game_type=game_type, rtp=float(new_rtp))
        session.add(cfg)
    await session.commit()

    redis = await get_redis()
    await redis.delete(f'rtp:{game_type}')
    logger.info(f'# RTP: Обновлён RTP для {game_type} -> {new_rtp}')


async def place_bet(session: AsyncSession, user_id: int, game_type: str, bet_amount: Decimal) -> dict:
    """
    # СТАВКА: размещает ставку, блокирует пользователя через Redis и списывает баланс
    """
    bet_amount = _quantize_amount(bet_amount)
    if bet_amount <= Decimal('0.00'):
        return {'success': False, 'error': 'invalid_amount'}

    redis = await get_redis()
    lock_key = f'lock:bet:{user_id}'
    acquired = await redis.set(lock_key, '1', nx=True, ex=LOCK_EXPIRE_SECONDS)
    if not acquired:
        return {'success': False, 'error': 'concurrent_bet'}

    try:
        async with session.begin():
            stmt = select(User).where(User.user_id == user_id).with_for_update()
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            if not user:
                return {'success': False, 'error': 'user_not_found'}

            balance = _quantize_amount(Decimal(user.balance or Decimal('0.00')))
            if bet_amount > balance:
                return {'success': False, 'error': 'insufficient_balance'}

            user.balance = _quantize_amount(balance - bet_amount)
            session.add(user)

            game_session = GameSession(
                user_id=user.id,
                game_type=game_type,
                bet_amount=bet_amount,
            )
            session.add(game_session)

        await session.refresh(game_session)
        logger.info(
            f'# ИГРЫ: Пользователь {user_id} разместил ставку {bet_amount} на {game_type} (session {game_session.id})'
        )
        return {
            'success': True,
            'session_id': game_session.id,
            'game_session': game_session,
        }
    finally:
        await redis.delete(lock_key)


async def resolve_bet(session: AsyncSession, session_id: int) -> dict:
    """
    # РЕЗОЛЬВ: рассчитывает исход раунда по RTP и обновляет баланс пользователя
    """
    async with session.begin():
        stmt = select(GameSession).where(GameSession.id == session_id).with_for_update()
        result = await session.execute(stmt)
        game_session = result.scalar_one_or_none()
        if not game_session:
            return {'success': False, 'error': 'session_not_found'}

        if game_session.result is not None:
            stmt_user = select(User).where(User.id == game_session.user_id).with_for_update()
            user_res = await session.execute(stmt_user)
            user = user_res.scalar_one_or_none()
            balance = _quantize_amount(Decimal(user.balance or Decimal('0.00'))) if user else Decimal('0.00')
            win_amount = _quantize_amount(Decimal(game_session.win_amount or Decimal('0.00')))
            return {
                'success': True,
                'game_session': game_session,
                'win_amount': win_amount,
                'balance': balance,
            }

        rtp = await get_rtp(session, game_session.game_type)
        stmt_user = select(User).where(User.id == game_session.user_id).with_for_update()
        user_res = await session.execute(stmt_user)
        user = user_res.scalar_one_or_none()
        if not user:
            return {'success': False, 'error': 'user_not_found'}

        vip_level = int(user.vip_level or 0)
        draw_bonus_percent = get_draw_bonus_percent(vip_level)
        cashback_percent = get_cashback_percent(vip_level)

        rtp_percent = Decimal(str(rtp))
        bet_amount = _quantize_amount(Decimal(game_session.bet_amount))
        draw_chance = Decimal('0.02')
        win_probability = min(
            Decimal('0.40'),
            max(
                Decimal('0.15'),
                (rtp_percent - Decimal('50.0')) / Decimal('200.0') + Decimal('0.18'),
            )
        )
        draw_amount = _quantize_amount(bet_amount * Decimal(draw_bonus_percent) / Decimal('100'))

        lost_return = (Decimal('1.0') - draw_chance - win_probability) * (bet_amount * Decimal(cashback_percent) / Decimal('100'))
        expected_return = bet_amount * rtp_percent / Decimal('100')
        expected_draw_return = draw_chance * draw_amount
        remaining_return = max(Decimal('0.00'), expected_return - expected_draw_return - lost_return)

        roll = Decimal(str(random.random()))
        result_type = GameResult.LOSE
        win_amount = Decimal('0.00')

        if roll < draw_chance:
            result_type = GameResult.DRAW
            win_amount = draw_amount
        elif roll < draw_chance + win_probability:
            result_type = GameResult.WIN
            average_coeff = (
                remaining_return / (win_probability * bet_amount)
                if win_probability > Decimal('0.00')
                else DEFAULT_MIN_COEFF
            )
            average_coeff = max(DEFAULT_MIN_COEFF, min(DEFAULT_MAX_COEFF, average_coeff))
            coeff_min = max(DEFAULT_MIN_COEFF, average_coeff * Decimal('0.85'))
            coeff_max = min(DEFAULT_MAX_COEFF, average_coeff * Decimal('1.25'))
            coeff = Decimal(str(random.uniform(float(coeff_min), float(coeff_max)))).quantize(Decimal('0.01'))
            win_amount = _quantize_amount(bet_amount * coeff)
        else:
            result_type = GameResult.LOSE
            win_amount = _quantize_amount(bet_amount * Decimal(cashback_percent) / Decimal('100'))
            if win_amount > Decimal('0.00'):
                logger.info(
                    f'# БАЛАНС: Пользователь {game_session.user_id} получил кэшбэк {win_amount} при проигрыше'
                )

        game_session.result = result_type
        game_session.win_amount = win_amount
        game_session.rtp_applied = float(rtp)
        session.add(game_session)

        if win_amount > Decimal('0.00'):
            current_balance = _quantize_amount(Decimal(user.balance or Decimal('0.00')))
            user.balance = _quantize_amount(current_balance + win_amount)
            session.add(user)

        balance = _quantize_amount(Decimal(user.balance or Decimal('0.00')))

    logger.info(
        f'# ИГРЫ: Сессия {session_id} resolved: {game_session.result.value}, win {win_amount}, rtp {rtp}, vip {vip_level}'
    )
    return {
        'success': True,
        'game_session': game_session,
        'win_amount': win_amount,
        'balance': balance,
    }


async def get_active_session(session: AsyncSession, user_id: int, game_type: str) -> dict:
    """
    # ИГРЫ: ищет незавершённую игровую сессию для пользователя
    """
    stmt = (
        select(GameSession)
        .join(User)
        .where(
            User.user_id == user_id,
            GameSession.game_type == game_type,
            GameSession.result.is_(None),
        )
        .order_by(GameSession.created_at.desc())
    )
    result = await session.execute(stmt)
    game_session = result.scalar_one_or_none()
    if not game_session:
        return {'success': False, 'error': 'active_session_not_found'}
    return {'success': True, 'game_session': game_session}


async def cancel_bet(session: AsyncSession, session_id: int) -> dict:
    """
    # ИГРЫ: откатывает неиспользованную ставку и возвращает сумму на баланс
    """
    async with session.begin():
        stmt = select(GameSession).where(GameSession.id == session_id).with_for_update()
        result = await session.execute(stmt)
        game_session = result.scalar_one_or_none()
        if not game_session:
            return {'success': False, 'error': 'session_not_found'}
        if game_session.result is not None:
            return {'success': False, 'error': 'already_resolved'}

        user_stmt = select(User).where(User.id == game_session.user_id).with_for_update()
        user_res = await session.execute(user_stmt)
        user = user_res.scalar_one_or_none()
        if not user:
            return {'success': False, 'error': 'user_not_found'}

        refunded = _quantize_amount(Decimal(game_session.bet_amount))
        user.balance = _quantize_amount(Decimal(user.balance or Decimal('0.00')) + refunded)
        await session.delete(game_session)

    logger.info(
        f'# ИГРЫ: Ставка session {session_id} отменена, возвращено {refunded} на баланс пользователя {user.user_id}'
    )
    return {'success': True, 'refunded_amount': refunded}

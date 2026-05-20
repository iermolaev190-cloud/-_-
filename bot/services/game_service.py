import random
from decimal import Decimal
from typing import Optional
from loguru import logger

from sqlalchemy import select

from bot.database import get_async_session, get_redis
from bot.models import GameSession, RTPConfig, User
from bot.services.vip_service import get_cashback_percent, get_draw_bonus_percent
from bot.config import settings


async def get_rtp(game_type: str) -> float:
    """
    # RTP: получаем значение RTP из redis-кэша или из БД
    # Ключ в redis: rtp:{game_type}
    """
    redis = await get_redis()
    key = f'rtp:{game_type}'
    val = await redis.get(key)
    if val:
        try:
            return float(val)
        except Exception:
            pass

    async for session in get_async_session():
        stmt = select(RTPConfig).where(RTPConfig.game_type == game_type)
        res = await session.execute(stmt)
        cfg = res.scalar_one_or_none()
        if cfg:
            rtp = float(cfg.rtp)
            await redis.set(key, str(rtp), ex=60)
            return rtp

    # default
    return float(settings.RTP_DEFAULT)


async def update_rtp(game_type: str, new_rtp: float) -> None:
    """
    # RTP: обновляем значение в БД и сбрасываем кэш
    """
    async for session in get_async_session():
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


async def place_bet(user_id: int, game_type: str, bet_amount: Decimal) -> Optional[GameSession]:
    """
    # СТАВКА: размещает ставку, блокирует пользователя через Redis и списывает баланс в транзакции
    # ВАЖНО: возвращает созданную GameSession
    """
    if bet_amount <= 0:
        return None

    redis = await get_redis()
    lock_key = f'lock:bet:{user_id}'
    got = await redis.set(lock_key, '1', nx=True, ex=5)
    if not got:
        # уже есть активная ставка
        return None

    try:
        async for session in get_async_session():
            # находим пользователя и блокируем строку
            stmt = select(User).where(User.user_id == user_id).with_for_update()
            res = await session.execute(stmt)
            user = res.scalar_one_or_none()
            if not user:
                return None

            bal = Decimal(user.balance or Decimal('0.00'))
            if bet_amount > bal:
                return None

            # списываем сумму
            user.balance = (bal - bet_amount).quantize(Decimal('0.01'))

            # создаём GameSession
            gs = GameSession(
                user_id=user.id,
                game_type=game_type,
                bet_amount=bet_amount,
            )
            session.add(gs)
            await session.commit()
            await session.refresh(gs)
            logger.info(f'# СТАВКИ: Пользователь {user_id} разместил ставку {bet_amount} на {game_type} (session {gs.id})')
            return gs

    finally:
        # снимаем блокировку
        await redis.delete(lock_key)


async def resolve_bet(session_id: int) -> Optional[GameSession]:
    """
    # РЕЗОЛЬВ: рассчитывает исход раунда по RTP и возвращает обновлённую GameSession
    """
    async for session in get_async_session():
        stmt = select(GameSession).where(GameSession.id == session_id)
        res = await session.execute(stmt)
        gs = res.scalar_one_or_none()
        if not gs:
            return None

        # если уже решено — возвращаем
        if gs.result is not None:
            return gs

        # получаем rtp
        rtp = await get_rtp(gs.game_type)

        # получаем VIP уровень пользователя
        user_stmt = select(User).where(User.id == gs.user_id)
        user_res = await session.execute(user_stmt)
        user = user_res.scalar_one_or_none()
        vip_level = int(user.vip_level or 0) if user else 0

        # сначала шанс ничьи 2%
        draw_chance = 0.02
        roll = random.random()
        result = 'lose'
        win_amount = Decimal('0.00')

        if roll < draw_chance:
            result = 'draw'
            bonus_percent = get_draw_bonus_percent(vip_level)
            win_amount = (Decimal(gs.bet_amount) * bonus_percent / Decimal('100')).quantize(Decimal('0.01'))
        else:
            # новое случайное число для RTP
            r = random.random()
            if r < rtp:
                result = 'win'
                # коэффициент из эксп. распределения с матожиданием 1/rtp
                coeff = max(0.1, min(50.0, random.expovariate(rtp)))
                amt = Decimal(gs.bet_amount) * Decimal(str(coeff))
                win_amount = amt.quantize(Decimal('0.01'))
            else:
                result = 'lose'
                cashback = (Decimal(gs.bet_amount) * get_cashback_percent(vip_level) / Decimal('100')).quantize(Decimal('0.01'))
                win_amount = cashback
                if cashback > 0:
                    logger.info(f'# КЭШБЭК: Пользователь {gs.user_id} получил кэшбэк {cashback} фишек при проигрыше')

        # обновляем сессию
        gs.result = result
        gs.win_amount = win_amount
        gs.rtp_applied = float(rtp)
        session.add(gs)

        if user and win_amount > 0:
            user.balance = (Decimal(user.balance or Decimal('0.00')) + win_amount).quantize(Decimal('0.01'))
            session.add(user)

        await session.commit()
        logger.info(f'# ИГРЫ: Сессия {session_id} resolved: {result}, win {win_amount}, rtp {rtp}, vip {vip_level}')
        return gs


async def get_active_session(user_id: int, game_type: str) -> Optional[GameSession]:
    """
    # ИГРЫ: ищет последнюю незавершённую игровую сессию для пользователя и game_type
    """
    async for session in get_async_session():
        stmt = select(GameSession).join(User).where(
            User.user_id == user_id,
            GameSession.game_type == game_type,
            GameSession.result == None,
        ).order_by(GameSession.created_at.desc())
        res = await session.execute(stmt)
        return res.scalar_one_or_none()


async def cancel_bet(session_id: int) -> bool:
    """
    # ИГРЫ: откатывает ставку, если игра не запустилась
    """
    async for session in get_async_session():
        stmt = select(GameSession).where(GameSession.id == session_id)
        res = await session.execute(stmt)
        gs = res.scalar_one_or_none()
        if not gs or gs.result is not None:
            return False

        user_stmt = select(User).where(User.id == gs.user_id).with_for_update()
        user_res = await session.execute(user_stmt)
        user = user_res.scalar_one_or_none()
        if not user:
            return False

        user.balance = (Decimal(user.balance or Decimal('0.00')) + Decimal(gs.bet_amount)).quantize(Decimal('0.01'))
        await session.delete(gs)
        await session.commit()
        logger.info(f'# ИГРЫ: Ставка session {session_id} отменена и возвращена на баланс пользователя {user.user_id}')
        return True

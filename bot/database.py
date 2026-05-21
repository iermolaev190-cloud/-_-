# БД: асинхронное подключение к PostgreSQL и Redis
import redis.asyncio as aioredis
from loguru import logger
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool

from bot.config import settings

logger.info('# БД: Инициализация модуля database началась')
engine_kwargs = {
    'echo': False,
    'future': True,
}
if getattr(settings, 'DEBUG', False):
    engine_kwargs['poolclass'] = NullPool
    logger.info('# БД: DEBUG=True, используется NullPool')

logger.info('# БД: Создание SQLAlchemy engine...')
engine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs,
)
logger.info('# БД: SQLAlchemy engine создан ✓')

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)
logger.info('# БД: async_sessionmaker создан ✓')

redis_client: aioredis.Redis | None = None


async def get_async_session() -> AsyncSession:
    """
    # БД: асинхронный генератор, предоставляющий сессию SQLAlchemy.
    Используется в обработчиках для работы с БД.
    """
    async with async_session() as session:
        yield session


async def init_redis() -> None:
    """
    # БД: инициализация подключения к Redis
    """
    global redis_client
    redis_client = await aioredis.from_url(
        settings.REDIS_URL,
        encoding='utf-8',
        decode_responses=True,
    )
    logger.info('# БД: Redis подключение инициализировано ✓')


async def close_redis() -> None:
    """
    # БД: закрытие подключения к Redis
    """
    global redis_client
    if redis_client:
        await redis_client.close()
        logger.info('# БД: Redis подключение закрыто ✓')


async def get_redis() -> aioredis.Redis:
    """
    # БД: получить Redis клиент
    """
    global redis_client
    if redis_client is None:
        raise RuntimeError('# БД: Redis не инициализирован')
    return redis_client


async def create_all() -> None:
    """
    # БД: создать все таблицы в БД на основе моделей из models.py.
    Вызывается при старте бота.
    """
    from bot.models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """
    # БД: закрыть подключение к БД при завершении бота
    """
    await engine.dispose()
    logger.info('# БД: SQLAlchemy engine отключён ✓')

# БД: асинхронное подключение к PostgreSQL и Redis
import sys
print('🤖 DATABASE: Импорт модуля database начался', file=sys.stderr, flush=True)

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.pool import NullPool

from bot.config import settings
print(f'🤖 DATABASE: Конфиг загружен (DATABASE_URL={settings.DATABASE_URL[:30]}...)', file=sys.stderr, flush=True)

# # БД: асинхронный движок SQLAlchemy с поддержкой asyncpg
print('🤖 DATABASE: Создание SQLAlchemy engine...', file=sys.stderr, flush=True)
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # # БД: установи True для отладки SQL-запросов
    poolclass=NullPool,  # # БД: отключаем пул соединений для простоты на стадии разработки
    future=True,
)
print('🤖 DATABASE: SQLAlchemy engine создан ✓', file=sys.stderr, flush=True)

# # БД: асинхронный sessionmaker для создания сессий
print('🤖 DATABASE: Создание async_sessionmaker...', file=sys.stderr, flush=True)
async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)
print('🤖 DATABASE: async_sessionmaker создан ✓', file=sys.stderr, flush=True)

# # БД: глобальный Redis клиент
redis_client: aioredis.Redis | None = None

print('🤖 DATABASE: Модуль database полностью инициализирован ✓', file=sys.stderr, flush=True)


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


async def close_redis() -> None:
    """
    # БД: закрытие подключения к Redis
    """
    global redis_client
    if redis_client:
        await redis_client.close()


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
    # # БД: импортируем Base из models для получения всех метаданных
    from bot.models import Base
    
    async with engine.begin() as conn:
        # # БД: создаём все таблицы, если их ещё нет
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """
    # БД: закрыть подключение к БД при завершении бота
    """
    await engine.dispose()

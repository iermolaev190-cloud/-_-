# # МИГРАЦИИ: конфигурация Alembic для асинхронных миграций
from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context

# # МИГРАЦИИ: получаем объект конфигурации Alembic
config = context.config

# # МИГРАЦИИ: настройка логирования для Alembic
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# # МИГРАЦИИ: импортируем метаданные моделей и URL БД из нашей конфигурации
from bot.models import Base
from bot.config import settings

target_metadata = Base.metadata
config.set_main_option('sqlalchemy.url', settings.DATABASE_URL)


def run_migrations_offline() -> None:
    """
    # МИГРАЦИИ: запуск миграций в режиме offline (без подключения к БД)
    """
    url = config.get_main_option('sqlalchemy.url')
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={'paramstyle': 'named'},
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """
    # МИГРАЦИИ: запуск миграций в режиме online (с подключением к БД)
    Для асинхронных операций.
    """
    # # МИГРАЦИИ: создание асинхронного движка
    configuration = config.get_section(config.config_ini_section)
    configuration['sqlalchemy.url'] = settings.DATABASE_URL
    
    connectable = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        future=True,
    )

    async with connectable.begin() as connection:
        await connection.run_sync(do_run_migrations)
    
    await connectable.dispose()


def do_run_migrations(connection: Connection) -> None:
    """
    # МИГРАЦИИ: вспомогательная функция для выполнения миграций
    """
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
    )

    with context.begin_transaction():
        context.run_migrations()


# # МИГРАЦИИ: выбор режима миграций (online или offline)
if context.is_offline_mode():
    run_migrations_offline()
else:
    # # МИГРАЦИИ: для асинхронного режима используем asyncio.run
    import asyncio
    asyncio.run(run_migrations_online())

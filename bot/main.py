# ОСНОВНОЕ: точка входа бота, инициализация Aiogram, ASGI приложение и вебхук
import logging
import sys

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from loguru import logger

print('🤖 BOT MAIN: Импорт bot.main начался', file=sys.stderr, flush=True)

from bot.config import settings
print(f'🤖 BOT MAIN: Конфиг загружен (PORT={settings.PORT})', file=sys.stderr, flush=True)
from bot.database import (
    create_all,
    init_redis,
    close_redis,
    close_db,
    get_async_session,
)
from bot.models import RTPConfig
from sqlalchemy import select

# # ОСНОВНОЕ: удалить дефолтные логгеры
logging.getLogger("aiogram").setLevel(logging.WARNING)
logging.getLogger("aiohttp").setLevel(logging.WARNING)

# ОСНОВНОЕ: настройка логирования через loguru
import sys
logger.remove()
logger.add(
    sys.stderr,
    format='<level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>',
    level='INFO',
    enqueue=True,
)

bot = None
dp = None
_app_initialized = False


async def on_startup():
    logger.info('# ОСНОВНОЕ: Инициализация бота...')
    
    try:
        await create_all()
        logger.success('# БД: Таблицы успешно созданы/проверены')
    except Exception as e:
        logger.error(f'# БД: Ошибка при создании таблиц: {e}')
        raise
    
    try:
        await init_redis()
        logger.success('# ОСНОВНОЕ: Redis подключен')
    except Exception as e:
        logger.error(f'# ОСНОВНОЕ: Ошибка при подключении к Redis: {e}')
        raise
    
    if not settings.BOT_USERNAME:
        try:
            me = await bot.get_me()
            settings.BOT_USERNAME = me.username
            logger.info(f'# ОСНОВНОЕ: Username бота установлен: {settings.BOT_USERNAME}')
        except Exception as e:
            logger.error(f'# ОСНОВНОЕ: Не удалось получить username бота: {e}')

    try:
        await _init_rtp_config()
        logger.success('# ОСНОВНОЕ: RTP конфигурация инициализирована')
    except Exception as e:
        logger.error(f'# ОСНОВНОЕ: Ошибка при инициализации RTP: {e}')
        raise

    try:
        from bot.services.channel_service import load_result_photo_ids
        await load_result_photo_ids(bot)
        logger.success('# ФОТО: result photo file_ids загружены')
    except Exception as e:
        logger.error(f'# ФОТО: Ошибка загрузки фото для канала: {e}')

    try:
        await bot.set_webhook(
            url=settings.WEBHOOK_URL,
            drop_pending_updates=True,
        )
        logger.success(f'# ОСНОВНОЕ: Вебхук установлен: {settings.WEBHOOK_URL}')
    except Exception as e:
        logger.error(f'# ОСНОВНОЕ: Ошибка при установке вебхука: {e}')
        raise
    
    logger.success('# ОСНОВНОЕ: Бот полностью инициализирован')


async def on_shutdown():
    logger.info('# ОСНОВНОЕ: Завершение работы бота...')
    
    try:
        await close_redis()
        logger.success('# ОСНОВНОЕ: Redis отключен')
    except Exception as e:
        logger.error(f'# ОСНОВНОЕ: Ошибка при отключении Redis: {e}')
    
    try:
        await close_db()
        logger.success('# ОСНОВНОЕ: БД отключена')
    except Exception as e:
        logger.error(f'# ОСНОВНОЕ: Ошибка при отключении БД: {e}')
    
    logger.success('# ОСНОВНОЕ: Бот остановлен')


async def _init_rtp_config():
    async for session in get_async_session():
        try:
            game_types = ['slots', 'darts', 'dice', 'blackjack']
            for game_type in game_types:
                stmt = select(RTPConfig).where(RTPConfig.game_type == game_type)
                result = await session.execute(stmt)
                config = result.scalar_one_or_none()
                if not config:
                    session.add(RTPConfig(game_type=game_type, rtp=settings.RTP_DEFAULT))
                    logger.info(f'# ОСНОВНОЕ: Создана RTP конфигурация для {game_type}: {settings.RTP_DEFAULT}')
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error(f'# ОСНОВНОЕ: Ошибка при инициализации RTP конфигурации: {e}')
            raise


def create_app():
    global bot, dp, _app_initialized
    
    print('🤖 BOT MAIN: create_app() вызвана', file=sys.stderr, flush=True)
    
    # # ОСНОВНОЕ: гарантируем, что инициализация происходит только один раз
    if _app_initialized:
        print('🤖 BOT MAIN: app уже инициализировано, возвращаю существующее', file=sys.stderr, flush=True)
        logger.warning('# ОСНОВНОЕ: app уже инициализировано')
        if bot is None or dp is None:
            raise RuntimeError('# ОСНОВНОЕ: Bot или Dispatcher не инициализированы')
        app = web.Application()
        SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=settings.WEBHOOK_PATH)
        setup_application(app, dp, bot=bot)
        return app

    _app_initialized = True
    print('🤖 BOT MAIN: Инициализирую бота и диспатчер', file=sys.stderr, flush=True)
    
    # # ОСНОВНОЕ: создаём бота и диспатчер с FSM storage
    from aiogram.fsm.storage.memory import MemoryStorage
    
    bot = Bot(token=settings.BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # # ОСНОВНОЕ: ленивый импорт middlewares и роутеров
    from bot.middlewares.i18n import I18nMiddleware
    from bot.handlers.user import user_router
    from bot.handlers.referral import referral_router
    from bot.handlers.payments import payments_router
    from bot.handlers.games import games_router
    from bot.handlers.admin import admin_router
    from bot.services.payment_service import handle_crypto_pay_webhook

    # # ОСНОВНОЕ: регистрируем middlewares
    dp.message.middleware(I18nMiddleware())
    dp.callback_query.middleware(I18nMiddleware())

    # # ОСНОВНОЕ: регистрируем роутеры
    dp.include_router(user_router)
    dp.include_router(referral_router)
    dp.include_router(payments_router)
    dp.include_router(games_router)
    dp.include_router(admin_router)

    # # ОСНОВНОЕ: регистрируем обработчики старта и остановки
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # # ОСНОВНОЕ: создаём aiohttp веб-приложение и регистрируем webhook-хендлер
    app = web.Application()
    app.router.add_post('/crypto-pay', handle_crypto_pay_webhook)
    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=settings.WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)

    logger.success('# ОСНОВНОЕ: ASGI приложение успешно создано')
    return app


# # ОСНОВНОЕ: Railway нужен глобальный app, создаём при импорте модуля
print('🤖 BOT MAIN: Создание ASGI приложения...', file=sys.stderr, flush=True)
app = create_app()
print('🤖 BOT MAIN: ASGI приложение готово! Бот готов к запуску', file=sys.stderr, flush=True)


if __name__ == '__main__':
    print(f'🤖 BOT MAIN: Запуск веб-сервера на 0.0.0.0:{settings.PORT}', file=sys.stderr, flush=True)
    web.run_app(app, host='0.0.0.0', port=settings.PORT)
# ОСНОВНОЕ: точка входа бота, инициализация Aiogram, ASGI приложение и вебхук
import logging
from aiohttp import web
from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.types import CallbackQuery, Message
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from loguru import logger

from bot.config import settings
from bot.database import (
    async_session,
    create_all,
    get_redis,
    init_redis,
    close_redis,
    close_db,
)
from bot.models import RTPConfig
from sqlalchemy import select

# # ОСНОВНОЕ: удалить дефолтные логгеры
logging.getLogger('aiogram').setLevel(logging.WARNING)
logging.getLogger('aiohttp').setLevel(logging.WARNING)

import sys

logger.remove()
logger.add(
    sys.stderr,
    format='<level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>',
    level='INFO',
    enqueue=True,
)

logger.info('# ОСНОВНОЕ: bot.main импортируется и инициализируется')
logger.info(f'# ОСНОВНОЕ: Конфиг загружен (PORT={settings.PORT})')

bot = None
dp = None
_app_initialized = False


class ThrottlingMiddleware(BaseMiddleware):
    """# ОСНОВНОЕ: middleware для защиты от флуда игровых callback-запросов."""

    def __init__(self, limit_seconds: float = 1.5):
        super().__init__()
        self.limit_seconds = limit_seconds

    @staticmethod
    def _build_rate_key(user_id: int, handler_name: str) -> str:
        return f'rate_limit:{user_id}:{handler_name}'

    @staticmethod
    def _is_game_callback(event: Message | CallbackQuery) -> bool:
        if isinstance(event, CallbackQuery):
            data = event.data or ''
            return data.startswith(('select_game:', 'bet_amount:', 'game_over:'))
        return False

    async def __call__(self, handler, event, data):
        user_id = None
        if isinstance(event, (Message, CallbackQuery)):
            user_id = event.from_user.id

        if user_id is None or not self._is_game_callback(event):
            return await handler(event, data)

        try:
            redis = await get_redis()
            rate_key = self._build_rate_key(user_id, handler.__name__)
            acquired = await redis.set(rate_key, '1', nx=True, px=int(self.limit_seconds * 1000))
            if not acquired:
                await event.answer('⏳ Не спамь! Подожди немного.', show_alert=True)
                return
        except Exception as e:
            logger.warning(f'# ОСНОВНОЕ: Не удалось применить ThrottlingMiddleware: {e}')

        return await handler(event, data)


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
    async with async_session() as session:
        async with session.begin():
            game_types = ['slots', 'darts', 'dice', 'blackjack']
            for game_type in game_types:
                stmt = select(RTPConfig).where(RTPConfig.game_type == game_type)
                result = await session.execute(stmt)
                config = result.scalar_one_or_none()
                if not config:
                    session.add(RTPConfig(game_type=game_type, rtp=settings.RTP_DEFAULT))
                    logger.info(f'# ОСНОВНОЕ: Создана RTP конфигурация для {game_type}: {settings.RTP_DEFAULT}')


def create_app():
    global bot, dp, _app_initialized

    if _app_initialized:
        logger.warning('# ОСНОВНОЕ: app уже инициализировано')
        if bot is None or dp is None:
            raise RuntimeError('# ОСНОВНОЕ: Bot или Dispatcher не инициализированы')
        app = web.Application()
        SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=settings.WEBHOOK_PATH)
        setup_application(app, dp, bot=bot)
        return app

    _app_initialized = True
    logger.info('# ОСНОВНОЕ: Инициализирую бота и диспатчер')

    from aiogram.fsm.storage.memory import MemoryStorage

    bot = Bot(token=settings.BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    from bot.middlewares.i18n import I18nMiddleware
    from bot.handlers.user import user_router
    from bot.handlers.referral import referral_router
    from bot.handlers.payments import payments_router
    from bot.handlers.games import games_router
    from bot.handlers.admin import admin_router
    from bot.services.payment_service import handle_crypto_pay_webhook

    throttling_middleware = ThrottlingMiddleware()
    dp.message.middleware(throttling_middleware)
    dp.callback_query.middleware(throttling_middleware)
    dp.message.middleware(I18nMiddleware())
    dp.callback_query.middleware(I18nMiddleware())

    dp.include_router(user_router)
    dp.include_router(referral_router)
    dp.include_router(payments_router)
    dp.include_router(games_router)
    dp.include_router(admin_router)

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    app = web.Application()
    app.router.add_post('/crypto-pay', handle_crypto_pay_webhook)
    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=settings.WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)

    logger.success('# ОСНОВНОЕ: ASGI приложение успешно создано')
    return app


logger.info('# ОСНОВНОЕ: Создание ASGI приложения')
app = create_app()
logger.info('# ОСНОВНОЕ: ASGI приложение готово, бот готов к запуску')


if __name__ == '__main__':
    logger.info(f'# ОСНОВНОЕ: Запуск веб-сервера на 0.0.0.0:{settings.PORT}')
    web.run_app(app, host='0.0.0.0', port=settings.PORT)

import gettext
from pathlib import Path
from typing import Optional

from aiogram import Bot
from aiogram.types import InputFile, Message
from loguru import logger
from sqlalchemy import select

from bot.config import settings
from bot.database import get_async_session
from bot.models import GameSession, User
from bot.utils.file_ids import RESULT_PHOTOS

# # КАНАЛ: статичные тексты канала на русском
_localedir = Path(__file__).resolve().parents[1] / 'locales'
_ru = gettext.translation('bot', localedir=str(_localedir), languages=['ru'], fallback=True).gettext

GAME_EMOJI = {
    'slots': '🎰',
    'darts': '🎯',
    'dice': '🎲',
    'blackjack': '🃏',
}

GAME_NAMES_RU = {
    'slots': 'Слоты',
    'darts': 'Дартс',
    'dice': 'Кости',
    'blackjack': 'Блэкджек',
}

RESULT_TEXT_KEY = {
    'win': 'channel_win',
    'lose': 'channel_lose',
    'draw': 'channel_draw',
}


async def load_result_photo_ids(bot: Bot) -> None:
    """
    # ФОТО: загружает локальные изображения из папки media/ и сохраняет file_id.
    # ВАЖНО: положите картинки в папку media/ перед запуском.
    """
    media_dir = Path(__file__).resolve().parents[2] / 'media'
    candidates = {
        'win': ['win.jpg', 'win.png'],
        'lose': ['lose.jpg', 'lose.png'],
        'draw': ['draw.jpg', 'draw.png'],
    }

    admin_chat = settings.ADMIN_IDS[0] if settings.ADMIN_IDS else None
    for key, names in candidates.items():
        RESULT_PHOTOS[key] = ''
        for name in names:
            file_path = media_dir / name
            if file_path.exists():
                try:
                    if not admin_chat:
                        break
                    photo = InputFile(path=str(file_path))
                    message = await bot.send_photo(chat_id=admin_chat, photo=photo, caption=f'load {key}')
                    RESULT_PHOTOS[key] = message.photo[-1].file_id
                    await message.delete()
                    logger.info(f'# ФОТО: загружен file_id для {key} из {file_path.name}')
                    break
                except Exception as exc:
                    logger.error(f'# ФОТО: нельзя загрузить {file_path.name}: {exc}')
                    RESULT_PHOTOS[key] = ''
                    break


async def publish_result(bot: Bot, session: GameSession) -> Optional[Message]:
    """
    # КАНАЛ: публикует результат игровой сессии в публичный канал.
    """
    if session.result not in RESULT_TEXT_KEY:
        logger.warning(f'# КАНАЛ: Неподдерживаемый результат {session.result} для сессии {session.id}')
        return None

    username = None
    async for db in get_async_session():
        stmt = select(User).where(User.id == session.user_id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            username = getattr(user, 'username', None) or f'@{user.user_id}'
            break

    if not username:
        username = f'Игрок {session.user_id}'

    game_name = GAME_NAMES_RU.get(session.game_type, session.game_type.title())
    game_emoji = GAME_EMOJI.get(session.game_type, '🎰')
    result_text = _ru(RESULT_TEXT_KEY.get(session.result))
    caption = result_text.format(
        username=username,
        game_name=game_name,
        bet_amount=str(session.bet_amount),
        win_amount=str(session.win_amount or 0),
    )

    photo_id = RESULT_PHOTOS.get(session.result) or ''
    try:
        if photo_id:
            logger.info(f'# КАНАЛ: отправка результата с фото для сессии {session.id}')
            return await bot.send_photo(
                chat_id=settings.CHANNEL_ID,
                photo=photo_id,
                caption=caption,
                parse_mode='HTML',
            )

        logger.info(f'# КАНАЛ: отправка результата без фото для сессии {session.id}')
        return await bot.send_message(
            chat_id=settings.CHANNEL_ID,
            text=f"{game_emoji} {caption}",
            parse_mode='HTML',
        )
    except Exception as exc:
        logger.error(f'# КАНАЛ: Ошибка публикации результата в канал для session={session.id}: {exc}')
        return None

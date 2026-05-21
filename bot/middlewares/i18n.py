# ЛОКАЛИЗАЦИЯ: middleware для определения языка пользователя и загрузки переводов
import ast
import asyncio
import gettext
import io
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from loguru import logger

from bot.database import async_session, get_redis
from bot.models import User
from sqlalchemy import select


class PoTranslations(gettext.NullTranslations):
    """# ЛОКАЛИЗАЦИЯ: простая обёртка для переводов из .po файла."""

    def __init__(self, mapping: Dict[str, str]):
        super().__init__()
        self.mapping = mapping

    def gettext(self, message: str) -> str:
        return self.mapping.get(message, message)

    def ngettext(self, singular: str, plural: str, n: int) -> str:
        return self.mapping.get(singular if n == 1 else plural, singular if n == 1 else plural)


class I18nMiddleware(BaseMiddleware):
    """
    # ЛОКАЛИЗАЦИЯ: middleware для работы с gettext переводами.
    Загружает языковые файлы для каждого пользователя и передает функцию _() в data.
    """

    def __init__(self):
        super().__init__()
        self.locales_dir = Path(__file__).parent.parent / 'locales'
        self.translations_cache: Dict[str, gettext.GNUTranslations] = {}
        self.default_lang = 'ru'

    async def __call__(
        self,
        handler: Callable[[Any, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any],
    ) -> Any:
        if isinstance(event, (Message, CallbackQuery)):
            user_id = event.from_user.id
        else:
            user_id = None

        user_lang = await self._get_user_language(user_id)
        translation = await self._load_translation(user_lang)
        if isinstance(translation, gettext.NullTranslations) and user_lang != self.default_lang:
            translation = await self._load_translation(self.default_lang)

        data['_'] = translation.gettext
        data['user_lang'] = user_lang
        data['user_id'] = user_id

        return await handler(event, data)

    async def _get_user_language(self, user_id: int | None) -> str:
        if user_id is None:
            return self.default_lang

        try:
            redis = await get_redis()
            cache_key = f'user:lang:{user_id}'
            cached_lang = await redis.get(cache_key)
            if cached_lang:
                return cached_lang

            async with async_session() as session:
                stmt = select(User.language).where(User.user_id == user_id)
                result = await session.execute(stmt)
                language = result.scalar_one_or_none()

            language = language if language in ('ru', 'en') else self.default_lang
            await redis.set(cache_key, language, ex=86400)
            return language
        except Exception as e:
            logger.error(f'# ЛОКАЛИЗАЦИЯ: Ошибка при получении языка пользователя {user_id}: {e}')
            return self.default_lang

    async def _load_translation(self, lang: str) -> gettext.GNUTranslations:
        if lang in self.translations_cache:
            return self.translations_cache[lang]

        try:
            translation = await self._load_translations_from_po_or_mo(lang)
            self.translations_cache[lang] = translation
            return translation
        except Exception as e:
            logger.error(f'# ЛОКАЛИЗАЦИЯ: Ошибка при загрузке переводов {lang}: {e}')
            return gettext.NullTranslations()

    async def _load_translations_from_po_or_mo(self, lang: str) -> gettext.GNUTranslations:
        mo_file = self.locales_dir / lang / 'LC_MESSAGES' / 'bot.mo'
        if await asyncio.to_thread(mo_file.exists):
            mo_bytes = await asyncio.to_thread(mo_file.read_bytes)
            translation = await asyncio.to_thread(gettext.GNUTranslations, io.BytesIO(mo_bytes))
            logger.info(f'# ЛОКАЛИЗАЦИЯ: Загружены .mo переводы для языка {lang}')
            return translation

        po_file = self.locales_dir / lang / 'LC_MESSAGES' / 'bot.po'
        if await asyncio.to_thread(po_file.exists):
            mapping = await asyncio.to_thread(self._parse_po_file_sync, po_file)
            logger.info(f'# ЛОКАЛИЗАЦИЯ: Загружены .po переводы для языка {lang}')
            return PoTranslations(mapping)

        logger.warning(f'# ЛОКАЛИЗАЦИЯ: Файл переводов {lang} не найден, используется null translation')
        return gettext.NullTranslations()

    @staticmethod
    def _parse_po_file_sync(po_file: Path) -> Dict[str, str]:
        translations: Dict[str, str] = {}
        current_msgid = None
        current_msgstr = None
        collecting = None

        def unquote(line: str) -> str:
            try:
                return ast.literal_eval(line)
            except Exception:
                if line.startswith('"') and line.endswith('"'):
                    return line[1:-1]
                return line

        with open(po_file, 'r', encoding='utf-8') as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith('#'):
                    continue
                if line.startswith('msgid '):
                    if current_msgid is not None and current_msgstr is not None:
                        translations[current_msgid] = current_msgstr
                    current_msgid = unquote(line[6:])
                    current_msgstr = ''
                    collecting = 'msgid'
                    continue
                if line.startswith('msgstr '):
                    current_msgstr = unquote(line[7:])
                    collecting = 'msgstr'
                    continue
                if line.startswith('"') and collecting:
                    part = unquote(line)
                    if collecting == 'msgid' and current_msgid is not None:
                        current_msgid += part
                    elif collecting == 'msgstr' and current_msgstr is not None:
                        current_msgstr += part
        if current_msgid is not None and current_msgstr is not None:
            translations[current_msgid] = current_msgstr
        return translations

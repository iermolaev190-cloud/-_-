# ЛОКАЛИЗАЦИЯ: middleware для определения языка пользователя и загрузки переводов

import ast
import os
import gettext
from typing import Callable, Dict, Any, Awaitable
from pathlib import Path

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from loguru import logger

from bot.database import get_async_session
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
        # # ЛОКАЛИЗАЦИЯ: директория с переводами
        self.locales_dir = Path(__file__).parent.parent / 'locales'
        # # ЛОКАЛИЗАЦИЯ: кэш загруженных переводов (язык -> translation object)
        self.translations_cache: Dict[str, gettext.GNUTranslations] = {}
        # # ЛОКАЛИЗАЦИЯ: язык по умолчанию
        self.default_lang = 'ru'
    
    async def __call__(
        self,
        handler: Callable[[Any, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        """
        # ЛОКАЛИЗАЦИЯ: вызывается перед каждым хендлером
        """
        if isinstance(event, Message):
            user_id = event.from_user.id
        elif isinstance(event, CallbackQuery):
            user_id = event.from_user.id
        else:
            user_id = None
        
        user_lang = await self._get_user_language(user_id)
        translation = self._load_translation(user_lang)
        if isinstance(translation, gettext.NullTranslations) and user_lang != self.default_lang:
            translation = self._load_translation(self.default_lang)

        data['_'] = translation.gettext
        data['user_lang'] = user_lang
        data['user_id'] = user_id
        
        return await handler(event, data)
    
    async def _get_user_language(self, user_id: int | None) -> str:
        """
        # ЛОКАЛИЗАЦИЯ: получить язык пользователя из БД или вернуть default
        """
        if user_id is None:
            return self.default_lang
        
        try:
            async for session in get_async_session():
                stmt = select(User).where(User.user_id == user_id)
                result = await session.execute(stmt)
                user = result.scalar_one_or_none()
                return user.language if user else self.default_lang
        except Exception as e:
            logger.error(f'# ЛОКАЛИЗАЦИЯ: Ошибка при получении языка пользователя {user_id}: {e}')
            return self.default_lang
    
    def _load_translation(self, lang: str) -> gettext.GNUTranslations:
        """
        # ЛОКАЛИЗАЦИЯ: загрузить объект переводов для языка (кэшируется)
        """
        if lang in self.translations_cache:
            return self.translations_cache[lang]
        
        try:
            translations = self._load_translations_from_po_or_mo(lang)
            self.translations_cache[lang] = translations
            return translations
        except Exception as e:
            logger.error(f'# ЛОКАЛИЗАЦИЯ: Ошибка при загрузке переводов {lang}: {e}')
            return gettext.NullTranslations()

    def _load_translations_from_po_or_mo(self, lang: str) -> gettext.GNUTranslations:
        mo_file = self.locales_dir / lang / 'LC_MESSAGES' / 'bot.mo'
        if mo_file.exists():
            with open(mo_file, 'rb') as f:
                translation = gettext.GNUTranslations(f)
            logger.info(f'# ЛОКАЛИЗАЦИЯ: Загружены .mo переводы для языка {lang}')
            return translation

        po_file = self.locales_dir / lang / 'LC_MESSAGES' / 'bot.po'
        if po_file.exists():
            mapping = self._parse_po_file(po_file)
            logger.info(f'# ЛОКАЛИЗАЦИЯ: Загружены .po переводы для языка {lang}')
            return PoTranslations(mapping)

        logger.warning(f'# ЛОКАЛИЗАЦИЯ: Файл переводов {lang} не найден, используется null translation')
        return gettext.NullTranslations()

    @staticmethod
    def _parse_po_file(po_file: Path) -> Dict[str, str]:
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


# # ЛОКАЛИЗАЦИЯ: ИНСТРУКЦИЯ ПО КОМПИЛЯЦИИ ПЕРЕВОДОВ
"""
# ЛОКАЛИЗАЦИЯ: КАК СКОМПИЛИРОВАТЬ .po в .mo:

# Установи gettext:
# На macOS: brew install gettext
# На Linux: apt-get install gettext
# На Windows: загрузи с https://mlocati.github.io/articles/gettext-iconv-windows.html

# Или через Python (рекомендуется):
pip install polib

# Используй msgfmt (встроен в gettext):
msgfmt bot/locales/ru/LC_MESSAGES/bot.po -o bot/locales/ru/LC_MESSAGES/bot.mo
msgfmt bot/locales/en/LC_MESSAGES/bot.po -o bot/locales/en/LC_MESSAGES/bot.mo

# Или напиши Python скрипт (create_locale_script.py):
```python
import polib
import os

def compile_po_to_mo():
    locales_dir = 'bot/locales'
    for lang_dir in os.listdir(locales_dir):
        po_file = os.path.join(locales_dir, lang_dir, 'LC_MESSAGES', 'bot.po')
        mo_file = os.path.join(locales_dir, lang_dir, 'LC_MESSAGES', 'bot.mo')
        
        if os.path.exists(po_file):
            po = polib.pofile(po_file)
            po.save_as_mofile(mo_file)
            print(f'Compiled {po_file} -> {mo_file}')

if __name__ == '__main__':
    compile_po_to_mo()
```

# Запусти: python create_locale_script.py
"""

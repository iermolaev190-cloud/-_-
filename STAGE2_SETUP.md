# # ЛОКАЛИЗАЦИЯ: инструкция по компиляции .po файлов в .mo и проверке работы ЭТАПА 2

## 🌍 ЭТАП 2: Локализация и обработчики готовы!

### Что было добавлено:
- ✅ **keyboards.py** - inline клавиатуры для всех команд
- ✅ **handlers/user.py** - обработчики /start, /profile, /language
- ✅ **middlewares/i18n.py** - middleware для определения языка и загрузки переводов
- ✅ **locales/ru/LC_MESSAGES/bot.po** - переводы на русский
- ✅ **locales/en/LC_MESSAGES/bot.po** - переводы на английский
- ✅ **utils/file_ids.py** и **utils/texts.py** - утилиты для фото и текстовых ключей
- ✅ **main.py** - обновлен для регистрации роутера и middleware

---

## 📝 ШАГ 1: Компиляция .po файлов в .mo

**Для функционирования gettext нужны скомпилированные .mo файлы.**

### Вариант 1: Использование msgfmt (рекомендуется)

**Установи gettext:**

**На macOS:**
```bash
brew install gettext
```

**На Linux (Ubuntu/Debian):**
```bash
apt-get install gettext
```

**На Windows:**
Загрузи с https://mlocati.github.io/articles/gettext-iconv-windows.html
или используй WSL (Windows Subsystem for Linux)

**Скомпилируй .po в .mo:**
```bash
# Русский
msgfmt bot/locales/ru/LC_MESSAGES/bot.po -o bot/locales/ru/LC_MESSAGES/bot.mo

# Английский
msgfmt bot/locales/en/LC_MESSAGES/bot.po -o bot/locales/en/LC_MESSAGES/bot.mo
```

### Вариант 2: Python скрипт (если gettext не установлен)

**Установи polib:**
```bash
pip install polib
```

**Создай скрипт compile_locales.py в корне проекта:**
```python
#!/usr/bin/env python3
# # ЛОКАЛИЗАЦИЯ: скрипт для компиляции .po в .mo

import os
import sys
from pathlib import Path

try:
    import polib
except ImportError:
    print("Установи polib: pip install polib")
    sys.exit(1)

def compile_po_to_mo():
    """Компилирует все .po файлы в .mo"""
    locales_dir = Path('bot/locales')
    compiled_count = 0
    
    for lang_dir in locales_dir.iterdir():
        if not lang_dir.is_dir() or lang_dir.name == '__pycache__':
            continue
        
        po_file = lang_dir / 'LC_MESSAGES' / 'bot.po'
        mo_file = lang_dir / 'LC_MESSAGES' / 'bot.mo'
        
        if po_file.exists():
            try:
                po = polib.pofile(str(po_file))
                po.save_as_mofile(str(mo_file))
                print(f'✓ Compiled: {po_file} → {mo_file}')
                compiled_count += 1
            except Exception as e:
                print(f'✗ Error compiling {po_file}: {e}')
                sys.exit(1)
    
    if compiled_count > 0:
        print(f'\n✅ Successfully compiled {compiled_count} locale(s)')
    else:
        print('❌ No .po files found')
        sys.exit(1)

if __name__ == '__main__':
    compile_po_to_mo()
```

**Запусти скрипт:**
```bash
python compile_locales.py
```

---

## 🧪 ШАГ 2: Проверка работы локализации

### Проверить структуру файлов:
```bash
# Проверь наличие .mo файлов
ls -la bot/locales/ru/LC_MESSAGES/
ls -la bot/locales/en/LC_MESSAGES/

# Должны быть файлы:
# bot.mo (скомпилированный перевод)
# bot.po (исходный перевод)
```

### Тестирование локализации в Python:
```python
import gettext
from pathlib import Path

locales_dir = Path('bot/locales')
mo_file = locales_dir / 'ru' / 'LC_MESSAGES' / 'bot.mo'

# Загружаем переводы
with open(mo_file, 'rb') as f:
    translation = gettext.GNUTranslations(f)

# Тестируем перевод
print(translation.gettext('welcome_message'))
```

---

## 🚀 ШАГ 3: Запуск бота с локализацией

**После компиляции .mo файлов запусти бота:**

```bash
# Убедись, что переменные окружения установлены
# (смотри .env.example)

# Запусти бота
python -m bot.main
```

**Ожидаемый вывод:**
```
INFO | # ОСНОВНОЕ: Инициализация бота...
SUCCESS | # БД: Таблицы успешно созданы/проверены
SUCCESS | # ОСНОВНОЕ: Redis подключен
SUCCESS | # ОСНОВНОЕ: RTP конфигурация инициализирована
INFO | # ЛОКАЛИЗАЦИЯ: Загружены переводы для языка ru
SUCCESS | # ОСНОВНОЕ: Вебхук установлен: https://...
SUCCESS | # ОСНОВНОЕ: Бот полностью инициализирован
```

---

## 🧑‍💻 ШАГ 4: Тестирование в Telegram

**Команды для тестирования:**

1. **/start** – регистрация, приветствие
   - Должна загруститься локализация на русском (default)
   - Появиться главное меню

2. **Нажми кнопку "🌐 Язык"** – переключение языка
   - Выбери English
   - Интерфейс переключится на английский

3. **/profile** или кнопка "👤 Профиль" – профиль пользователя
   - Показывает баланс, VIP уровень, статистику

4. Кнопка "🎁 Рефералы" – реферальная программа
   - Показывает реферальную ссылку и статистику

---

## 📚 ДОПОЛНИТЕЛЬНО: Добавление новых переводов

### Если нужно добавить новый текст:

1. **Добавь ключ в .po файлы:**

**bot/locales/ru/LC_MESSAGES/bot.po:**
```
msgid "new_key_name"
msgstr "Новый текст на русском"
```

**bot/locales/en/LC_MESSAGES/bot.po:**
```
msgid "new_key_name"
msgstr "New text in English"
```

2. **Скомпилируй заново:**
```bash
msgfmt bot/locales/ru/LC_MESSAGES/bot.po -o bot/locales/ru/LC_MESSAGES/bot.mo
msgfmt bot/locales/en/LC_MESSAGES/bot.po -o bot/locales/en/LC_MESSAGES/bot.mo
```

3. **Используй в коде:**
```python
text = _('new_key_name')  # % vars if needed
```

---

## 🔍 ОТЛАДКА

### Если переводы не загружаются:

1. **Проверь логи бота:**
   - Ищи "# ЛОКАЛИЗАЦИЯ" в логах
   - Если видишь "файл переводов не найден" – скомпилируй .mo

2. **Проверь язык пользователя в БД:**
```sql
SELECT user_id, language FROM "user" LIMIT 5;
```

3. **Включи отладку:**
   - В `bot/middlewares/i18n.py` добавь `echo=True` для вывода отладки

### Если видишь текст оригинального ключа вместо перевода:
- Это значит, что перевод не найден (вероятно, ключ в .po не совпадает)
- Проверь точное совпадение ключей в коде и .po файлах

---

## 📋 СТРУКТУРА ФАЙЛОВ ЭТАПА 2

```
bot/
├── keyboards.py                    # Все inline-клавиатуры
├── handlers/
│   ├── __init__.py
│   └── user.py                    # Обработчики /start, /profile, /language
├── middlewares/
│   ├── __init__.py
│   └── i18n.py                    # Middleware локализации
├── utils/
│   ├── __init__.py
│   ├── file_ids.py                # Заглушка для фото
│   └── texts.py                   # Ключи переводов
├── locales/
│   ├── ru/LC_MESSAGES/
│   │   ├── bot.po                 # Переводы русский (исходник)
│   │   └── bot.mo                 # Переводы русский (скомпилированно)
│   └── en/LC_MESSAGES/
│       ├── bot.po                 # Переводы английский (исходник)
│       └── bot.mo                 # Переводы английский (скомпилированно)
└── main.py                        # Обновлен (новые импорты и регистрации)
```

---

## ✅ ГОТОВО К СЛЕДУЮЩЕМУ ЭТАПУ

**ЭТАП 2 завершен!** Бот теперь имеет:
- ✅ Полнофункциональное главное меню
- ✅ Команды /start, /profile, /language
- ✅ Локализация на русский и английский
- ✅ Динамическая смена языка в БД
- ✅ Красивые inline-клавиатуры

**Следующий этап:** ЭТАП 3 – Платежная система (Crypto Pay, ручные переводы)

---

**Успехов! 🚀**

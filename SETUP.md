# # ПРОЕКТ: инструкция по первому запуску и локальной разработке

## 🎰 КАЗИК - Telegram казино бот
### ЭТАП 1: Инициализация проекта и база данных

Этот файл содержит подробные инструкции по запуску проекта на локальной машине.

---

## ✅ ТРЕБОВАНИЯ

Убедись, что установлены:
- **Python 3.11+** (проверь: `python --version`)
- **PostgreSQL** (БД)
- **Redis** (кэш)
- **pip** (менеджер пакетов Python)

---

## 📝 ШАГИ ПЕРВОГО ЗАПУСКА

### 1️⃣ Клонирование и переход в директорию
```bash
cd c:\казик
```

### 2️⃣ Создание виртуального окружения
Виртуальное окружение изолирует зависимости проекта от остальной системы.

**На Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**На Windows (CMD):**
```cmd
python -m venv venv
venv\Scripts\activate.bat
```

**На Linux/macOS:**
```bash
python -m venv venv
source venv/bin/activate
```

### 3️⃣ Установка зависимостей
```bash
pip install -r requirements.txt
```

Это установит:
- `aiogram` - фреймворк для Telegram ботов
- `SQLAlchemy` - ORM для работы с БД
- `asyncpg` - асинхронный драйвер PostgreSQL
- `redis` - клиент Redis
- `alembic` - управление миграциями БД
- `aiohttp` - асинхронный HTTP сервер
- `loguru` - логирование

### 4️⃣ Настройка переменных окружения
```bash
# # КОНФИГ: скопируй пример в рабочий файл
cp .env.example .env
```

**На Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

Отредактируй `.env` файл и заполни своими значениями:

```
# Получи токен у @BotFather в Telegram
BOT_TOKEN=YOUR_BOT_TOKEN_HERE

# Настрой подключение к PostgreSQL
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/casino_db

# Настрой подключение к Redis
REDIS_URL=redis://localhost:6379/0

# ID администраторов (твой Telegram ID)
ADMIN_IDS=YOUR_TELEGRAM_ID

# ID канала для публикации результатов
CHANNEL_ID=-100YOUR_CHANNEL_ID

# Токен Crypto Pay
CRYPTO_PAY_TOKEN=YOUR_CRYPTO_PAY_TOKEN

# Остальные параметры имеют хорошие дефолты
```

### 5️⃣ Подготовка базы данных PostgreSQL

**Создай новую БД (если её нет):**
```sql
CREATE DATABASE casino_db;
```

**В .env файле укажи правильный DATABASE_URL:**
```
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/casino_db
```

### 6️⃣ Подготовка Redis

Redis должен быть запущен и доступен по адресу из REDIS_URL.

**Проверь подключение к Redis:**
```bash
redis-cli ping
```

Должен вернуть `PONG`.

### 7️⃣ Запуск бота на локальной машине

**Первый запуск (создаст все таблицы):**
```bash
python -m bot.main
```

Должна видеть вывод логов:
```
✓ INFO | БД: Таблицы успешно созданы/проверены
✓ INFO | Redis подключен
✓ INFO | RTP конфигурация инициализирована
✓ INFO | Вебхук установлен: https://...
✓ SUCCESS | Бот полностью инициализирован
```

**Бот слушает на `http://0.0.0.0:8000`**

---

## 🚀 РАЗРАБОТКА И РАСШИРЕНИЕ

### Структура проекта:
```
bot/
  ├── __init__.py
  ├── main.py              # # Точка входа, ASGI приложение
  ├── config.py            # # Переменные окружения
  ├── database.py          # # Подключение PostgreSQL и Redis
  ├── models.py            # # Модели SQLAlchemy
  ├── keyboards.py         # # (будет) Inline клавиатуры
  ├── handlers/            # # Обработчики команд и событий
  ├── services/            # # Бизнес-логика (игры, платежи и т.д.)
  ├── middlewares/         # # (будет) Мидлвари (i18n, throttling и т.д.)
  ├── utils/               # # Утилиты (логирование, тексты и т.д.)
  └── locales/             # # (будет) Переводы (.po/.mo файлы)

alembic/                   # # Управление миграциями БД
requirements.txt           # # Зависимости
.env.example               # # Пример конфигурации
```

### Добавление новых обработчиков:

1. Создай функцию в `bot/handlers/your_handler.py`:
```python
from aiogram import Router, F
from aiogram.types import Message

router = Router()

@router.message(F.text == '/command')
async def handle_command(message: Message):
    await message.answer('Ответ бота')
```

2. Зарегистрируй роутер в `bot/main.py`:
```python
from bot.handlers import your_handler
# ...
dp.include_router(your_handler.router)
```

### Создание миграций БД:

```bash
# # МИГРАЦИИ: автогенерация миграции на основе изменений в models.py
alembic revision --autogenerate -m "Описание изменения"

# # МИГРАЦИИ: применение миграции
alembic upgrade head
```

---

## 🐛 ОТЛАДКА

### Включить отладку SQL запросов:
Измени в `bot/database.py`:
```python
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=True,  # # БД: вкл. вывод SQL запросов
    ...
)
```

### Подключиться к PostgreSQL напрямую:
```bash
psql -U postgres -d casino_db
```

### Проверить Redis:
```bash
redis-cli
> KEYS *
```

---

## 📦 ДЕПЛОЙ НА RAILWAY

1. Создай аккаунт на https://railway.app
2. Подключи GitHub репозиторий
3. Railway автоматически установит переменные окружения из файла конфигурации
4. Бот будет запущен командой из `railway.json`:
   ```bash
   python -m bot.main
   ```

---

## 📝 КОММЕНТИРОВАНИЕ И ПОИСК КОДА

Весь код комментируется с использованием хэштегов для быстрого поиска:

- `# ВАЖНО` - критически важные части
- `# БД` - всё, что касается БД и SQL
- `# КОНФИГ` - конфигурация и переменные окружения
- `# ПЛАТЕЖИ` - всё о платежах и балансе
- `# ИГРЫ` - игровая логика
- `# КАНАЛ` - публикация результатов
- `# АДМИН` - админ-панель
- `# ТЕКСТ` - текстовые сообщения бота
- `# ОСНОВНОЕ` - основная логика инициализации

Используй поиск в VS Code (Ctrl+F) для быстрого нахождения нужных частей.

---

## ❓ ЧАСТО ЗАДАВАЕМЫЕ ВОПРОСЫ

**Q: Ошибка `DATABASE_URL not found`**
A: Заполни `.env` файл и убедись, что PostgreSQL запущена и доступна.

**Q: Ошибка при подключении к Redis**
A: Убедись, что Redis запущен и доступен по адресу из REDIS_URL.

**Q: Как изменить текст сообщения бота?**
A: Используй Ctrl+F для поиска по комментарию `# ТЕКСТ`, найди нужное сообщение и отредактируй его.

---

## 🎯 СЛЕДУЮЩИЕ ЭТАПЫ РАЗРАБОТКИ

- **ЭТАП 2**: Клавиатуры, handlers и основной функционал
- **ЭТАП 3**: Платежная система (Crypto Pay, ручные переводы)
- **ЭТАП 4**: Игровая логика и RTP
- **ЭТАП 5**: Публикация результатов в канал
- **ЭТАП 6**: Реферальная система
- **ЭТАП 7**: VIP уровни и бонусы
- **ЭТАП 8**: Админ-панель
- **ЭТАП 9**: i18n (локализация)
- **ЭТАП 10**: Готовность к production деплою

---

**Успехов в разработке! 🚀**

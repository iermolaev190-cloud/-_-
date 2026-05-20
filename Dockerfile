# # DEPLOY: Dockerfile для запуска бота на Railway
FROM python:3.11-slim

# # DEPLOY: установка рабочей директории
WORKDIR /app

# # DEPLOY: установка системных зависимостей
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# # DEPLOY: копирование файла зависимостей
COPY requirements.txt .

# # DEPLOY: установка Python зависимостей
RUN pip install --no-cache-dir -r requirements.txt

# # DEPLOY: копирование всех файлов приложения
COPY . .

# # DEPLOY: слушаем на порту из переменной окружения PORT (Railway автоматически устанавливает)
EXPOSE 8000

# # DEPLOY: отключаем буферизацию вывода Python, чтобы логи сразу шли в Railway
ENV PYTHONUNBUFFERED=1
ENV PYTHONIOENCODING=utf-8

# # DEPLOY: запуск ASGI приложения через python
# Railway автоматически устанавливает переменную PORT, которую читает config.py
CMD ["python", "-u", "-m", "bot.main"]

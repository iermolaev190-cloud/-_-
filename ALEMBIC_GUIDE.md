# # МИГРАЦИИ: ИНСТРУКЦИИ ПО РАБОТЕ С ALEMBIC

## 📖 Что такое Alembic?
Alembic — это инструмент для управления версиями схемы БД SQLAlchemy.
Он позволяет отслеживать изменения в моделях и применять их к БД.

## 🚀 ПЕРВАЯ МИГРАЦИЯ

После создания/изменения моделей в `bot/models.py` создай первую миграцию:

### 1. Генерация миграции (автоматическое определение изменений)
```bash
# # МИГРАЦИИ: создать новую миграцию на основе изменений в models.py
alembic revision --autogenerate -m "Initial migration: create all tables"
```

Это создаст файл в `alembic/versions/` с именем вроде `001_initial_migration.py`.

### 2. Проверь содержимое миграции
Файл будет содержать `upgrade()` и `downgrade()` функции.
Проверь, что всё корректно, особенно для новых полей и таблиц.

### 3. Применение миграции к БД
```bash
# # МИГРАЦИИ: применить все ожидающие миграции
alembic upgrade head
```

Это выполнит все `upgrade()` функции и создаст/обновит таблицы в БД.

## 📝 ТИПИЧНЫЙ РАБОЧИЙ ПРОЦЕСС

### Сценарий: добавление нового поля в User
1. Измени модель в `bot/models.py`:
```python
class User(Base):
    # ... существующие поля ...
    new_field = Column(String, default='value')
```

2. Сгенерируй миграцию:
```bash
alembic revision --autogenerate -m "Add new_field to User table"
```

3. Применить её:
```bash
alembic upgrade head
```

4. Опубликуй изменения в git.

## ⚠️ ВАЖНО: Обработка миграций в production

На Railway при деплое миграции могут запуститься автоматически.
Убедись, что:
1. Миграция обратима (есть `downgrade()` функция)
2. Нет потери данных при миграции
3. `downgrade()` корректно откатывает изменения

## 🔍 ПОЛЕЗНЫЕ КОМАНДЫ

```bash
# # МИГРАЦИИ: показать текущую версию БД
alembic current

# # МИГРАЦИИ: показать все примененные миграции
alembic history

# # МИГРАЦИИ: откатить последнюю миграцию
alembic downgrade -1

# # МИГРАЦИИ: откатить всё до начального состояния
alembic downgrade base

# # МИГРАЦИИ: создать пустую миграцию (вручную заполнить upgrade/downgrade)
alembic revision -m "Custom migration"

# # МИГРАЦИИ: показать SQL запросы, которые будут выполнены (dry-run)
alembic upgrade head --sql
```

## 🛠️ РЕДАКТИРОВАНИЕ МИГРАЦИИ ВРУЧНУЮ

Если `alembic revision --autogenerate` что-то упустил, можешь отредактировать файл вручную:

```python
# alembic/versions/001_add_field.py

def upgrade() -> None:
    op.add_column('user', sa.Column('new_field', sa.String(), nullable=True))

def downgrade() -> None:
    op.drop_column('user', 'new_field')
```

## 🚨 ОШИБКИ И ИХ РЕШЕНИЕ

### Ошибка: "Target database is not up to date"
```bash
# # МИГРАЦИИ: синхронизировать текущее состояние
alembic stamp head
```

### Ошибка: "Cannot emit DDL within a transaction"
Проверь, что твоя миграция не заключена в транзакцию (это уже делает Alembic).

### Ошибка: Миграция не применилась
```bash
# # МИГРАЦИИ: проверить логи
alembic current
alembic history
```

## 🌐 МИГРАЦИИ НА RAILWAY

1. Убедись, что все миграции закоммичены в git
2. Railway автоматически запустит `alembic upgrade head` при деплое
3. Если что-то пошло не так, можешь откатить в Railway UI

---

**Полная документация Alembic:** https://alembic.sqlalchemy.org/

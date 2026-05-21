# КОНФИГ: загрузка переменных окружения и создание объекта Settings
import os
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())  # # КОНФИГ: подгружаем .env файл из корня проекта, если он существует


class Settings:
    """
    # КОНФИГ: класс Settings загружает всю конфигурацию из переменных окружения.
    Вызывает ValueError, если обязательная переменная отсутствует.
    """
    
    def __init__(self):
        # # КОНФИГ: токен Telegram бота (обязательно)
        self.BOT_TOKEN: str = self._get_required_env('BOT_TOKEN')
        
        # # БД: URL подключения к PostgreSQL, автоматически приводим к postgresql+asyncpg://
        self.DATABASE_URL: str = self._normalize_database_url(self._get_required_env('DATABASE_URL'))
        
        # # КОНФИГ: URL подключения к Redis (обязательно)
        self.REDIS_URL: str = self._get_required_env('REDIS_URL')
        
        # # АДМИН: список ID администраторов через запятую (обязательно)
        admin_ids_str = self._get_required_env('ADMIN_IDS')
        self.ADMIN_IDS: list[int] = [int(aid.strip()) for aid in admin_ids_str.split(',')]
        
        # # КОНФИГ: username бота Telegram (необязательно, используется для реферальных ссылок)
        self.BOT_USERNAME: str | None = os.getenv('BOT_USERNAME')
        
        # # КАНАЛ: ID канала для публикации результатов (обязательно)
        self.CHANNEL_ID: int = int(self._get_required_env('CHANNEL_ID'))
        
        # # ПЛАТЕЖИ: токен Crypto Pay API (обязательно)
        self.CRYPTO_PAY_TOKEN: str = self._get_required_env('CRYPTO_PAY_TOKEN')
        self.CRYPTO_BOT_TOKEN: str = os.getenv('CRYPTO_BOT_TOKEN', self.CRYPTO_PAY_TOKEN)
        
        # # КОНФИГ: режим отладки для разработки и тестирования
        self.DEBUG: bool = os.getenv('DEBUG', 'False').lower() in ('1', 'true', 'yes')

        # # КОНФИГ: стандартное значение RTP (Return To Player) для всех игр, по умолчанию 95.0
        self.RTP_DEFAULT: float = float(os.getenv('RTP_DEFAULT', '95.0'))
        
        # # КОНФИГ: порт для запуска вебхука, по умолчанию 8000
        self.PORT: int = int(os.getenv('PORT', '8000'))
        
        # # КОНФИГ: полный URL доменаRailway (для установки вебхука)
        self.WEBHOOK_DOMAIN: str = self._get_required_env('WEBHOOK_DOMAIN')
        self.WEBHOOK_PATH: str = '/webhook'
        self.WEBHOOK_URL: str = f'https://{self.WEBHOOK_DOMAIN}{self.WEBHOOK_PATH}'
    
    @staticmethod
    def _get_required_env(key: str) -> str:
        """
        # КОНФИГ: получить обязательную переменную окружения или бросить ошибку
        """
        value = os.getenv(key)
        if not value:
            raise ValueError(
                f'# КОНФИГ: Обязательная переменная окружения {key} не установлена. '
                f'Заполните .env файл.'
            )
        return value

    @staticmethod
    def _normalize_database_url(url: str) -> str:
        """
        # # КОНФИГ: приводим URL PostgreSQL к формату asyncpg.
        """
        if url.startswith('postgres://'):
            return url.replace('postgres://', 'postgresql+asyncpg://', 1)
        if url.startswith('postgresql://') and '+asyncpg' not in url:
            return url.replace('postgresql://', 'postgresql+asyncpg://', 1)
        return url

# # КОНФИГ: глобальный экземпляр Settings, создается при импорте модуля
settings = Settings()

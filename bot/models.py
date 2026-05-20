# МОДЕЛИ: определение всех таблиц в БД через SQLAlchemy ORM
import sys
print('🤖 MODELS: Импорт модуля models начался', file=sys.stderr, flush=True)

from datetime import datetime
from decimal import Decimal
from enum import Enum as PythonEnum

from sqlalchemy import (
    Column,
    Integer,
    BigInteger,
    String,
    Numeric,
    DateTime,
    Float,
    Enum,
    ForeignKey,
    func,
)
from sqlalchemy.orm import declarative_base, relationship

# # МОДЕЛИ: базовый класс для всех моделей
Base = declarative_base()


class PaymentStatus(PythonEnum):
    """# МОДЕЛИ: статусы платежа"""
    PENDING = 'pending'      # # МОДЕЛИ: ожидает подтверждения админом
    CONFIRMED = 'confirmed'  # # МОДЕЛИ: подтвержден, фишки начислены
    REJECTED = 'rejected'    # # МОДЕЛИ: отклонен


class GameResult(PythonEnum):
    """# МОДЕЛИ: результаты игры"""
    WIN = 'win'      # # МОДЕЛИ: выигрыш
    LOSE = 'lose'    # # МОДЕЛИ: проигрыш
    DRAW = 'draw'    # # МОДЕЛИ: ничья


class User(Base):
    """
    # МОДЕЛИ: основная таблица пользователей казино
    """
    __tablename__ = 'user'
    
    id = Column(Integer, primary_key=True)
    # # МОДЕЛИ: уникальный Telegram ID пользователя
    user_id = Column(BigInteger, unique=True, nullable=False, index=True)
    # # МОДЕЛИ: баланс фишек в казино (Decimal для точности денежных операций)
    balance = Column(Numeric(18, 2), default=Decimal('0.00'), nullable=False)
    # # МОДЕЛИ: VIP-уровень (0=обычный, 1=Silver, 2=Gold, 3=Platinum)
    vip_level = Column(Integer, default=0, nullable=False)
    # # МОДЕЛИ: уникальный реферальный код для приглашения друзей
    referral_code = Column(String(6), unique=True, nullable=False, index=True)
    # # МОДЕЛИ: ID пользователя, который пригласил этого (рефер)
    referred_by = Column(Integer, ForeignKey('user.id'), nullable=True)
    # # МОДЕЛИ: сумма всех пополнений для расчета VIP-уровня
    total_deposits = Column(Numeric(18, 2), default=Decimal('0.00'), nullable=False)
    # # МОДЕЛИ: дата регистрации пользователя
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    # # МОДЕЛИ: язык пользователя (ru или en)
    language = Column(String(2), default='ru', nullable=False)
    
    # # МОДЕЛИ: отношения для связи с другими таблицами
    payments = relationship('Payment', back_populates='user', foreign_keys='Payment.user_id')
    game_sessions = relationship('GameSession', back_populates='user')
    referral_rewards_as_referrer = relationship(
        'ReferralReward',
        back_populates='referrer',
        foreign_keys='ReferralReward.referrer_id'
    )
    referral_rewards_as_referred = relationship(
        'ReferralReward',
        back_populates='referred_user',
        foreign_keys='ReferralReward.referred_id'
    )


class Payment(Base):
    """
    # МОДЕЛИ: таблица для отслеживания пополнений баланса
    """
    __tablename__ = 'payment'
    
    id = Column(Integer, primary_key=True)
    # # МОДЕЛИ: ID пользователя, который пополнил баланс
    user_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    # # МОДЕЛИ: сумма пополнения
    amount = Column(Numeric(18, 2), nullable=False)
    # # МОДЕЛИ: валюта (USD, RUB, USDT и т.д.)
    currency = Column(String(10), nullable=False)
    # # МОДЕЛИ: статус платежа (pending, confirmed, rejected)
    status = Column(
        Enum(PaymentStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default='pending',
        nullable=False,
        index=True
    )
    # # МОДЕЛИ: file_id скриншота платежа (для ручного подтверждения)
    proof_image_id = Column(String, nullable=True)
    # # МОДЕЛИ: ID администратора, который подтвердил платеж
    admin_id = Column(Integer, ForeignKey('user.id'), nullable=True)
    # # МОДЕЛИ: дата создания платежа
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    # # МОДЕЛИ: дата подтверждения платежа
    confirmed_at = Column(DateTime, nullable=True)
    
    # # МОДЕЛИ: отношения для связи с таблицей User
    user = relationship('User', back_populates='payments', foreign_keys='Payment.user_id')


class PromoCode(Base):
    """
    # МОДЕЛИ: таблица промокодов для начисления бонусов пользователям
    """
    __tablename__ = 'promo_code'
    
    id = Column(Integer, primary_key=True)
    # # МОДЕЛИ: текст промокода (например, WELCOME100)
    code = Column(String(50), unique=True, nullable=False, index=True)
    # # МОДЕЛИ: сумма фишек, которая начисляется при использовании кода
    amount = Column(Numeric(18, 2), nullable=False)
    # # МОДЕЛИ: максимальное количество использований этого кода
    max_uses = Column(Integer, nullable=False)
    # # МОДЕЛИ: количество оставшихся использований
    uses_left = Column(Integer, nullable=False)
    # # МОДЕЛИ: ID администратора, который создал этот промокод
    created_by_admin = Column(Integer, ForeignKey('user.id'), nullable=True)
    # # МОДЕЛИ: дата создания промокода
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class ReferralReward(Base):
    """
    # МОДЕЛИ: таблица для отслеживания реферальных вознаграждений
    """
    __tablename__ = 'referral_reward'
    
    id = Column(Integer, primary_key=True)
    # # МОДЕЛИ: ID пользователя, пригласившего реферала
    referrer_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    # # МОДЕЛИ: ID пользователя, который был приглашен (реферал)
    referred_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    # # МОДЕЛИ: сумма вознаграждения, начисленная реферреру
    amount = Column(Numeric(18, 2), nullable=False)
    # # МОДЕЛИ: уровень реферала (1=прямой, 2=реферал реферала и т.д.)
    level = Column(Integer, nullable=False)
    # # МОДЕЛИ: дата начисления вознаграждения
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    
    # # МОДЕЛИ: отношения для связи с таблицей User
    referrer = relationship(
        'User',
        back_populates='referral_rewards_as_referrer',
        foreign_keys='ReferralReward.referrer_id'
    )
    referred_user = relationship(
        'User',
        back_populates='referral_rewards_as_referred',
        foreign_keys='ReferralReward.referred_id'
    )


class GameSession(Base):
    """
    # МОДЕЛИ: таблица для отслеживания всех игровых сессий
    """
    __tablename__ = 'game_session'
    
    id = Column(Integer, primary_key=True)
    # # МОДЕЛИ: ID пользователя, который играл
    user_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    # # МОДЕЛИ: тип игры (slots, darts, dice, blackjack и т.д.)
    game_type = Column(String(50), nullable=False, index=True)
    # # МОДЕЛИ: сумма ставки в фишках
    bet_amount = Column(Numeric(18, 2), nullable=False)
    # # МОДЕЛИ: результат игры (win, lose, draw)
    result = Column(
        Enum(GameResult, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=True,
        index=True
    )
    # # МОДЕЛИ: сумма выигрыша (если win) или потери (если lose)
    win_amount = Column(Numeric(18, 2), nullable=True)
    # # МОДЕЛИ: значение RTP, которое было применено при этой игре
    rtp_applied = Column(Float, nullable=True)
    # # МОДЕЛИ: дата и время игры
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    
    # # МОДЕЛИ: отношение для связи с таблицей User
    user = relationship('User', back_populates='game_sessions')


class RTPConfig(Base):
    """
    # МОДЕЛИ: таблица конфигурации RTP (Return To Player) для каждого типа игры
    """
    __tablename__ = 'rtp_config'
    
    id = Column(Integer, primary_key=True)
    # # МОДЕЛИ: тип игры, для которого настраивается RTP (slots, darts и т.д.)
    game_type = Column(String(50), unique=True, nullable=False, index=True)
    # # МОДЕЛИ: значение RTP (от 0.0 до 1.0, где 0.95 = 95% возврата для игроков)
    rtp = Column(Float, nullable=False)
    # # МОДЕЛИ: ID администратора, который последний раз изменял RTP
    updated_by_admin = Column(Integer, ForeignKey('user.id'), nullable=True)
    # # МОДЕЛИ: дата последнего обновления RTP
    updated_at = Column(DateTime, server_default=func.now(), nullable=False)

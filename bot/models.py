# МОДЕЛИ: определение всех таблиц в БД через SQLAlchemy ORM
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
    Boolean,
    Enum,
    ForeignKey,
    func,
    CheckConstraint,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class PaymentStatus(PythonEnum):
    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    REJECTED = 'rejected'


class GameResult(PythonEnum):
    WIN = 'win'
    LOSE = 'lose'
    DRAW = 'draw'


class User(Base):
    __tablename__ = 'user'
    __table_args__ = (
        CheckConstraint('balance >= 0', name='check_user_balance_positive'),
        CheckConstraint('total_deposits >= 0', name='check_user_total_deposits_positive'),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, nullable=False, index=True)
    balance = Column(Numeric(18, 2), default=Decimal('0.00'), nullable=False)
    vip_level = Column(Integer, default=0, nullable=False)
    referral_code = Column(String(6), unique=True, nullable=False, index=True)
    referrer_id = Column(Integer, ForeignKey('user.id'), nullable=True, index=True)
    total_deposits = Column(Numeric(18, 2), default=Decimal('0.00'), nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    language = Column(String(2), default='ru', nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)

    payments = relationship('Payment', back_populates='user', foreign_keys='Payment.user_id')
    game_sessions = relationship('GameSession', back_populates='user')
    referral_rewards_as_referrer = relationship(
        'ReferralReward',
        back_populates='referrer',
        foreign_keys='ReferralReward.referrer_id',
    )
    referral_rewards_as_referred = relationship(
        'ReferralReward',
        back_populates='referred_user',
        foreign_keys='ReferralReward.referred_id',
    )
    promo_code_activations = relationship(
        'UserPromoCode',
        back_populates='user',
        foreign_keys='UserPromoCode.user_id',
    )


class Payment(Base):
    __tablename__ = 'payment'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    amount = Column(Numeric(18, 2), nullable=False)
    currency = Column(String(10), nullable=False)
    invoice_id = Column(String, unique=True, nullable=True, index=True)
    status = Column(
        Enum(PaymentStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=PaymentStatus.PENDING.value,
        nullable=False,
        index=True,
    )
    proof_image_id = Column(String, nullable=True)
    admin_id = Column(Integer, ForeignKey('user.id'), nullable=True, index=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    confirmed_at = Column(DateTime, nullable=True)

    user = relationship('User', back_populates='payments', foreign_keys='Payment.user_id')


class RTPConfig(Base):
    __tablename__ = 'rtp_config'

    id = Column(Integer, primary_key=True)
    game_type = Column(String(50), unique=True, nullable=False, index=True)
    rtp = Column(Numeric(5, 2), nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)


class GameSession(Base):
    __tablename__ = 'game_session'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    game_type = Column(String(50), nullable=False, index=True)
    bet_amount = Column(Numeric(18, 2), nullable=False)
    result = Column(
        Enum(GameResult, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        nullable=True,
        index=True,
    )
    win_amount = Column(Numeric(18, 2), default=Decimal('0.00'), nullable=False)
    rtp_applied = Column(Numeric(5, 2), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)

    user = relationship('User', back_populates='game_sessions', foreign_keys=[user_id])


class PromoCode(Base):
    __tablename__ = 'promo_code'

    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False, index=True)
    amount = Column(Numeric(18, 2), nullable=False)
    max_uses = Column(Integer, nullable=False)
    uses_left = Column(Integer, nullable=False)
    created_by_admin = Column(Integer, ForeignKey('user.id'), nullable=True, index=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    activations = relationship(
        'UserPromoCode',
        back_populates='promo_code',
        foreign_keys='UserPromoCode.promo_id',
    )


class UserPromoCode(Base):
    __tablename__ = 'user_promo_code'
    __table_args__ = (
        UniqueConstraint('user_id', 'promo_id', name='uq_user_promo_code_user_promo'),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    promo_id = Column(Integer, ForeignKey('promo_code.id', ondelete='CASCADE'), nullable=False, index=True)
    activated_at = Column(DateTime, server_default=func.now(), nullable=False)

    user = relationship('User', back_populates='promo_code_activations', foreign_keys=[user_id])
    promo_code = relationship('PromoCode', back_populates='activations', foreign_keys=[promo_id])


class ReferralReward(Base):
    __tablename__ = 'referral_reward'

    id = Column(Integer, primary_key=True)
    referrer_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    referred_id = Column(Integer, ForeignKey('user.id'), nullable=False, index=True)
    amount = Column(Numeric(18, 2), nullable=False)
    level = Column(Integer, nullable=False)

    referrer = relationship('User', back_populates='referral_rewards_as_referrer', foreign_keys=[referrer_id])
    referred_user = relationship('User', back_populates='referral_rewards_as_referred', foreign_keys=[referred_id])

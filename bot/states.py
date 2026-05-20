# СОСТОЯНИЯ: FSM состояния для различных handler flow

from aiogram.fsm.state import StatesGroup, State


class GameState(StatesGroup):
    """
    # СОСТОЯНИЯ: FSM состояния для игрового процесса
    """
    # # СОСТОЯНИЯ: ожидание ввода суммы ставки
    waiting_bet = State()


class PaymentState(StatesGroup):
    """
    # СОСТОЯНИЯ: FSM состояния для обработки платежей (Crypto Pay, промокодов и ручного пополнения)
    """
    # # СОСТОЯНИЯ: ожидание ввода суммы пополнения через Crypto Pay
    waiting_crypto_amount = State()
    # # СОСТОЯНИЯ: ожидание ввода кода промокода
    waiting_promo_code = State()
    # # СОСТОЯНИЯ: ожидание ввода суммы для ручного пополнения
    waiting_manual_amount = State()

# ИГРЫ: обработчики для выбора игр, ставок и результатов
# ВАЖНО: все сообщения с результатами используют премиум-стиль (эмодзи, разделители, деньги в коде)

import html
import random
from decimal import Decimal, InvalidOperation
from loguru import logger

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.exceptions import TelegramAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.games_config import GAME_SHORT_NAME_TO_TYPE, GAME_SHORT_NAMES
from bot.keyboards import (
    get_games_menu,
    get_bet_amount_menu,
    get_game_result_menu,
)
from bot.models import GameSession
from bot.services.channel_service import publish_result
from bot.services.game_service import place_bet, resolve_bet, cancel_bet
from bot.states import GameState

games_router = Router()

# # ИГРЫ: карта эмодзи для каждого типа игры
GAME_EMOJI_MAP = {
    'slots': '🎰',
    'dice': '🎲',
    'darts': '🎯',
    'blackjack': '🃏',
}


def _require_session(kwargs: dict) -> AsyncSession:
    session = kwargs.get('session')
    if session is None:
        raise RuntimeError('# ИГРЫ: AsyncSession отсутствует в kwargs. Проверьте middleware.')
    return session


@games_router.callback_query(F.data == 'games')
async def handle_games_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # ИГРЫ: показать список доступных игр
    """
    try:
        games_text = _(
            'games_menu_header'
        ) or (
            '🎮 <b>Выбери игру</b>\n'
            '<code>──────────────────</code>\n\n'
            'Выбери одну из доступных игр и начни играть!'
        )

        await query.message.edit_text(
            games_text,
            parse_mode='HTML',
            reply_markup=get_games_menu(_)
        )
        await query.answer()
        logger.info(f'# ИГРЫ: Меню игр для {query.from_user.id}')

    except TelegramAPIError as e:
        logger.error(f'# ИГРЫ: Telegram API ошибка меню игр: {e}')
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка меню игр: {e}')


@games_router.callback_query(F.data.startswith('select_game:'))
async def handle_select_game(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ИГРЫ: выбор игры → запрос суммы ставки
    """
    user_id = query.from_user.id

    try:
        data = query.data.split(':')
        if len(data) != 2:
            await query.answer(_('error_invalid_game') or '❌ Ошибка выбора', show_alert=True)
            return

        game_type = data[1]
        if game_type not in GAME_SHORT_NAMES:
            await query.answer(_('error_unknown_game') or '❌ Неизвестная игра', show_alert=True)
            return

        await state.set_state(GameState.waiting_bet)
        await state.update_data(game_type=game_type)

        game_emoji = GAME_EMOJI_MAP.get(game_type, '🎮')
        bet_text = _(
            'bet_request'
        ) or (
            f'{game_emoji} <b>Выбери сумму ставки</b>\n'
            '<code>──────────────────</code>\n\n'
            'Минимум: <code>$1.00</code>\n'
            'Максимум: <code>$10,000.00</code>\n\n'
            '<code>──────────────────</code>'
        )

        await query.message.edit_text(
            bet_text,
            parse_mode='HTML',
            reply_markup=get_bet_amount_menu(_)
        )
        await query.answer()
        logger.info(f'# ИГРЫ: {user_id} выбрал игру {game_type}')

    except TelegramAPIError as e:
        logger.error(f'# ИГРЫ: Telegram API ошибка выбора игры {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка выбора игры {user_id}: {e}')
        await query.answer(_('error_occurred') or '❌ Ошибка', show_alert=True)


@games_router.callback_query(F.data.startswith('bet_amount:'))
async def handle_bet_amount(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ИГРЫ: выбор суммы ставки через кнопку
    """
    user_id = query.from_user.id
    session = _require_session(kwargs)

    try:
        amount_str = query.data.split(':')[1]
        bet_amount = Decimal(amount_str).quantize(Decimal('0.01'))

        await state.update_data(bet_amount=bet_amount)

        data = await state.get_data()
        game_type = data.get('game_type')
        if not game_type:
            await query.answer(_('error_game_not_selected') or '❌ Ошибка - игра не выбрана', show_alert=True)
            await state.clear()
            return

        placement_result = await place_bet(session, user_id, game_type, bet_amount)
        if not placement_result.get('success'):
            await query.answer(
                f"❌ {_(placement_result.get('error')) or placement_result.get('error', 'Ошибка ставки')}",
                show_alert=True,
            )
            await state.clear()
            return

        game_session_id = placement_result['session_id']
        game_short_name = GAME_SHORT_NAME_TO_TYPE.get(game_type, game_type)

        try:
            await query.message.delete()
            await query.bot.send_game(
                user_id,
                game_short_name=game_short_name,
            )
            logger.info(f'# ИГРЫ: Отправлена игра {game_type} пользователю {user_id} сессия {game_session_id}')
        except Exception as game_error:
            logger.error(f'# ИГРЫ: Ошибка отправки игры {user_id}: {game_error}')
            await cancel_bet(session, game_session_id)
            await query.answer(_('error_game_start') or '❌ Ошибка при загрузке игры', show_alert=True)
            await state.clear()
            return

        await query.answer()

    except (ValueError, InvalidOperation):
        logger.error(f'# ИГРЫ: Неверная сумма ставки {query.data}')
        await query.answer(_('error_invalid_amount') or '❌ Неверная сумма', show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# ИГРЫ: Telegram API ошибка ставки {user_id}: {e}')
        await query.answer(_('error_occurred') or '❌ Ошибка', show_alert=True)
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка ставки {user_id}: {e}')
        await query.answer(_('error_occurred') or '❌ Ошибка', show_alert=True)
        await state.clear()


@games_router.message(GameState.waiting_bet)
async def handle_bet_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # ИГРЫ: ввод пользовательской суммы ставки через сообщение
    """
    user_id = message.from_user.id
    session = _require_session(kwargs)

    try:
        bet_text = message.text.strip()
        try:
            bet_amount = Decimal(bet_text.replace('$', '').replace(',', '').strip()).quantize(Decimal('0.01'))
        except (ValueError, InvalidOperation):
            await message.answer(_('error_invalid_amount_text') or '❌ Введи число (например: 10 или 50.50)', parse_mode='HTML')
            return

        if bet_amount < Decimal('1.00') or bet_amount > Decimal('10000.00'):
            await message.answer(
                _('error_amount_range') or '❌ Сумма должна быть от <code>$1.00</code> до <code>$10,000.00</code>',
                parse_mode='HTML',
            )
            return

        data = await state.get_data()
        game_type = data.get('game_type')
        if not game_type:
            await message.answer(_('error_game_not_selected') or '❌ Ошибка - игра не выбрана', parse_mode='HTML')
            await state.clear()
            return

        placement_result = await place_bet(session, user_id, game_type, bet_amount)
        if not placement_result.get('success'):
            await message.answer(
                f"❌ {_(placement_result.get('error')) or placement_result.get('error', 'Ошибка ставки')}",
                parse_mode='HTML',
            )
            await state.clear()
            return

        game_session_id = placement_result['session_id']
        game_short_name = GAME_SHORT_NAME_TO_TYPE.get(game_type, game_type)

        try:
            await message.bot.send_game(
                user_id,
                game_short_name=game_short_name,
            )
            logger.info(f'# ИГРЫ: Отправлена игра {game_type} пользователю {user_id} сессия {game_session_id}')
        except Exception as game_error:
            logger.error(f'# ИГРЫ: Ошибка отправки игры {user_id}: {game_error}')
            await cancel_bet(session, game_session_id)
            await message.answer(_('error_game_start') or '❌ Ошибка при загрузке игры', parse_mode='HTML')
            await state.clear()
            return

        await state.clear()

    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка ввода ставки {user_id}: {e}')
        await message.answer(_('error_occurred') or '❌ Ошибка при обработке ставки', parse_mode='HTML')


@games_router.callback_query(F.data.startswith('game_over:'))
async def handle_game_result(query: CallbackQuery, _: callable, **kwargs):
    """
    # ИГРЫ: обработка результата игры от Telegram
    """
    user_id = query.from_user.id
    session = _require_session(kwargs)

    try:
        data = query.data.split(':')
        if len(data) != 2:
            await query.answer(_('error_invalid_game') or '❌ Ошибка результата', show_alert=True)
            return

        game_session_id = int(data[1])
        resolve_result = await resolve_bet(session, game_session_id)
        if not resolve_result.get('success'):
            logger.error(f"# ИГРЫ: Ошибка разрешения ставки {game_session_id}: {resolve_result.get('error')}")
            await query.answer(_('error_game_result') or '❌ Ошибка при обработке результата', show_alert=True)
            return

        game_session = resolve_result['game_session']
        win_amount = resolve_result['win_amount']
        user_balance = resolve_result['balance']
        game_result = game_session.result.value if hasattr(game_session.result, 'value') else str(game_session.result)

        game_name = GAME_SHORT_NAMES.get(game_session.game_type, game_session.game_type)
        game_emoji = GAME_EMOJI_MAP.get(game_session.game_type, '🎮')

        bet_fmt = f'<code>${game_session.bet_amount:,.2f}</code>'
        win_fmt = f'<code>${win_amount:,.2f}</code>'
        balance_fmt = f'<code>${user_balance:,.2f}</code>'

        result_label = {
            'win': _('result_win') or 'ВЫИГРЫШ',
            'lose': _('result_lose') or 'ПРОИГРЫШ',
            'draw': _('result_draw') or 'НИЧЬЯ',
        }.get(game_result, _('result_unknown') or 'РЕЗУЛЬТАТ')
        result_emoji = {
            'win': '🏆',
            'lose': '📉',
            'draw': '🤝',
        }.get(game_result, '❓')

        result_message = (
            f'{result_emoji} <b>{result_label}</b>\n'
            '<code>──────────────────</code>\n\n'
            f'{game_emoji} <b>Игра:</b> {html.escape(game_name)}\n'
            f'💵 <b>Ставка:</b> {bet_fmt}\n'
            f'🎁 <b>Выигрыш:</b> {win_fmt}\n'
            f'💰 <b>Баланс:</b> {balance_fmt}\n\n'
            '<code>──────────────────</code>'
        )

        try:
            from bot.database import async_session

            async with async_session() as db_session:
                await publish_result(
                    query.bot,
                    db_session,
                    game_session,
                )
        except Exception as publish_error:
            logger.warning(f'# ИГРЫ: Не удалось опубликовать результат в канал: {publish_error}')

        await query.message.edit_text(
            result_message,
            parse_mode='HTML',
            reply_markup=get_game_result_menu(_),
        )
        await query.answer()
        logger.info(f'# ИГРЫ: Результат {game_result} для {user_id} выигрыш {win_amount}')

    except ValueError:
        await query.answer(_('error_invalid_game') or '❌ Неверный идентификатор игры', show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# ИГРЫ: Telegram API ошибка результата {user_id}: {e}')
        await query.answer(_('error_occurred') or '❌ Ошибка при обновлении', show_alert=True)
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка результата игры {user_id}: {e}')
        await query.answer(_('error_occurred') or '❌ Ошибка', show_alert=True)

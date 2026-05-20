# ИГРЫ: обработчики для выбора игр, ставок и результатов
# ВАЖНО: все сообщения с результатами используют премиум-стиль (эмодзи, разделители, деньги в коде)

import asyncio
from decimal import Decimal, InvalidOperation
from loguru import logger

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import select

from bot.games_config import GAME_SHORT_NAME_TO_TYPE, GAME_SHORT_NAMES
from bot.keyboards import (
    get_games_menu,
    get_bet_amount_menu,
    get_game_result_menu,
    get_back_button,
)
from bot.models import User, GameSession
from bot.database import get_async_session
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


@games_router.callback_query(F.data == 'games')
async def handle_games_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # ИГРЫ: показать список доступных игр
    """
    try:
        games_text = (
            f'🎮 <b>Выбери игру</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Выбери одну из доступных игр и начни играть!'
        )
        
        await query.message.edit_text(
            games_text,
            parse_mode='HTML',
            reply_markup=get_games_menu(_)
        )
        await query.answer()
        logger.info(f'# ИГРЫ: Меню игр {query.from_user.id}')
        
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
        if len(data) < 2:
            await query.answer('❌ Ошибка выбора', show_alert=True)
            return
        
        game_type = data[1]
        if game_type not in GAME_SHORT_NAMES.values():
            await query.answer('❌ Неизвестная игра', show_alert=True)
            return
        
        # # ИГРЫ: сохраняем тип игры и устанавливаем FSM
        await state.set_state(GameState.waiting_bet)
        await state.update_data(game_type=game_type)
        
        game_emoji = GAME_EMOJI_MAP.get(game_type, '🎮')
        bet_text = (
            f'{game_emoji} <b>Выбери сумму ставки</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Минимум: <code>$1.00</code>\n'
            f'Максимум: <code>$10,000.00</code>\n\n'
            f'<code>──────────────────</code>'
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
        await query.answer('❌ Ошибка', show_alert=True)


@games_router.callback_query(F.data.startswith('bet_amount:'))
async def handle_bet_amount(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ИГРЫ: выбор суммы ставки через кнопку
    """
    user_id = query.from_user.id
    
    try:
        amount_str = query.data.split(':')[1]
        bet_amount = Decimal(amount_str)
        
        await state.update_data(bet_amount=bet_amount)
        
        # # ИГРЫ: начинаем игру
        data = await state.get_data()
        game_type = data.get('game_type')
        
        if not game_type:
            await query.answer('❌ Ошибка - игра не выбрана', show_alert=True)
            await state.clear()
            return
        
        # # ИГРЫ: размещаем ставку в БД
        placement_result = await place_bet(user_id, game_type, bet_amount)
        
        if not placement_result.get('success'):
            await query.answer(
                f"❌ {placement_result.get('error', 'Ошибка ставки')}",
                show_alert=True
            )
            await state.clear()
            return
        
        # # ИГРЫ: отправляем игру через Telegram Gaming Platform
        game_session_id = placement_result.get('session_id')
        game_short_name = GAME_SHORT_NAME_TO_TYPE.get(game_type, game_type)
        
        try:
            await query.message.delete()
            await query.bot.send_game(
                user_id,
                game_short_name=game_short_name
            )
            logger.info(f'# ИГРЫ: Отправлена игра {game_type} {user_id} сессия {game_session_id}')
        except Exception as game_error:
            logger.error(f'# ИГРЫ: Ошибка отправки игры {user_id}: {game_error}')
            
            # # ИГРЫ: отменяем ставку если не получилось отправить игру
            await cancel_bet(game_session_id)
            await query.answer('❌ Ошибка при загрузке игры', show_alert=True)
            await state.clear()
        
        await query.answer()
        
    except (ValueError, InvalidOperation):
        logger.error(f'# ИГРЫ: Неверная сумма ставки {query.data}')
        await query.answer('❌ Неверная сумма', show_alert=True)
    except TelegramAPIError as e:
        logger.error(f'# ИГРЫ: Telegram API ошибка ставки {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка ставки {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)
        await state.clear()


@games_router.message(GameState.waiting_bet)
async def handle_bet_input(message: Message, state: FSMContext, _: callable, **kwargs):
    """
    # ИГРЫ: ввод пользовательской суммы ставки через сообщение
    """
    user_id = message.from_user.id
    
    try:
        bet_text = message.text.strip()
        
        # # ИГРЫ: парсим сумму (удаляем $, запятые)
        try:
            bet_amount = Decimal(bet_text.replace('$', '').replace(',', '').strip())
        except (ValueError, InvalidOperation):
            await message.answer('❌ Введи число (например: 10 или 50.50)', parse_mode='HTML')
            return
        
        if bet_amount < Decimal('1.00') or bet_amount > Decimal('10000.00'):
            await message.answer(
                f'❌ Сумма должна быть от <code>$1.00</code> до <code>$10,000.00</code>',
                parse_mode='HTML'
            )
            return
        
        # # ИГРЫ: получаем тип игры из контекста
        data = await state.get_data()
        game_type = data.get('game_type')
        
        if not game_type:
            await message.answer('❌ Ошибка - игра не выбрана', parse_mode='HTML')
            await state.clear()
            return
        
        # # ИГРЫ: размещаем ставку
        placement_result = await place_bet(user_id, game_type, bet_amount)
        
        if not placement_result.get('success'):
            error_text = placement_result.get('error', 'Ошибка ставки')
            await message.answer(f'❌ {error_text}', parse_mode='HTML')
            await state.clear()
            return
        
        # # ИГРЫ: отправляем игру
        game_session_id = placement_result.get('session_id')
        game_short_name = GAME_SHORT_NAME_TO_TYPE.get(game_type, game_type)
        
        try:
            await message.bot.send_game(
                user_id,
                game_short_name=game_short_name
            )
            logger.info(f'# ИГРЫ: Отправлена игра {game_type} {user_id} сессия {game_session_id}')
        except Exception as game_error:
            logger.error(f'# ИГРЫ: Ошибка отправки игры {user_id}: {game_error}')
            await cancel_bet(game_session_id)
            await message.answer('❌ Ошибка при загрузке игры', parse_mode='HTML')
            await state.clear()
            return
        
        await state.clear()
        
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка ввода ставки {user_id}: {e}')
        await message.answer('❌ Ошибка при обработке ставки', parse_mode='HTML')


@games_router.callback_query(F.data.startswith('game_over:'))
async def handle_game_result(query: CallbackQuery, _: callable, **kwargs):
    """
    # ИГРЫ: обработка результата игры от Telegram Gaming Platform
    """
    user_id = query.from_user.id
    
    try:
        # # ИГРЫ: получаем последнюю сессию игрока
        async for session in get_async_session():
            stmt = select(GameSession).where(GameSession.user_id == user_id).order_by(GameSession.id.desc())
            result = await session.execute(stmt)
            game_session = result.scalars().first()
            
            if not game_session:
                await query.answer('❌ Игра не найдена', show_alert=True)
                return
            
            # # ИГРЫ: разрешаем ставку (вычисляем итоговый результат и выигрыш)
            resolve_result = await resolve_bet(game_session.id)
            
            if not resolve_result.get('success'):
                logger.error(f'# ИГРЫ: Ошибка разрешения ставки {game_session.id}: {resolve_result.get("error")}')
                await query.answer('❌ Ошибка при обработке результата', show_alert=True)
                return
            
            game_result = resolve_result.get('result')  # 'win' или 'lose' или 'draw'
            win_amount = resolve_result.get('win_amount', Decimal('0.00'))
            user_balance = resolve_result.get('balance', Decimal('0.00'))
            
            # # ТЕКСТ: строим красивый результат
            result_emoji = {
                'win': '🏆',
                'lose': '📉',
                'draw': '🤝',
            }.get(game_result, '❓')
            
            result_text = {
                'win': 'ВЫИГРЫШ',
                'lose': 'ПРОИГРЫШ',
                'draw': 'НИЧЬЯ',
            }.get(game_result, 'РЕЗУЛЬТАТ')
            
            game_name = GAME_SHORT_NAMES.get(game_session.game_type, game_session.game_type)
            game_emoji = GAME_EMOJI_MAP.get(game_session.game_type, '🎮')
            
            bet_fmt = f'<code>${game_session.bet_amount:,.2f}</code>'
            win_fmt = f'<code>${win_amount:,.2f}</code>' if win_amount > 0 else '<code>$0.00</code>'
            balance_fmt = f'<code>${user_balance:,.2f}</code>'
            
            result_message = (
                f'{result_emoji} <b>{result_text}</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'{game_emoji} <b>Игра:</b> {game_name}\n'
                f'💵 <b>Ставка:</b> {bet_fmt}\n'
                f'🎁 <b>Выигрыш:</b> {win_fmt}\n'
                f'💰 <b>Баланс:</b> {balance_fmt}\n\n'
                f'<code>──────────────────</code>'
            )
            
            # # КАНАЛЫ: публикуем результат в канал если настроен
            try:
                await publish_result(
                    query.bot,
                    user_id,
                    game_session.game_type,
                    game_session.bet_amount,
                    win_amount,
                    game_result
                )
            except Exception as publish_error:
                logger.warning(f'# ИГРЫ: Не удалось опубликовать результат в канал: {publish_error}')
            
            await query.message.edit_text(
                result_message,
                parse_mode='HTML',
                reply_markup=get_game_result_menu(_)
            )
            await query.answer()
            logger.info(f'# ИГРЫ: Результат {game_result} {user_id} выигрыш {win_amount}')
            
    except TelegramAPIError as e:
        logger.error(f'# ИГРЫ: Telegram API ошибка результата {user_id}: {e}')
        await query.answer('❌ Ошибка при обновлении', show_alert=True)
    except Exception as e:
        logger.error(f'# ИГРЫ: Ошибка результата игры {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)

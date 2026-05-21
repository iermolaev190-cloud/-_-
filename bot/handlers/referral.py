# РЕФЕРАЛЫ: обработчики реферальной программы с статистикой и ссылками
# ВАЖНО: все текстовые сообщения локализированы через параметр _

import asyncio
from decimal import Decimal
from loguru import logger

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import select, func

from bot.config import settings
from bot.models import User, ReferralReward
from bot.keyboards import (
    get_referral_menu,
    get_main_menu,
    get_back_button,
)
from bot.services.referral_service import get_referral_stats

referral_router = Router()


@referral_router.callback_query(F.data == 'referral')
async def handle_referral_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # РЕФЕРАЛЫ: главное меню реферальной программы
    """
    user_id = query.from_user.id
    
    try:
        referral_text = (
            f'👥 <b>Реферальная программа</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Приглашай друзей и получай награды!\n\n'
            f'💰 <b>Награды по уровням:</b>\n'
            f'🥇 Уровень 1: 5%\n'
            f'🥈 Уровень 2: 3%\n'
            f'🥉 Уровень 3: 2%\n'
            f'Уровень 4: 1%\n'
            f'Уровень 5: 0.5%'
        )
        
        await query.message.edit_text(
            referral_text,
            parse_mode='HTML',
            reply_markup=get_referral_menu(_)
        )
        await query.answer()
        logger.info(f'# РЕФЕРАЛЫ: Показано меню рефералов {user_id}')
        
    except TelegramAPIError as e:
        logger.error(f'# РЕФЕРАЛЫ: Telegram API ошибка меню {user_id}: {e}')
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка меню {user_id}: {e}')


@referral_router.callback_query(F.data == 'referral:stats')
async def handle_referral_stats(query: CallbackQuery, _: callable, **kwargs):
    """
    # РЕФЕРАЛЫ: статистика реферальной программы пользователя
    """
    user_id = query.from_user.id
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            # # РЕФЕРАЛЫ: получаем данные пользователя
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user:
                await query.answer('❌ Пользователь не найден', show_alert=True)
                return
            
            # # РЕФЕРАЛЫ: подсчитываем рефералов по уровням
            level_stats = {}
            for level in range(1, 6):
                count_stmt = select(func.count(ReferralReward.id)).where(
                    (ReferralReward.referrer_id == user.id) & (ReferralReward.level == level)
                )
                count_result = await session.execute(count_stmt)
                count = count_result.scalar() or 0
                
                # # РЕФЕРАЛЫ: подсчитываем заработки по уровню
                earn_stmt = select(func.sum(ReferralReward.amount)).where(
                    (ReferralReward.referrer_id == user.id) & (ReferralReward.level == level)
                )
                earn_result = await session.execute(earn_stmt)
                earn = earn_result.scalar() or Decimal('0.00')
                
                level_stats[level] = {'count': count, 'earn': earn}
            
            # # РЕФЕРАЛЫ: общие статистики
            total_referrals = sum(s['count'] for s in level_stats.values())
            total_earnings = sum(s['earn'] for s in level_stats.values())
            
            # # ТЕКСТ: форматируем статистику
            total_earnings_fmt = f'<code>${total_earnings:,.2f}</code>'
            
            stats_text = (
                f'👥 <b>Статистика рефералов</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'💰 <b>Всего заработано:</b> {total_earnings_fmt}\n'
                f'👥 <b>Всего рефералов:</b> <code>({total_referrals})</code>\n\n'
                f'<code>──────────────────</code>\n\n'
                f'<b>По уровням:</b>\n'
            )
            
            level_names = ['', '🥇 Уровень 1', '🥈 Уровень 2', '🥉 Уровень 3', 'Уровень 4', 'Уровень 5']
            
            for level in range(1, 6):
                if level in level_stats:
                    ls = level_stats[level]
                    count = ls['count']
                    earn = ls['earn']
                    earn_fmt = f'<code>${earn:,.2f}</code>'
                    stats_text += f'\n{level_names[level]}: <code>({count})</code> {earn_fmt}'
            
            await query.message.edit_text(
                stats_text,
                parse_mode='HTML',
                reply_markup=get_referral_menu(_)
            )
            await query.answer()
            logger.info(f'# РЕФЕРАЛЫ: Показана статистика {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# РЕФЕРАЛЫ: Telegram API ошибка статистики {user_id}: {e}')
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка статистики {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@referral_router.callback_query(F.data == 'referral:invite')
async def handle_referral_invite(query: CallbackQuery, _: callable, **kwargs):
    """
    # РЕФЕРАЛЫ: показ реферальной ссылки и инструкций
    """
    user_id = query.from_user.id
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user or not user.referral_code:
                await query.answer('❌ Ошибка при загрузке ссылки', show_alert=True)
                return
            
            # # РЕФЕРАЛЫ: строим реферальную ссылку
            bot_username = settings.BOT_USERNAME or 'your_bot_username'
            referral_link = f'https://t.me/{bot_username}?start={user.referral_code}'
            
            # # ТЕКСТ: инструкции по приглашению
            invite_text = (
                f'📤 <b>Пригласить друзей</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'Твоя реферальная ссылка:\n'
                f'<code>{referral_link}</code>\n\n'
                f'<code>──────────────────</code>\n\n'
                f'Как это работает:\n'
                f'1️⃣ Поделись ссылкой с друзьями\n'
                f'2️⃣ Друзья регистрируются по ссылке\n'
                f'3️⃣ Ты получаешь 5% от их первого депозита\n'
                f'4️⃣ И до 5% от их будущих платежей\n\n'
                f'<code>──────────────────</code>\n\n'
                f'Нажми кнопку ниже, чтобы скопировать ссылку'
            )
            
            await query.message.edit_text(
                invite_text,
                parse_mode='HTML',
                reply_markup=get_referral_menu(_)
            )
            await query.answer()
            logger.info(f'# РЕФЕРАЛЫ: Показана ссылка {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# РЕФЕРАЛЫ: Telegram API ошибка приглашения {user_id}: {e}')
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка приглашения {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@referral_router.callback_query(F.data == 'referral:copy')
async def handle_referral_copy(query: CallbackQuery, _: callable, **kwargs):
    """
    # РЕФЕРАЛЫ: копирование реферальной ссылки в буфер обмена
    """
    user_id = query.from_user.id
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user or not user.referral_code:
                await query.answer('❌ Ошибка', show_alert=True)
                return
            
            # # РЕФЕРАЛЫ: строим ссылку
            bot_username = settings.BOT_USERNAME or 'your_bot_username'
            referral_link = f'https://t.me/{bot_username}?start={user.referral_code}'
            
            # # ТЕКСТ: отправляем ссылку в отдельном сообщении (Telegram скопирует автоматически)
            copy_text = (
                f'🔗 <b>Твоя реферальная ссылка:</b>\n\n'
                f'<code>{referral_link}</code>\n\n'
                f'Скопируй и поделись с друзьями!'
            )
            
            await query.message.answer(copy_text, parse_mode='HTML', reply_markup=get_main_menu(_))
            await query.answer()
            logger.info(f'# РЕФЕРАЛЫ: Ссылка скопирована {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# РЕФЕРАЛЫ: Telegram API ошибка копирования {user_id}: {e}')
    except Exception as e:
        logger.error(f'# РЕФЕРАЛЫ: Ошибка копирования {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)

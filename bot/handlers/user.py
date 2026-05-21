# ОБРАБОТЧИКИ: основные команды (/start, /profile, /language), главное меню
# ВАЖНО: все текстовые сообщения локализированы через параметр _

import html
from decimal import Decimal
import secrets

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.exceptions import TelegramAPIError
from loguru import logger
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from bot.models import User, GameSession
from bot.keyboards import (
    get_main_menu,
    get_language_menu,
    get_profile_menu,
    get_deposit_menu,
    get_games_menu,
    get_referral_menu,
)
from bot.config import settings
from bot.services.referral_service import get_referral_stats
from bot.services.vip_service import calculate_vip_level, get_vip_name, get_vip_progress

user_router = Router()


def _generate_referral_code() -> str:
    """
    # ОБРАБОТЧИКИ: генерирует 6-символьный реферальный код
    """
    alphabet = 'abcdefghijklmnopqrstuvwxyz0123456789'
    code = ''.join(secrets.choice(alphabet) for _ in range(6))
    return code


async def _create_user(user_id: int, referrer_id: int | None = None, language: str = 'ru') -> User:
    """
    # ОБРАБОТЧИКИ: создание нового пользователя в базе
    """
    max_attempts = 10
    for attempt in range(max_attempts):
        try:
            referral_code = _generate_referral_code()
            new_user = User(
                user_id=user_id,
                balance=Decimal('0.00'),
                total_deposits=Decimal('0.00'),
                referral_code=referral_code,
                referrer_id=referrer_id,
                language=language,
            )
            
            from bot.database import async_session
            async with async_session() as session:
                session.add(new_user)
                await session.commit()
                logger.info(f'# ОБРАБОТЧИКИ: Создан пользователь {user_id} с кодом {referral_code}')
                return new_user

        except IntegrityError:
            if attempt == max_attempts - 1:
                logger.error(f'# ОБРАБОТЧИКИ: Не создан пользователь {user_id} после {max_attempts} попыток')
                raise


async def _get_or_create_user(user_id: int, referrer_id: int | None = None, language: str = 'ru') -> User:
    """
    # ОБРАБОТЧИКИ: получить или создать пользователя
    """
    from bot.database import async_session
    async with async_session() as session:
        stmt = select(User).where(User.user_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            return user
    
    return await _create_user(user_id, referrer_id, language)


@user_router.message(Command('start'))
async def handle_start(message: Message, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: /start – регистрация и приветствие
    """
    user_id = message.from_user.id
    args = message.text.split()
    referrer_id = None
    
    if len(args) > 1 and args[1].strip():
        ref_code = args[1].strip()
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.referral_code == ref_code)
            result = await session.execute(stmt)
            referrer = result.scalar_one_or_none()
            if referrer:
                referrer_id = referrer.id
    
    try:
        user = await _get_or_create_user(user_id, referrer_id, language='ru')
        
        vip_level = calculate_vip_level(user.total_deposits)
        vip_name = _('vip_' + get_vip_name(vip_level).lower()) or get_vip_name(vip_level)
        balance_fmt = f'<code>${user.balance:,.2f}</code>'
        
        welcome_text = (
            f'🎰 <b>Добро пожаловать в HIT Casino!</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'👤 <b>Ваш ID:</b> <code>{user_id}</code>\n'
            f'💰 <b>Баланс:</b> {balance_fmt}\n'
            f'⭐ <b>VIP:</b> {vip_name}\n\n'
            f'<code>──────────────────</code>\n\n'
            f'Здесь вы сможете:\n'
            f'🎮 Играть в азартные игры\n'
            f'💰 Пополнить баланс\n'
            f'🎁 Получать бонусы через рефералов\n'
            f'🌍 Выбрать язык'
        )
        
        await message.answer(
            welcome_text,
            parse_mode='HTML',
            reply_markup=get_main_menu(_)
        )
        logger.info(f'# ОБРАБОТЧИКИ: Пользователь {user_id} завершил /start')
        
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка /start {user_id}: {e}')
        await message.answer('❌ Ошибка при инициализации', parse_mode='HTML')


@user_router.callback_query(F.data == 'profile')
async def handle_profile(query: CallbackQuery, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: профиль пользователя со статистикой
    """
    user_id = query.from_user.id
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user:
                await query.answer(_('error_user_not_found') or '❌ Пользователь не найден', show_alert=True)
                return
            
            # # БАЛАНС: форматируем с разделителем тысяч
            balance_fmt = f'<code>${user.balance:,.2f}</code>'
            total_deposits_fmt = f'<code>${user.total_deposits:,.2f}</code>'
            
            # # ВИП: уровень и прогресс
            vip_level = calculate_vip_level(user.total_deposits)
            vip_name = _('vip_' + get_vip_name(vip_level).lower()) or get_vip_name(vip_level)
            _, vip_progress = get_vip_progress(user.total_deposits)
            vip_progress_fmt = f'<code>${vip_progress:,.2f}</code>'
            
            # # СТАТИСТИКА: игры и рефералы
            win_stmt = select(func.count(GameSession.id)).where(
                (GameSession.user_id == user.id) & (GameSession.result == 'win')
            )
            loss_stmt = select(func.count(GameSession.id)).where(
                (GameSession.user_id == user.id) & (GameSession.result == 'lose')
            )
            win_result = await session.execute(win_stmt)
            loss_result = await session.execute(loss_stmt)
            wins = win_result.scalar() or 0
            losses = loss_result.scalar() or 0
            total_games = wins + losses
            
            ref_count_stmt = select(func.count(User.id)).where(User.referrer_id == user.id)
            ref_count_result = await session.execute(ref_count_stmt)
            ref_count = ref_count_result.scalar() or 0
            
            try:
                ref_stats = await get_referral_stats(session, user.user_id)
                ref_earnings = ref_stats.get('total_earnings', Decimal('0.00'))
            except Exception:
                ref_earnings = Decimal('0.00')
            
            ref_earnings_fmt = f'<code>${ref_earnings:,.2f}</code>'
            
            # # ТЕКСТ: профиль с полной информацией
            profile_text = (
                f'👤 <b>Мой профиль</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'💰 <b>Баланс:</b> {balance_fmt}\n'
                f'⭐ <b>VIP:</b> {vip_name}\n'
                f'📈 <b>До след. VIP:</b> {vip_progress_fmt}\n'
                f'💵 <b>Всего пополнено:</b> {total_deposits_fmt}\n\n'
                f'<code>──────────────────</code>\n\n'
                f'🎮 <b>Всего игр:</b> {total_games}\n'
                f'🏆 <b>Выигрышей:</b> {wins}\n'
                f'📉 <b>Проигрышей:</b> {losses}\n'
                f'👥 <b>Рефералов:</b> {ref_count}\n'
                f'💰 <b>Доход с рефералов:</b> {ref_earnings_fmt}'
            )
            
            await query.message.edit_text(
                profile_text,
                parse_mode='HTML',
                reply_markup=get_profile_menu(_)
            )
            await query.answer()
            logger.info(f'# ОБРАБОТЧИКИ: Показан профиль {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# ОБРАБОТЧИКИ: Telegram API ошибка в профиле {user_id}: {e}')
        await query.answer('❌ Ошибка при обновлении сообщения', show_alert=True)
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка профиля {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@user_router.callback_query(F.data == 'back_to_menu')
async def handle_back_to_menu(query: CallbackQuery, state: FSMContext, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: возврат в главное меню
    """
    user_id = query.from_user.id
    await state.clear()
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user:
                await query.answer(_('error_user_not_found') or '❌ Пользователь не найден', show_alert=True)
                return
            
            balance_fmt = f'<code>${user.balance:,.2f}</code>'
            vip_level = calculate_vip_level(user.total_deposits)
            vip_name = _('vip_' + get_vip_name(vip_level).lower()) or get_vip_name(vip_level)
            
            menu_text = (
                f'🎰 <b>HIT Casino</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'💰 <b>Баланс:</b> {balance_fmt}\n'
                f'⭐ <b>VIP:</b> {vip_name}\n\n'
                f'<code>──────────────────</code>'
            )
            
            await query.message.edit_text(
                menu_text,
                parse_mode='HTML',
                reply_markup=get_main_menu(_)
            )
            await query.answer()
            logger.info(f'# ОБРАБОТЧИКИ: {user_id} вернулся в меню')
            
    except TelegramAPIError as e:
        logger.error(f'# ОБРАБОТЧИКИ: Telegram API ошибка при возврате {user_id}: {e}')
        await query.answer('❌ Ошибка при обновлении', show_alert=True)
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка при возврате {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@user_router.callback_query(F.data == 'deposit')
async def handle_deposit_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: меню пополнения баланса
    """
    try:
        deposit_text = (
            f'💰 <b>Пополнить баланс</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'💳 <b>Crypto Pay</b> — быстрый платеж\n'
            f'🎟️ <b>Промокод</b> — активировать промокод\n'
            f'📨 <b>Ручной перевод</b> — скриншот платежа\n\n'
            f'<code>──────────────────</code>'
        )
        
        await query.message.edit_text(
            deposit_text,
            parse_mode='HTML',
            reply_markup=get_deposit_menu(_)
        )
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ОБРАБОТЧИКИ: Telegram API ошибка в меню пополнения: {e}')
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка меню пополнения: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@user_router.callback_query(F.data.startswith('lang:'))
async def handle_language_switch(query: CallbackQuery, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: переключение языка интерфейса
    """
    user_id = query.from_user.id
    lang = query.data.split(':')[1]
    
    if lang not in ['ru', 'en']:
        await query.answer(_('error_invalid_language') or '❌ Неверный язык')
        return
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if user:
                user.language = lang
                await session.commit()
                logger.info(f'# ЯЗЫКИ: {user_id} переключился на {lang}')
        
        lang_names = {'ru': 'Русский', 'en': 'English'}
        success_text = f'✅ Язык изменён на <b>{lang_names.get(lang, lang)}</b>'
        
        await query.message.edit_text(
            success_text,
            parse_mode='HTML',
            reply_markup=get_main_menu(_)
        )
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ЯЗЫКИ: Telegram API ошибка при смене {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ЯЗЫКИ: Ошибка смены языка {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@user_router.callback_query(F.data == 'switch_lang')
async def handle_switch_lang(query: CallbackQuery, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: показ меню выбора языка
    """
    try:
        lang_text = (
            f'🌐 <b>Выбери язык</b>\n'
            f'<code>──────────────────</code>'
        )
        
        await query.message.edit_text(
            lang_text,
            parse_mode='HTML',
            reply_markup=get_language_menu(_)
        )
        await query.answer()
        
    except TelegramAPIError as e:
        logger.error(f'# ОБРАБОТЧИКИ: Telegram API ошибка при выборе языка: {e}')
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка выбора языка: {e}')


@user_router.callback_query(F.data == 'games')
async def handle_games_menu(query: CallbackQuery, _: callable, state: FSMContext, **kwargs):
    """
    # ОБРАБОТЧИКИ: меню выбора игр
    """
    user_id = query.from_user.id
    await state.clear()
    
    try:
        from bot.database import async_session
        async with async_session() as session:
            stmt = select(User).where(User.user_id == user_id)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user:
                await query.answer(_('error_user_not_found') or '❌ Пользователь не найден', show_alert=True)
                return
            
            balance_fmt = f'<code>${user.balance:,.2f}</code>'
            
            games_text = (
                f'🎮 <b>Выбери игру</b>\n'
                f'<code>──────────────────</code>\n\n'
                f'💰 <b>Баланс:</b> {balance_fmt}\n\n'
                f'<code>──────────────────</code>'
            )
            
            await query.message.edit_text(
                games_text,
                parse_mode='HTML',
                reply_markup=get_games_menu(_)
            )
            await query.answer()
            logger.info(f'# ОБРАБОТЧИКИ: Меню игр {user_id}')
            
    except TelegramAPIError as e:
        logger.error(f'# ОБРАБОТЧИКИ: Telegram API ошибка меню игр {user_id}: {e}')
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка меню игр {user_id}: {e}')
        await query.answer('❌ Ошибка', show_alert=True)


@user_router.callback_query(F.data == 'referral')
async def handle_referral_menu(query: CallbackQuery, _: callable, **kwargs):
    """
    # ОБРАБОТЧИКИ: главное меню реферальной программы
    """
    try:
        referral_text = (
            f'👥 <b>Реферальная программа</b>\n'
            f'<code>──────────────────</code>\n\n'
            f'Приглашай друзей и получай бонусы!\n'
            f'Комиссия: 5% на уровень 1\n\n'
            f'<code>──────────────────</code>'
        )
        
        await query.message.edit_text(
            referral_text,
            parse_mode='HTML',
            reply_markup=get_referral_menu(_)
        )
        await query.answer()
        logger.info(f'# ОБРАБОТЧИКИ: Меню рефералов {query.from_user.id}')
        
    except TelegramAPIError as e:
        logger.error(f'# ОБРАБОТЧИКИ: Telegram API ошибка меню рефералов: {e}')
    except Exception as e:
        logger.error(f'# ОБРАБОТЧИКИ: Ошибка меню рефералов: {e}')

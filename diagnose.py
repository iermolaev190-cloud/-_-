#!/usr/bin/env python3
# # ДИАГНОСТИКА: скрипт проверки инициализации всех компонентов без внешних зависимостей

import asyncio
import os
import sys
from pathlib import Path

# Setup env for local testing
os.environ.setdefault('BOT_TOKEN', '123:ABC')
os.environ.setdefault('DATABASE_URL', 'postgresql+asyncpg://postgres:postgres@localhost:5432/casino_db')
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/0')
os.environ.setdefault('ADMIN_IDS', '123456789')
os.environ.setdefault('CHANNEL_ID', '-1001234567890')
os.environ.setdefault('CRYPTO_PAY_TOKEN', 'test_token')
os.environ.setdefault('WEBHOOK_DOMAIN', 'example.com')

from loguru import logger

logger.remove()
logger.add(
    lambda msg: print(msg, end=''),
    format='<level>{level: <8}</level> | <cyan>{name}</cyan> - <level>{message}</level>',
    level='DEBUG'
)

async def diagnose():
    logger.info('=' * 60)
    logger.info('ДИАГНОСТИКА: Начало полной проверки всех компонентов')
    logger.info('=' * 60)
    
    checks = 0
    passed = 0
    
    # Check 1: Config
    checks += 1
    try:
        logger.info('[1/12] КОНФИГ: загружаю config.py')
        from bot.config import settings
        logger.success(f'  ✓ BOT_TOKEN present')
        logger.success(f'  ✓ DATABASE_URL = {settings.DATABASE_URL}')
        logger.success(f'  ✓ REDIS_URL = {settings.REDIS_URL}')
        logger.success(f'  ✓ ADMIN_IDS = {settings.ADMIN_IDS}')
        logger.success(f'  ✓ CHANNEL_ID = {settings.CHANNEL_ID}')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ КОНФИГ ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 2: Database module
    checks += 1
    try:
        logger.info('[2/12] БД: загружаю database.py')
        from bot.database import engine, async_session, create_all, init_redis, close_redis
        logger.success('  ✓ engine создан')
        logger.success('  ✓ async_session готов')
        logger.success('  ✓ create_all функция')
        logger.success('  ✓ init_redis функция')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ БД ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 3: Models
    checks += 1
    try:
        logger.info('[3/12] МОДЕЛИ: загружаю models.py')
        from bot.models import User, Payment, PromoCode, ReferralReward, GameSession, RTPConfig
        logger.success('  ✓ User')
        logger.success('  ✓ Payment')
        logger.success('  ✓ PromoCode')
        logger.success('  ✓ ReferralReward')
        logger.success('  ✓ GameSession')
        logger.success('  ✓ RTPConfig')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ МОДЕЛИ ПАДАЮТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 4: Game Service
    checks += 1
    try:
        logger.info('[4/12] СЕРВИСЫ: загружаю game_service.py')
        from bot.services.game_service import place_bet, resolve_bet, get_active_session, cancel_bet, get_rtp, update_rtp
        logger.success('  ✓ place_bet')
        logger.success('  ✓ resolve_bet')
        logger.success('  ✓ get_active_session')
        logger.success('  ✓ cancel_bet')
        logger.success('  ✓ get_rtp')
        logger.success('  ✓ update_rtp')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ GAME_SERVICE ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 5: Payment Service
    checks += 1
    try:
        logger.info('[5/12] СЕРВИСЫ: загружаю payment_service.py')
        from bot.services.payment_service import create_invoice, confirm_deposit
        logger.success('  ✓ create_invoice')
        logger.success('  ✓ confirm_deposit')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ PAYMENT_SERVICE ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 6: VIP Service
    checks += 1
    try:
        logger.info('[6/12] СЕРВИСЫ: загружаю vip_service.py')
        from bot.services.vip_service import calculate_vip_level, get_vip_name, get_cashback_percent, get_draw_bonus_percent, get_vip_progress, update_user_vip
        logger.success('  ✓ calculate_vip_level')
        logger.success('  ✓ get_vip_name')
        logger.success('  ✓ get_cashback_percent')
        logger.success('  ✓ get_draw_bonus_percent')
        logger.success('  ✓ get_vip_progress')
        logger.success('  ✓ update_user_vip')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ VIP_SERVICE ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 7: Referral Service
    checks += 1
    try:
        logger.info('[7/12] СЕРВИСЫ: загружаю referral_service.py')
        from bot.services.referral_service import process_referral_reward, get_referral_stats
        logger.success('  ✓ process_referral_reward')
        logger.success('  ✓ get_referral_stats')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ REFERRAL_SERVICE ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 8: Channel Service
    checks += 1
    try:
        logger.info('[8/12] СЕРВИСЫ: загружаю channel_service.py')
        from bot.services.channel_service import load_result_photo_ids, publish_result
        logger.success('  ✓ load_result_photo_ids')
        logger.success('  ✓ publish_result')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ CHANNEL_SERVICE ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 9: Handlers
    checks += 1
    try:
        logger.info('[9/12] HANDLERS: загружаю все роутеры')
        from bot.handlers.user import user_router
        from bot.handlers.games import games_router
        from bot.handlers.payments import payments_router
        from bot.handlers.referral import referral_router
        from bot.handlers.admin import admin_router
        logger.success('  ✓ user_router')
        logger.success('  ✓ games_router')
        logger.success('  ✓ payments_router')
        logger.success('  ✓ referral_router')
        logger.success('  ✓ admin_router')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ HANDLERS ПАДАЮТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 10: Middlewares
    checks += 1
    try:
        logger.info('[10/12] MIDDLEWARES: загружаю i18n.py')
        from bot.middlewares.i18n import I18nMiddleware
        logger.success('  ✓ I18nMiddleware')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ MIDDLEWARES ПАДАЮТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 11: Keyboards
    checks += 1
    try:
        logger.info('[11/12] КЛАВИАТУРЫ: загружаю keyboards.py')
        from bot.keyboards import (
            get_main_menu,
            get_language_menu,
            get_profile_menu,
            get_deposit_menu,
            get_games_menu,
            get_bet_amount_menu,
            get_referral_menu,
            get_back_button,
        )
        logger.success('  ✓ get_main_menu')
        logger.success('  ✓ get_language_menu')
        logger.success('  ✓ get_profile_menu')
        logger.success('  ✓ get_deposit_menu')
        logger.success('  ✓ get_games_menu')
        logger.success('  ✓ get_bet_amount_menu')
        logger.success('  ✓ get_referral_menu')
        logger.success('  ✓ get_back_button')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ KEYBOARDS ПАДАЮТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    # Check 12: Main App
    checks += 1
    try:
        logger.info('[12/12] AIOGRAM: создаю ASGI app через bot/main.py')
        from bot.main import app, bot, dp
        logger.success('  ✓ app создано')
        logger.success(f'  ✓ bot={bot}')
        logger.success(f'  ✓ dp={dp}')
        passed += 1
    except Exception as e:
        logger.error(f'  ✗ AIOGRAM ПАДАЕТ: {e}')
        import traceback
        traceback.print_exc()
        return False
    
    logger.info('=' * 60)
    logger.success(f'ДИАГНОСТИКА ЗАВЕРШЕНА: {passed}/{checks} проверок пройдено')
    logger.info('=' * 60)
    return passed == checks

if __name__ == '__main__':
    success = asyncio.run(diagnose())
    sys.exit(0 if success else 1)

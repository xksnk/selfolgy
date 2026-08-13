#!/usr/bin/env python3
"""
Selfology Bot Controller - Простой управляющий файл

Архитектура:
- Bot Controller: только управление ботом и routing
- MessageService: только сообщения и шаблоны
- Services: бизнес логика (пока заглушки)

Чистая архитектура без сложных imports

АРХИТЕКТУРНЫЕ УЛУЧШЕНИЯ (October 2025):
- Graceful shutdown с ожиданием background tasks
- Proper integration с OnboardingOrchestrator shutdown
- Observability для мониторинга системы
"""

import asyncio
import json
import logging
import os
import sys
import signal
from datetime import datetime
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.redis import RedisStorage
import redis.asyncio as redis

# Добавляем путь для импорта MessageService и DatabaseService
sys.path.insert(0, str(Path(__file__).parent))

from selfology_bot.messages import get_message, get_keyboard, get_message_service
from selfology_bot.messages.human_names import HumanNames
from selfology_bot.database import DatabaseService, UserDAO, OnboardingDAO
from selfology_bot.services.onboarding.orchestrator_v2 import OnboardingOrchestratorV2
from services.chat_coach import ChatCoachService  # 🔥 PHASE 2-3 ACTIVE!
# Components: Enhanced Router, Adaptive Style, Deep Questions, Micro Interventions, Confidence Calculator, Vector Storytelling
# All 6 Phase 2-3 components integrated and tested
from selfology_bot.monitoring import initialize_onboarding_monitoring  # 🆕 Monitoring System
from selfology_bot.bot.states import OnboardingStates, ChatStates, InboxStates  # 🔧 Extracted to module
from selfology_bot.bot.handlers.onboarding import OnboardingHandlersMixin  # 🔧 Extracted handlers
from selfology_bot.bot.handlers.program import ProgramHandlersMixin  # 🔧 Extracted handlers
from selfology_bot.bot.handlers.menu_chat import MenuChatHandlersMixin  # 🔧 Extracted handlers
from selfology_bot.bot.handlers.gdpr import GDPRHandlersMixin  # 🔒 GDPR Art. 17 + Art. 20
from selfology_bot.bot.handlers.inbox import InboxHandlersMixin  # 📬 Inbox capture
from selfology_bot.database.gdpr_dao import GDPRDao

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# FSM States moved to: selfology_bot/bot/states.py

# Конфигурация из .env (ОБЯЗАТЕЛЬНО)
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise RuntimeError("❌ BOT_TOKEN не задан! Проверьте .env файл")

# Database config - selfology-postgres контейнер
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5434"))
DB_USER = os.getenv("DB_USER", "selfology_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "selfology")
if not DB_PASSWORD:
    raise RuntimeError("❌ DB_PASSWORD не задан! Проверьте .env файл")
DB_SCHEMA = "selfology"

# Redis FSM Storage config
REDIS_FSM_HOST = os.getenv("REDIS_FSM_HOST", "localhost")
REDIS_FSM_PORT = int(os.getenv("REDIS_FSM_PORT", "6379"))
REDIS_FSM_DB = int(os.getenv("REDIS_FSM_DB", "1"))

# DEBUG конфигурация для отладки workflow
DEBUG_MESSAGES = os.getenv("DEBUG_MESSAGES", "false").lower() == "true"  # Через .env
# Загружаем список админов из .env (ADMIN_USER_ID + MONITORING_ADMIN_IDS)
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "")
ADMIN_IDS = set(filter(None, [
    ADMIN_USER_ID,
    *os.getenv("MONITORING_ADMIN_IDS", "").split(",")
]))

# Bot instance lock key for preventing duplicate instances
BOT_INSTANCE_LOCK_KEY = "selfology:bot:instance_lock"
BOT_INSTANCE_LOCK_TTL = 30  # seconds - will refresh periodically

class SelfologyController(OnboardingHandlersMixin, ProgramHandlersMixin, MenuChatHandlersMixin, GDPRHandlersMixin, InboxHandlersMixin):
    """Простой контроллер Selfology бота

    Наследует от:
    - OnboardingHandlersMixin: handlers онбординга
    - ProgramHandlersMixin: handlers программ
    - MenuChatHandlersMixin: handlers меню и чата
    """

    def __init__(self):
        """
        Инициализация контроллера бота

        ВАЖНО: Redis FSM Storage используется для персистентности состояний
        между перезапусками и предотвращения конфликтов при множественных экземплярах
        """
        self.bot = Bot(token=BOT_TOKEN)

        # 🔴 КРИТИЧНО: RedisStorage вместо MemoryStorage для персистентности FSM состояний
        # FSM и Streams на DB 0 (общая DB для Selfology, ключи не пересекаются)
        redis_storage = RedisStorage.from_url(
            f"redis://{REDIS_FSM_HOST}:{REDIS_FSM_PORT}/{REDIS_FSM_DB}"
        )
        self.dp = Dispatcher(storage=redis_storage)
        self.messages = get_message_service(debug_mode=DEBUG_MESSAGES)

        # Redis client для instance locking
        self.redis_client: Optional[redis.Redis] = None
        self.instance_lock_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()

        # Инициализация баз данных
        self.db_service = None
        self.user_dao = None
        self.onboarding_dao = None
        self.gdpr_dao = None

        # Инициализация системы онбординга - ТОЛЬКО новая система
        # self.onboarding_service = None  # DISABLED - старый SimpleOnboardingService
        self.onboarding_orchestrator = OnboardingOrchestratorV2()  # 🆕 v2 cluster system

        # 🆕 Инициализация Chat Coach Service
        self.chat_coach = None  # Инициализируется после db_service

        # 🆕 Инициализация Monitoring System
        self.monitoring_system = None  # Инициализируется после db_service
        self.monitoring_task: Optional[asyncio.Task] = None

        # Регистрируем все handlers
        self._register_handlers()

        logger.info("🤖 Selfology Controller initialized")
        logger.info("🎨 MessageService integrated")
        logger.info("🗄 DatabaseService prepared")
        logger.info("🔴 Redis FSM Storage configured")
        logger.info("✅ Ready to start polling")

    async def _send_long_message(self, message: Message, text: str, parse_mode: str = 'HTML'):
        """
        Отправляет длинное сообщение, разбивая его на части если нужно

        Telegram лимит: 4096 символов
        Разбивает по параграфам чтобы не резать посередине предложения
        """
        MAX_LENGTH = 4000  # Оставляем запас

        if len(text) <= MAX_LENGTH:
            await message.answer(text, parse_mode=parse_mode)
            return

        # Разбиваем по параграфам
        parts = []
        current_part = ""

        # Сначала пробуем разбить по двойным переносам строк (параграфы)
        paragraphs = text.split('\n\n')

        for paragraph in paragraphs:
            # Если параграф сам по себе слишком длинный
            if len(paragraph) > MAX_LENGTH:
                # Разбиваем по одинарным переносам
                lines = paragraph.split('\n')
                for line in lines:
                    if len(current_part) + len(line) + 1 <= MAX_LENGTH:
                        current_part += line + '\n'
                    else:
                        if current_part:
                            parts.append(current_part.strip())
                        current_part = line + '\n'
            else:
                # Проверяем поместится ли параграф
                if len(current_part) + len(paragraph) + 2 <= MAX_LENGTH:
                    current_part += paragraph + '\n\n'
                else:
                    if current_part:
                        parts.append(current_part.strip())
                    current_part = paragraph + '\n\n'

        # Добавляем последнюю часть
        if current_part:
            parts.append(current_part.strip())

        # Отправляем все части
        for i, part in enumerate(parts):
            # Добавляем номер части если их больше 1
            if len(parts) > 1:
                part_indicator = f"\n\n<i>📄 Часть {i+1}/{len(parts)}</i>"
                await message.answer(part + part_indicator, parse_mode=parse_mode)
            else:
                await message.answer(part, parse_mode=parse_mode)

            # Небольшая задержка между сообщениями
            if i < len(parts) - 1:
                await asyncio.sleep(0.3)

    async def _log_state_change(self, handler, event, data):
        """
        Middleware для логирования FSM state transitions

        Логирует все изменения состояний для отладки и мониторинга
        """
        # Получаем user_id из event (поддерживаем Message и CallbackQuery)
        user_id = None
        if hasattr(event, 'from_user') and event.from_user:
            user_id = event.from_user.id

        state: FSMContext = data.get("state")
        if state:
            current_state = await state.get_state()

            # Логируем before handler
            if user_id:
                logger.debug(
                    f"🔄 FSM State [BEFORE]: user={user_id}, "
                    f"state={current_state or 'None'}, "
                    f"handler={handler.__name__ if hasattr(handler, '__name__') else 'unknown'}"
                )

        # Выполняем handler
        result = await handler(event, data)

        # Логируем after handler
        if state and user_id:
            new_state = await state.get_state()
            if new_state != current_state:
                logger.info(
                    f"✨ FSM State [CHANGED]: user={user_id}, "
                    f"{current_state or 'None'} → {new_state or 'None'}"
                )

        return result

    def _register_handlers(self):
        """Регистрация всех обработчиков"""

        # 🔄 Регистрируем middleware для логирования state transitions
        self.dp.message.middleware(self._log_state_change)
        self.dp.callback_query.middleware(self._log_state_change)
        logger.info("🔄 FSM state transition logging enabled")

        # Основные команды
        self.dp.message.register(self.cmd_start, CommandStart())
        self.dp.message.register(self.cmd_help, Command("help"))
        self.dp.message.register(self.cmd_profile, Command("profile"))
        self.dp.message.register(self.cmd_onboarding, Command("onboarding"))
        self.dp.message.register(self.cmd_onboarding_profile, Command("onboarding_profile"))  # 🆕 Детальный профиль онбординга
        self.dp.message.register(self.cmd_chat, Command("chat"))  # 🆕 AI Coach Chat
        self.dp.message.register(self.cmd_inbox, Command("inbox"))  # 📬 Inbox capture

        # 🔒 GDPR команды (Art. 17 + Art. 20)
        self.dp.message.register(self.cmd_delete_me, Command("delete_me"))
        self.dp.message.register(self.cmd_export_me, Command("export_me"))

        # Admin команды для отладки
        self.dp.message.register(self.cmd_debug_on, Command("debug_on"))
        self.dp.message.register(self.cmd_debug_off, Command("debug_off"))
        self.dp.message.register(self.cmd_debug_status, Command("debug_status"))
        self.dp.message.register(self.cmd_reload_templates, Command("reload_templates"))

        # Callback обработчики
        self.dp.callback_query.register(self.callback_main_menu, F.data == "main_menu")
        self.dp.callback_query.register(self.callback_help, F.data == "help")

        # GDPR handlers
        self.dp.callback_query.register(self.callback_gdpr_details, F.data == "gdpr_details")
        self.dp.callback_query.register(self.callback_gdpr_accept, F.data == "gdpr_accept")
        self.dp.callback_query.register(self.callback_gdpr_decline, F.data == "gdpr_decline")

        # GDPR deletion confirm/cancel
        self.dp.callback_query.register(self.callback_delete_confirm, F.data == "delete_confirm_yes")
        self.dp.callback_query.register(self.callback_delete_cancel, F.data == "delete_confirm_cancel")

        # Assessment кнопки (после GDPR accept)
        self.dp.callback_query.register(self.callback_assessment_start, F.data == "assessment_start")
        self.dp.callback_query.register(self.callback_assessment_info, F.data == "assessment_info")
        self.dp.callback_query.register(self.callback_assessment_later, F.data == "assessment_later")

        # 🆕 Onboarding handlers (для новой системы)
        self.dp.message.register(
            self.handle_onboarding_answer,
            OnboardingStates.waiting_for_answer
        )

        # 🆕 Onboarding callback handlers
        self.dp.callback_query.register(self.callback_skip_question, F.data == "skip_question")
        self.dp.callback_query.register(self.callback_end_session, F.data == "end_session")
        self.dp.callback_query.register(self.callback_flag_question, F.data == "flag_question")
        self.dp.callback_query.register(self.callback_end_onboarding, F.data == "end_onboarding")
        self.dp.callback_query.register(self.callback_pause_onboarding, F.data == "pause_onboarding")
        self.dp.callback_query.register(self.callback_continue_onboarding, F.data == "continue_onboarding")
        self.dp.callback_query.register(self.callback_process_orphaned, F.data.startswith("process_orphaned:"))

        # 🆕 Блочная система программ - callback handlers
        self.dp.callback_query.register(self.callback_mode_auto, F.data == "mode_auto")
        self.dp.callback_query.register(self.callback_mode_program, F.data == "mode_program")
        self.dp.callback_query.register(self.callback_select_program, F.data.startswith("select_program:"))
        self.dp.callback_query.register(self.callback_back_to_mode_selection, F.data == "back_to_mode_selection")
        self.dp.callback_query.register(self.callback_continue_session, F.data == "continue_session")
        self.dp.callback_query.register(self.callback_continue_program_block, F.data == "continue_program_block")
        self.dp.callback_query.register(self.callback_pause_program, F.data == "pause_program")
        self.dp.callback_query.register(self.callback_skip_program_question, F.data == "skip_program_question")

        # 🆕 v2 кластерная система - дополнительные handlers
        self.dp.callback_query.register(self.callback_mode_finish, F.data == "mode_finish")
        self.dp.callback_query.register(self.callback_continue_next_cluster, F.data == "continue_next_cluster")
        self.dp.callback_query.register(self.callback_pause_cluster, F.data == "pause_cluster")
        self.dp.callback_query.register(self.callback_continue_cluster, F.data.startswith("continue_cluster:"))

        # 🆕 Обработчик выбора программы по номеру
        self.dp.message.register(
            self.handle_program_number_input,
            OnboardingStates.choosing_program
        )

        # 🆕 Program answer handler
        self.dp.message.register(
            self.handle_program_answer,
            OnboardingStates.waiting_program_answer
        )

        # 🆕 Chat handlers
        self.dp.callback_query.register(self.callback_start_chat, F.data == "start_chat")
        self.dp.message.register(self.handle_chat_message, ChatStates.active)

        # 📬 Inbox handlers
        self.dp.callback_query.register(self.callback_inbox, F.data == "inbox")
        self.dp.callback_query.register(self.callback_inbox_cancel, F.data == "inbox_cancel")
        self.dp.message.register(self.handle_inbox_thought, InboxStates.waiting_for_thought)

        # Меню: Знакомство и Профиль (кнопки главного меню)
        self.dp.callback_query.register(self.callback_start_onboarding, F.data == "start_onboarding")
        self.dp.callback_query.register(self.callback_profile, F.data == "show_profile")

        # Обработчик неизвестных команд
        self.dp.message.register(self.handle_unknown, F.text)

        logger.info("📋 All handlers registered")

    async def cmd_start(self, message: Message, state: FSMContext):
        """Команда /start - точка входа"""

        user_name = message.from_user.full_name or "Друг"
        telegram_id = str(message.from_user.id)
        logger.info(f"👤 User started: {user_name} (ID: {telegram_id})")

        # 🗄 Проверяем пользователя в базе данных selfology
        telegram_data = {
            'id': message.from_user.id,
            'username': message.from_user.username,
            'first_name': message.from_user.first_name,
            'last_name': message.from_user.last_name
        }

        user = await self.user_dao.get_or_create_user(telegram_data)

        # Проверяем статус пользователя (только GDPR согласие важно для /start)
        has_consent = user.get('consent', False)

        if not has_consent:
            # 🆕 Новый пользователь без согласия - показываем приветствие с GDPR
            text = self.messages.get_message('welcome', 'ru', 'onboarding')
            keyboard = self.messages.get_keyboard('gdpr_consent', 'ru')

            await message.answer(text, reply_markup=keyboard, parse_mode='HTML')
            await state.set_state(OnboardingStates.gdpr_consent)
        else:
            # ✅ Пользователь с согласием - показываем главное меню
            # onboarding_completed НЕ влияет на /start - это отдельный процесс через /onboarding
            await self._show_main_menu(message, user_name)

    async def cmd_help(self, message: Message):
        """Команда /help"""

        text = self.messages.get_message('help', 'ru', 'general')
        keyboard = self.messages.get_keyboard('back_to_menu', 'ru')

        await message.answer(text, reply_markup=keyboard, parse_mode='HTML')

    async def cmd_profile(self, message: Message):
        """Команда /profile - показать профиль пользователя"""

        telegram_id = str(message.from_user.id)
        logger.info(f"📊 Profile requested by user {telegram_id}")

        # Получаем данные профиля из базы данных
        profile_data = await self.user_dao.get_user_profile_data(telegram_id)

        if profile_data:
            text = self.messages.get_message('user_profile', 'ru', 'general', **profile_data)
            keyboard = self.messages.get_keyboard('profile_actions', 'ru')

            await message.answer(text, reply_markup=keyboard, parse_mode='HTML')
        else:
            # Пользователь не найден
            text = self.messages.get_message('access_denied', 'ru', 'errors',
                access_reason="Профиль не найден",
                action_suggestion="Пройдите регистрацию с помощью /start"
            )
            keyboard = self.messages.get_keyboard('back_to_menu', 'ru')

            await message.answer(text, reply_markup=keyboard, parse_mode='HTML')


    # ═══════════════════════════════════════════════════════════════════════════
    # ONBOARDING HANDLERS moved to: selfology_bot/bot/handlers/onboarding.py
    # Inherited from OnboardingHandlersMixin (637 lines extracted)
    # ═══════════════════════════════════════════════════════════════════════════


    # ═══════════════════════════════════════════════════════════════════════════
    # PROGRAM HANDLERS moved to: selfology_bot/bot/handlers/program.py
    # Inherited from ProgramHandlersMixin (601 lines extracted)
    # ═══════════════════════════════════════════════════════════════════════════


    # ═══════════════════════════════════════════════════════════════════════════
    # MENU & CHAT HANDLERS moved to: selfology_bot/bot/handlers/menu_chat.py
    # Inherited from MenuChatHandlersMixin (240 lines extracted)
    # ═══════════════════════════════════════════════════════════════════════════

    async def _show_main_menu(self, message: Message, user_name: str):
        """Показать главное меню в новом сообщении"""

        status_message = f"Добро пожаловать, {user_name}!"

        text = self.messages.get_message('main_menu', 'ru', 'general', status_message=status_message)
        keyboard = self.messages.get_keyboard('main_menu', 'ru')

        await message.answer(text, reply_markup=keyboard, parse_mode='HTML')

    async def _show_main_menu_callback(self, callback: CallbackQuery, user_name: str):
        """Показать главное меню через callback"""

        status_message = f"Добро пожаловать, {user_name}!"

        text = self.messages.get_message('main_menu', 'ru', 'general', status_message=status_message)
        keyboard = self.messages.get_keyboard('main_menu', 'ru')

        await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='HTML')

    async def _acquire_instance_lock(self) -> bool:
        """
        Получить блокировку для предотвращения множественных экземпляров бота

        Returns:
            True если блокировка получена, False если другой экземпляр уже запущен
        """
        try:
            # Создаем Redis клиент если еще не создан
            if not self.redis_client:
                self.redis_client = await redis.Redis(
                    host=REDIS_FSM_HOST,
                    port=REDIS_FSM_PORT,
                    db=REDIS_FSM_DB,
                    decode_responses=True
                )

            # Пытаемся установить блокировку с TTL
            # SET NX (only if Not eXists) с expiration
            lock_acquired = await self.redis_client.set(
                BOT_INSTANCE_LOCK_KEY,
                f"pid:{os.getpid()}:started:{datetime.now().isoformat()}",
                nx=True,
                ex=BOT_INSTANCE_LOCK_TTL
            )

            if lock_acquired:
                logger.info(f"✅ Bot instance lock acquired (PID: {os.getpid()})")
                return True
            else:
                # Проверяем кто держит блокировку
                existing_lock = await self.redis_client.get(BOT_INSTANCE_LOCK_KEY)
                logger.error(
                    f"❌ Another bot instance is already running!\n"
                    f"   Lock holder: {existing_lock}\n"
                    f"   Please stop other instances before starting a new one."
                )
                return False

        except Exception as e:
            logger.error(f"❌ Failed to acquire instance lock: {e}")
            return False

    async def _refresh_instance_lock(self):
        """
        Периодически обновлять блокировку экземпляра чтобы показать что бот активен
        """
        try:
            while not self._shutdown_event.is_set():
                # Обновляем TTL блокировки
                await self.redis_client.expire(BOT_INSTANCE_LOCK_KEY, BOT_INSTANCE_LOCK_TTL)
                logger.debug(f"🔄 Instance lock refreshed (TTL: {BOT_INSTANCE_LOCK_TTL}s)")

                # Ждем перед следующим обновлением (обновляем каждые 15 секунд)
                await asyncio.sleep(BOT_INSTANCE_LOCK_TTL // 2)

        except asyncio.CancelledError:
            logger.info("🛑 Instance lock refresh task cancelled")
        except Exception as e:
            logger.error(f"❌ Error refreshing instance lock: {e}")

    async def _release_instance_lock(self):
        """
        Освободить блокировку экземпляра при shutdown
        """
        try:
            if self.redis_client:
                await self.redis_client.delete(BOT_INSTANCE_LOCK_KEY)
                logger.info("✅ Bot instance lock released")
        except Exception as e:
            logger.error(f"❌ Error releasing instance lock: {e}")

    async def _setup_signal_handlers(self):
        """
        Настроить обработчики сигналов для graceful shutdown
        """
        loop = asyncio.get_event_loop()

        def signal_handler(sig):
            logger.info(f"🛑 Received signal {sig}, initiating graceful shutdown...")
            self._shutdown_event.set()

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda s=sig: signal_handler(s))

    async def start_polling(self):
        """Запуск бота с проверкой на дублирующие экземпляры"""

        try:
            # 🔒 КРИТИЧНО: Проверяем что нет других экземпляров
            lock_acquired = await self._acquire_instance_lock()
            if not lock_acquired:
                logger.error("🚫 Aborting startup - another instance is running")
                return

            # 🔄 Запускаем task для обновления блокировки
            self.instance_lock_task = asyncio.create_task(self._refresh_instance_lock())

            # 📡 Настраиваем signal handlers для graceful shutdown
            await self._setup_signal_handlers()

            # 🗄 Инициализация базы данных
            self.db_service = DatabaseService(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                database=DB_NAME,
                schema=DB_SCHEMA
            )
            db_initialized = await self.db_service.initialize()

            if not db_initialized:
                logger.error("❌ Failed to initialize database")
                await self._release_instance_lock()
                return

            # Создаем DAO объекты
            self.user_dao = UserDAO(self.db_service)
            self.onboarding_dao = OnboardingDAO(self.db_service)  # 🆕 NEW clean version
            self.gdpr_dao = GDPRDao(self.db_service)  # 🔒 GDPR delete/export

            # 🆕 Передаём DB pool в OrchestratorV2
            await self.onboarding_orchestrator.set_db_pool(self.db_service.pool)
            logger.info("🎯 OrchestratorV2 connected to database")

            # 🛡️ Rate Limiting Middleware (Redis-based)
            if self.redis_client:
                from selfology_bot.bot.middleware import RateLimitMiddleware
                self.dp.message.middleware(RateLimitMiddleware(self.redis_client))
                logger.info("🛡️ Rate limiting middleware enabled (30 msg/min, 100 AI/day)")

            # 🔬 Beta Monitoring (включается через BETA_MONITORING=true)
            if os.getenv("BETA_MONITORING", "false").lower() == "true":
                from selfology_bot.monitoring.beta_events import initialize_beta_recorder
                from selfology_bot.monitoring.beta_middleware import BetaMonitoringMiddleware
                recorder = await initialize_beta_recorder(self.db_service.pool)
                if recorder:
                    self.dp.message.middleware(BetaMonitoringMiddleware(recorder))
                    self.dp.callback_query.middleware(BetaMonitoringMiddleware(recorder))
                    logger.info("🔬 BETA monitoring enabled — all events → beta_events table")
                else:
                    logger.warning("🔬 BETA_MONITORING=true but beta_events table missing. Run migration.")

            # 🔥 PHASE 2-3 ACTIVE! Инициализируем Chat Coach Service
            self.chat_coach = ChatCoachService(self.db_service.pool, redis_client=self.redis_client)
            logger.info("🔥 ChatCoachService ACTIVE with all 6 Phase 2-3 components!")

            # 🆕 Инициализируем Monitoring System
            monitoring_enabled = os.getenv("MONITORING_ENABLED", "true").lower() == "true"
            if monitoring_enabled:
                admin_ids_str = os.getenv("MONITORING_ADMIN_IDS", ADMIN_USER_ID)
                admin_ids = [int(id.strip()) for id in admin_ids_str.split(",") if id.strip()]

                self.monitoring_system = await initialize_onboarding_monitoring(
                    db_config={
                        "host": DB_HOST,
                        "port": DB_PORT,
                        "user": DB_USER,
                        "password": DB_PASSWORD,
                        "database": DB_NAME
                    },
                    bot_token=BOT_TOKEN,
                    admin_chat_ids=admin_ids,
                    enable_alerting=os.getenv("TELEGRAM_ALERTS_ENABLED", "true").lower() == "true",
                    enable_auto_retry=os.getenv("AUTO_RETRY_ENABLED", "true").lower() == "true"
                )
                logger.info("📊 Onboarding Monitoring System initialized")
            else:
                logger.info("📊 Monitoring System disabled (MONITORING_ENABLED=false)")

            # Создаем новые чистые таблицы онбординга
            await self.onboarding_dao.create_onboarding_tables()

            # Проверяем подключение к правильной схеме
            async with self.db_service.get_connection() as conn:
                schema = await conn.fetchval("SELECT current_schema()")

            # Проверяем MessageService
            available_locales = self.messages.get_available_locales()
            available_categories = self.messages.get_available_categories('ru')

            logger.info("🚀 Selfology Bot Controller initialized")
            logger.info(f"✅ DB schema: {schema} | Redis FSM: {REDIS_FSM_HOST}:{REDIS_FSM_PORT}/{REDIS_FSM_DB}")
            logger.info(f"✅ Instance lock active (PID: {os.getpid()}) | Locales: {available_locales}")
            logger.info("🔗 Ready for users!")

            # 📋 Устанавливаем меню команд в Telegram
            from aiogram.types import BotCommand
            await self.bot.set_my_commands([
                BotCommand(command="start", description="Главное меню"),
                BotCommand(command="inbox", description="📬 Быстрый захват мысли"),
                BotCommand(command="chat", description="💬 Чат с AI-коучем"),
                BotCommand(command="onboarding", description="🧠 Знакомство"),
                BotCommand(command="profile", description="📊 Мой профиль"),
                BotCommand(command="help", description="🆘 Помощь"),
            ])
            logger.info("📋 Bot commands menu set")

            logger.info("Starting Selfology Bot polling...")

            # 🆕 Запускаем Monitoring System как background task
            if self.monitoring_system:
                self.monitoring_task = asyncio.create_task(self.monitoring_system.start())
                logger.info("📊 Monitoring System started")

            # Запускаем polling с graceful shutdown через shutdown_event
            polling_task = asyncio.create_task(self.dp.start_polling(self.bot))

            # Ждем сигнала shutdown
            await self._shutdown_event.wait()

            # Graceful shutdown
            logger.info("🛑 Initiating graceful shutdown...")
            polling_task.cancel()

            try:
                await polling_task
            except asyncio.CancelledError:
                logger.info("✅ Polling task cancelled")

        except KeyboardInterrupt:
            logger.info("Bot stopped by user (Ctrl+C)")
        except Exception as e:
            logger.error(f"Bot error: {e}", exc_info=True)
            raise
        finally:
            # Всегда освобождаем ресурсы
            await self.stop()

    async def stop(self):
        """
        Graceful остановка бота с освобождением всех ресурсов

        АРХИТЕКТУРНЫЕ УЛУЧШЕНИЯ (October 2025):
        - Ждем завершения background tasks в OnboardingOrchestrator
        - Proper shutdown sequence с таймаутами
        - Observability статистики shutdown
        """
        logger.info("🛑 Stopping bot gracefully...")

        try:
            # ✅ 1. Останавливаем OnboardingOrchestrator background tasks
            if self.onboarding_orchestrator:
                logger.info("🔬 Shutting down OnboardingOrchestrator background tasks...")
                shutdown_stats = await self.onboarding_orchestrator.shutdown(timeout=30.0)

                logger.info(
                    f"📊 Orchestrator shutdown stats: "
                    f"status={shutdown_stats['status']}, "
                    f"completed={shutdown_stats['tasks_completed']}, "
                    f"cancelled={shutdown_stats['tasks_cancelled']}, "
                    f"time={shutdown_stats['shutdown_time']:.2f}s"
                )

            # ✅ 2. Останавливаем Monitoring System
            if self.monitoring_task and not self.monitoring_task.done():
                logger.info("📊 Shutting down Monitoring System...")
                self.monitoring_task.cancel()
                try:
                    await self.monitoring_task
                except asyncio.CancelledError:
                    pass
                logger.info("✅ Monitoring System stopped")

            # 3. Останавливаем task обновления блокировки
            if self.instance_lock_task and not self.instance_lock_task.done():
                self.instance_lock_task.cancel()
                try:
                    await self.instance_lock_task
                except asyncio.CancelledError:
                    pass
                logger.info("✅ Instance lock refresh task stopped")

            # 4. Освобождаем блокировку экземпляра
            await self._release_instance_lock()

            # 5. Закрываем Redis клиент
            if self.redis_client:
                await self.redis_client.close()
                logger.info("✅ Redis client closed")

            # 6. Закрываем Telegram bot session
            await self.bot.session.close()
            logger.info("✅ Bot session closed")

            # 7. Закрываем database service
            if self.db_service:
                await self.db_service.close()
                logger.info("✅ Database connection closed")

            logger.info("🎉 Bot stopped successfully")

        except Exception as e:
            logger.error(f"❌ Error during shutdown: {e}", exc_info=True)

    async def cmd_onboarding_profile(self, message: Message):
        """
        Команда /onboarding_profile - детальный профиль онбординга

        Запускает onboarding_profiler.py и показывает результат в Telegram
        """
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

        user_id = message.from_user.id
        logger.info(f"🔬 Onboarding profile requested by user {user_id}")

        # Отправляем сообщение что обрабатываем
        processing_msg = await message.answer("🔬 Анализирую ваш профиль онбординга...")

        try:
            import subprocess
            import re

            # Запускаем профилировщик через venv
            result = subprocess.run(
                ["bash", "-c", f"source venv/bin/activate && python onboarding_profiler.py {user_id}"],
                capture_output=True,
                text=True,
                timeout=15,
                cwd=str(Path(__file__).parent)
            )

            if result.returncode == 0:
                # Профилировщик успешно выполнился
                output = result.stdout

                # Удаляем ANSI escape codes для чистого текста
                clean_output = re.sub(r'\x1b\[[0-9;]*m', '', output)

                # Разбиваем по строкам для более точного контроля
                lines = clean_output.split('\n')
                parts = []
                current_part = ""

                for line in lines:
                    # Проверяем не превысит ли добавление строки лимит
                    if len(current_part) + len(line) + 1 > 3900:  # Оставляем запас для ``` и \n
                        if current_part:
                            parts.append(current_part)
                        current_part = line + '\n'
                    else:
                        current_part += line + '\n'

                if current_part:
                    parts.append(current_part)

                # Создаем клавиатуру с кнопкой для обработки orphaned ответов
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(
                        text="🔄 Обработать пропущенные ответы",
                        callback_data=f"process_orphaned:{user_id}"
                    )]
                ])

                # Отправляем первую часть (редактируем processing_msg)
                if len(parts) > 0:
                    await processing_msg.edit_text(
                        f"```\n{parts[0]}```",
                        parse_mode="Markdown"
                    )

                    # Отправляем остальные части
                    for i, part in enumerate(parts[1:], 1):
                        # Добавляем клавиатуру только к последнему сообщению
                        reply_markup = keyboard if i == len(parts) - 1 else None
                        await message.answer(
                            f"```\n{part}```",
                            parse_mode="Markdown",
                            reply_markup=reply_markup
                        )

                    # Если была только одна часть, добавляем клавиатуру отдельным сообщением
                    if len(parts) == 1:
                        await message.answer(
                            "ℹ️ Используйте кнопку ниже для обработки ответов без AI анализа:",
                            reply_markup=keyboard
                        )
            else:
                # Ошибка выполнения
                error_text = result.stderr or "Unknown error"
                await processing_msg.edit_text(
                    f"❌ Ошибка при генерации профиля:\n```\n{error_text[:500]}```",
                    parse_mode="Markdown"
                )

        except subprocess.TimeoutExpired:
            await processing_msg.edit_text(
                "⏱ Таймаут: профилировщик работал слишком долго"
            )

        except Exception as e:
            await processing_msg.edit_text(
                f"❌ Ошибка: {str(e)[:200]}"
            )

    async def cmd_debug_on(self, message: Message):
        """Включить debug режим (только для админа)"""

        if str(message.from_user.id) not in ADMIN_IDS:
            await message.answer("❌ Команда доступна только администратору")
            return

        global DEBUG_MESSAGES
        DEBUG_MESSAGES = True
        self.messages = get_message_service(debug_mode=True)

        await message.answer("🔧 <b>DEBUG режим ВКЛЮЧЕН</b>\n\nТеперь все сообщения будут содержать:\n• MESSAGE_ID\n• Имя файла шаблона\n\nДля отключения: /debug_off", parse_mode='HTML')
        logger.info("🔧 Debug mode ENABLED by admin")

    async def cmd_debug_off(self, message: Message):
        """Выключить debug режим (только для админа)"""

        if str(message.from_user.id) not in ADMIN_IDS:
            await message.answer("❌ Команда доступна только администратору")
            return

        global DEBUG_MESSAGES
        DEBUG_MESSAGES = False
        self.messages = get_message_service(debug_mode=False)

        await message.answer("✅ <b>DEBUG режим ОТКЛЮЧЕН</b>\n\nСообщения теперь отображаются без отладочной информации.\n\nДля включения: /debug_on", parse_mode='HTML')
        logger.info("✅ Debug mode DISABLED by admin")

    async def cmd_debug_status(self, message: Message):
        """Статус debug режима (только для админа)"""

        if str(message.from_user.id) not in ADMIN_IDS:
            await message.answer("❌ Команда доступна только администратору")
            return

        status = "ВКЛЮЧЕН" if DEBUG_MESSAGES else "ОТКЛЮЧЕН"
        emoji = "🔧" if DEBUG_MESSAGES else "✅"

        # Статистика сообщений
        available_locales = self.messages.get_available_locales()
        available_categories = self.messages.get_available_categories('ru')

        # ✅ Observability - статус background tasks
        tasks_status = self.onboarding_orchestrator.get_background_tasks_status()

        debug_text = f"""
{emoji} <b>DEBUG статус: {status}</b>

📊 <b>Статистика шаблонов:</b>
• Языки: {len(available_locales)} ({', '.join(available_locales)})
• Категории: {len(available_categories)} ({', '.join(available_categories)})

🔬 <b>Background Tasks (Orchestrator):</b>
• Всего tasks: {tasks_status['total_tasks']}
• Активных: {tasks_status['active_tasks']}
• Завершено: {tasks_status['completed_tasks']}
• Отменено: {tasks_status['cancelled_tasks']}
• С ошибками: {tasks_status['failed_tasks']}
• Shutdown: {'да' if tasks_status['shutdown_initiated'] else 'нет'}

🔧 <b>Управление:</b>
/debug_on - включить DEBUG режим
/debug_off - отключить DEBUG режим
/debug_status - этот статус

<i>DEBUG режим показывает MESSAGE_ID в каждом сообщении для удобной отладки workflow.</i>
        """

        await message.answer(debug_text, parse_mode='HTML')
        logger.info(f"📊 Debug status checked by admin: {status}")

    async def cmd_reload_templates(self, message: Message):
        """Перезагрузить шаблоны сообщений (только для админа)"""

        if str(message.from_user.id) not in ADMIN_IDS:
            await message.answer("❌ Команда доступна только администратору")
            return

        try:
            # Перезагружаем шаблоны
            self.messages.reload_templates()

            # Получаем статистику после перезагрузки
            available_locales = self.messages.get_available_locales()
            available_categories = self.messages.get_available_categories('ru')

            reload_text = f"""
🔄 <b>Шаблоны перезагружены!</b>

📊 <b>Загружено:</b>
• Языки: {len(available_locales)} ({', '.join(available_locales)})
• Категории: {len(available_categories)} ({', '.join(available_categories)})

✅ Все изменения в JSON файлах теперь активны!

🔧 <b>Admin команды:</b>
/reload_templates - перезагрузить шаблоны
/debug_status - статус системы
            """

            await message.answer(reload_text, parse_mode='HTML')
            logger.info("🔄 Templates reloaded by admin")

        except Exception as e:
            error_text = f"❌ <b>Ошибка перезагрузки:</b>\n\n<code>{e}</code>\n\nПроверьте синтаксис JSON файлов."
            await message.answer(error_text, parse_mode='HTML')
            logger.error(f"❌ Template reload failed: {e}")


async def main():
    """Главная функция"""

    logger.info(f"🚀 Starting Selfology Bot with HOT RELOAD - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    controller = SelfologyController()

    try:
        await controller.start_polling()
    finally:
        await controller.stop()


if __name__ == "__main__":
    asyncio.run(main())

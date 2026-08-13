"""
Inbox Handler — быстрый захват мыслей через Telegram → Coach API.
Уровень: Handler Mixin.
"""
import logging
import os

import aiohttp
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext

from selfology_bot.bot.states import InboxStates

logger = logging.getLogger(__name__)

# URL Coach API из .env (дефолт — локальный raspberry)
COACH_API_URL = os.getenv("COACH_API_URL", "http://localhost:8086")
COACH_API_TOKEN = os.getenv("COACH_API_TOKEN", "")


class InboxHandlersMixin:
    """Mixin для inbox handlers. Наследуется SelfologyController."""

    async def cmd_inbox(self, message: Message, state: FSMContext):
        """Команда /inbox — показываем промпт для ввода мысли."""
        text = self.messages.get_message('inbox_prompt', 'ru', 'general')
        keyboard = self.messages.get_keyboard('inbox_cancel', 'ru')

        await message.answer(text, reply_markup=keyboard, parse_mode='HTML')
        await state.set_state(InboxStates.waiting_for_thought)

    async def callback_inbox(self, callback: CallbackQuery, state: FSMContext):
        """Кнопка 📬 Inbox — показываем промпт для ввода мысли."""
        await callback.answer()

        text = self.messages.get_message('inbox_prompt', 'ru', 'general')
        keyboard = self.messages.get_keyboard('inbox_cancel', 'ru')

        await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='HTML')
        await state.set_state(InboxStates.waiting_for_thought)

    async def callback_inbox_cancel(self, callback: CallbackQuery, state: FSMContext):
        """Отмена inbox — возврат в главное меню."""
        await callback.answer()
        await state.clear()

        user_name = callback.from_user.full_name or "Друг"
        await self._show_main_menu_callback(callback, user_name)

    async def handle_inbox_thought(self, message: Message, state: FSMContext):
        """Получили текст мысли — отправляем в Coach API."""
        thought_text = message.text.strip()
        if not thought_text:
            await message.answer("Напишите текст мысли.")
            return

        try:
            # HTTP POST в Coach API
            headers = {}
            if COACH_API_TOKEN:
                headers["Authorization"] = f"Bearer {COACH_API_TOKEN}"

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{COACH_API_URL}/api/v1/inbox",
                    params={"text": thought_text, "source": "telegram"},
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        # Формируем label с area если AI определил
                        area_label = ""
                        suggested = data.get("data", {}).get("suggested_area")
                        if suggested:
                            area_label = f"\n🏷 {suggested}"
                        text = self.messages.get_message(
                            'inbox_saved', 'ru', 'general',
                            text=thought_text[:200],
                            area_label=area_label,
                        )
                    else:
                        logger.error(f"Coach API error: {resp.status}")
                        text = self.messages.get_message('inbox_error', 'ru', 'general')

        except Exception as e:
            logger.error(f"❌ Inbox capture failed: {e}")
            text = self.messages.get_message('inbox_error', 'ru', 'general')

        await state.clear()

        keyboard = self.messages.get_keyboard('main_menu', 'ru')
        await message.answer(text, reply_markup=keyboard, parse_mode='HTML')

"""
GDPR Handlers Mixin — /delete_me и /export_me команды.
Уровень: Организм (бизнес-логика).
Максимум строк: 150

Реализует:
- Right to Erasure (GDPR Art. 17): /delete_me
- Right to Portability (GDPR Art. 20): /export_me
"""

import json
import logging
import tempfile
from datetime import datetime

from aiogram.types import BufferedInputFile, CallbackQuery, Message
from aiogram.fsm.context import FSMContext

logger = logging.getLogger(__name__)


class GDPRHandlersMixin:
    """Хэндлеры GDPR: удаление и экспорт данных пользователя."""

    async def cmd_delete_me(self, message: Message, state: FSMContext):
        """Команда /delete_me — запрос на удаление всех данных."""
        telegram_id = str(message.from_user.id)
        locale = self._get_locale(message)

        text = self.messages.get_message("delete_me_confirm", locale, "general")
        keyboard = self.messages.get_keyboard("delete_confirm", locale)
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

    async def callback_delete_confirm(self, callback: CallbackQuery, state: FSMContext):
        """Подтверждение удаления — каскадное удаление из всех хранилищ."""
        telegram_id = int(callback.from_user.id)
        locale = self._get_locale(callback)

        await callback.answer()

        # Шаг 1: Audit log ДО удаления
        await self.gdpr_dao.log_gdpr_action(telegram_id, "deletion_requested")

        # Шаг 2: Удаление из Qdrant
        qdrant_deleted = False
        try:
            from data_access.vector_dao import VectorDAO
            vector_dao = VectorDAO()
            qdrant_deleted = await vector_dao.delete_user_vectors(str(telegram_id))
        except Exception as e:
            logger.warning(f"Qdrant delete failed for {telegram_id}: {e}")

        # Шаг 3: Очистка Redis (FSM state, cache)
        try:
            if self.redis_client:
                keys = await self.redis_client.keys(f"fsm:{telegram_id}:*")
                keys += await self.redis_client.keys(f"dossier:{telegram_id}")
                keys += await self.redis_client.keys(f"user:{telegram_id}")
                if keys:
                    await self.redis_client.delete(*keys)
        except Exception as e:
            logger.warning(f"Redis cleanup failed for {telegram_id}: {e}")

        # Шаг 4: Каскадное удаление из PostgreSQL
        report = await self.gdpr_dao.delete_all_user_data(telegram_id)

        # Шаг 5: Сбросить FSM
        await state.clear()

        # Шаг 6: Финальный audit (в отдельной записи, т.к. users уже удалён)
        await self.gdpr_dao.log_gdpr_action(
            telegram_id, "deletion_completed",
            json.dumps({"pg": report, "qdrant": qdrant_deleted}, default=str),
        )

        text = self.messages.get_message("delete_me_success", locale, "general")
        await callback.message.edit_text(text, parse_mode="HTML")
        logger.info(f"GDPR: Пользователь {telegram_id} полностью удалён")

    async def callback_delete_cancel(self, callback: CallbackQuery, state: FSMContext):
        """Отмена удаления — возврат в меню."""
        await callback.answer("Удаление отменено")
        locale = self._get_locale(callback)
        text = self.messages.get_message("main_menu", locale, "general",
                                         status_message="Удаление отменено.")
        keyboard = self.messages.get_keyboard("main_menu", locale)
        await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

    async def cmd_export_me(self, message: Message, state: FSMContext):
        """Команда /export_me — экспорт всех данных в JSON."""
        telegram_id = int(message.from_user.id)
        locale = self._get_locale(message)

        status_msg = await message.answer(
            self.messages.get_message("export_me_preparing", locale, "general"),
            parse_mode="HTML",
        )

        # Audit
        await self.gdpr_dao.log_gdpr_action(telegram_id, "export_requested")

        # Собираем данные
        export_data = await self.gdpr_dao.export_user_data(telegram_id)

        # Отправляем JSON файлом
        json_bytes = json.dumps(export_data, ensure_ascii=False, indent=2).encode("utf-8")
        filename = f"selfology_export_{telegram_id}_{datetime.now().strftime('%Y%m%d')}.json"

        doc = BufferedInputFile(json_bytes, filename=filename)
        await message.answer_document(
            doc,
            caption=self.messages.get_message("export_me_success", locale, "general"),
            parse_mode="HTML",
        )

        await self.gdpr_dao.log_gdpr_action(telegram_id, "export_completed")
        await status_msg.delete()

    def _get_locale(self, event) -> str:
        """Определяет locale пользователя (fallback: ru)."""
        if hasattr(event, "from_user") and event.from_user.language_code:
            lang = event.from_user.language_code[:2]
            if lang in ("en",):
                return lang
        return "ru"

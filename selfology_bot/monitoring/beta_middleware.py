"""
Beta Monitoring Middleware — перехват ВСЕХ handler событий.
Уровень: Молекула (2 зависимости — beta_events, beta_error_classifier).
Максимум строк: 150

Записывает: user_id, handler name, timing, FSM state, metadata.
Паттерн: аналогичен rate_limit.py (BaseMiddleware).
"""

import logging
import time
from typing import Any, Awaitable, Callable, Dict, Union

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from .beta_error_classifier import classify_error
from .beta_events import BetaEventRecorder

logger = logging.getLogger(__name__)


class BetaMonitoringMiddleware(BaseMiddleware):
    """Записывает каждое обращение к handler в beta_events."""

    def __init__(self, recorder: BetaEventRecorder):
        self.recorder = recorder

    async def __call__(
        self,
        handler: Callable[[Union[Message, CallbackQuery], Dict[str, Any]], Awaitable[Any]],
        event: Union[Message, CallbackQuery],
        data: Dict[str, Any],
    ) -> Any:
        # Guard: пропускаем если нет from_user (channel posts и т.д.)
        from_user = getattr(event, "from_user", None)
        if not from_user:
            return await handler(event, data)

        user_id = from_user.id

        # FSM state ДО
        state = data.get("state")
        state_before = None
        if state:
            try:
                state_before = await state.get_state()
            except Exception:
                pass

        start = time.monotonic()
        handler_name = _get_handler_name(handler)

        try:
            result = await handler(event, data)

            duration = (time.monotonic() - start) * 1000

            # FSM state ПОСЛЕ
            state_after = None
            if state:
                try:
                    state_after = await state.get_state()
                except Exception:
                    pass

            handler_type = _classify_handler(event)
            metadata = _extract_metadata(event)

            self.recorder.record(
                event_type="handler",
                event_name=handler_name,
                user_id=user_id,
                duration_ms=round(duration, 1),
                handler_type=handler_type,
                fsm_state_before=state_before,
                fsm_state_after=state_after,
                metadata=metadata,
            )

            # Отдельное событие при смене state
            if state_before != state_after and (state_before or state_after):
                self.recorder.record(
                    event_type="state_change",
                    event_name=f"{state_before} → {state_after}",
                    user_id=user_id,
                    fsm_state_before=state_before,
                    fsm_state_after=state_after,
                )

            return result

        except Exception as e:
            duration = (time.monotonic() - start) * 1000
            category, msg = classify_error(e)

            self.recorder.record(
                event_type="handler",
                event_name=handler_name,
                user_id=user_id,
                duration_ms=round(duration, 1),
                handler_type=_classify_handler(event),
                fsm_state_before=state_before,
                success=False,
                error_category=category,
                error_message=msg,
                metadata=_extract_metadata(event),
            )
            raise  # Не глотаем ошибки


def _get_handler_name(handler) -> str:
    """Извлекает имя handler-функции."""
    # aiogram оборачивает handlers — ищем __name__ или __wrapped__
    name = getattr(handler, "__name__", None)
    if not name:
        wrapped = getattr(handler, "__wrapped__", None)
        name = getattr(wrapped, "__name__", None) if wrapped else None
    return name or type(handler).__name__


def _classify_handler(event: Union[Message, CallbackQuery]) -> str:
    """Определяет тип: command / callback / message."""
    if isinstance(event, CallbackQuery):
        return "callback"
    if isinstance(event, Message):
        text = event.text or ""
        if text.startswith("/"):
            return "command"
        return "message"
    return "unknown"


def _extract_metadata(event: Union[Message, CallbackQuery]) -> dict:
    """Извлекает безопасные метаданные из события."""
    meta = {}

    if isinstance(event, CallbackQuery):
        meta["callback_data"] = event.data or ""
        if event.message and hasattr(event.message, "text"):
            meta["message_length"] = len(event.message.text or "")
    elif isinstance(event, Message):
        text = event.text or ""
        meta["message_length"] = len(text)
        # Preview первых 100 символов (для отладки, не PII)
        if text:
            meta["text_preview"] = text[:100]

    return meta

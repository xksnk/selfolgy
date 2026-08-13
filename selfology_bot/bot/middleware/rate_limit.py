"""
Rate Limiting Middleware — ограничение запросов на пользователя.
Уровень: Молекула (1 зависимость — Redis).
Максимум строк: 80

Лимиты:
- 30 сообщений в минуту (anti-flood)
- 100 AI вызовов в день (cost control)
"""

import logging
import time
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message

logger = logging.getLogger(__name__)

# Лимиты
MSG_PER_MINUTE = 30
AI_CALLS_PER_DAY = 100


class RateLimitMiddleware(BaseMiddleware):
    """Redis-based rate limiting для Telegram бота."""

    def __init__(self, redis_client):
        self.redis = redis_client

    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or not event.from_user:
            return await handler(event, data)

        user_id = event.from_user.id
        now = int(time.time())

        # Проверяем лимит сообщений в минуту
        msg_key = f"rl:msg:{user_id}"
        try:
            pipe = self.redis.pipeline()
            pipe.zadd(msg_key, {str(now): now})
            pipe.zremrangebyscore(msg_key, 0, now - 60)
            pipe.zcard(msg_key)
            pipe.expire(msg_key, 120)
            results = await pipe.execute()
            msg_count = results[2]

            if msg_count > MSG_PER_MINUTE:
                logger.warning(f"Rate limit: user {user_id} — {msg_count} msg/min")
                await event.answer(
                    "⏳ Слишком много сообщений. Подождите минуту.",
                    parse_mode="HTML",
                )
                return None
        except Exception as e:
            # Если Redis недоступен — пропускаем (graceful degradation)
            logger.debug(f"Rate limit Redis error: {e}")

        return await handler(event, data)

    async def check_ai_limit(self, user_id: int) -> bool:
        """Проверяет лимит AI вызовов в день. Вызывать из сервисов."""
        day_key = f"rl:ai:{user_id}:{time.strftime('%Y%m%d')}"
        try:
            count = await self.redis.incr(day_key)
            if count == 1:
                await self.redis.expire(day_key, 86400)
            return count <= AI_CALLS_PER_DAY
        except Exception:
            return True  # Graceful degradation

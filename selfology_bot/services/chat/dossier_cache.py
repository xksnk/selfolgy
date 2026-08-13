"""
DossierCacheMixin - кэширование досье в Redis + memory fallback.

Уровень: Молекула (зависимость от Redis + DB pool)
Ответственность: сериализация, десериализация, валидация актуальности
"""

import logging
import json
import hashlib
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class DossierCacheMixin:
    """
    Миксин для кэширования досье пользователей.

    Стратегия:
    1. Redis как основной кэш (TTL 1 час)
    2. In-memory dict как fallback
    3. Инвалидация по хэшу данных или порогу новых ответов
    """

    async def invalidate_dossier(self, user_id: int):
        """Инвалидировать кэш досье (вызывать после новых ответов)"""
        cache_key = f"dossier:{user_id}"

        if self.redis_client:
            try:
                await self.redis_client.delete(cache_key)
            except Exception as e:
                logger.warning(f"Redis delete failed: {e}")

        if user_id in self._cache:
            del self._cache[user_id]

        logger.info(f"Invalidated dossier for user {user_id}")

    async def _get_cached_dossier(self, user_id: int):
        """Получить досье из кэша (Redis -> memory fallback)"""
        from .user_dossier_service import UserDossier  # noqa: F811

        cache_key = f"dossier:{user_id}"

        # Сначала Redis
        if self.redis_client:
            try:
                data = await self.redis_client.get(cache_key)
                if data:
                    return self._deserialize_dossier(data)
            except Exception as e:
                logger.warning(f"Redis get failed: {e}")

        # Fallback to memory
        return self._cache.get(user_id)

    async def _cache_dossier(self, user_id: int, dossier):
        """Сохранить досье в кэш (Redis + memory)"""
        cache_key = f"dossier:{user_id}"

        # Redis
        if self.redis_client:
            try:
                data = self._serialize_dossier(dossier)
                await self.redis_client.setex(cache_key, self.cache_ttl, data)
            except Exception as e:
                logger.warning(f"Redis set failed: {e}")

        # Memory fallback
        self._cache[user_id] = dossier

    async def _is_dossier_valid(self, user_id: int, dossier) -> bool:
        """Проверить актуальность досье (по количеству ответов + хэш данных)"""
        if not self.db_pool:
            return True

        try:
            async with self.db_pool.acquire() as conn:
                # Проверяем количество ответов
                row = await conn.fetchrow("""
                    SELECT COUNT(*) as count
                    FROM selfology.user_answers_v2
                    WHERE user_id = $1
                """, user_id)

                current_count = row['count'] if row else 0

                # Если новых ответов >= threshold - нужно обновить
                if current_count - dossier.answers_count_at_generation >= self.update_threshold:
                    return False

                # Проверяем хэш данных
                current_hash = await self._compute_data_hash(user_id)
                if current_hash != dossier.raw_data_hash:
                    return False

                return True

        except Exception as e:
            logger.warning(f"Validity check failed: {e}")
            return True  # Безопасный fallback

    async def _compute_data_hash(self, user_id: int) -> str:
        """Вычислить хэш данных для отслеживания изменений"""
        if not self.db_pool:
            return ""

        try:
            async with self.db_pool.acquire() as conn:
                row = await conn.fetchrow("""
                    SELECT updated_at FROM selfology.digital_personality
                    WHERE user_id = $1
                """, user_id)

                if row and row['updated_at']:
                    return hashlib.md5(str(row['updated_at']).encode()).hexdigest()[:8]
        except Exception as e:
            logger.debug(f"Hash calculation failed for user {user_id}: {e}")

        return ""

    def _serialize_dossier(self, dossier) -> str:
        """Сериализовать досье для Redis"""
        return json.dumps({
            'user_id': dossier.user_id,
            'who': dossier.who,
            'top_goals': dossier.top_goals,
            'top_barriers': dossier.top_barriers,
            'patterns': dossier.patterns,
            'contradictions': dossier.contradictions,
            'hypothesis': dossier.hypothesis,
            'style_hints': dossier.style_hints,
            'generated_at': dossier.generated_at.isoformat() if dossier.generated_at else None,
            'answers_count_at_generation': dossier.answers_count_at_generation,
            'raw_data_hash': dossier.raw_data_hash
        })

    def _deserialize_dossier(self, data: str):
        """Десериализовать досье из Redis"""
        from .user_dossier_service import UserDossier

        try:
            d = json.loads(data)
            dossier = UserDossier(
                user_id=d['user_id'],
                who=d.get('who', ''),
                top_goals=d.get('top_goals', []),
                top_barriers=d.get('top_barriers', []),
                patterns=d.get('patterns', []),
                contradictions=d.get('contradictions', []),
                hypothesis=d.get('hypothesis', ''),
                style_hints=d.get('style_hints', {}),
                answers_count_at_generation=d.get('answers_count_at_generation', 0),
                raw_data_hash=d.get('raw_data_hash', '')
            )

            if d.get('generated_at'):
                dossier.generated_at = datetime.fromisoformat(d['generated_at'])

            return dossier
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.debug(f"Dossier deserialization failed: {e}")
            return None

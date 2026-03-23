"""
Модуль: memory.py
Уровень: Молекула (зависит от UserDAO, CoachVectorDAO, db_pool)
Ответственность: Загрузка контекста пользователя, personality, истории чата
Максимум строк: 250
"""

import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

import asyncpg

from services.message_analyzer import MessageAnalyzer
from selfology_bot.analysis.personality_extractor import PERSONALITY_LAYERS


@dataclass
class UserContext:
    """Контекст пользователя для персонализации ответов"""
    user_id: str
    personality_profile: Optional[Dict[str, Any]] = None
    recent_messages: List[Dict[str, Any]] = None
    insights_history: List[Dict[str, Any]] = None
    assessment_data: Optional[Dict[str, Any]] = None
    onboarding_answers: List[Dict[str, Any]] = None  # Ответы онбординга (работа, цели и т.д.)
    context_stories: List[Dict[str, Any]] = None  # Специальные вопросы (цели, дилеммы, контекст)
    current_mood: Optional[str] = None
    conversation_stage: str = "general"
    digital_profile: Optional[Dict[str, Any]] = None  # Rich данные из digital_personality


class MemoryManager:
    """
    Управление памятью/контекстом чата.

    Загружает personality из Qdrant -> PostgreSQL (fallback),
    историю сообщений, инсайты, onboarding-ответы.
    Redis-кеш для стабильных данных профиля (TTL 24ч).
    """

    # TTL кеша профиля: 24 часа (инвалидируется при обновлении профиля)
    PROFILE_CACHE_TTL = 86400

    def __init__(self, user_dao, vector_dao, coach_vector_dao, db_pool, analyzer: MessageAnalyzer, logger, context_window: int = 10, redis_client=None):
        self.user_dao = user_dao
        self.vector_dao = vector_dao
        self.coach_vector_dao = coach_vector_dao
        self.db_pool = db_pool
        self.analyzer = analyzer
        self.logger = logger
        self.context_window = context_window
        self.redis_client = redis_client

    async def _get_cached_profile(self, user_id: str):
        """Получить профиль из Redis кеша"""
        if not self.redis_client:
            return None
        try:
            data = await self.redis_client.get(f"profile_cache:{user_id}")
            if data:
                self.logger.debug(f"Profile cache HIT for user {user_id}")
                return json.loads(data)
        except Exception as e:
            self.logger.debug(f"Profile cache read failed: {e}")
        return None

    async def _cache_profile(self, user_id: str, profile_data: dict):
        """Сохранить профиль в Redis кеш (TTL 24ч)"""
        if not self.redis_client:
            return
        try:
            await self.redis_client.setex(
                f"profile_cache:{user_id}",
                self.PROFILE_CACHE_TTL,
                json.dumps(profile_data, ensure_ascii=False, default=str),
            )
            self.logger.debug(f"Profile cached for user {user_id}")
        except Exception as e:
            self.logger.debug(f"Profile cache write failed: {e}")

    async def load_user_context(self, user_id: str) -> UserContext:
        """
        Загрузить полный контекст пользователя для персонализации.

        Стабильные данные (профиль, personality) — из Redis кеша.
        Динамические (сообщения, mood) — всегда свежие из DB.
        """
        # Кеш: стабильные данные профиля (меняются только после онбординга)
        cached = await self._get_cached_profile(user_id)

        if cached:
            personality_vector = cached.get("personality")
            onboarding_answers = cached.get("onboarding_answers")
            context_stories = cached.get("context_stories")
            digital_profile = cached.get("digital_profile")
        else:
            # Полная загрузка из DB
            personality_vector = await self._load_personality(user_id)

            onboarding_answers = await self.user_dao.get_onboarding_answers(user_id, limit=30)
            if onboarding_answers:
                self.logger.info(f"Loaded {len(onboarding_answers)} onboarding answers for user {user_id}")

            context_stories = await self.user_dao.get_context_stories(user_id, limit=10)
            if context_stories:
                self.logger.info(f"Loaded {len(context_stories)} context stories for user {user_id}")

            digital_profile = await self._load_digital_profile(user_id)

            # Сохраняем в кеш
            await self._cache_profile(user_id, {
                "personality": personality_vector,
                "onboarding_answers": onboarding_answers,
                "context_stories": context_stories,
                "digital_profile": digital_profile,
            })

        # Всегда свежие: сообщения, настроение, стадия
        user_profile = await self.user_dao.get_user_profile(user_id)
        recent_messages = await self.user_dao.get_recent_chat_history(user_id, self.context_window)
        insights_history = await self.user_dao.get_user_insights(user_id, 10)
        current_mood = self.analyzer.analyze_mood(recent_messages)
        conversation_stage = self.analyzer.determine_stage(user_profile, recent_messages)

        return UserContext(
            user_id=user_id,
            personality_profile=personality_vector,
            recent_messages=recent_messages,
            insights_history=insights_history,
            assessment_data=user_profile.get("assessment_stats") if user_profile else None,
            onboarding_answers=onboarding_answers,
            context_stories=context_stories,
            digital_profile=digital_profile,
            current_mood=current_mood,
            conversation_stage=conversation_stage,
        )

    async def _load_personality(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Загрузить personality: Qdrant -> PostgreSQL fallback -> None"""
        personality_vector = None

        # Попытка 1: Qdrant (быстрый)
        if self.coach_vector_dao:
            try:
                personality_vector = await self.coach_vector_dao.get_current_personality_vector(int(user_id))
                if personality_vector:
                    self.logger.info(f"Loaded personality from Qdrant for user {user_id}")
            except Exception as e:
                self.logger.warning(f"Qdrant personality load failed: {e}")

        # Попытка 2: PostgreSQL (fallback)
        if not personality_vector and self.db_pool:
            try:
                personality_vector = await self._load_personality_from_postgres(int(user_id))
                if personality_vector:
                    self.logger.info(f"Loaded personality from PostgreSQL for user {user_id}")
            except Exception as e:
                self.logger.warning(f"PostgreSQL personality load failed: {e}")

        if not personality_vector:
            self.logger.warning(f"No personality data for user {user_id}")

        return personality_vector

    async def _load_personality_from_postgres(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Fallback: загрузить personality из PostgreSQL таблицы digital_personality"""
        if not self.db_pool:
            return None

        async with self.db_pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT
                    identity, interests, goals, barriers, relationships,
                    values, current_state, skills, experiences, health,
                    total_answers_analyzed, last_updated, completeness_score
                FROM selfology.digital_personality
                WHERE user_id = $1
            """, user_id)

        if not row:
            return None

        # Формируем summary из всех 10 слоёв (контракт: prompts.py:273 читает traits.big_five)
        summary = {}
        for layer in PERSONALITY_LAYERS:
            data = row[layer]
            if isinstance(data, str):
                data = json.loads(data)
            if data:
                summary[layer] = data

        return {
            "user_id": user_id,
            "traits": {"big_five": {}},
            "summary": summary,
            "source": "postgresql",
            "total_answers": row["total_answers_analyzed"] or 0,
            "completeness": row["completeness_score"] or 0.0,
            "updated_at": row["last_updated"].isoformat() if row["last_updated"] else None,
        }

    async def _load_digital_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Загрузить rich данные из digital_personality (интересы, цели, барьеры)"""
        if not self.db_pool:
            return None

        try:
            async with self.db_pool.acquire() as conn:
                row = await conn.fetchrow("""
                    SELECT identity, interests, goals, barriers, values, skills,
                           current_state, relationships, experiences, health
                    FROM selfology.digital_personality
                    WHERE user_id = $1
                """, int(user_id))

            if not row:
                return None

            profile = {}
            for col in PERSONALITY_LAYERS:
                data = row[col]
                if isinstance(data, str):
                    data = json.loads(data)
                if data:
                    profile[col] = data

            if profile:
                counts = ", ".join(
                    f"{k}: {len(v) if isinstance(v, list) else 1}"
                    for k, v in profile.items()
                )
                self.logger.info(f"Loaded digital profile for user {user_id} ({counts})")

            return profile or None

        except Exception as e:
            self.logger.warning(f"Failed to load digital profile: {e}")
            return None

    async def get_conversation_history(self, user_id: str, limit: int = 20) -> list:
        """Получить форматированную историю чата"""
        messages = await self.user_dao.get_recent_chat_history(user_id, limit)

        formatted_history = []
        for msg in messages:
            formatted_history.append({
                "timestamp": msg["timestamp"].isoformat(),
                "type": msg["message_type"],
                "content": (
                    msg["content"][:200] + "..."
                    if len(msg["content"]) > 200
                    else msg["content"]
                ),
                "ai_model": msg.get("ai_model_used"),
            })

        return formatted_history

    async def extract_personality_updates(
        self, message: str
    ) -> Optional[Dict[str, float]]:
        """Извлечь обновления personality из текста сообщения"""
        updates = {}
        message_lower = message.lower()

        # Индикаторы открытости
        if any(word in message_lower for word in ["новое", "творчество", "идея", "эксперимент"]):
            updates["openness"] = 0.05

        # Индикаторы добросовестности
        if any(word in message_lower for word in ["план", "организация", "дисциплина", "цель"]):
            updates["conscientiousness"] = 0.05

        # Индикаторы экстраверсии
        if any(word in message_lower for word in ["люди", "компания", "общение", "вечеринка"]):
            updates["extraversion"] = 0.05

        # Индикаторы доброжелательности
        if any(word in message_lower for word in ["помощь", "доброта", "сотрудничество"]):
            updates["agreeableness"] = 0.05

        return updates if updates else None

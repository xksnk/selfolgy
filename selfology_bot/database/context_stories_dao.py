"""
Context Stories DAO Mixin - операции с контекстными историями пользователей

Извлечено из onboarding_dao.py.
Мixin подключается к OnboardingDAO через наследование.
"""

import logging
import json
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class ContextStoriesMixin:
    """
    Mixin для работы с контекстными историями пользователей.

    Зависимости (от OnboardingDAO):
    - self.db: DatabaseService
    """

    async def save_context_story(
        self,
        user_id: int,
        session_id: Optional[int],
        story_text: str,
        story_type: str = 'onboarding_intro',
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Сохранить контекстную историю пользователя

        Args:
            user_id: ID пользователя
            session_id: ID сессии онбординга (может быть None для внесессионных историй)
            story_text: Текст истории
            story_type: Тип истории (onboarding_intro, crisis_context, goal_setting, etc.)
            metadata: Дополнительные метаданные (tags, sentiment, etc.)

        Returns:
            ID созданной записи истории
        """
        try:
            async with self.db.get_connection() as conn:
                story_id = await conn.fetchval("""
                    INSERT INTO user_context_stories (
                        user_id, session_id, story_text,
                        story_type, metadata
                    ) VALUES ($1, $2, $3, $4, $5)
                    RETURNING id
                """,
                    user_id,
                    session_id,
                    story_text,
                    story_type,
                    json.dumps(metadata or {}, ensure_ascii=False)
                )

                logger.info(f"📖 Saved context story {story_id} for user {user_id} (type: {story_type})")
                return story_id

        except Exception as e:
            logger.error(f"❌ Error saving context story for user {user_id}: {e}")
            raise

    async def save_context_story_analysis(
        self,
        context_story_id: int,
        analysis_result: Dict[str, Any]
    ) -> int:
        """
        Сохранить AI анализ контекстной истории

        Args:
            context_story_id: ID контекстной истории
            analysis_result: Результат анализа из AnswerAnalyzer

        Returns:
            ID созданной записи анализа
        """
        try:
            processing_meta = analysis_result.get("processing_metadata", {})
            quality_meta = analysis_result.get("quality_metadata", {})
            psychological = analysis_result.get("psychological_analysis", {})
            traits = analysis_result.get("personality_traits", {})
            router_rec = analysis_result.get("router_recommendations", {})

            async with self.db.get_connection() as conn:
                analysis_id = await conn.fetchval("""
                    INSERT INTO answer_analysis (
                        context_story_id, analysis_version, psychological_insights,
                        trait_scores, emotional_state, fatigue_level,
                        next_question_hints, ai_model_used, processing_time_ms,
                        raw_ai_response, debug_priority, quality_score,
                        confidence_score, special_situation, is_milestone
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                    RETURNING id
                """,
                    context_story_id,
                    analysis_result.get("analysis_version", "2.0"),
                    json.dumps(psychological.get("insights", {}), ensure_ascii=False),
                    json.dumps(traits, ensure_ascii=False),
                    psychological.get("emotional_assessment", {}).get("primary", "neutral"),
                    quality_meta.get("fatigue_indicators", 0.0),
                    json.dumps(router_rec, ensure_ascii=False),
                    processing_meta.get("model_used", "unknown"),
                    processing_meta.get("processing_time_ms", 0),
                    json.dumps(analysis_result, ensure_ascii=False),
                    1 if processing_meta.get("special_situation") else 0,
                    quality_meta.get("overall_reliability", 0.0),
                    quality_meta.get("data_completeness", 0.0),
                    processing_meta.get("special_situation"),
                    processing_meta.get("special_situation") == "breakthrough"
                )

                logger.info(f"💾 Saved context story analysis {analysis_id} for story {context_story_id}")
                return analysis_id

        except Exception as e:
            logger.error(f"❌ Error saving context story analysis for story {context_story_id}: {e}")
            raise

    async def get_user_context_stories(
        self,
        user_id: int,
        story_type: Optional[str] = None,
        limit: int = 10,
        include_analysis: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Получить контекстные истории пользователя

        Args:
            user_id: ID пользователя
            story_type: Фильтр по типу истории (опционально)
            limit: Максимальное количество записей
            include_analysis: Включить результаты анализа

        Returns:
            Список историй с опциональным анализом
        """
        try:
            async with self.db.get_connection() as conn:
                if include_analysis:
                    if story_type:
                        rows = await conn.fetch("""
                            SELECT * FROM context_stories_with_analysis
                            WHERE user_id = $1 AND story_type = $2
                            ORDER BY created_at DESC
                            LIMIT $3
                        """, user_id, story_type, limit)
                    else:
                        rows = await conn.fetch("""
                            SELECT * FROM context_stories_with_analysis
                            WHERE user_id = $1
                            ORDER BY created_at DESC
                            LIMIT $2
                        """, user_id, limit)
                else:
                    if story_type:
                        rows = await conn.fetch("""
                            SELECT id, user_id, session_id, story_text, story_type,
                                   story_source, created_at, metadata
                            FROM user_context_stories
                            WHERE user_id = $1 AND story_type = $2 AND is_active = true
                            ORDER BY created_at DESC
                            LIMIT $3
                        """, user_id, story_type, limit)
                    else:
                        rows = await conn.fetch("""
                            SELECT id, user_id, session_id, story_text, story_type,
                                   story_source, created_at, metadata
                            FROM user_context_stories
                            WHERE user_id = $1 AND is_active = true
                            ORDER BY created_at DESC
                            LIMIT $2
                        """, user_id, limit)

                stories = [dict(row) for row in rows]
                logger.debug(f"📚 Retrieved {len(stories)} context stories for user {user_id}")
                return stories

        except Exception as e:
            logger.error(f"❌ Error getting context stories for user {user_id}: {e}")
            return []

    async def search_context_stories(
        self,
        user_id: int,
        search_query: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Полнотекстовый поиск по контекстным историям пользователя

        Args:
            user_id: ID пользователя
            search_query: Поисковый запрос
            limit: Максимальное количество результатов

        Returns:
            Список найденных историй с relevance score
        """
        try:
            async with self.db.get_connection() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM search_user_context_stories($1, $2, $3)
                """, user_id, search_query, limit)

                results = []
                for row in rows:
                    results.append({
                        'story_id': row['story_id'],
                        'story_text': row['story_text'],
                        'story_type': row['story_type'],
                        'created_at': row['created_at'].isoformat() if row['created_at'] else None,
                        'relevance': float(row['relevance'])
                    })

                logger.debug(f"🔍 Found {len(results)} stories for query '{search_query}' (user {user_id})")
                return results

        except Exception as e:
            logger.error(f"❌ Error searching context stories for user {user_id}: {e}")
            return []

    async def deactivate_context_story(self, story_id: int) -> None:
        """Деактивировать (мягкое удаление) контекстной истории"""
        try:
            async with self.db.get_connection() as conn:
                await conn.execute("""
                    UPDATE user_context_stories
                    SET is_active = false, updated_at = NOW()
                    WHERE id = $1
                """, story_id)

                logger.info(f"🗑️ Deactivated context story {story_id}")

        except Exception as e:
            logger.error(f"❌ Error deactivating context story {story_id}: {e}")
            raise

    async def get_session_context_story(self, session_id: int) -> Optional[Dict[str, Any]]:
        """
        Получить контекстную историю для конкретной сессии онбординга

        Args:
            session_id: ID сессии

        Returns:
            Данные истории с анализом (если есть) или None
        """
        try:
            async with self.db.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT * FROM context_stories_with_analysis
                    WHERE session_id = $1
                    ORDER BY created_at DESC
                    LIMIT 1
                """, session_id)

                if row:
                    return dict(row)
                return None

        except Exception as e:
            logger.error(f"❌ Error getting context story for session {session_id}: {e}")
            return None

"""
Analysis DAO Mixin - операции с результатами AI анализа

Извлечено из onboarding_dao.py.
Мixin подключается к OnboardingDAO через наследование.
"""

import logging
import json
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class AnalysisDaoMixin:
    """
    Mixin для работы с результатами анализа ответов.

    Зависимости (от OnboardingDAO):
    - self.db: DatabaseService
    """

    async def get_session_analysis_insights(self, session_id: int) -> List[Dict[str, Any]]:
        """
        Получить AI анализ всех ответов в сессии для умного роутинга

        Args:
            session_id: ID сессии

        Returns:
            Список с insights из анализа
        """
        try:
            async with self.db.get_connection() as conn:
                rows = await conn.fetch("""
                    SELECT
                        ua.question_json_id,
                        ua.raw_answer,
                        aa.emotional_state,
                        aa.quality_score,
                        aa.confidence_score,
                        aa.special_situation,
                        aa.next_question_hints,
                        qm.domain
                    FROM user_answers_new ua
                    LEFT JOIN answer_analysis aa ON aa.user_answer_id = ua.id
                    LEFT JOIN questions_metadata qm ON qm.json_id = ua.question_json_id
                    WHERE ua.session_id = $1
                    ORDER BY ua.answered_at ASC
                """, session_id)

                insights = []
                for row in rows:
                    insights.append({
                        'question_id': row['question_json_id'],
                        'answer': row['raw_answer'],
                        'emotional_state': row['emotional_state'],
                        'quality_score': row['quality_score'] or 0.0,
                        'confidence_score': row['confidence_score'] or 0.0,
                        'special_situation': row['special_situation'],
                        'next_question_hints': row['next_question_hints'] or {},
                        'domain': row['domain']
                    })

                logger.debug(f"📊 Retrieved {len(insights)} analysis insights for session {session_id}")
                return insights

        except Exception as e:
            logger.error(f"❌ Error getting session analysis insights for session {session_id}: {e}")
            return []

    async def save_analysis_result(
        self,
        user_answer_id: int,
        analysis_result: Dict[str, Any]
    ) -> int:
        """
        Сохранить результат анализа ответа в БД

        Args:
            user_answer_id: ID ответа пользователя
            analysis_result: Полный результат анализа из AnswerAnalyzer

        Returns:
            ID созданной записи анализа
        """

        try:
            processing_meta = analysis_result.get("processing_metadata", {})
            quality_meta = analysis_result.get("quality_metadata", {})
            psychological = analysis_result.get("psychological_analysis", {})
            traits = analysis_result.get("personality_traits", {})
            router_rec = analysis_result.get("router_recommendations", {})

            # trait_scores: CHECK constraint требует ключи version, big_five, timestamp
            from datetime import datetime
            trait_scores = {
                "version": "2.0",
                "big_five": traits.get("big_five", {}),
                "timestamp": datetime.now().isoformat(),
                **{k: v for k, v in traits.items() if k != "big_five"}
            }

            async with self.db.get_connection() as conn:
                analysis_id = await conn.fetchval("""
                    INSERT INTO selfology.answer_analysis (
                        user_answer_id, analysis_version, psychological_insights,
                        trait_scores, emotional_state, fatigue_level,
                        next_question_hints, ai_model_used, processing_time_ms,
                        raw_ai_response, debug_priority, quality_score,
                        confidence_score, special_situation, is_milestone
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                    RETURNING id
                """,
                    user_answer_id,
                    analysis_result.get("analysis_version", "2.0"),
                    json.dumps(psychological.get("insights", {}), ensure_ascii=False),
                    json.dumps(trait_scores, ensure_ascii=False),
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

                logger.info(f"💾 Analysis saved with ID {analysis_id} for answer {user_answer_id}")
                return analysis_id

        except Exception as e:
            logger.error(f"❌ Error saving analysis for answer {user_answer_id}: {e}")
            raise

    # Методы update_vectorization_status, update_dp_update_status,
    # mark_background_task_completed, increment_retry_count удалены (Mar 2026):
    # Ссылались на несуществующие колонки в answer_analysis
    # (vectorization_status, dp_update_status, background_task_duration_ms, retry_count)

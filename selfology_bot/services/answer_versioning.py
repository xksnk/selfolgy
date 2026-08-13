"""
Answer Versioning Mixin - версионирование ответов и обработка коррекций.

Уровень: Молекула (зависит от VectorService, AI clients)
Отвечает за: коррекция ответов, расчёт влияния на вектор личности,
            хранение инсайтов, обновление personality vector.
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone
from dataclasses import asdict

from ..ai.router import AIModel
from ..core.error_handling import handle_errors, ErrorCode

logger = logging.getLogger(__name__)


class AnswerVersioningMixin:
    """
    Mixin для версионирования ответов и управления коррекциями.
    Требует: self.vector_service, self.answer_versions, self.active_insights,
             self.log_error(), self.log_user_action()
    """

    @handle_errors(ErrorCode.AI_API_ERROR, "Ошибка обработки коррекции ответа")
    async def handle_answer_correction(self, user_id: int, original_question_id: str,
                                       new_answer: str, correction_reason: str) -> Dict[str, Any]:
        """
        Обработка коррекции предыдущего ответа на вопрос.
        Создаёт новую версию ответа и пересчитывает вектор.
        """

        # Получаем предыдущие версии ответов
        if user_id not in self.answer_versions:
            self.answer_versions[user_id] = {}

        question_versions = self.answer_versions[user_id].get(original_question_id, [])

        # Создаём новую версию
        new_version = {
            "version": len(question_versions) + 1,
            "answer": new_answer,
            "correction_reason": correction_reason,
            "timestamp": datetime.now(timezone.utc),
            "is_current": True
        }

        # Помечаем предыдущие версии как superseded
        for version in question_versions:
            version["is_current"] = False

        question_versions.append(new_version)
        self.answer_versions[user_id][original_question_id] = question_versions

        # Анализируем новый ответ и пересчитываем вектор
        try:
            from .intelligent_questioning import intelligent_questioning

            question = intelligent_questioning.question_core.get_question(original_question_id)
            if question:
                # Старый анализ для сравнения
                old_analysis = question_versions[-2].get("analysis") if len(question_versions) > 1 else {}

                # Анализируем новый ответ
                new_analysis = await intelligent_questioning._analyze_answer_with_ai(
                    question=question,
                    answer=new_answer,
                    model=question["processing_hints"]["recommended_model"],
                    user_context=await intelligent_questioning._get_user_context(user_id)
                )

                new_version["analysis"] = new_analysis

                # Рассчитываем коррекции вектора
                vector_corrections = await self._calculate_answer_correction_impact(
                    question, old_analysis, new_analysis
                )

                # Применяем коррекции к вектору
                if vector_corrections:
                    await self.vector_service.apply_vector_corrections(
                        user_id=str(user_id),
                        corrections=vector_corrections,
                        source=f"answer_correction_{original_question_id}_v{new_version['version']}"
                    )

                # Логируем коррекцию
                self.log_user_action(
                    "answer_corrected",
                    user_id,
                    question_id=original_question_id,
                    version=new_version["version"],
                    reason=correction_reason
                )

                return {
                    "correction_applied": True,
                    "new_version": new_version["version"],
                    "vector_corrections": vector_corrections,
                    "analysis": new_analysis
                }

        except Exception as e:
            self.log_error("ANSWER_CORRECTION_ERROR", f"Failed to process correction: {e}", user_id)

        return {
            "correction_applied": False,
            "error": "processing_failed"
        }

    async def _store_chat_insight(self, insight):
        """Сохранение инсайта в БД и векторное хранилище"""

        # Сохраняем в PostgreSQL (нужна таблица)
        insight_data = asdict(insight)

        # Сохраняем в векторную БД для семантического поиска
        await self.vector_service.store_insight(
            user_id=insight.user_id,
            insight_text=insight.insight_text,
            insight_type=insight.insight_type,
            metadata={
                "domain": insight.domain,
                "depth_level": insight.depth_level,
                "confidence": insight.confidence,
                "related_questions": insight.related_question_ids,
                "timestamp": insight.timestamp.isoformat()
            }
        )

        # Обновляем кэш активных инсайтов
        if insight.user_id not in self.active_insights:
            self.active_insights[insight.user_id] = []

        self.active_insights[insight.user_id].append(insight)

    async def _apply_insight_to_vector(self, insight):
        """Применение влияния инсайта на вектор личности пользователя"""

        if insight.vector_impact:
            await self.vector_service.update_user_personality_dimensions(
                user_id=insight.user_id,
                dimension_updates=insight.vector_impact,
                source_question=f"chat_insight_{insight.timestamp.isoformat()}",
                confidence=insight.confidence
            )

    async def _calculate_insight_vector_impact(self, insight_text: str, analysis: Dict, related_questions: List[Dict]) -> Dict[str, float]:
        """Расчёт влияния инсайта на вектор личности"""

        domain = analysis["psychological_domain"]
        depth = analysis["depth_level"]
        markers = analysis.get("psychological_markers", {})

        # Базовое влияние по домену
        domain_impact_mapping = {
            "IDENTITY": {"self_awareness": 0.1, "identity_clarity": 0.1},
            "EMOTIONS": {"emotional_intelligence": 0.1, "emotional_stability": 0.05},
            "RELATIONSHIPS": {"social_skills": 0.05, "empathy": 0.1},
            "WORK": {"achievement_orientation": 0.05, "career_clarity": 0.1}
        }

        base_impact = domain_impact_mapping.get(domain, {"general_insight": 0.05})

        # Множитель по глубине
        depth_multipliers = {
            "SURFACE": 0.5,
            "CONSCIOUS": 1.0,
            "EDGE": 1.5
        }

        multiplier = depth_multipliers.get(depth, 1.0)

        # Применяем психологические маркеры
        vector_impact = {}
        for dimension, base_value in base_impact.items():
            final_value = base_value * multiplier

            # Если есть специфичные маркеры — учитываем
            if dimension in markers:
                final_value *= markers[dimension]

            vector_impact[dimension] = round(final_value, 3)

        return vector_impact

    async def _calculate_answer_correction_impact(self, question: Dict, old_analysis: Dict, new_analysis: Dict) -> Dict[str, float]:
        """Расчёт коррекций вектора при изменении ответа"""

        if not old_analysis or not new_analysis:
            return {}

        corrections = {}

        # Сравниваем ключевые психологические маркеры
        old_markers = old_analysis.get("personality_markers", {})
        new_markers = new_analysis.get("personality_markers", {})

        for marker in set(old_markers.keys()) | set(new_markers.keys()):
            old_value = old_markers.get(marker, 0.0)
            new_value = new_markers.get(marker, 0.0)

            difference = new_value - old_value
            if abs(difference) > 0.1:  # Только значимые изменения
                corrections[marker] = difference

        return corrections

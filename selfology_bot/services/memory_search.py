"""
Memory Search Mixin - поиск и извлечение инсайтов из чата.

Уровень: Молекула (зависит от VectorService, AI clients)
Отвечает за: обнаружение спонтанных инсайтов, поиск связанных вопросов,
            создание виртуальных вопросов, сводка инсайтов пользователя.
"""

import json
import logging
import re
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone, timedelta

from ..ai.clients import ai_client_manager
from ..ai.router import AIModel

logger = logging.getLogger(__name__)


class MemorySearchMixin:
    """
    Mixin для поиска и извлечения инсайтов.
    Требует: self.vector_service, self.active_insights,
             self.log_error(), self.log_user_action(), self._parse_json_response()
    """

    async def _find_related_core_questions(self, message: str, domain: str) -> List[Dict]:
        """
        Поиск вопросов из intelligent core, связанных с сообщением пользователя.
        """

        try:
            from .intelligent_questioning import intelligent_questioning

            # Ищем вопросы в том же домене
            domain_questions = intelligent_questioning.question_core.search_questions(
                domain=domain,
                depth_level="CONSCIOUS"
            )

            # AI определяет наиболее релевантные вопросы
            relevance_analysis = await ai_client_manager.generate_response(
                model=AIModel.GPT_4O_MINI,
                messages=[{
                    "role": "user",
                    "content": f"""
Пользователь сказал: "{message}"

Какие из этих вопросов наиболее связаны с его утверждением?
Верните JSON: {{"relevant_question_ids": ["q_xxx", "q_yyy"], "relevance_scores": [0.9, 0.7]}}

Вопросы для анализа:
{json.dumps([{"id": q["id"], "text": q["text"]} for q in domain_questions[:20]], ensure_ascii=False)}
                    """
                }],
                max_tokens=200
            )

            # Парсим результаты релевантности
            relevance_data = self._parse_json_response(relevance_analysis)
            relevant_ids = relevance_data.get("relevant_question_ids", [])

            # Возвращаем релевантные вопросы (максимум 3)
            return [
                q for q in domain_questions
                if q["id"] in relevant_ids
            ][:3]

        except Exception as e:
            self.log_error("RELATED_QUESTIONS_ERROR", f"Failed to find related questions: {e}")
            return []

    async def detect_spontaneous_insights(self, user_id: int, chat_message: str) -> List[Dict]:
        """
        Обнаружение спонтанных инсайтов в сообщении пользователя.
        Ищет паттерны вроде "я понял что...", "оказывается...", "теперь я вижу..."
        """

        # Паттерны распознавания инсайтов
        insight_patterns = [
            r"я понял\s+что\s+(.+)",
            r"оказывается\s+(.+)",
            r"интересно\s+что\s+(.+)",
            r"теперь\s+я\s+вижу\s+(.+)",
            r"это\s+объясняет\s+(.+)",
            r"получается\s+(.+)",
            r"значит\s+(.+)",
            r"ага\s*[,!]*\s*(.+)",
            r"блин\s*[,!]*\s+(.+)",
            r"вот\s+оно\s+что\s*[,!]*\s*(.+)"
        ]

        detected_insights = []

        for pattern in insight_patterns:
            matches = re.finditer(pattern, chat_message.lower(), re.IGNORECASE)

            for match in matches:
                insight_text = match.group(1).strip()

                if len(insight_text) > 10:  # Только осмысленные инсайты

                    # Анализируем инсайт через AI
                    insight_analysis = await self._analyze_spontaneous_insight(
                        user_id, insight_text, chat_message
                    )

                    if insight_analysis["is_meaningful"]:
                        # Находим или создаём связанные вопросы
                        related_questions = await self._find_or_create_insight_questions(
                            insight_text,
                            insight_analysis["domain"]
                        )

                        # Создаём запись инсайта
                        insight_record = {
                            "text": insight_text,
                            "trigger_context": chat_message,
                            "analysis": insight_analysis,
                            "related_questions": related_questions,
                            "capture_timestamp": datetime.now(timezone.utc).isoformat()
                        }

                        detected_insights.append(insight_record)

        # Сохраняем значимые инсайты
        if detected_insights:
            await self._store_spontaneous_insights(user_id, detected_insights)

            self.log_user_action(
                "spontaneous_insights_detected",
                user_id,
                insights_count=len(detected_insights),
                context={"insights": [i["text"] for i in detected_insights]}
            )

        return detected_insights

    async def _analyze_spontaneous_insight(self, user_id: int, insight_text: str, full_context: str) -> Dict[str, Any]:
        """
        Анализ психологической значимости спонтанного инсайта.
        """

        system_prompt = """
Вы - эксперт психолог, анализирующий спонтанный инсайт пользователя.

Определите психологическую значимость инсайта и верните JSON:
{
  "is_meaningful": true/false,
  "domain": "IDENTITY/EMOTIONS/RELATIONSHIPS/WORK/MONEY/HEALTH/CREATIVITY/SPIRITUALITY/PAST/FUTURE/LIFESTYLE/THOUGHTS",
  "depth_level": "SURFACE/CONSCIOUS/EDGE",
  "insight_type": "self_awareness/pattern_recognition/emotional_understanding/behavioral_change/value_clarification",
  "psychological_markers": {
    "self_reflection": 0.0-1.0,
    "emotional_awareness": 0.0-1.0,
    "behavioral_insight": 0.0-1.0,
    "growth_potential": 0.0-1.0
  },
  "vector_implications": {
    "dimensions_affected": ["dimension1", "dimension2"],
    "expected_changes": {"dimension1": 0.1, "dimension2": -0.2}
  },
  "significance": "low/medium/high",
  "requires_follow_up": true/false
}

Анализируйте глубоко психологические значения и паттерны.
        """

        messages = [{
            "role": "user",
            "content": f"""
Инсайт пользователя: "{insight_text}"
Контекст сообщения: "{full_context}"

Проанализируйте психологическую значимость.
            """
        }]

        try:
            analysis_result = await ai_client_manager.generate_response(
                model=AIModel.GPT_4,  # GPT-4 для анализа инсайтов
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=400
            )

            return self._parse_json_response(analysis_result)

        except Exception as e:
            self.log_error("INSIGHT_ANALYSIS_ERROR", f"Failed to analyze insight: {e}", user_id)

            # Fallback — считаем инсайт значимым (консервативно)
            return {
                "is_meaningful": True,
                "domain": "THOUGHTS",
                "depth_level": "CONSCIOUS",
                "significance": "medium",
                "confidence": 0.3
            }

    async def _find_or_create_insight_questions(self, insight_text: str, domain: str) -> List[Dict]:
        """
        Поиск существующих вопросов, связанных с инсайтом, или создание виртуальных.
        """

        try:
            from .intelligent_questioning import intelligent_questioning

            # Сначала ищем существующие вопросы
            domain_questions = intelligent_questioning.question_core.search_questions(
                domain=domain,
                depth_level="CONSCIOUS"
            )

            # Семантический поиск наиболее релевантных
            if domain_questions:
                # Генерируем embedding для инсайта
                insight_embedding = await self.vector_service.generate_embedding(insight_text)

                # Находим похожие вопросы (упрощённо — в проде через vector similarity)
                related_questions = domain_questions[:3]  # Топ-3 из домена

                return related_questions

            # Если подходящих нет — создаём виртуальный вопрос
            virtual_question = await self._create_virtual_question_for_insight(insight_text, domain)
            return [virtual_question] if virtual_question else []

        except Exception as e:
            self.log_error("INSIGHT_QUESTIONS_ERROR", f"Failed to find related questions: {e}")
            return []

    async def _create_virtual_question_for_insight(self, insight_text: str, domain: str) -> Optional[Dict]:
        """
        Создание виртуального вопроса, который мог бы привести к данному инсайту.
        """

        system_prompt = f"""
На основе инсайта пользователя создайте психологический вопрос, который мог бы привести к такому пониманию.

Требования:
- Домен: {domain}
- Вопрос должен быть глубоким и провоцирующим размышления
- Безопасный для эмоционального состояния
- В стиле профессионального психолога

Верните JSON:
{{
  "question_text": "текст вопроса",
  "classification": {{
    "journey_stage": "EXPLORING",
    "depth_level": "CONSCIOUS/EDGE",
    "domain": "{domain}",
    "energy_dynamic": "PROCESSING"
  }},
  "psychology": {{
    "complexity": 3,
    "emotional_weight": 2,
    "safety_level": 3,
    "trust_requirement": 3
  }}
}}
        """

        messages = [{
            "role": "user",
            "content": f"Инсайт пользователя: '{insight_text}'"
        }]

        try:
            question_result = await ai_client_manager.generate_response(
                model=AIModel.CLAUDE_SONNET,  # Лучшая модель для генерации вопросов
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=300
            )

            question_data = self._parse_json_response(question_result)

            # Метаданные виртуального вопроса
            question_data["id"] = f"v_{user_id}_{int(datetime.now().timestamp())}"
            question_data["source_system"] = "ai_generated_from_insight"
            question_data["is_virtual"] = True
            question_data["original_insight"] = insight_text

            return question_data

        except Exception as e:
            self.log_error("VIRTUAL_QUESTION_ERROR", f"Failed to create virtual question: {e}")
            return None

    async def get_user_insights_summary(self, user_id: int, days: int = 7) -> Dict[str, Any]:
        """
        Сводка инсайтов пользователя за указанный период.
        """

        user_insights = self.active_insights.get(str(user_id), [])

        # Фильтруем по периоду
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        recent_insights = [
            i for i in user_insights
            if i.timestamp > cutoff_date
        ]

        # Категоризация инсайтов
        insights_by_domain = {}
        insights_by_type = {}

        for insight in recent_insights:
            domain = insight.domain
            insight_type = insight.insight_type

            if domain not in insights_by_domain:
                insights_by_domain[domain] = []
            insights_by_domain[domain].append(insight.insight_text)

            if insight_type not in insights_by_type:
                insights_by_type[insight_type] = []
            insights_by_type[insight_type].append(insight.insight_text)

        return {
            "total_insights": len(recent_insights),
            "insights_by_domain": insights_by_domain,
            "insights_by_type": insights_by_type,
            "average_confidence": sum(i.confidence for i in recent_insights) / len(recent_insights) if recent_insights else 0,
            "most_active_domain": max(insights_by_domain.keys(), key=lambda k: len(insights_by_domain[k])) if insights_by_domain else None
        }

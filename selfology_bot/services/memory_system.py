"""
Enhanced Memory System for Selfology - Chat Insights & Answer Versioning.

Уровень: Организм (композиция из MemorySearchMixin + AnswerVersioningMixin)
Отвечает за: анализ важности сообщений, создание инсайтов,
            публичный API системы памяти.
"""

import json
import logging
import re
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone
from dataclasses import dataclass

from .vector_service import VectorService
from .user_service import UserService
from .memory_search import MemorySearchMixin
from .answer_versioning import AnswerVersioningMixin
from ..ai.clients import ai_client_manager
from ..ai.router import AIModel, AIRouter
from ..core.logging import LoggerMixin
from ..core.error_handling import handle_errors, ErrorCode

logger = logging.getLogger(__name__)


@dataclass
class ChatInsight:
    """Structured representation of chat insight"""
    user_id: str
    insight_text: str
    insight_type: str  # factual_update, emotional_insight, behavioral_pattern, value_expression
    domain: str        # IDENTITY, EMOTIONS, etc.
    depth_level: str   # SURFACE, CONSCIOUS, EDGE
    confidence: float  # AI confidence in insight importance
    trigger_context: str  # What triggered this insight
    related_question_ids: List[str]  # Connected core questions
    vector_impact: Dict[str, float]  # Impact on personality vector
    timestamp: datetime
    supersedes: Optional[str] = None  # ID of previous insight it replaces


class EnhancedMemorySystem(MemorySearchMixin, AnswerVersioningMixin, LoggerMixin):
    """
    Основная система памяти — композиция из миксинов:
    1. MemorySearchMixin — поиск инсайтов, спонтанные инсайты, виртуальные вопросы
    2. AnswerVersioningMixin — версионирование ответов, коррекции вектора
    3. LoggerMixin — логирование

    Публичный API:
    - analyze_chat_message_importance() — определяет важность сообщения
    - create_chat_insight() — создаёт инсайт из важного сообщения
    - detect_spontaneous_insights() — находит инсайты в тексте (из MemorySearchMixin)
    - handle_answer_correction() — коррекция ответа (из AnswerVersioningMixin)
    - get_user_insights_summary() — сводка инсайтов (из MemorySearchMixin)
    """

    def __init__(self):
        self.vector_service = VectorService()
        self.user_service = UserService()
        self.ai_router = AIRouter()

        # In-memory хранилище активных сессий (production: Redis)
        self.active_insights = {}  # user_id -> List[ChatInsight]
        self.answer_versions = {}  # user_id -> {question_id -> List[versions]}

    @handle_errors(ErrorCode.AI_API_ERROR, "Ошибка анализа важности сообщения")
    async def analyze_chat_message_importance(self, user_id: int, message: str,
                                              conversation_context: List[str] = None) -> Dict[str, Any]:
        """
        Анализ важности сообщения для психологического профиля.
        Определяет, стоит ли запомнить информацию.
        """

        # Промпт для анализа важности
        system_prompt = """
Вы - AI система анализа важности информации для психологического профиля.

Проанализируйте сообщение пользователя и определите, содержит ли оно информацию,
которую стоит запомнить для углубления понимания его личности.

Верните JSON:
{
  "should_remember": true/false,
  "importance_score": 0.0-1.0,
  "memory_type": "factual_update/emotional_insight/behavioral_pattern/value_expression/goal_statement/belief_change",
  "extracted_insights": ["инсайт1", "инсайт2"],
  "psychological_domain": "IDENTITY/EMOTIONS/RELATIONSHIPS/WORK/etc",
  "depth_level": "SURFACE/CONSCIOUS/EDGE",
  "confidence": 0.0-1.0,
  "reasoning": "почему это важно запомнить"
}

ПРИМЕРЫ ВАЖНОЙ ИНФОРМАЦИИ:
- Личностные паттерны: "Я всегда откладываю сложные разговоры"
- Эмоциональные инсайты: "Понял что злюсь когда чувствую себя непонятым"
- Ценности: "Для меня семья важнее карьеры"
- Цели и мечты: "Хочу открыть свой бизнес к 35 годам"
- Убеждения: "Считаю что успех зависит только от меня"
- Травматический опыт: "После развода родителей не доверяю отношениям"

НЕ важная информация:
- Бытовые факты: "Завтракал овсянкой"
- Вопросы к боту: "Как дела?"
- Технические сообщения
        """

        messages = [{
            "role": "user",
            "content": f"""
Сообщение для анализа: "{message}"

{"Контекст разговора: " + str(conversation_context) if conversation_context else ""}

Проанализируйте важность для психологического профиля.
            """
        }]

        try:
            # Быстрая модель для анализа важности
            analysis_result = await ai_client_manager.generate_response(
                model=AIModel.GPT_4O_MINI,
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=500
            )

            # Парсим JSON-ответ
            analysis = self._parse_importance_analysis(analysis_result)

            # Логируем результат анализа
            self.log_ai_interaction(
                model="gpt-4o-mini",
                user_id=user_id,
                context={
                    "analysis_type": "importance_detection",
                    "should_remember": analysis.get("should_remember", False),
                    "importance_score": analysis.get("importance_score", 0.0)
                }
            )

            return analysis

        except Exception as e:
            self.log_error("IMPORTANCE_ANALYSIS_ERROR", f"Failed to analyze importance: {e}", user_id)
            return {
                "should_remember": False,
                "importance_score": 0.0,
                "error": "analysis_failed"
            }

    @handle_errors(ErrorCode.AI_API_ERROR, "Ошибка создания инсайта")
    async def create_chat_insight(self, user_id: int, message: str, importance_analysis: Dict) -> Optional[ChatInsight]:
        """
        Создание структурированного инсайта из важного сообщения.
        """

        if not importance_analysis.get("should_remember"):
            return None

        # Находим связанные вопросы из core
        related_questions = await self._find_related_core_questions(
            message,
            importance_analysis["psychological_domain"]
        )

        # Рассчитываем влияние на вектор
        vector_impact = await self._calculate_insight_vector_impact(
            message,
            importance_analysis,
            related_questions
        )

        # Создаём объект инсайта
        insight = ChatInsight(
            user_id=str(user_id),
            insight_text=message,
            insight_type=importance_analysis["memory_type"],
            domain=importance_analysis["psychological_domain"],
            depth_level=importance_analysis["depth_level"],
            confidence=importance_analysis["confidence"],
            trigger_context="chat_session",
            related_question_ids=[q["id"] for q in related_questions],
            vector_impact=vector_impact,
            timestamp=datetime.now(timezone.utc)
        )

        # Сохраняем инсайт
        await self._store_chat_insight(insight)

        # Обновляем вектор в БД
        await self._apply_insight_to_vector(insight)

        self.log_user_action(
            "chat_insight_captured",
            user_id,
            insight_type=insight.insight_type,
            domain=insight.domain,
            confidence=insight.confidence
        )

        return insight

    async def _store_spontaneous_insights(self, user_id: int, insights: List[Dict]):
        """Сохранение спонтанных инсайтов (заглушка для будущей реализации)"""
        # TODO: реализовать сохранение в PostgreSQL
        pass

    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Парсинг JSON из ответа AI модели"""
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {}
        except json.JSONDecodeError:
            return {}

    def _parse_importance_analysis(self, response: str) -> Dict[str, Any]:
        """Парсинг анализа важности с гарантией обязательных полей"""
        parsed = self._parse_json_response(response)

        return {
            "should_remember": parsed.get("should_remember", False),
            "importance_score": parsed.get("importance_score", 0.0),
            "memory_type": parsed.get("memory_type", "general"),
            "psychological_domain": parsed.get("psychological_domain", "THOUGHTS"),
            "depth_level": parsed.get("depth_level", "SURFACE"),
            "confidence": parsed.get("confidence", 0.5),
            "reasoning": parsed.get("reasoning", "No specific reason"),
            "extracted_insights": parsed.get("extracted_insights", [])
        }


# Глобальный экземпляр
enhanced_memory = EnhancedMemorySystem()

"""
Модуль: context_builder.py
Уровень: Организм (композиция analyzer, storyteller, coach_vector_dao)
Ответственность: Построение обогащенного контекста для AI ответов + welcome message
Максимум строк: 250
"""

import os
from typing import Dict, List, Any, Optional

from .prompts import get_trait_value, normalize_big_five
from .memory import UserContext

# Admin ID для Knowledge Hub injection (только admin получает обогащённый контекст)
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "")


class ContextBuilder:
    """
    Строит обогащённый контекст для AI-ответов.

    Собирает данные из нескольких источников:
    - Недавние топики разговора
    - Рабочий/бизнес контекст из онбординга
    - Trajectory insights (анализ изменения личности)
    - Vector Storytelling (нарратив о пути пользователя)
    """

    def __init__(self, analyzer, storyteller, coach_vector_dao, logger):
        self.analyzer = analyzer
        self.storyteller = storyteller
        self.coach_vector_dao = coach_vector_dao
        self.logger = logger

    async def build_context_enrichment(
        self,
        user_id: str,
        message: str,
        user_context: UserContext,
        message_analysis: Dict[str, Any],
    ) -> tuple:
        """
        Построить обогащённый контекст для AI.

        Возвращает (context_enrichment_text, trajectory_insights).
        """
        intent = message_analysis.get("intent", "general_conversation")
        context_enrichment = ""

        # 1. Недавние топики разговора
        recent_topics = self.analyzer.extract_recent_topics(user_context.recent_messages)
        if recent_topics:
            context_enrichment += f"\nТемы прошлых разговоров: {', '.join(recent_topics)}. Можешь ссылаться, но НЕ перечисляй их списком в ответе."
            self.logger.info(f"Added recent topics: {recent_topics}")

        # 2. Рабочий/бизнес контекст из онбординга
        if intent == "advice_request" and message_analysis.get("domain") == "work":
            work_background = self.analyzer.extract_work_background(user_context.onboarding_answers)
            if work_background:
                context_enrichment += f"\nТвой рабочий контекст: {work_background}"
                self.logger.info("Added work background from onboarding")

        # 3. Trajectory insights (анализ эволюции личности)
        trajectory_insights = await self._load_trajectory_insights(user_id, user_context)

        if trajectory_insights and trajectory_insights.get("insights"):
            top_insight = trajectory_insights["insights"][0]
            context_enrichment += f"\nТраектория: {top_insight}"

        # 4. Vector Storytelling (нарратив о пути) -- только для эмоциональных контекстов
        storytelling_text = await self._build_storytelling_if_relevant(
            user_id, message, user_context, message_analysis, trajectory_insights
        )
        if storytelling_text:
            context_enrichment += f"\n\n{storytelling_text}"

        # 5. Knowledge Hub injection (только для admin)
        if str(user_id) == ADMIN_USER_ID:
            hub_context = await self._fetch_knowledge_hub()
            if hub_context:
                context_enrichment += f"\n\n{hub_context}"

        return context_enrichment, trajectory_insights

    async def _load_trajectory_insights(
        self, user_id: str, user_context: UserContext
    ) -> Optional[Dict[str, Any]]:
        """Загрузить trajectory insights для storytelling"""
        if not user_context.personality_profile or not self.coach_vector_dao:
            return None

        try:
            trajectory_insights = await self.coach_vector_dao.analyze_personality_trajectory(
                int(user_id), window=20
            )

            if trajectory_insights:
                evolution_points = await self.coach_vector_dao.get_personality_trajectory(
                    int(user_id), limit=132
                )
                trajectory_insights["evolution_points"] = evolution_points

                self.logger.info(
                    f"Trajectory: {len(trajectory_insights.get('insights', []))} insights, "
                    f"{len(evolution_points)} evolution points"
                )

            return trajectory_insights

        except Exception as e:
            self.logger.warning(f"Trajectory analysis failed: {e}")
            return None

    async def _build_storytelling_if_relevant(
        self,
        user_id: str,
        message: str,
        user_context: UserContext,
        message_analysis: Dict[str, Any],
        trajectory_insights: Optional[Dict[str, Any]],
    ) -> Optional[str]:
        """
        Строит storytelling нарратив ТОЛЬКО для релевантных вопросов.

        Storytelling релевантен для эмоциональных/self-identity вопросов,
        НЕ для бизнес-вопросов и advice_request.
        """
        if not user_context.personality_profile or not trajectory_insights:
            return None

        evolution_points = trajectory_insights.get("evolution_points", [])
        intent = message_analysis.get("intent", "general_conversation")
        domain = message_analysis.get("domain", "general")

        # Проверяем: это эмоциональный контекст?
        is_emotional_context = (
            intent == "emotional_sharing"
            or domain == "emotions"
            or any(
                keyword in message.lower()
                for keyword in [
                    "кто я", "что со мной", "как я изменился",
                    "мой путь", "моя история", "чувствую себя",
                ]
            )
        )

        # Проверяем: это action-oriented вопрос?
        # Убраны "блог", "проект", "бизнес" — это могут быть темы идентичности
        is_action_oriented = (
            intent == "advice_request"
            or any(
                keyword in message.lower()
                for keyword in [
                    "что делать", "как решить", "помоги выбрать",
                    "направление",
                ]
            )
        )

        if is_emotional_context and not is_action_oriented and len(evolution_points) >= 3:
            narrative = await self.storyteller.create_narrative(
                user_id=int(user_id),
                evolution_points=evolution_points,
            )
            if narrative:
                self.logger.info(f"Added personality journey narrative ({len(narrative)} chars)")
                return narrative

        self.logger.info(f"Skipped storytelling (not relevant for {intent}/{domain})")
        return None

    async def _fetch_knowledge_hub(self) -> Optional[str]:
        """Получает контекст из Knowledge Hub (Coach + Ghost Media) для admin."""
        try:
            import httpx
            aggregator_url = os.getenv("AGGREGATOR_URL", "http://localhost:8090")
            token = os.getenv("AGGREGATOR_TOKEN", "")
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(
                    f"{aggregator_url}/me/context",
                    headers={"x-api-key": token},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    # Компактное представление для AI system prompt
                    parts = []
                    coach = data.get("sources", {}).get("coach", {})
                    if coach and "life_balance" in coach:
                        parts.append(f"Life balance: {coach['life_balance']}")
                        if coach.get("active_habits"):
                            parts.append(f"Active habits: {', '.join(coach['active_habits'][:5])}")
                        if coach.get("current_focus"):
                            parts.append(f"Current focus: {coach['current_focus']}")
                    return "Knowledge Hub: " + "; ".join(parts) if parts else None
        except Exception as e:
            self.logger.debug(f"Knowledge Hub unavailable: {e}")
            return None

    def generate_welcome_message(self, user_context: UserContext) -> str:
        """Сгенерировать персонализированное приветственное сообщение"""
        user_profile = user_context.personality_profile

        # Персонализация на основе personality
        if user_profile and user_profile.get("traits"):
            personality = user_profile["traits"].get("big_five", {})
            extraversion = get_trait_value(personality.get("extraversion", 0))
            openness = get_trait_value(personality.get("openness", 0))
            conscientiousness = get_trait_value(personality.get("conscientiousness", 0))

            if extraversion > 0.7:
                return "Привет! Рад тебя слышать. Чем живёшь?"
            elif openness > 0.7:
                return "Привет! О чём думаешь сегодня?"
            elif conscientiousness > 0.7:
                return "Привет! Готов помочь разобраться. Что на повестке?"
            else:
                return "Привет! Что у тебя на душе?"
        else:
            return "Привет! Что у тебя на душе?"

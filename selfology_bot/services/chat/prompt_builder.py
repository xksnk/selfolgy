"""
PromptBuilderMixin - Построение промптов для AI коуча.

Уровень: Молекула (зависит от UserDossier, UserKnowledge, SessionState)
Ответственность: Формирование промптов и шаблонных ответов
"""

import logging
from typing import Dict, Optional

from .session_manager import SessionState
from .user_dossier_service import UserDossier

logger = logging.getLogger(__name__)


class PromptBuilderMixin:
    """
    Миксин для построения промптов.

    Методы:
    - _build_ai_prompt: Полный промпт для AI с досье/знаниями
    - _generate_template_response: Шаблонный ответ (fallback без AI)
    - _generate_ai_response: Оркестрация генерации ответа
    """

    async def _generate_ai_response(
        self,
        user_id: int,
        user_message: str,
        session: SessionState,
        knowledge=None,
        dossier: Optional[UserDossier] = None
    ) -> Optional[str]:
        """
        Генерировать AI ответ С ДОСЬЕ или ЗНАНИЯМИ о пользователе.

        Приоритет:
        1. dossier - AI-резюме (~500 токенов, рекомендуется)
        2. knowledge - сырые данные (fallback)
        """
        # Если нет AI клиента - используем шаблонный ответ
        if not self.ai_client:
            return self._generate_template_response(user_message, knowledge, dossier, session)

        # Формируем промпт с ДОСЬЕ или знаниями
        prompt = self._build_ai_prompt(user_message, knowledge, dossier, session)

        try:
            response = await self.ai_client.generate(prompt)
            return response
        except Exception as e:
            logger.error(f"AI generation failed: {e}")
            return self._generate_template_response(user_message, knowledge, dossier, session)

    def _generate_template_response(
        self,
        user_message: str,
        knowledge,
        dossier: Optional[UserDossier],
        session: SessionState
    ) -> str:
        """
        Генерировать шаблонный ответ с учётом досье или знаний.

        Приоритет: dossier -> knowledge -> общий ответ
        """
        message_lower = user_message.lower()
        response_parts = []

        # Приоритет 1: Используем досье
        if dossier and (dossier.top_goals or dossier.top_barriers):
            # Если пользователь говорит о целях
            if any(word in message_lower for word in ['цель', 'хочу', 'мечта', 'план']):
                if dossier.top_goals:
                    goal = dossier.top_goals[0][:50]
                    response_parts.append(f"Это связано с твоей целью \"{goal}\"?")

            # Если говорит о проблемах - связываем с барьерами
            elif any(word in message_lower for word in ['сложно', 'трудно', 'проблема', 'не могу']):
                if dossier.top_barriers:
                    barrier = dossier.top_barriers[0][:50]
                    response_parts.append(f"Похоже это связано с тем, что \"{barrier}\".")

            # Если есть паттерны - упоминаем
            elif dossier.patterns:
                pattern = dossier.patterns[0][:50]
                response_parts.append(f"Замечаю связь с паттерном: \"{pattern}\".")

        # Приоритет 2: Используем raw knowledge
        elif knowledge:
            if any(word in message_lower for word in ['цель', 'хочу', 'мечта', 'план']):
                if knowledge.goals:
                    goal = knowledge.goals[0].get('goal', '')
                    if goal:
                        response_parts.append(f"Это связано с твоей целью \"{goal[:50]}\"?")

            elif any(word in message_lower for word in ['сложно', 'трудно', 'проблема', 'не могу']):
                if knowledge.barriers:
                    barrier = knowledge.barriers[0].get('barrier', '')
                    if barrier:
                        response_parts.append(f"Похоже это связано с тем, что \"{barrier[:50]}\".")

            elif any(word in message_lower for word in ['работа', 'блог', 'проект', 'делаю']):
                if knowledge.current_state:
                    activity = knowledge.current_state[0].get('activity', '')
                    if activity:
                        response_parts.append(f"Как это связано с тем, что ты {activity}?")

        # Если ничего не нашли - общий ответ
        if not response_parts:
            if len(user_message) > 200:
                return "Интересное наблюдение. Что ещё приходит в голову?"
            elif len(user_message) < 30:
                return "Можешь рассказать подробнее?"
            else:
                return "Понимаю. Продолжим?"

        return " ".join(response_parts)

    def _build_ai_prompt(
        self,
        user_message: str,
        knowledge,
        dossier: Optional[UserDossier],
        session: SessionState
    ) -> str:
        """
        Построить промпт для AI коуча с ДОСЬЕ или знаниями.

        Приоритет: dossier (~500 токенов) -> knowledge (fallback)
        """
        # Получаем контекст - приоритет досье
        if dossier:
            user_context = dossier.to_prompt_context()
            style_hints = dossier.style_hints
        elif knowledge:
            user_context = knowledge.to_prompt_context()
            style_hints = {}
        else:
            user_context = "Данных о пользователе пока нет."
            style_hints = {}

        # Формируем style instructions
        style_instructions = ""
        if style_hints:
            style_parts = [f"- {k}: {v}" for k, v in style_hints.items()]
            style_instructions = "\n".join(style_parts)

        prompt = f"""Ты AI-коуч в психологическом приложении Selfology.

=== ДОСЬЕ ПОЛЬЗОВАТЕЛЯ (AI-резюме) ===
{user_context}

=== КАК ОБЩАТЬСЯ (на основе Big Five) ===
{style_instructions if style_instructions else "Стандартный стиль общения"}

=== КОНТЕКСТ СЕССИИ ===
Программа: {session.program_name or 'не выбрана'}
Этап: {session.journey_stage.value}
Глубина: {session.current_depth.value}

=== СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ ===
"{user_message}"

=== ПРАВИЛА КОУЧА ===
1. Ты ЗНАЕШЬ этого человека - упоминай конкретные факты из досье
2. СВЯЗЫВАЙ ответ с целями, барьерами, паттернами пользователя
3. Если есть ПРОТИВОРЕЧИЯ в досье - можешь мягко указать на них
4. Если пользователь говорит о проблеме - свяжи с его барьерами
5. Если о целях - свяжи с его целями
6. Адаптируй стиль под указанные выше рекомендации

=== ФОРМАТ ОТВЕТА ===
- Начни с отражения/эмпатии
- Упомяни что-то КОНКРЕТНОЕ из досье (цель, барьер, паттерн)
- Задай один углубляющий вопрос
- 2-4 предложения, без эмодзи

Ответ:"""

        return prompt

"""
Fatigue Responses Mixin - Шаблоны сообщений и рекомендации при усталости

Миксин для FatigueDetector: генерация ответов, рекомендаций,
стратегий продолжения и персонализированных лимитов сессии.
"""

import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class FatigueResponsesMixin:
    """
    Миксин с методами генерации ответов при усталости

    Содержит:
    - Рекомендации действий по уровню усталости
    - Шаблоны сообщений для пользователя
    - Стратегии продолжения сессии
    - Безопасный fallback при ошибках
    - Персонализированные лимиты на основе Big Five
    """

    def _get_recommendation(self, fatigue_level: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Получение рекомендаций на основе уровня усталости"""

        base_rec = self.fatigue_thresholds[fatigue_level].copy()
        question_count = context.get("previous_answers_count", 0)

        if fatigue_level == "high_fatigue":
            return {
                "action": "suggest_end_session",
                "urgency": "high",
                "reasoning": f"Обнаружено несколько индикаторов усталости после {question_count} вопросов",
                "suggested_buttons": ["🏁 Закончить на сегодня", "⚡ Нет, мне интересно!"],
                "continue_available": True,  # Пользователь может настоять на продолжении
                "next_session_suggestion": "Попробуйте продолжить завтра утром"
            }

        elif fatigue_level == "medium_fatigue":
            return {
                "action": "offer_pause",
                "urgency": "medium",
                "reasoning": f"Легкие признаки усталости, но можно продолжать",
                "suggested_buttons": ["⏸️ Пауза", "✅ Продолжаем", "🏁 Хватит на сегодня"],
                "continue_available": True,
                "pause_duration_suggestion": "5-10 минут"
            }

        else:  # energized
            return {
                "action": "continue",
                "urgency": "none",
                "reasoning": "Пользователь активен и вовлечен",
                "suggested_buttons": ["✅ Следующий вопрос"],
                "encouragement": "Отличный прогресс! Продолжаем?"
            }

    def _get_message_template(self, fatigue_level: str, history: List[Dict]) -> Dict[str, str]:
        """Получение шаблонов сообщений для разных уровней усталости"""

        question_count = len(history)

        if fatigue_level == "high_fatigue":
            return {
                "template": """😌 <b>Кажется, вы устали</b>

🎯 Мы уже узнали много интересного о вас!
📊 Пройдено: {question_count}/693 вопросов

Достаточно на сегодня? Можем продолжить в любое время!

💡 <i>Качественные ответы важнее количества</i>""",
                "variables": {"question_count": question_count},
                "tone": "caring_completion"
            }

        elif fatigue_level == "medium_fatigue":
            return {
                "template": """⏸️ <b>Хотите сделать паузу?</b>

📈 Отличный прогресс: {question_count} вопросов!
💡 Может быть, передохнем немного?

🌱 <i>Самопознание - это марафон, не спринт</i>""",
                "variables": {"question_count": question_count},
                "tone": "gentle_pause_offer"
            }

        else:  # energized
            return {
                "template": """✨ <b>Отличный настрой!</b>

🚀 Вы активно погружены в процесс самопознания
📊 Пройдено: {question_count} вопросов

Продолжаем исследование? 🤗""",
                "variables": {"question_count": question_count},
                "tone": "encouraging_continuation"
            }

    def get_continuation_strategy(self, fatigue_analysis: Dict[str, Any]) -> Dict[str, str]:
        """
        Стратегия продолжения если пользователь настаивает

        Returns:
            Рекомендации для адаптации процесса
        """

        fatigue_level = fatigue_analysis["fatigue_level"]

        if fatigue_level == "high_fatigue":
            return {
                "question_strategy": "only_light_questions",
                "complexity_adjustment": "decrease_significantly",
                "energy_preference": "OPENING_or_NEUTRAL_only",
                "max_additional_questions": "3",
                "frequent_check_ins": "every_2_questions",
                "tone_adjustment": "extra_supportive"
            }

        elif fatigue_level == "medium_fatigue":
            return {
                "question_strategy": "prefer_engaging_domains",
                "complexity_adjustment": "slight_decrease",
                "energy_preference": "avoid_HEAVY",
                "max_additional_questions": "5",
                "frequent_check_ins": "every_3_questions",
                "tone_adjustment": "encouraging"
            }

        else:
            return {
                "question_strategy": "normal",
                "complexity_adjustment": "maintain",
                "energy_preference": "balanced",
                "max_additional_questions": "unlimited",
                "frequent_check_ins": "every_5_questions",
                "tone_adjustment": "normal"
            }

    def _get_safe_fatigue_result(self) -> Dict[str, Any]:
        """Безопасный fallback результат при ошибках"""

        return {
            "fatigue_score": 0.5,  # Средний уровень
            "fatigue_level": "medium_fatigue",
            "recommendation": {
                "action": "offer_pause",
                "reasoning": "Не удалось точно определить усталость - предосторожность"
            },
            "should_pause": True,
            "should_end": False,
            "error": "fatigue_analysis_failed",
            "fallback_used": True
        }

    def get_smart_session_limits(self, user_profile: Dict[str, Any]) -> Dict[str, int]:
        """
        Умные лимиты сессии на основе профиля пользователя

        Returns:
            Персонализированные лимиты
        """

        # Базовые лимиты
        base_limits = {
            "max_questions": 15,
            "max_duration_minutes": 20,
            "fatigue_check_interval": 5
        }

        # Адаптация под личность пользователя
        big_five = user_profile.get("traits", {}).get("big_five", {})

        if big_five:
            # Высокая conscientiousness = может дольше
            if big_five.get("conscientiousness", 0.5) > 0.7:
                base_limits["max_questions"] += 5
                base_limits["max_duration_minutes"] += 10

            # Высокий neuroticism = нужны частые проверки
            if big_five.get("neuroticism", 0.5) > 0.6:
                base_limits["fatigue_check_interval"] = 3
                base_limits["max_duration_minutes"] -= 5

            # Высокая openness = может больше вопросов
            if big_five.get("openness", 0.5) > 0.7:
                base_limits["max_questions"] += 3

        return base_limits

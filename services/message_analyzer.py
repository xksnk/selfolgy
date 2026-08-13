"""
Message Analyzer — Анализ сообщений пользователя

Извлечён из chat_coach.py.
Определяет intent, инсайты, настроение, домен, эмоциональную интенсивность.
"""

from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


class MessageAnalyzer:
    """Анализатор сообщений для AI-коуча (stateless, все методы чистые)"""

    def analyze_for_insights(self, message: str) -> List[Dict[str, Any]]:
        """Ищет психологические инсайты в сообщении"""
        insights = []
        message_lower = message.lower()

        # Паттерны инсайтов
        insight_patterns = [
            ("я понял", "realization"),
            ("оказывается", "discovery"),
            ("понимаю что", "understanding"),
            ("осознаю", "awareness"),
            ("получается", "conclusion")
        ]

        for pattern, insight_type in insight_patterns:
            if pattern in message_lower:
                pattern_index = message_lower.find(pattern)
                insight_context = message[max(0, pattern_index - 20):pattern_index + 100]

                insights.append({
                    "text": insight_context.strip(),
                    "type": f"spontaneous_{insight_type}",
                    "confidence": 0.7,
                    "domain": self.detect_domain(insight_context)
                })

        # Эмоциональные инсайты
        if any(word in message_lower for word in ["чувствую себя", "мое состояние", "я в"]):
            emotional_insight = self.extract_emotional_insight(message)
            if emotional_insight:
                insights.append(emotional_insight)

        # Инсайты про цели
        if any(word in message_lower for word in ["хочу", "планирую", "мечтаю", "стремлюсь"]):
            goal_insight = self.extract_goal_insight(message)
            if goal_insight:
                insights.append(goal_insight)

        return insights

    def analyze_intent(self, message: str) -> Dict[str, Any]:
        """Определяет intent и стратегию ответа"""
        message_lower = message.lower()

        # 1. Кризис (наивысший приоритет)
        if any(m in message_lower for m in ["не хочу жить", "суицид", "самоповреждение", "покончить"]):
            return {
                "intent": "crisis",
                "urgency": "critical",
                "domain": "emotions",
                "emotional_intensity": "high",
                "recommended_model": "claude-opus-4-6"
            }

        # 2. Запрос совета (конкретный запрос помощи)
        advice_markers = ["что делать", "помоги", "посоветуй", "как мне", "совет", "подскажи"]
        if any(m in message_lower for m in advice_markers):
            return {
                "intent": "advice_request",
                "urgency": "high" if any(w in message_lower for w in ["срочно", "помогите", "не знаю что делать"]) else "normal",
                "domain": self.detect_domain(message),
                "recommended_model": "gpt-4o"
            }

        # 3. Эмоциональное sharing
        # Точные паттерны (1-е лицо) + standalone маркеры эмоционального состояния
        emotional_exact = ["я чувствую", "я переживаю", "мне болит", "мне трудно", "мне тяжело", "мне плохо", "мне больно", "я устал"]
        emotional_standalone = ["трудно", "тяжело", "плохо", "больно"]
        has_emotional_exact = any(m in message_lower for m in emotional_exact)
        has_emotional_standalone = any(m in message_lower for m in emotional_standalone) and any(p in message_lower for p in ["мне", "я ", "себя"])
        if has_emotional_exact or has_emotional_standalone:
            return {
                "intent": "emotional_sharing",
                "emotional_intensity": self.assess_intensity(message),
                "support_needed": True,
                "domain": self.detect_domain(message),
                "recommended_model": "gpt-4o-mini"
            }

        # 4. Прогресс
        if any(marker in message_lower for marker in ["получилось", "сделал", "удалось", "достиг"]):
            return {
                "intent": "progress_sharing",
                "celebration_appropriate": True,
                "domain": self.detect_domain(message),
                "recommended_model": "gpt-4o-mini"
            }

        # 5. Обсуждение (вопрос без запроса помощи)
        if "?" in message:
            return {
                "intent": "discussion",
                "domain": self.detect_domain(message),
                "recommended_model": "gpt-4o-mini"
            }

        # 6. Свободный разговор
        return {
            "intent": "general_conversation",
            "domain": self.detect_domain(message),
            "recommended_model": "gpt-4o-mini"
        }

    def analyze_mood(self, recent_messages: List[Dict[str, Any]]) -> str:
        """Анализирует настроение из последних сообщений"""
        if not recent_messages:
            return "neutral"

        user_messages = [msg for msg in recent_messages[-5:] if msg["message_type"] == "user"]
        if not user_messages:
            return "neutral"

        positive_count = 0
        negative_count = 0
        positive_words = ["хорошо", "отлично", "рад", "счастлив", "вдохновляет"]
        negative_words = ["плохо", "грустно", "тяжело", "проблема", "болит"]

        for msg in user_messages:
            content = msg["content"].lower()
            positive_count += sum(1 for word in positive_words if word in content)
            negative_count += sum(1 for word in negative_words if word in content)

        if negative_count > positive_count:
            return "negative"
        elif positive_count > negative_count:
            return "positive"
        return "neutral"

    def determine_stage(self, user_profile: Optional[Dict],
                        recent_messages: List[Dict[str, Any]]) -> str:
        """Определяет стадию разговора"""
        if not user_profile:
            return "initial"

        total_messages = user_profile.get("chat_stats", {}).get("total_messages", 0)
        assessment_complete = user_profile.get("user", {}).get("onboarding_completed", False)

        if total_messages < 5:
            return "getting_acquainted"
        elif not assessment_complete:
            return "pre_assessment"
        elif total_messages < 50:
            return "building_rapport"
        return "deep_coaching"

    def detect_domain(self, text: str) -> str:
        """Определяет психологический домен текста"""
        text_lower = text.lower()

        if any(w in text_lower for w in ["отношения", "люди", "семья", "друзья", "партнер"]):
            return "relationships"
        elif any(w in text_lower for w in ["работа", "карьера", "бизнес", "коллеги"]):
            return "work"
        elif any(w in text_lower for w in ["чувствую", "эмоции", "настроение", "переживаю"]):
            return "emotions"
        elif any(w in text_lower for w in ["цель", "мечта", "планы", "будущее"]):
            return "future"
        elif any(w in text_lower for w in ["здоровье", "тело", "самочувствие"]):
            return "health"
        return "general"

    def assess_intensity(self, message: str) -> str:
        """Оценивает эмоциональную интенсивность"""
        message_lower = message.lower()

        if any(m in message_lower for m in ["очень", "крайне", "невыносимо", "ужасно", "прекрасно", "восхитительно"]):
            return "high"
        elif any(m in message_lower for m in ["довольно", "достаточно", "вполне"]):
            return "medium"
        return "low"

    def extract_emotional_insight(self, message: str) -> Optional[Dict[str, Any]]:
        """Извлекает инсайт про эмоциональное состояние"""
        message_lower = message.lower()

        if "чувствую себя" in message_lower:
            start_idx = message_lower.find("чувствую себя") + len("чувствую себя")
            emotional_state = message[start_idx:start_idx + 50].strip()

            return {
                "text": f"Текущее эмоциональное состояние: {emotional_state}",
                "type": "emotional_state",
                "domain": "emotions",
                "confidence": 0.8
            }
        return None

    def extract_goal_insight(self, message: str) -> Optional[Dict[str, Any]]:
        """Извлекает инсайт про цели"""
        message_lower = message.lower()

        for verb in ["хочу", "планирую", "мечтаю", "стремлюсь", "собираюсь"]:
            if verb in message_lower:
                start_idx = message_lower.find(verb)
                goal_description = message[start_idx:start_idx + 100].strip()

                return {
                    "text": f"Выраженная цель/желание: {goal_description}",
                    "type": "goal_expression",
                    "domain": "future",
                    "confidence": 0.7
                }
        return None

    def extract_recent_topics(self, recent_messages: List[Dict[str, Any]]) -> List[str]:
        """Извлекает темы из недавней истории чата"""
        topics = []
        if not recent_messages:
            return topics

        topic_patterns = {
            'блог и бизнес-стратегия': ['блог', 'бизнес', 'проект', 'контент', 'стратегия', 'клиент'],
            'отношения и близость': ['отношения', 'партнер', 'семья', 'друзья', 'любовь'],
            'самопознание и идентичность': ['понять себя', 'кто я', 'ценности', 'цели', 'мечты'],
            'эмоциональное состояние': ['чувствую', 'тревожно', 'страх', 'радость', 'грусть'],
            'личностный рост': ['развитие', 'рост', 'навыки', 'обучение', 'изменения'],
        }

        for msg in recent_messages[-10:]:
            content = msg.get('content', '').lower()
            for topic, keywords in topic_patterns.items():
                if any(kw in content for kw in keywords):
                    topics.append(topic)

        return list(dict.fromkeys(topics))[:3]

    def extract_work_background(self, onboarding_answers: List[Dict[str, Any]]) -> Optional[str]:
        """Извлекает контекст работы из ответов онбординга"""
        if not onboarding_answers:
            return None

        work_keywords = ['работа', 'бизнес', 'проект', 'профессия', 'карьера', 'клиент', 'стратегия', 'блог']

        for answer in onboarding_answers:
            insights = answer.get('psychological_insights', '')
            if isinstance(insights, str) and any(kw in insights.lower() for kw in work_keywords):
                return insights[:200]

        return None

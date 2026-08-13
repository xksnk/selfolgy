"""
Enhanced AI Router — Двухуровневый роутинг Claude моделей.

Opus 4.6 — кризис, экзистенциальные вопросы, глубокие паттерны.
Sonnet 4.6 — всё остальное (разговор, коучинг, советы).
GPT-4o — только как fallback при недоступности Anthropic.
"""
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class EnhancedAIRouter:
    """Выбирает оптимальную AI модель на основе психологического контекста"""

    def route(self, message_context: Dict[str, Any]) -> str:
        """
        Выбирает модель на основе контекста.

        Returns:
            'claude-opus-4-6' | 'claude-sonnet-4-6'
        """
        msg = message_context.get('message', '').lower()

        # Opus: deep thinking — кризис, экзистенция, глубокие паттерны
        if any([
            message_context.get('crisis_detected'),
            message_context.get('existential_question'),
            self._is_meaning_question(msg),
            message_context.get('depth_level') == 'SHADOW',
            message_context.get('emotional_support_needed') and len(msg) > 150,
            self._is_deep_pattern(msg),
        ]):
            return 'claude-opus-4-6'

        # Sonnet: всё остальное (разговор, коучинг, простые сообщения)
        return 'claude-sonnet-4-6'

    def _is_meaning_question(self, message: str) -> bool:
        """Детектит экзистенциальные вопросы"""
        meaning_keywords = ['смысл', 'зачем', 'кто я', 'предназначение', 'зачем жить']
        return any(kw in message for kw in meaning_keywords)

    def _is_deep_pattern(self, message: str) -> bool:
        """Детектит глубокие психологические паттерны, требующие Opus"""
        deep_markers = [
            'замкнутый круг', 'я всегда так', 'опять повторяется',
            'не могу простить', 'я потерялся', 'чувствую пустоту',
            'не вижу смысла', 'ненавижу себя', 'я сломан',
            'абьюз', 'травма', 'панические атаки',
            'менять жизнь', 'всё бросить', 'начать заново',
            'не знаю кто я', 'теряю себя', 'разрушаю всё',
        ]
        return any(m in message for m in deep_markers)

"""
Big Five Extractor Mixin - Извлечение черт Big Five из AI анализа

Миксин для TraitExtractor, содержащий логику извлечения Big Five:
- Основное извлечение из структурированного AI ответа
- Контекстная нормализация (глубина, энергия, время суток)
- Эвристический fallback из текста ответа
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class BigFiveExtractorMixin:
    """
    Миксин для извлечения Big Five черт личности

    Методы:
    - _extract_big_five: Основной метод извлечения
    - _apply_contextual_normalization: Нормализация по контексту
    - _estimate_trait_from_text: Эвристический fallback
    """

    def _extract_big_five(
        self,
        ai_analysis: Dict[str, Any],
        question_metadata: Dict[str, Any],
        user_context: Dict[str, Any]
    ) -> Dict[str, float]:
        """Извлечение Big Five черт"""

        big_five_traits = {}

        # Пытаемся получить из структурированного ответа AI
        ai_traits = ai_analysis.get("traits", {}).get("big_five", {})

        for trait in self.config.BIG_FIVE_TRAITS:
            # Если AI дал оценку - используем её
            if trait in ai_traits and isinstance(ai_traits[trait], (int, float)):
                raw_value = float(ai_traits[trait])

                # Применяем контекстную нормализацию
                normalized_value = self._apply_contextual_normalization(
                    raw_value, trait, question_metadata, user_context
                )

                big_five_traits[trait] = round(normalized_value, 2)

            else:
                # Fallback - эвристический анализ текста ответа
                estimated_value = self._estimate_trait_from_text(
                    trait,
                    user_context.get("user_answer", ""),
                    question_metadata
                )
                big_five_traits[trait] = round(estimated_value, 2)

        return big_five_traits

    def _apply_contextual_normalization(
        self,
        raw_value: float,
        trait_name: str,
        question_metadata: Dict[str, Any],
        user_context: Dict[str, Any]
    ) -> float:
        """
        Применить контекстную нормализацию для точности оценки

        Args:
            raw_value: Сырое значение от AI (0-1)
            trait_name: Название черты
            question_metadata: Метаданные вопроса
            user_context: Контекст пользователя

        Returns:
            Нормализованное значение
        """

        depth_level = question_metadata["classification"]["depth_level"]
        energy_dynamic = question_metadata["classification"]["energy_dynamic"]
        time_of_day = user_context.get("time_of_day", 12)

        normalized = raw_value

        # Коррекция по глубине вопроса
        if depth_level == "SHADOW":
            # На глубоких уровнях люди более открыты
            normalized *= 0.95  # Компенсируем завышенные оценки
        elif depth_level == "SURFACE":
            # На поверхности люди более осторожны
            normalized *= 1.05  # Компенсируем заниженные

        # Коррекция по энергии
        if energy_dynamic == "HEAVY" and trait_name in ["neuroticism"]:
            # В тяжелые моменты neuroticism может быть завышен
            normalized *= 0.9
        elif energy_dynamic == "OPENING" and trait_name in ["openness"]:
            # В вдохновляющие моменты openness может быть завышен
            normalized *= 0.95

        # Коррекция по времени суток
        if time_of_day >= 20:  # Вечером
            if trait_name == "conscientiousness":
                normalized *= 0.95  # Вечером менее организованы
        elif time_of_day <= 8:  # Утром
            if trait_name == "extraversion":
                normalized *= 0.9  # Утром менее социальны

        # Убеждаемся что значение в диапазоне 0-1
        return max(0.0, min(1.0, normalized))

    def _estimate_trait_from_text(self, trait_name: str, answer_text: str, question_metadata: Dict) -> float:
        """Эвристическая оценка черты из текста (fallback)"""

        if not answer_text:
            return 0.5  # Нейтральное значение

        answer_lower = answer_text.lower()
        answer_length = len(answer_text)

        # Эвристики для каждой черты Big Five
        if trait_name == "openness":
            # Маркеры открытости: абстрактные слова, метафоры, нестандартные ответы
            openness_markers = ["интересно", "возможно", "может быть", "творчество", "искусство", "необычно"]
            marker_count = sum(1 for marker in openness_markers if marker in answer_lower)
            return min(0.9, 0.3 + (marker_count * 0.1) + (answer_length / 1000))

        elif trait_name == "conscientiousness":
            # Маркеры добросовестности: структура, планы, организация
            conscient_markers = ["план", "организ", "системно", "порядок", "регулярно", "дисциплин"]
            marker_count = sum(1 for marker in conscient_markers if marker in answer_lower)
            return min(0.9, 0.3 + (marker_count * 0.15))

        elif trait_name == "extraversion":
            # Маркеры экстраверсии: люди, общение, энергия
            extra_markers = ["люди", "друзья", "общение", "команда", "энергия", "активность"]
            marker_count = sum(1 for marker in extra_markers if marker in answer_lower)
            return min(0.9, 0.2 + (marker_count * 0.12))

        elif trait_name == "agreeableness":
            # Маркеры доброжелательности: помощь, понимание, гармония
            agree_markers = ["помощь", "понимание", "поддержка", "гармония", "мир", "забота"]
            marker_count = sum(1 for marker in agree_markers if marker in answer_lower)
            return min(0.9, 0.4 + (marker_count * 0.1))

        elif trait_name == "neuroticism":
            # Маркеры нейротизма: тревога, стресс, проблемы
            neurotic_markers = ["волнуюсь", "тревога", "стресс", "проблема", "сложно", "боюсь"]
            marker_count = sum(1 for marker in neurotic_markers if marker in answer_lower)
            return min(0.9, 0.1 + (marker_count * 0.15))

        # Fallback для неизвестных черт
        return 0.5

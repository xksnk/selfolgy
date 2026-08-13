"""
Dynamic Traits Mixin - Извлечение динамических, адаптивных и доменных черт

Миксин для TraitExtractor, содержащий:
- Динамические черты (resilience, authenticity, growth_mindset и др.)
- Адаптивные черты (current_energy, stress_level, creative_flow и др.)
- Доменные черты (специфичные для области вопроса)
- Утилиты (энергия по времени суток)
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class DynamicTraitsMixin:
    """
    Миксин для извлечения динамических, адаптивных и доменных черт

    Методы:
    - _extract_dynamic_traits / _estimate_dynamic_trait
    - _extract_adaptive_traits / _estimate_adaptive_trait
    - _extract_domain_specific_traits / _estimate_domain_trait
    - _get_time_energy_factor
    """

    def _extract_dynamic_traits(self, ai_analysis: Dict[str, Any], question_metadata: Dict[str, Any]) -> Dict[str, float]:
        """Извлечение динамических черт"""

        dynamic_traits = {}
        ai_dynamic = ai_analysis.get("traits", {}).get("dynamic_traits", {})

        for trait in self.config.DYNAMIC_TRAITS:
            if trait in ai_dynamic:
                dynamic_traits[trait] = round(float(ai_dynamic[trait]), 2)
            else:
                # Эвристическая оценка на основе контекста
                estimated = self._estimate_dynamic_trait(trait, ai_analysis, question_metadata)
                dynamic_traits[trait] = round(estimated, 2)

        return dynamic_traits

    def _estimate_dynamic_trait(self, trait_name: str, ai_analysis: Dict, question_metadata: Dict) -> float:
        """Эвристическая оценка динамической черты"""

        insights = ai_analysis.get("insights", {})
        emotional_state = ai_analysis.get("emotional_state", {})

        if trait_name == "resilience":
            # Устойчивость к стрессу
            valence = emotional_state.get("valence", 0.0)
            return max(0.1, min(0.9, 0.5 + valence * 0.3))

        elif trait_name == "authenticity":
            # Уровень аутентичности из AI анализа
            return ai_analysis.get("meta_assessment", {}).get("answer_authenticity", 0.5)

        elif trait_name == "growth_mindset":
            # Установка на рост
            growth_indicators = ["развитие", "рост", "изменение", "учусь", "развиваюсь"]
            main_insight = insights.get("main", "").lower()
            indicator_count = sum(1 for indicator in growth_indicators if indicator in main_insight)
            return min(0.9, 0.4 + indicator_count * 0.15)

        elif trait_name == "emotional_granularity":
            # Тонкость различения эмоций
            nuances = emotional_state.get("nuances", [])
            return min(0.9, 0.3 + len(nuances) * 0.1)

        elif trait_name == "cognitive_flexibility":
            # Гибкость мышления
            complexity = question_metadata.get("psychology", {}).get("complexity", 1)
            return min(0.9, 0.2 + (complexity / 5.0) * 0.6)

        # Fallback
        return 0.5

    def _extract_adaptive_traits(self, ai_analysis: Dict[str, Any], user_context: Dict[str, Any]) -> Dict[str, float]:
        """Извлечение адаптивных черт (текущее состояние)"""

        adaptive_traits = {}

        # Извлекаем из мета-оценки AI
        meta_assessment = ai_analysis.get("meta_assessment", {})

        for trait in self.config.ADAPTIVE_TRAITS:
            if trait in meta_assessment:
                adaptive_traits[trait] = round(float(meta_assessment[trait]), 2)
            else:
                # Оценка на основе контекстных признаков
                estimated = self._estimate_adaptive_trait(trait, ai_analysis, user_context)
                adaptive_traits[trait] = round(estimated, 2)

        return adaptive_traits

    def _estimate_adaptive_trait(self, trait_name: str, ai_analysis: Dict, user_context: Dict) -> float:
        """Оценка адаптивных черт (текущее состояние)"""

        if trait_name == "current_energy":
            # Текущий уровень энергии
            arousal = ai_analysis.get("emotional_state", {}).get("arousal", 0.5)
            time_factor = self._get_time_energy_factor(user_context.get("time_of_day", 12))
            return max(0.1, min(0.9, arousal * time_factor))

        elif trait_name == "stress_level":
            # Уровень стресса
            return ai_analysis.get("meta_assessment", {}).get("fatigue_indicators", 0.3)

        elif trait_name == "openness_state":
            # Текущая готовность открываться
            depth_readiness = ai_analysis.get("meta_assessment", {}).get("insight_readiness", 0.5)
            trust_level = user_context.get("trust_level", 0.5)
            return (depth_readiness + trust_level) / 2.0

        elif trait_name == "creative_flow":
            # В потоке ли сейчас
            answer_length = user_context.get("answer_length", 50)
            response_time = user_context.get("response_time_seconds", 30)

            # Длинный ответ + быстрая реакция = поток
            if answer_length > 100 and response_time < 60:
                return 0.8
            elif answer_length < 20:
                return 0.2
            else:
                return 0.5

        elif trait_name == "social_battery":
            # Социальная энергия
            extraversion_context = user_context.get("current_extraversion", 0.5)
            session_length = user_context.get("session_length_minutes", 5)

            # Уменьшается от времени сессии для интровертов
            if extraversion_context < 0.5:  # Интроверт
                battery = max(0.1, 0.9 - (session_length / 60.0) * 0.5)
            else:  # Экстраверт
                battery = max(0.3, 0.9 - (session_length / 120.0) * 0.3)

            return battery

        return 0.5

    def _extract_domain_specific_traits(self, ai_analysis: Dict, question_metadata: Dict) -> Dict[str, Any]:
        """Извлечение доменных черт"""

        domain = question_metadata["classification"]["domain"]
        relevant_traits = self.config.DOMAIN_SPECIFIC_TRAITS.get(domain, [])

        if not relevant_traits:
            return {}

        domain_traits = {}
        ai_domain_data = ai_analysis.get("traits", {}).get("domain_specific", {}).get(domain, {})

        for trait in relevant_traits:
            if trait in ai_domain_data:
                domain_traits[trait] = round(float(ai_domain_data[trait]), 2)
            else:
                # Эвристическая оценка для конкретного домена и черты
                estimated = self._estimate_domain_trait(trait, domain, ai_analysis)
                domain_traits[trait] = round(estimated, 2)

        return {domain: domain_traits} if domain_traits else {}

    def _estimate_domain_trait(self, trait_name: str, domain: str, ai_analysis: Dict) -> float:
        """Эвристическая оценка доменной черты"""

        insights = ai_analysis.get("insights", {}).get("main", "").lower()

        # Специфичные эвристики для каждого домена
        if domain == "RELATIONSHIPS":
            if trait_name == "empathy":
                empathy_markers = ["понимаю", "чувствую", "сопереживаю", "эмпатия"]
                return min(0.9, 0.3 + sum(0.15 for marker in empathy_markers if marker in insights))
            elif trait_name == "boundaries":
                boundary_markers = ["границы", "сказать нет", "своё мнение", "отказать"]
                return min(0.9, 0.2 + sum(0.2 for marker in boundary_markers if marker in insights))

        elif domain == "CAREER":
            if trait_name == "ambition":
                ambition_markers = ["карьера", "цели", "достижения", "успех", "амбиции"]
                return min(0.9, 0.3 + sum(0.12 for marker in ambition_markers if marker in insights))
            elif trait_name == "leadership":
                leader_markers = ["лидер", "команда", "руководить", "ответственность"]
                return min(0.9, 0.2 + sum(0.15 for marker in leader_markers if marker in insights))

        elif domain == "CREATIVITY":
            if trait_name == "divergent_thinking":
                creative_markers = ["необычно", "по-другому", "креативно", "альтернатива"]
                return min(0.9, 0.4 + sum(0.1 for marker in creative_markers if marker in insights))

        # Fallback - средняя оценка
        return 0.5

    def _get_time_energy_factor(self, hour: int) -> float:
        """
        Оценка энергетического фактора в зависимости от времени суток

        Args:
            hour: Час дня (0-23)

        Returns:
            float: Множитель энергии (0.5 - 1.2)
        """

        # Утро (6-9): высокая энергия
        if 6 <= hour < 9:
            return 1.2

        # День (9-12): пиковая энергия
        elif 9 <= hour < 12:
            return 1.3

        # После обеда (12-14): спад
        elif 12 <= hour < 14:
            return 0.9

        # Послеобеденная активность (14-18): хорошая энергия
        elif 14 <= hour < 18:
            return 1.1

        # Вечер (18-22): снижение
        elif 18 <= hour < 22:
            return 0.8

        # Ночь (22-6): низкая энергия
        else:
            return 0.5

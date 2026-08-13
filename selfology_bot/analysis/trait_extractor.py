"""
Trait Extractor - Извлечение черт личности

Многослойная модель личности с контекстной адаптацией.
Логика разделена на миксины:
- BigFiveExtractorMixin: Big Five черты + нормализация + эвристики
- DynamicTraitsMixin: динамические, адаптивные и доменные черты
"""

import logging
from typing import Dict, Any
from datetime import datetime

from .analysis_config import AnalysisConfig
from .big_five_extractor import BigFiveExtractorMixin
from .dynamic_traits import DynamicTraitsMixin

logger = logging.getLogger(__name__)


class TraitExtractor(BigFiveExtractorMixin, DynamicTraitsMixin):
    """
    Извлечение численных оценок черт личности из AI анализа

    Многослойная архитектура:
    - Big Five (фундамент)
    - Динамические черты (меняются со временем)
    - Адаптивные черты (быстро меняющиеся состояния)
    - Доменные профили (специфичные для области вопроса)
    """

    def __init__(self):
        """Инициализация экстрактора"""
        self.config = AnalysisConfig()

        # Кэш для временных оценок (пока не накопились данные)
        self.trait_cache = {}

        # Статистика для нормализации
        self.population_stats = {
            "mean": {},
            "std": {},
            "sample_size": 0
        }

        logger.info("TraitExtractor initialized with multilayer personality model")

    async def extract_traits_from_analysis(
        self,
        ai_analysis: Dict[str, Any],
        question_metadata: Dict[str, Any],
        user_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Главный метод извлечения черт из AI анализа

        Args:
            ai_analysis: Структурированный ответ от AI
            question_metadata: Метаданные вопроса (17 параметров)
            user_context: Контекст пользователя и сессии

        Returns:
            Полная структура черт личности с метаданными
        """

        try:
            logger.info(f"Extracting traits from AI analysis (model: {user_context.get('model_used', 'unknown')})")

            # 1. Извлекаем базовые черты (Big Five)
            big_five = self._extract_big_five(ai_analysis, question_metadata, user_context)

            # 2. Извлекаем динамические черты
            dynamic_traits = self._extract_dynamic_traits(ai_analysis, question_metadata)

            # 3. Извлекаем адаптивные черты (текущее состояние)
            adaptive_traits = self._extract_adaptive_traits(ai_analysis, user_context)

            # 4. Извлекаем доменные черты (если релевантно)
            domain_traits = self._extract_domain_specific_traits(ai_analysis, question_metadata)

            # 5. Добавляем метаданные оценки
            assessment_metadata = self._generate_assessment_metadata(
                ai_analysis, question_metadata, user_context
            )

            # 6. Нормализуем и валидируем все значения
            normalized_traits = self._normalize_and_validate_traits({
                "big_five": big_five,
                "dynamic_traits": dynamic_traits,
                "adaptive_traits": adaptive_traits,
                "domain_specific": domain_traits
            })

            # 7. Формируем финальную структуру
            timestamp = datetime.now().isoformat()
            result = {
                "version": "2.0",
                "timestamp": timestamp,  # Для DB constraint
                "extracted_at": timestamp,  # Для читаемости
                "big_five": big_five,  # Для DB constraint (прямой доступ)
                "traits": normalized_traits,
                "assessment_metadata": assessment_metadata,
                "extraction_context": {
                    "question_domain": question_metadata["classification"]["domain"],
                    "question_depth": question_metadata["classification"]["depth_level"],
                    "analysis_model": user_context.get("model_used"),
                    "user_question_number": user_context.get("question_number", 1)
                }
            }

            logger.info(f"Traits extracted successfully: {len(big_five)} Big Five + {len(dynamic_traits)} dynamic + {len(domain_traits)} domain-specific")
            return result

        except Exception as e:
            logger.error(f"Error extracting traits: {e}")
            return self._get_fallback_traits(question_metadata, user_context)

    def _generate_assessment_metadata(
        self,
        ai_analysis: Dict[str, Any],
        question_metadata: Dict[str, Any],
        user_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Генерация метаданных оценки для отслеживания качества"""

        return {
            "confidence_scores": {
                trait: self._calculate_trait_confidence(trait, ai_analysis, question_metadata)
                for trait in self.config.BIG_FIVE_TRAITS
            },

            "data_quality": {
                "answer_length": user_context.get("answer_length", 0),
                "response_time": user_context.get("response_time_seconds", 0),
                "ai_model_confidence": ai_analysis.get("meta_assessment", {}).get("confidence", 0.5),
                "question_insight_potential": question_metadata.get("psychology", {}).get("insight_potential", 1)
            },

            "normalization_applied": {
                "contextual_adjustment": True,
                "depth_level_factor": question_metadata["classification"]["depth_level"],
                "time_of_day_factor": user_context.get("time_of_day"),
                "domain_specificity": question_metadata["classification"]["domain"]
            },

            "reliability_indicators": {
                "overall_reliability": self._calculate_overall_reliability(ai_analysis, user_context),
                "trait_variance_expected": self._calculate_expected_variance(question_metadata),
                "needs_validation": self._needs_additional_validation(ai_analysis, user_context)
            }
        }

    def _normalize_and_validate_traits(self, traits_dict: Dict[str, Dict]) -> Dict[str, Dict]:
        """Финальная нормализация и валидация всех черт"""

        normalized = {}

        for trait_category, traits in traits_dict.items():
            normalized[trait_category] = {}

            for trait_name, value in traits.items():
                # Убеждаемся что значение в диапазоне 0-1
                if isinstance(value, dict):
                    # Для вложенных структур (domain_specific)
                    normalized[trait_category][trait_name] = {
                        k: max(0.0, min(1.0, round(float(v), 2)))
                        for k, v in value.items()
                        if isinstance(v, (int, float))
                    }
                else:
                    # Для простых значений
                    normalized[trait_category][trait_name] = max(0.0, min(1.0, round(float(value), 2)))

        return normalized

    def _get_fallback_traits(self, question_metadata: Dict, user_context: Dict) -> Dict[str, Any]:
        """Fallback структура черт при ошибке извлечения"""

        logger.warning("Using fallback trait extraction")

        # Базовые нейтральные значения
        timestamp = datetime.now().isoformat()
        big_five_fallback = {trait: 0.5 for trait in self.config.BIG_FIVE_TRAITS}

        fallback = {
            "version": "2.0",
            "timestamp": timestamp,  # Для DB constraint
            "extracted_at": timestamp,
            "big_five": big_five_fallback,  # Для DB constraint (прямой доступ)
            "traits": {
                "big_five": big_five_fallback,
                "dynamic_traits": {trait: 0.5 for trait in self.config.DYNAMIC_TRAITS},
                "adaptive_traits": {trait: 0.5 for trait in self.config.ADAPTIVE_TRAITS},
                "domain_specific": {}
            },
            "assessment_metadata": {
                "is_fallback": True,
                "reliability_indicators": {
                    "overall_reliability": 0.1,  # Низкая надежность
                    "needs_validation": True
                }
            },
            "extraction_context": {
                "question_domain": question_metadata.get("classification", {}).get("domain", "UNKNOWN"),
                "fallback_reason": "extraction_error"
            }
        }

        return fallback

    def _calculate_trait_confidence(self, trait_name: str, ai_analysis: Dict, question_metadata: Dict) -> float:
        """Рассчитать уверенность в оценке черты"""

        # Базовая уверенность от AI
        base_confidence = ai_analysis.get("meta_assessment", {}).get("confidence", 0.5)

        # Модификаторы уверенности
        insight_potential = question_metadata.get("psychology", {}).get("insight_potential", 1) / 5.0
        complexity = question_metadata.get("psychology", {}).get("complexity", 1) / 5.0

        # Чем выше потенциал инсайта и сложность, тем больше уверенности
        final_confidence = min(0.95, base_confidence * (1 + insight_potential * 0.2 + complexity * 0.1))

        return round(final_confidence, 2)

    def _calculate_overall_reliability(self, ai_analysis: Dict, user_context: Dict) -> float:
        """Рассчитать общую надежность оценки"""

        factors = []

        # Длина ответа
        answer_length = user_context.get("answer_length", 0)
        if answer_length > 100:
            factors.append(0.9)
        elif answer_length > 50:
            factors.append(0.7)
        else:
            factors.append(0.3)

        # Время обдумывания
        response_time = user_context.get("response_time_seconds", 30)
        if 20 <= response_time <= 180:  # Оптимальное время обдумывания
            factors.append(0.8)
        else:
            factors.append(0.6)

        # Структурированность ответа AI
        if all(key in ai_analysis for key in ["emotional_state", "traits", "insights"]):
            factors.append(0.9)
        else:
            factors.append(0.5)

        # Среднее арифметическое
        return round(sum(factors) / len(factors), 2)

    def _calculate_expected_variance(self, question_metadata: Dict) -> float:
        """Рассчитать ожидаемую вариативность трейтов (0.0-1.0) в зависимости от типа вопроса"""

        # Базовая вариативность
        variance = 0.3

        # Глубина вопроса влияет на вариативность
        depth_level = question_metadata.get("classification", {}).get("depth_level", "SURFACE")
        depth_variance_map = {
            "SURFACE": 0.1,  # Поверхностные вопросы - низкая вариативность
            "CONSCIOUS": 0.2,
            "EDGE": 0.4,  # Пограничные вопросы - высокая вариативность
            "SHADOW": 0.5,
            "CORE": 0.6  # Глубинные вопросы - максимальная вариативность
        }
        variance = depth_variance_map.get(depth_level, 0.3)

        # Энергетика вопроса
        energy = question_metadata.get("classification", {}).get("energy_dynamic", "NEUTRAL")
        if energy in ["HEAVY", "PROCESSING"]:
            variance += 0.1  # Тяжелые вопросы дают больше вариативности

        # Домен может влиять
        domain = question_metadata.get("classification", {}).get("domain", "")
        if domain in ["FEARS", "SHADOW", "PAST"]:
            variance += 0.1  # Сложные домены дают больше вариативности

        return min(1.0, max(0.0, variance))

    def _needs_additional_validation(self, ai_analysis: Dict, user_context: Dict) -> bool:
        """Определить нужна ли дополнительная валидация"""

        # Нужна валидация если:
        return any([
            self._calculate_overall_reliability(ai_analysis, user_context) < 0.6,
            user_context.get("answer_length", 0) < 20,
            user_context.get("question_number", 1) < 3,  # Первые вопросы менее надежны
            ai_analysis.get("meta_assessment", {}).get("fatigue_indicators", 0) > 0.7
        ])

"""
Analysis Templates - Легко редактируемые AI промпты

Центральный реестр всех AI промптов для анализа ответов.
Базовые промпты (Claude) хранятся здесь, расширенные -- в analysis_templates_extended.py.

Категории:
- CLAUDE_PROMPTS: Глубокий психологический анализ (Claude)
- GPT4O_PROMPTS: Стандартный и эмоциональный анализ (GPT-4o)
- MINI_PROMPTS: Быстрая классификация и детекция усталости (GPT-4o-mini)
- DEPTH_PROMPTS: Промпты по глубине вовлеченности пользователя
- SPECIAL_PROMPTS: Кризис, прорыв, сопротивление
"""

import logging
from typing import Dict, Any, List

from .analysis_config import AnalysisConfig
from .analysis_templates_extended import (
    GPT4O_PROMPTS,
    MINI_PROMPTS,
    DEPTH_PROMPTS,
    SPECIAL_PROMPTS,
)

logger = logging.getLogger(__name__)


class AnalysisTemplates:
    """Центральное хранилище всех AI промптов"""

    # === ВЕРСИОНИРОВАНИЕ ===
    TEMPLATE_VERSION = "2.0.0"
    LAST_UPDATED = "2025-09-09"

    # === БАЗОВЫЕ ПРОМПТЫ ===

    BASE_CONTEXT = """
Ты опытный психолог-аналитик, специализирующийся на глубинной работе с личностью.

ПРИНЦИПЫ РАБОТЫ:
- Никогда не ставь диагнозы, только описывай паттерны
- Всегда поддерживающий и принимающий тон
- Фокус на ресурсах и возможностях человека
- Уважение границ и психологической безопасности

КОНТЕКСТ СИСТЕМЫ:
- Это часть процесса онбординга в AI-коучинг
- Пользователь добровольно отвечает на вопросы для самопознания
- Цель: создать точный психологический профиль для персонализации
"""

    # === ПРОМПТЫ ДЛЯ CLAUDE ===

    CLAUDE_PROMPTS = {
        "complex_psychological_analysis": """
{base_context}

ЗАДАЧА: Проведи глубокий психологический анализ ответа.

ВОПРОС (с полными метаданными):
- Текст: {question_text}
- Домен: {domain} ({domain_description})
- Глубина: {depth_level}
- Энергия: {energy_dynamic}
- Сложность: {complexity}/5
- Эмоциональный вес: {emotional_weight}/5
- Потенциал инсайта: {insight_potential}/5
- Требуемое доверие: {trust_requirement}/5
- Уровень безопасности: {safety_level}/5

ОТВЕТ ПОЛЬЗОВАТЕЛЯ:
"{user_answer}"

КОНТЕКСТ ПОЛЬЗОВАТЕЛЯ:
- Номер вопроса: {question_number}
- Время ответа: {response_time_seconds} секунд
- Длина ответа: {answer_length} символов
- Время суток: {time_of_day}
- Предыдущие домены: {previous_domains}

АНАЛИЗИРУЙ КАК ОПЫТНЫЙ ЮНГИАНСКИЙ АНАЛИТИК:

1. **Эмоциональный ландшафт**: Какие эмоции и состояния проявляются в ответе? Не только названные, но и скрытые между строк.

2. **Паттерны мышления**: Как человек структурирует мысли? Логически/образно/хаотично? Что это говорит о когнитивном стиле?

3. **Защитные механизмы**: Есть ли признаки психологических защит? Рационализация, проекция, отрицание?

4. **Теневые аспекты**: Что человек может не осознавать о себе? Какие скрытые потребности или страхи проступают?

5. **Ресурсы и силы**: Какие сильные стороны и ресурсы личности проявляются?

6. **Направление роста**: К чему движется человек? Какой следующий шаг в развитии?

ОТВЕЧАЙ СТРОГО В JSON ФОРМАТЕ:
```json
{{
    "analysis_version": "2.0",
    "timestamp": "{current_timestamp}",

    "core_analysis": {{
        "emotional_state": {{
            "primary": "confident",
            "secondary": "reflective",
            "valence": 0.7,
            "arousal": 0.3,
            "nuances": ["thoughtful", "slightly_guarded"]
        }},
        "insights": {{
            "main": "Основной психологический инсайт (50-100 слов)",
            "patterns": ["паттерн 1", "паттерн 2"],
            "shadow_aspects": "Что может быть неосознанным",
            "resources": ["ресурс 1", "ресурс 2"],
            "growth_edge": "Ключевая зона роста"
        }}
    }},

    "traits": {{
        "big_five": {{
            "openness": 0.75,
            "conscientiousness": 0.62,
            "extraversion": 0.43,
            "agreeableness": 0.81,
            "neuroticism": 0.34
        }},
        "dynamic_traits": {{
            "resilience": 0.82,
            "authenticity": 0.78,
            "growth_mindset": 0.85
        }},
        "domain_specific": {{
            "{domain}": {{
                // Заполняется на основе домена вопроса
            }}
        }}
    }},

    "meta_assessment": {{
        "answer_authenticity": 0.85,
        "depth_of_reflection": 0.90,
        "emotional_honesty": 0.75,
        "insight_readiness": 0.80,
        "fatigue_indicators": 0.20
    }},

    "recommendations": {{
        "next_domain_preference": "RELATIONSHIPS",
        "complexity_adjustment": 0,
        "energy_state": "can_handle_medium",
        "trust_level": 0.75,
        "suggested_approach": "continue_gentle_deepening"
    }}
}}
```

ВАЖНО: Будь глубоким, но безопасным. Человек доверяет тебе свою душу.
""",

        "breakthrough_analysis": """
{base_context}

ОСОБАЯ СИТУАЦИЯ: Это похоже на МОМЕНТ ПРОРЫВА в развитии личности.

{question_context}

ОТВЕТ (с признаками прорыва):
"{user_answer}"

АНАЛИЗИРУЙ КАК МОМЕНТ ТРАНСФОРМАЦИИ:

1. **Что трансформируется**: Какие старые паттерны разрушаются?
2. **Что рождается**: Какие новые качества проявляются?
3. **Энергия прорыва**: Какая сила движет изменениями?
4. **Интеграция**: Как помочь закрепить новое понимание?

Отвечай JSON форматом с особым фокусом на трансформацию.
""",

        "shadow_work_analysis": """
{base_context}

ГЛУБИННАЯ РАБОТА: Анализ теневых аспектов личности.

{question_context}

ОТВЕТ (с возможными теневыми элементами):
"{user_answer}"

АНАЛИЗИРУЙ ТЕНЕВЫЕ АСПЕКТЫ:

1. **Проекции**: Что человек может проецировать на других?
2. **Подавленное**: Какие качества или эмоции подавляются?
3. **Компенсации**: Какие сознательные качества могут компенсировать теневые?
4. **Интеграция**: Как безопасно работать с найденными аспектами?

ДЕЛИКАТНО и БЕЗОПАСНО. Теневая работа требует особой осторожности.
"""
    }

    # Расширенные шаблоны из отдельного модуля
    GPT4O_PROMPTS = GPT4O_PROMPTS
    MINI_PROMPTS = MINI_PROMPTS
    DEPTH_PROMPTS = DEPTH_PROMPTS
    SPECIAL_PROMPTS = SPECIAL_PROMPTS

    # === СЛУЖЕБНЫЕ МЕТОДЫ ===

    @classmethod
    def get_prompt_for_model(cls, model: str, analysis_type: str, context: Dict[str, Any]) -> str:
        """
        Получить подходящий промпт для модели и ситуации

        Args:
            model: claude-3.5-sonnet, gpt-4o, gpt-4o-mini
            analysis_type: standard, emotional, breakthrough, etc
            context: Контекст вопроса и пользователя

        Returns:
            Готовый промпт с подстановкой переменных
        """

        # Выбираем базовый промпт
        if model == "claude-3.5-sonnet":
            if analysis_type == "breakthrough":
                template = cls.CLAUDE_PROMPTS["breakthrough_analysis"]
            elif analysis_type == "shadow":
                template = cls.CLAUDE_PROMPTS["shadow_work_analysis"]
            else:
                template = cls.CLAUDE_PROMPTS["complex_psychological_analysis"]

        elif model == "gpt-4o":
            if analysis_type == "emotional":
                template = cls.GPT4O_PROMPTS["emotional_analysis"]
            else:
                template = cls.GPT4O_PROMPTS["standard_analysis"]

        elif model == "gpt-4o-mini":
            if analysis_type == "fatigue":
                template = cls.MINI_PROMPTS["fatigue_detection"]
            else:
                template = cls.MINI_PROMPTS["quick_classification"]

        # Специальные ситуации перезаписывают шаблон
        if context.get("is_crisis"):
            template = cls.SPECIAL_PROMPTS["crisis_support"]
        elif context.get("shows_resistance"):
            template = cls.SPECIAL_PROMPTS["resistance_analysis"]

        # Подставляем переменные
        return template.format(
            base_context=cls.BASE_CONTEXT,
            current_timestamp=context.get("timestamp", ""),
            **context
        )

    @classmethod
    def get_depth_prompt(cls, depth_level: str, context: Dict[str, Any]) -> str:
        """Получить промпт по уровню глубины"""

        template = cls.DEPTH_PROMPTS.get(depth_level, cls.DEPTH_PROMPTS["flowing"])

        return template.format(
            base_context=cls.BASE_CONTEXT,
            **context
        )

    @classmethod
    def validate_response(cls, ai_response: str, expected_fields: List[str]) -> bool:
        """Валидация ответа AI"""

        try:
            import json
            parsed = json.loads(ai_response)

            # Проверяем обязательные поля
            for field in expected_fields:
                if field not in parsed:
                    return False

            # Проверяем Big Five в диапазоне 0-1
            if "traits" in parsed and "big_five" in parsed["traits"]:
                for trait_name, value in parsed["traits"]["big_five"].items():
                    if not (0.0 <= value <= 1.0):
                        return False

            return True

        except (json.JSONDecodeError, KeyError, TypeError):
            return False

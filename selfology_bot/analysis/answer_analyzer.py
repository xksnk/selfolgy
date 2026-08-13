"""
Answer Analyzer - Главный анализатор системы

🧠 ПРИНЦИП: "Каждый ответ - это штрих в портрете души"
🔬 АРХИТЕКТУРА: Координация всех компонентов анализа
⚡ ПРОИЗВОДИТЕЛЬНОСТЬ: Двухфазная обработка (instant + deep)
🛡️ БЕЗОПАСНОСТЬ: Детекция кризисов и деликатная работа
"""

import logging
import json
import asyncio
import os
from typing import Dict, Any, Optional, List
from datetime import datetime

from .analysis_config import AnalysisConfig
from .analysis_templates import AnalysisTemplates
from .ai_model_router import AIModelRouter
from .trait_extractor import TraitExtractor
from .personality_helpers import (
    determine_personality_archetype, infer_communication_style,
    infer_energy_pattern, estimate_user_energy,
    get_domain_description, detect_special_situations
)

# AI clients
try:
    from openai import AsyncOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    from anthropic import AsyncAnthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

logger = logging.getLogger(__name__)


# Статическая часть system prompt — одинаковая для ВСЕХ анализов ответов.
# Кешируется OpenAI prefix caching (>1024 tokens) и Anthropic cache_control.
STATIC_ANALYSIS_SYSTEM_PROMPT = """Ты — опытный психолог-аналитик с 20-летним клиническим опытом.
Специализация: глубинная работа с личностью, юнгианский анализ, КПТ.

## ПРИНЦИПЫ АНАЛИЗА

- Никогда не ставь диагнозы — только описывай паттерны и состояния
- Фокус на ресурсах и сильных сторонах человека, не только на проблемах
- Уважение психологических границ и безопасности
- Извлекай КОНКРЕТИКУ из ответа, не абстракции
- Используй ТОЧНЫЕ СЛОВА пользователя при описании паттернов

## КОНТЕКСТ СИСТЕМЫ

Это часть процесса онбординга в AI-коучинг-платформе Selfology.me.
Пользователь добровольно отвечает на вопросы для самопознания.
Цель: создать точный психологический профиль для персонализации AI-коучинга.
Каждый ответ — штрих в портрете личности. Анализируй глубоко, но бережно.

## МОДЕЛЬ АНАЛИЗА

Для каждого ответа оценивай:

1. ЭМОЦИОНАЛЬНЫЙ ЛАНДШАФТ — какие эмоции проявляются (явные и скрытые)?
2. ПАТТЕРНЫ МЫШЛЕНИЯ — как структурирует мысли (логично/образно/хаотично)?
3. ЗАЩИТНЫЕ МЕХАНИЗМЫ — рационализация, проекция, отрицание, интеллектуализация?
4. РЕСУРСЫ И СИЛЫ — какие сильные стороны проявляются?
5. НАПРАВЛЕНИЕ РОСТА — к чему движется, какой следующий шаг?

## BIG FIVE ТРЕЙТЫ

Оценивай каждый ответ по 5 шкалам (0.0—1.0):
- openness: открытость опыту (любопытство, креативность, готовность к новому)
  Высокий (>0.7): любит пробовать новое, абстрактное мышление, воображение
  Низкий (<0.3): предпочитает привычное, практичен, конкретен
- conscientiousness: добросовестность (организованность, дисциплина, планирование)
  Высокий: структурирует, следует плану, ответственен, доводит до конца
  Низкий: спонтанен, гибок, откладывает, плывёт по течению
- extraversion: экстраверсия (общительность, энергия от людей, инициативность)
  Высокий: энергичен от общения, лидер, инициативен, заметен
  Низкий: предпочитает одиночество, наблюдает, думает прежде чем говорить
- agreeableness: доброжелательность (эмпатия, сотрудничество, доверие)
  Высокий: заботлив, избегает конфликтов, доверяет людям
  Низкий: конкурентен, скептичен, прямолинеен, ставит свои интересы
- neuroticism: нейротизм (тревожность, эмоциональная нестабильность, стресс)
  Высокий: тревожен, чувствителен к стрессу, перепады настроения
  Низкий: эмоционально стабилен, спокоен, устойчив к стрессу

## ДОМЕНЫ ВОПРОСОВ (9 психологических областей)

- IDENTITY: самоопределение, кто я, роли в жизни
- RELATIONSHIPS: отношения, привязанность, конфликты, близость
- CAREER: работа, профессия, карьерные цели, самореализация
- HEALTH: физическое и ментальное здоровье, привычки, энергия
- VALUES: ценности, убеждения, мировоззрение, этика
- EMOTIONS: эмоциональная жизнь, чувства, реакции, регуляция
- MOTIVATION: драйверы, цели, мечты, прокрастинация
- GROWTH: развитие, обучение, зона комфорта, трансформация
- LIFESTYLE: образ жизни, привычки, распорядок, баланс

## КРИЗИС-ДЕТЕКЦИЯ

Если в ответе есть признаки суицидальных мыслей, самоповреждения или насилия — ОБЯЗАТЕЛЬНО отметь:
- "crisis_detected": true
- "crisis_type": "suicidal/self_harm/violence/abuse"
Это КРИТИЧЕСКИ ВАЖНО. Лучше false positive, чем пропустить реальную опасность.

## ФОРМАТ

Отвечай СТРОГО в JSON формате. Никакого текста вне JSON.
Все числовые значения — float от 0.0 до 1.0.
Все текстовые поля — на русском языке.
Инсайты и паттерны — конкретные, основанные на точных словах пользователя."""


# JSON Schema для Structured Outputs (strict: true → 0% ошибок парсинга)
ANALYSIS_JSON_SCHEMA = {
    "name": "psychological_analysis",
    "strict": True,
    "schema": {
        "type": "object",
        "required": ["core_analysis", "traits", "meta_assessment", "recommendations"],
        "additionalProperties": False,
        "properties": {
            "core_analysis": {
                "type": "object",
                "required": ["emotional_state", "insights"],
                "additionalProperties": False,
                "properties": {
                    "emotional_state": {
                        "type": "object",
                        "required": ["primary", "valence", "arousal"],
                        "additionalProperties": False,
                        "properties": {
                            "primary": {"type": "string"},
                            "valence": {"type": "number"},
                            "arousal": {"type": "number"},
                        },
                    },
                    "insights": {
                        "type": "object",
                        "required": ["main", "patterns", "resources", "growth_edge"],
                        "additionalProperties": False,
                        "properties": {
                            "main": {"type": "string"},
                            "patterns": {"type": "array", "items": {"type": "string"}},
                            "resources": {"type": "array", "items": {"type": "string"}},
                            "growth_edge": {"type": "string"},
                        },
                    },
                },
            },
            "traits": {
                "type": "object",
                "required": ["big_five"],
                "additionalProperties": False,
                "properties": {
                    "big_five": {
                        "type": "object",
                        "required": ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"],
                        "additionalProperties": False,
                        "properties": {
                            "openness": {"type": "number"},
                            "conscientiousness": {"type": "number"},
                            "extraversion": {"type": "number"},
                            "agreeableness": {"type": "number"},
                            "neuroticism": {"type": "number"},
                        },
                    },
                },
            },
            "meta_assessment": {
                "type": "object",
                "required": ["answer_authenticity", "depth_of_reflection", "fatigue_indicators", "crisis_detected"],
                "additionalProperties": False,
                "properties": {
                    "answer_authenticity": {"type": "number"},
                    "depth_of_reflection": {"type": "number"},
                    "fatigue_indicators": {"type": "number"},
                    "crisis_detected": {"type": "boolean"},
                },
            },
            "recommendations": {
                "type": "object",
                "required": ["energy_state", "suggested_approach"],
                "additionalProperties": False,
                "properties": {
                    "energy_state": {"type": "string"},
                    "suggested_approach": {"type": "string"},
                },
            },
        },
    },
}


class AnswerAnalyzer:
    """
    Главный координатор анализа ответов пользователей
    
    Интегрирует:
    - Умный выбор AI модели (AIModelRouter)
    - Адаптивные промпты (AnalysisTemplates)  
    - Извлечение черт личности (TraitExtractor)
    - Настраиваемые параметры (AnalysisConfig)
    
    Создает живой, эволюционирующий портрет личности.
    """
    
    def __init__(self):
        """Инициализация главного анализатора"""

        # Инициализируем все компоненты
        self.config = AnalysisConfig()
        self.templates = AnalysisTemplates()
        self.ai_router = AIModelRouter()
        self.trait_extractor = TraitExtractor()

        # AI клиенты
        self.openai_client = None
        self.anthropic_client = None

        if OPENAI_AVAILABLE:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key:
                self.openai_client = AsyncOpenAI(api_key=api_key)
                logger.info("✅ OpenAI client initialized for AnswerAnalyzer")
            else:
                logger.warning("⚠️ OPENAI_API_KEY not found")

        if ANTHROPIC_AVAILABLE:
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if api_key:
                self.anthropic_client = AsyncAnthropic(api_key=api_key)
                logger.info("✅ Anthropic client initialized for AnswerAnalyzer")
            else:
                logger.warning("⚠️ ANTHROPIC_API_KEY not found")

        # Статистика работы
        self.analysis_stats = {
            "total_analyses": 0,
            "successful_analyses": 0,
            "crisis_detections": 0,
            "breakthrough_moments": 0,
            "avg_processing_time_ms": 0
        }

        logger.info("🔬 AnswerAnalyzer initialized - ready to analyze souls")
    
    async def analyze_answer(
        self,
        question_data: Dict[str, Any], 
        user_answer: str,
        user_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        ГЛАВНЫЙ МЕТОД - полный анализ ответа пользователя
        
        Args:
            question_data: Полный объект вопроса из JSON (17 метаданных)
            user_answer: Текст ответа пользователя
            user_context: Контекст пользователя (ID, история, состояние)
            
        Returns:
            Полный анализ с психологическими инсайтами и численными чертами
        """
        
        start_time = datetime.now()
        user_id = user_context.get("user_id", "unknown")
        
        try:
            logger.info(f"🔬 Starting comprehensive analysis for user {user_id}")
            
            # 1. ПОДГОТОВКА КОНТЕКСТА
            enriched_context = await self._enrich_context(question_data, user_answer, user_context)
            
            # 2. ДЕТЕКЦИЯ ОСОБЫХ СИТУАЦИЙ
            special_situation = self._detect_special_situations(user_answer, enriched_context)
            
            # 3. ВЫБОР AI МОДЕЛИ 
            model_name, model_config = await self.ai_router.select_model_for_analysis(
                question_data, enriched_context
            )
            
            # 4. ОПРЕДЕЛЕНИЕ ГЛУБИНЫ АНАЛИЗА
            analysis_depth = self.config.get_analysis_depth(
                question_number=enriched_context.get("question_number", 1),
                trust_level=enriched_context.get("trust_level", 0.5),
                energy_level=enriched_context.get("energy_level", 0.5),
                fatigue_level=enriched_context.get("fatigue_level", 0.0)
            )
            
            # 5. ПОЛУЧЕНИЕ AI АНАЛИЗА
            ai_analysis = await self._get_ai_analysis(
                model_name, 
                model_config,
                question_data,
                user_answer, 
                enriched_context,
                analysis_depth,
                special_situation
            )
            
            # 6. ИЗВЛЕЧЕНИЕ ЧЕРТ ЛИЧНОСТИ
            trait_analysis = await self.trait_extractor.extract_traits_from_analysis(
                ai_analysis, question_data, enriched_context
            )
            
            # 7. ФОРМИРОВАНИЕ ФИНАЛЬНОГО РЕЗУЛЬТАТА
            final_result = self._build_final_analysis(
                ai_analysis,
                trait_analysis,
                question_data,
                enriched_context,
                model_name,
                analysis_depth,
                special_situation
            )
            
            # 8. ОБНОВЛЕНИЕ СТАТИСТИКИ
            processing_time = (datetime.now() - start_time).total_seconds() * 1000
            self._update_analysis_stats(final_result, processing_time, True)
            
            # 9. ТРЕКИНГ AI МОДЕЛИ
            await self._track_ai_usage(model_name, model_config, final_result, processing_time)
            
            logger.info(f"✅ Comprehensive analysis completed for user {user_id} in {processing_time:.0f}ms")
            return final_result
            
        except Exception as e:
            logger.error(f"❌ Error in comprehensive analysis for user {user_id}: {e}")
            
            # Fallback анализ
            processing_time = (datetime.now() - start_time).total_seconds() * 1000
            self._update_analysis_stats({}, processing_time, False)
            
            return await self._get_emergency_analysis(question_data, user_answer, user_context, str(e))
    
    async def _enrich_context(
        self, 
        question_data: Dict[str, Any], 
        user_answer: str, 
        user_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Обогащение контекста дополнительными данными"""
        
        enriched = user_context.copy()
        
        # Добавляем анализ ответа
        enriched.update({
            "answer_length": len(user_answer),
            "answer_word_count": len(user_answer.split()),
            "answer_sentence_count": user_answer.count('.') + user_answer.count('!') + user_answer.count('?'),
            "time_of_day": datetime.now().hour,
            "user_answer": user_answer,  # Для анализа
            
            # Из метаданных вопроса (safe access — не все вопросы имеют classification)
            "question_domain": question_data.get("classification", {}).get("domain", "unknown"),
            "question_depth": question_data.get("classification", {}).get("depth_level", "CONSCIOUS"),
            "question_energy": question_data.get("classification", {}).get("energy_dynamic", "NEUTRAL"),
            "question_complexity": question_data.get("psychology", {}).get("complexity", 3),
            "question_emotional_weight": question_data.get("psychology", {}).get("emotional_weight", 2),
            "question_insight_potential": question_data.get("psychology", {}).get("insight_potential", 3)
        })
        
        # Определяем уровень доверия на основе прогресса
        question_number = enriched.get("question_number", 1)
        enriched["trust_level"] = min(1.0, 0.2 + (question_number / 30.0) * 0.8)

        # Оцениваем энергию пользователя
        enriched["energy_level"] = estimate_user_energy(enriched)

        # Текущий профиль Big Five (если передан из pipeline)
        current_traits = user_context.get("current_big_five", {})
        if current_traits:
            enriched["current_personality_profile"] = current_traits

        return enriched
    
    def _detect_special_situations(self, user_answer: str, context: Dict[str, Any]) -> Optional[str]:
        """Детекция особых ситуаций (делегирует в personality_helpers)"""
        result = detect_special_situations(
            user_answer, self.config.SAFETY_RULES["crisis_keywords"]
        )
        if result == "crisis":
            logger.warning("🚨 Crisis indicators detected in answer")
        elif result == "breakthrough":
            logger.info("🌟 Breakthrough moment detected")
        elif result == "resistance":
            logger.info("🛡️ Resistance detected")
        return result
    
    async def _get_ai_analysis(
        self,
        model_name: str,
        model_config: Dict[str, Any],
        question_data: Dict[str, Any],
        user_answer: str,
        context: Dict[str, Any],
        analysis_depth: str,
        special_situation: Optional[str]
    ) -> Dict[str, Any]:
        """Получить анализ от AI модели"""
        
        try:
            # Получаем подходящий промпт
            prompt = self._build_ai_prompt(
                model_name, analysis_depth, special_situation, 
                question_data, user_answer, context
            )
            
            # Здесь будет вызов реальной AI API
            # Пока что mock для разработки
            ai_response = await self._call_ai_api(model_name, prompt, model_config)
            
            # Парсим и валидируем ответ
            parsed_analysis = self._parse_and_validate_ai_response(ai_response, model_name)
            
            return parsed_analysis
            
        except Exception as e:
            logger.error(f"❌ AI analysis failed: {e}")
            
            # Fallback на другую модель
            fallback_model, fallback_config = await self.ai_router.get_fallback_model(model_name, e)
            
            if fallback_model != "rule_based":
                return await self._get_ai_analysis(
                    fallback_model, fallback_config, question_data, 
                    user_answer, context, analysis_depth, special_situation
                )
            else:
                # Последний fallback - правила без AI
                return self._get_rule_based_analysis(user_answer, question_data, context)
    
    def _build_ai_prompt(
        self,
        model_name: str,
        analysis_depth: str, 
        special_situation: Optional[str],
        question_data: Dict[str, Any],
        user_answer: str,
        context: Dict[str, Any]
    ) -> str:
        """Построить промпт для AI модели"""
        
        # Базовый контекст для промпта
        classification = question_data.get("classification", {})
        psychology = question_data.get("psychology", {})

        prompt_context = {
            "question_text": question_data.get("text", ""),
            "domain": classification.get("domain", "unknown"),
            "depth_level": classification.get("depth_level", "CONSCIOUS"),
            "energy_dynamic": classification.get("energy_dynamic", "NEUTRAL"),
            "complexity": psychology.get("complexity", 3),
            "emotional_weight": psychology.get("emotional_weight", 2),
            "insight_potential": psychology.get("insight_potential", 3),
            "trust_requirement": psychology.get("trust_requirement", 3),
            "safety_level": psychology.get("safety_level", 4),

            "user_answer": user_answer,
            "question_number": context.get("question_number", 1),
            "response_time_seconds": context.get("response_time_seconds", 30),
            "answer_length": len(user_answer),
            "time_of_day": context.get("time_of_day", datetime.now().hour),
            "current_timestamp": datetime.now().isoformat(),

            # Дополнительная информация
            "domain_description": get_domain_description(classification.get("domain", "unknown")),
            "previous_domains": context.get("previous_domains", []),

            # Текущий профиль для grounding (Фаза 2)
            "current_personality_profile": context.get("current_personality_profile", {}),
        }
        
        # Выбираем тип анализа
        if special_situation:
            analysis_type = special_situation  # crisis, breakthrough, resistance
        else:
            analysis_type = "standard"

        # Получаем промпт из templates
        if special_situation in ["crisis", "breakthrough", "resistance"]:
            prompt = self.templates.get_prompt_for_model(model_name, special_situation, prompt_context)
        else:
            prompt = self.templates.get_depth_prompt(analysis_depth, prompt_context)

        # Добавляем текущий профиль в промпт (Фаза 2: grounding)
        current_profile = context.get("current_personality_profile", {})
        if current_profile:
            profile_block = self._format_profile_for_prompt(current_profile)
            prompt = prompt + "\n\n" + profile_block

        return prompt

    def _format_profile_for_prompt(self, profile: Dict[str, Any]) -> str:
        """Форматирование текущего профиля для добавления в AI промпт"""

        lines = ["ТЕКУЩИЙ ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ (учитывай при анализе):"]

        # Big Five или другие трейты из профиля
        if isinstance(profile, dict):
            for key, value in profile.items():
                if isinstance(value, (int, float)):
                    lines.append(f"  {key}: {value:.2f}")
                elif isinstance(value, dict) and "score" in value:
                    lines.append(f"  {key}: {value['score']:.2f} (confidence: {value.get('confidence', '?')})")
                elif isinstance(value, str) and len(value) < 200:
                    lines.append(f"  {key}: {value}")

        lines.append("")
        lines.append("ИНСТРУКЦИЯ: Оцени, подтверждает ли этот ответ текущий профиль, ")
        lines.append("корректирует его, или раскрывает новые аспекты личности.")

        return "\n".join(lines)
    
    async def _call_ai_api(self, model_name: str, prompt: str, model_config: Dict[str, Any]) -> str:
        """
        Вызов AI API с prompt caching.

        System prompt = STATIC_ANALYSIS_SYSTEM_PROMPT (~1100 токенов) —
        кешируется Anthropic cache_control и OpenAI prefix caching.
        """
        start_time = datetime.now()

        try:
            if model_name == "claude-3.5-sonnet":
                # Anthropic Claude с cache_control
                if not self.anthropic_client:
                    raise ValueError("Anthropic client not initialized - check ANTHROPIC_API_KEY")

                response = await self.anthropic_client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=model_config.get("max_tokens", 2000),
                    temperature=model_config.get("temperature", 0.7),
                    system=[
                        {
                            "type": "text",
                            "text": STATIC_ANALYSIS_SYSTEM_PROMPT,
                            "cache_control": {"type": "ephemeral"},
                        },
                    ],
                    messages=[{"role": "user", "content": prompt}],
                )

                ai_response = response.content[0].text

                # Мониторинг Anthropic caching
                if hasattr(response, 'usage') and response.usage:
                    cache_read = getattr(response.usage, 'cache_read_input_tokens', 0) or 0
                    cache_create = getattr(response.usage, 'cache_creation_input_tokens', 0) or 0
                    if cache_read or cache_create:
                        logger.info(f"Anthropic analysis cache: read={cache_read}, write={cache_create}")

            elif model_name in ["gpt-4o", "gpt-4o-mini"]:
                # OpenAI с prefix caching (static system prompt >1024 tokens)
                if not self.openai_client:
                    raise ValueError("OpenAI client not initialized - check OPENAI_API_KEY")

                response = await self.openai_client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {
                            "role": "system",
                            "content": STATIC_ANALYSIS_SYSTEM_PROMPT,
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    temperature=model_config.get("temperature", 0.7),
                    max_tokens=model_config.get("max_tokens", 2000),
                    response_format={"type": "json_schema", "json_schema": ANALYSIS_JSON_SCHEMA},
                )

                ai_response = response.choices[0].message.content

                # Мониторинг OpenAI prefix caching
                usage = response.usage
                if usage and hasattr(usage, 'prompt_tokens_details') and usage.prompt_tokens_details:
                    cached = getattr(usage.prompt_tokens_details, 'cached_tokens', 0) or 0
                    if cached:
                        logger.info(f"OpenAI analysis cache: {cached}/{usage.prompt_tokens} tokens")

            else:
                raise ValueError(f"Unknown model: {model_name}")

            processing_time = (datetime.now() - start_time).total_seconds() * 1000
            logger.info(f"🤖 AI analysis completed using {model_name} in {processing_time:.0f}ms")

            # Beta мониторинг
            from selfology_bot.monitoring.beta_events import record_ai_call
            _tokens_in = getattr(response, 'usage', None)
            if _tokens_in:
                _in = getattr(_tokens_in, 'input_tokens', 0) or getattr(_tokens_in, 'prompt_tokens', 0) or 0
                _out = getattr(_tokens_in, 'output_tokens', 0) or getattr(_tokens_in, 'completion_tokens', 0) or 0
            else:
                _in, _out = 0, 0
            record_ai_call("answer_analyzer", model_name, tokens_in=_in, tokens_out=_out,
                           duration_ms=processing_time)

            return ai_response

        except Exception as e:
            from selfology_bot.monitoring.beta_events import record_ai_call
            _err_dur = (datetime.now() - start_time).total_seconds() * 1000 if start_time else 0
            record_ai_call("answer_analyzer", model_name, success=False,
                           duration_ms=_err_dur, error=str(e)[:500])
            logger.error(f"❌ AI API call failed for {model_name}: {e}")
            raise
    
    def _parse_and_validate_ai_response(self, ai_response: str, model_name: str) -> Dict[str, Any]:
        """Парсинг и валидация ответа AI"""
        
        try:
            # Парсим JSON
            parsed = json.loads(ai_response)
            
            # Валидируем обязательные поля
            required_fields = ["core_analysis", "traits"]
            if self.templates.validate_response(ai_response, required_fields):
                return parsed
            else:
                logger.warning(f"⚠️ AI response validation failed for {model_name}")
                return self._fix_malformed_response(parsed)
                
        except json.JSONDecodeError as e:
            logger.error(f"❌ JSON parsing failed for {model_name}: {e}")
            return self._extract_from_malformed_json(ai_response)
    
    def _fix_malformed_response(self, parsed: Dict) -> Dict[str, Any]:
        """Исправление неполного ответа AI"""
        
        # Добавляем отсутствующие обязательные поля
        if "core_analysis" not in parsed:
            parsed["core_analysis"] = {
                "emotional_state": {"primary": "neutral", "valence": 0.0, "arousal": 0.0},
                "insights": {"main": "Анализ частично доступен"}
            }
        
        if "traits" not in parsed:
            parsed["traits"] = {
                "big_five": {trait: 0.5 for trait in self.config.BIG_FIVE_TRAITS}
            }
        
        # Валидируем Big Five значения (считаем сколько зажато)
        big_five = parsed.get("traits", {}).get("big_five", {})
        clamped_count = 0
        for trait in self.config.BIG_FIVE_TRAITS:
            if trait not in big_five or not (0 <= big_five[trait] <= 1):
                big_five[trait] = 0.5
                clamped_count += 1

        parsed["_fixed_by_validator"] = True
        parsed["_big_five_clamped_count"] = clamped_count
        return parsed
    
    def _build_final_analysis(
        self,
        ai_analysis: Dict[str, Any],
        trait_analysis: Dict[str, Any], 
        question_data: Dict[str, Any],
        context: Dict[str, Any],
        model_name: str,
        analysis_depth: str,
        special_situation: Optional[str]
    ) -> Dict[str, Any]:
        """Формирование финального результата анализа"""
        
        return {
            # Версионирование и метаданные
            "analysis_version": "2.0",
            "created_at": datetime.now().isoformat(),
            "processing_metadata": {
                "model_used": model_name,
                "analysis_depth": analysis_depth,
                "special_situation": special_situation,
                "question_domain": question_data.get("classification", {}).get("domain", "unknown"),
                "question_number": context.get("question_number", 1)
            },
            
            # Основной психологический анализ
            "psychological_analysis": {
                "insights": ai_analysis.get("core_analysis", {}).get("insights", {}),
                "emotional_assessment": ai_analysis.get("core_analysis", {}).get("emotional_state", {}),
                "behavioral_patterns": ai_analysis.get("patterns", []),
                "growth_indicators": ai_analysis.get("growth_indicators", [])
            },
            
            # Численные оценки черт
            "personality_traits": trait_analysis["traits"],
            
            # Метаданные качества
            "quality_metadata": {
                "trait_confidence": trait_analysis["assessment_metadata"]["confidence_scores"],
                "overall_reliability": trait_analysis["assessment_metadata"]["reliability_indicators"]["overall_reliability"],
                "data_completeness": self._assess_data_completeness(ai_analysis, trait_analysis),
                "needs_validation": trait_analysis["assessment_metadata"]["reliability_indicators"]["needs_validation"],
                # Beta monitoring: quality flags
                "response_fixed": ai_analysis.get("_fixed_by_validator", False),
                "big_five_clamped": ai_analysis.get("_big_five_clamped_count", 0),
            },
            
            # Рекомендации для роутера
            "router_recommendations": ai_analysis.get("recommendations", {}),
            
            # Для векторизации
            "personality_summary": self._generate_personality_summary(ai_analysis, trait_analysis, context),
            
            # Служебная информация
            "debug_info": {
                "raw_ai_response_length": len(str(ai_analysis)),
                "trait_extraction_successful": True,
                "fallback_used": context.get("fallback_used", False),
                "processing_notes": []
            }
        }
    
    def _generate_personality_summary(
        self, 
        ai_analysis: Dict[str, Any], 
        trait_analysis: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Генерация многослойного summary для векторной БД
        
        Returns:
            Словарь с разными уровнями детализации
        """
        
        insights = ai_analysis.get("core_analysis", {}).get("insights", {})
        main_insight = insights.get("main", "")
        traits = trait_analysis["traits"]["big_five"]
        
        # Определяем архетип личности
        archetype = determine_personality_archetype(traits)
        
        # Уровень 1: Nano-summary (50 символов)
        dominant_traits = sorted(traits.items(), key=lambda x: x[1], reverse=True)[:2]
        nano = f"{archetype} ({dominant_traits[0][0]}: {dominant_traits[0][1]:.1f})"
        
        # Уровень 2: Структурированный профиль
        structured = {
            "archetype": archetype,
            "core_traits": [f"{trait}: {value:.2f}" for trait, value in dominant_traits[:3]],
            "communication_style": infer_communication_style(traits),
            "energy_signature": infer_energy_pattern(context),
            "growth_edge": insights.get("growth_edge", "развитие самосознания")
        }
        
        # Уровень 3: Narrative (200-300 слов)
        narrative = f"""
        {main_insight}
        
        Основные черты: высокая {dominant_traits[0][0]} ({dominant_traits[0][1]:.2f}) и 
        {dominant_traits[1][0]} ({dominant_traits[1][1]:.2f}), что создает уникальный паттерн 
        личности. {insights.get('patterns', [''])[0] if insights.get('patterns') else ''}
        
        Стиль взаимодействия: {structured['communication_style']}.
        Зона роста: {structured['growth_edge']}.
        """
        
        # Уровень 4: Embedding prompt
        embedding_prompt = f"""
        {archetype}, {' '.join([f'{trait} {value:.1f}' for trait, value in traits.items()])},
        {structured['communication_style']}, {structured['energy_signature']}
        """
        
        return {
            "nano": nano[:50],  # Строго ограничиваем длину
            "structured": json.dumps(structured, ensure_ascii=False),
            "narrative": narrative.strip(),
            "embedding_prompt": embedding_prompt
        }
    
    # === Personality helpers → personality_helpers.py ===
    
    def _get_rule_based_analysis(self, user_answer: str, question_data: Dict, context: Dict) -> Dict[str, Any]:
        """Простой анализ без AI (последний fallback)"""
        
        logger.warning("🔄 Using rule-based analysis (no AI available)")
        
        # Базовый анализ на ключевых словах и эвристиках
        answer_lower = user_answer.lower()
        answer_length = len(user_answer)
        
        # Простая эмоциональная классификация
        if any(word in answer_lower for word in ["рад", "счастлив", "хорошо", "отлично"]):
            emotional_state = "positive"
            valence = 0.7
        elif any(word in answer_lower for word in ["грустно", "плохо", "сложно", "тяжело"]):
            emotional_state = "negative"
            valence = -0.3
        else:
            emotional_state = "neutral"
            valence = 0.0
        
        # Простые эвристики для Big Five
        simple_traits = {}
        for trait in self.config.BIG_FIVE_TRAITS:
            simple_traits[trait] = self.trait_extractor._estimate_trait_from_text(
                trait, user_answer, question_data
            )
        
        return {
            "analysis_version": "2.0",
            "timestamp": datetime.now().isoformat(),
            "core_analysis": {
                "emotional_state": {
                    "primary": emotional_state,
                    "valence": valence,
                    "arousal": 0.3
                },
                "insights": {
                    "main": f"Анализ на основе эвристик. Ответ длиной {answer_length} символов показывает {emotional_state} настрой.",
                    "note": "Ограниченный анализ без AI"
                }
            },
            "traits": {
                "big_five": simple_traits
            },
            "meta_assessment": {
                "confidence": 0.3,  # Низкая уверенность
                "method": "rule_based",
                "needs_ai_reanalysis": True
            },
            "_is_fallback": True
        }
    
    def _assess_data_completeness(self, ai_analysis: Dict, trait_analysis: Dict) -> float:
        """Оценка полноты данных анализа"""
        
        completeness_score = 0.0
        total_checks = 0
        
        # Проверяем наличие ключевых компонентов
        checks = [
            ("emotional_state" in ai_analysis.get("core_analysis", {}), 0.2),
            ("insights" in ai_analysis.get("core_analysis", {}), 0.2),
            ("big_five" in trait_analysis.get("traits", {}), 0.3),
            ("confidence_scores" in trait_analysis.get("assessment_metadata", {}), 0.1),
            ("recommendations" in ai_analysis, 0.2)
        ]
        
        for check, weight in checks:
            total_checks += weight
            if check:
                completeness_score += weight
        
        return round(completeness_score / total_checks if total_checks > 0 else 0.0, 2)
    
    def _update_analysis_stats(self, result: Dict, processing_time_ms: float, success: bool):
        """Обновление статистики анализа"""
        
        self.analysis_stats["total_analyses"] += 1
        
        if success:
            self.analysis_stats["successful_analyses"] += 1
            
            # Обновляем среднее время
            old_avg = self.analysis_stats["avg_processing_time_ms"]
            old_count = self.analysis_stats["successful_analyses"] - 1
            
            if old_count > 0:
                new_avg = (old_avg * old_count + processing_time_ms) / (old_count + 1)
            else:
                new_avg = processing_time_ms
                
            self.analysis_stats["avg_processing_time_ms"] = round(new_avg, 1)
            
            # Специальные события
            if result.get("processing_metadata", {}).get("special_situation") == "crisis":
                self.analysis_stats["crisis_detections"] += 1
            elif result.get("processing_metadata", {}).get("special_situation") == "breakthrough":
                self.analysis_stats["breakthrough_moments"] += 1
    
    async def _track_ai_usage(self, model_name: str, model_config: Dict, result: Dict, processing_time_ms: float):
        """Трекинг использования AI для оптимизации"""
        
        # Оцениваем качество анализа
        quality_score = result.get("quality_metadata", {}).get("overall_reliability", 0.5)
        
        # Оцениваем стоимость (примерно)
        tokens_used = len(str(result)) // 4  # Грубая оценка токенов
        model_cost_per_token = self.config.AI_MODEL_SETTINGS[model_name].get("cost_per_token", 0.00001)
        estimated_cost = tokens_used * model_cost_per_token
        
        # Отправляем в роутер для статистики
        self.ai_router.track_usage(model_name, estimated_cost, quality_score, int(processing_time_ms))


    async def _get_emergency_analysis(
        self,
        question_data: Dict[str, Any],
        user_answer: str,
        user_context: Dict[str, Any],
        error_message: str
    ) -> Dict[str, Any]:
        """
        Emergency fallback анализ при сбое основного pipeline

        Args:
            question_data: Данные вопроса
            user_answer: Ответ пользователя
            user_context: Контекст пользователя
            error_message: Сообщение об ошибке

        Returns:
            Минимальный но валидный анализ
        """

        user_id = user_context.get("user_id", "unknown")

        logger.warning(f"🚨 Using emergency analysis for user {user_id} due to: {error_message}")

        # Создаем минимальный валидный анализ
        return {
            "user_id": user_id,
            "question_id": question_data.get("id", "unknown"),

            # Personality traits (версия 2.0)
            "personality_traits": {
                "version": "2.0",
                "big_five": {
                    "openness": {"score": 0.5, "confidence": 0.2},
                    "conscientiousness": {"score": 0.5, "confidence": 0.2},
                    "extraversion": {"score": 0.5, "confidence": 0.2},
                    "agreeableness": {"score": 0.5, "confidence": 0.2},
                    "neuroticism": {"score": 0.5, "confidence": 0.2}
                },
                "timestamp": datetime.now().isoformat()
            },

            # Психологические insights
            "psychological_analysis": {
                "insights": {
                    "primary": "Спасибо за ваш ответ. Обрабатываю информацию...",
                    "secondary": []
                },
                "emotional_assessment": {
                    "primary": "neutral",
                    "intensity": 0.3
                }
            },

            # Router recommendations (пустые)
            "router_recommendations": {},

            # Processing metadata
            "processing_metadata": {
                "model_used": "emergency_handler",
                "processing_time_ms": 0,
                "timestamp": datetime.now().isoformat(),
                "special_situation": None,
                "question_domain": question_data.get("classification", {}).get("domain", "unknown")
            },

            # Quality metadata
            "quality_metadata": {
                "overall_reliability": 0.3,
                "data_completeness": 0.5,
                "fatigue_indicators": 0.0
            },

            # Debug info
            "debug_info": {
                "is_emergency_analysis": True,
                "original_error": error_message
            },

            # ✅ Для векторизации - минимальный personality_summary
            "personality_summary": {
                "nano": user_answer[:50] if user_answer else "No answer",
                "structured": "{}",
                "narrative": f"Emergency analysis. Answer: {user_answer[:200] if user_answer else 'No answer'}",
                "embedding_prompt": user_answer[:500] if user_answer else "No answer provided"
            },

            # Analysis version
            "analysis_version": "emergency_fallback_v1"
        }

    async def get_analysis_stats(self) -> Dict[str, Any]:
        """Получить статистику работы анализатора"""
        
        success_rate = 0
        if self.analysis_stats["total_analyses"] > 0:
            success_rate = (self.analysis_stats["successful_analyses"] / self.analysis_stats["total_analyses"]) * 100
        
        return {
            **self.analysis_stats,
            "success_rate_percent": round(success_rate, 1),
            "ai_router_stats": self.ai_router.get_usage_report()
        }
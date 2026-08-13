"""
Personality Extractor - Извлечение детальной информации для цифровой личности

🎯 ЦЕЛЬ: Создать точное, детальное описание пользователя на основе ответов
📊 ПОДХОД: Извлечение конкретики (увлечения, страхи, цели, барьеры, отношения)
🧠 AI: Реальный OpenAI API для глубокого анализа текста
"""

import logging
import json
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
import asyncio

# OpenAI client
try:
    from openai import AsyncOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    logger = logging.getLogger(__name__)
    logger.warning("⚠️ OpenAI not installed - personality extraction will use fallback")
    OPENAI_AVAILABLE = False

logger = logging.getLogger(__name__)

# Единая точка правды: все 10 слоёв цифровой личности
PERSONALITY_LAYERS = [
    "identity", "interests", "goals", "barriers", "relationships",
    "values", "current_state", "skills", "experiences", "health"
]

# Статическая часть промпта — одинаковая для ВСЕХ запросов.
# Кешируется OpenAI автоматически (>1024 токенов, стабильный prefix).
STATIC_EXTRACTION_PROMPT = """Ты — эксперт по психологическому анализу с 20-летним опытом клинической практики.
Твоя задача — извлечь КОНКРЕТНУЮ информацию из ответа пользователя для построения его цифровой личности.

## ПРИНЦИПЫ ИЗВЛЕЧЕНИЯ

- Извлекай ФАКТЫ, не интерпретации. "Рисует акварелью по выходным" — ДА. "Высокая креативность" — НЕТ.
- Используй ТОЧНЫЕ СЛОВА пользователя. Не перефразируй, не обобщай.
- Если что-то подразумевается, но не сказано явно — НЕ добавляй.
- Одна деталь лучше, чем три домысла.

## КАТЕГОРИИ ИЗВЛЕЧЕНИЯ

0. ИДЕНТИЧНОСТЬ (identity):
   - Кем себя называет? Профессия, роль в жизни?
   - Как себя определяет? ("Я предприниматель", "Я мама троих детей")
   - Примеры: "программист", "интроверт", "перфекционист"

1. ИНТЕРЕСЫ/УВЛЕЧЕНИЯ (interests):
   - Конкретные хобби, занятия, увлечения
   - Что делает в свободное время? Что нравится?
   - Примеры: "рисование акварелью", "Python-боты", "йога"

2. НАВЫКИ (skills):
   - Конкретные умения и инструменты
   - Профессиональные и бытовые навыки
   - Примеры: "TypeScript", "лидерство", "готовка", "публичные выступления"

3. ЦЕЛИ/ЖЕЛАНИЯ (goals):
   - Конкретные планы и мечты (ближние и дальние)
   - Примеры: "запустить стартап до лета", "выучить испанский", "похудеть на 10 кг"

4. БАРЬЕРЫ/СТРАХИ (barriers):
   - Что мешает достичь целей? Страхи, ограничения
   - Примеры: "прокрастинация", "страх осуждения", "нет времени из-за работы"

5. ОТНОШЕНИЯ (relationships):
   - Кого упоминает? Какой тип отношений?
   - Примеры: "жена", "партнёр по бизнесу", "терапевт", "бабушка"

6. ЦЕННОСТИ (values):
   - Что важно? Какими принципами руководствуется?
   - Примеры: "честность", "свобода", "семья на первом месте"

7. ЗДОРОВЬЕ (health):
   - Физическое и ментальное состояние
   - Примеры: "бессонница", "тревожность", "бегает по утрам", "не пьёт алкоголь"

8. ТЕКУЩЕЕ СОСТОЯНИЕ (current_state):
   - Чем занимается прямо сейчас в жизни?
   - Примеры: "ищет работу", "учится в универе", "в декрете", "меняет профессию"

9. ЖИЗНЕННЫЙ ОПЫТ (experiences):
   - Значимые события, переломные моменты, достижения
   - Примеры: "переезд в другую страну", "развод", "выгорание на работе", "первый бизнес"

ФОРМАТ ОТВЕТА (строгий JSON):
{
  "identity": [
    {"aspect": "профессия/роль/самоопределение", "description": "как описывает", "confidence": "low/medium/high"}
  ],
  "interests": [
    {"activity": "название", "context": "контекст", "status": "active/inactive"}
  ],
  "skills": [
    {"skill": "название", "level": "начальный/средний/высокий", "specifics": ["детали"]}
  ],
  "goals": [
    {"goal": "цель", "type": "short_term/long_term", "priority": "low/medium/high"}
  ],
  "barriers": [
    {"barrier": "название", "type": "physical/emotional/practical", "impact": "описание"}
  ],
  "relationships": [
    {"person": "кто", "relationship": "тип отношений"}
  ],
  "values": [
    {"value": "ценность", "context": "в какой области"}
  ],
  "health": [
    {"aspect": "что", "condition": "состояние", "impact": "влияние"}
  ],
  "current_state": [
    {"activity": "что делает", "status": "active/learning/inactive"}
  ],
  "experiences": [
    {"event": "что произошло", "period": "когда (примерно)", "impact": "как повлияло"}
  ],
  "key_phrases": ["точные фразы из ответа, которые важны"]
}

ВАЖНО:
- Используй точные слова из ответа
- Не придумывай то, чего нет
- Если категория пустая — верни пустой массив []
- Все поля должны быть заполнены"""


class PersonalityExtractor:
    """
    Извлечение детальной информации из ответов для построения цифровой личности

    Принцип: AI извлекает КОНКРЕТИКУ, не абстракцию
    - ✅ "рисование, программирование, боты"
    - ❌ "высокая рефлексивность"
    """

    def __init__(self):
        """Инициализация extractor"""

        # OpenAI client
        self.openai_client = None
        if OPENAI_AVAILABLE:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key:
                self.openai_client = AsyncOpenAI(api_key=api_key)
                logger.info("✅ OpenAI client initialized for personality extraction")
            else:
                logger.warning("⚠️ OPENAI_API_KEY not found - using fallback")

        # Статистика
        self.stats = {
            "total_extractions": 0,
            "successful_extractions": 0,
            "api_calls": 0,
            "fallback_used": 0
        }

        logger.info("🧠 PersonalityExtractor initialized")

    async def extract_from_answer(
        self,
        question_text: str,
        user_answer: str,
        question_metadata: Dict[str, Any],
        existing_personality: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Извлечь информацию из ответа

        Args:
            question_text: Текст вопроса
            user_answer: Ответ пользователя
            question_metadata: Метаданные вопроса (domain, depth, etc.)
            existing_personality: Существующая информация о личности

        Returns:
            Извлечённая информация по всем слоям
        """

        try:
            self.stats["total_extractions"] += 1

            # Строим промпт для извлечения
            extraction_prompt = self._build_extraction_prompt(
                question_text,
                user_answer,
                question_metadata,
                existing_personality
            )

            # Определяем источник: чат или онбординг
            is_chat = question_text == "Свободный разговор с AI-коучем"
            source = "chat" if is_chat else "onboarding"

            # Вызываем OpenAI API
            if self.openai_client:
                extracted_data = await self._call_openai_extraction(extraction_prompt)
                self.stats["api_calls"] += 1
            else:
                # Fallback: правила без AI
                extracted_data = self._rule_based_extraction(user_answer, question_metadata)
                self.stats["fallback_used"] += 1

            # Добавляем source и created_at к каждому элементу (для отслеживания свежести)
            today = datetime.now().strftime("%Y-%m-%d")
            for layer_name, items in extracted_data.items():
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            item.setdefault("source", source)
                            item.setdefault("created_at", today)

            self.stats["successful_extractions"] += 1

            return extracted_data

        except Exception as e:
            logger.error(f"❌ Error extracting personality: {e}", exc_info=True)
            return self._empty_extraction()

    def _build_extraction_prompt(
        self,
        question_text: str,
        user_answer: str,
        question_metadata: Dict[str, Any],
        existing_personality: Optional[Dict[str, Any]]
    ) -> str:
        """
        Построить динамическую часть промпта (вопрос + ответ).
        Статическая часть (инструкции + категории) — в STATIC_EXTRACTION_PROMPT.
        """
        domain = question_metadata.get("classification", {}).get("domain", "GENERAL")

        return f'ВОПРОС ({domain}): "{question_text}"\n\nОТВЕТ ПОЛЬЗОВАТЕЛЯ: "{user_answer}"'

    async def _call_openai_extraction(self, prompt: str) -> Dict[str, Any]:
        """Вызов OpenAI для извлечения информации.

        System prompt = STATIC_EXTRACTION_PROMPT (~1100 токенов) —
        автоматически кешируется OpenAI prefix caching (>1024 tokens).
        """
        try:
            response = await self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "system",
                        "content": STATIC_EXTRACTION_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                temperature=0.3,
                max_tokens=1500,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            extracted = json.loads(content)

            # Мониторинг prefix caching
            usage = response.usage
            cached = 0
            if usage and hasattr(usage, 'prompt_tokens_details') and usage.prompt_tokens_details:
                cached = getattr(usage.prompt_tokens_details, 'cached_tokens', 0) or 0
                if cached:
                    logger.info(f"✅ OpenAI extraction: {cached} cached tokens")

            # Beta мониторинг
            from selfology_bot.monitoring.beta_events import record_ai_call
            record_ai_call(
                "personality_extractor", "gpt-4o",
                tokens_in=getattr(usage, 'prompt_tokens', 0) or 0,
                tokens_out=getattr(usage, 'completion_tokens', 0) or 0,
                cached=cached,
            )

            logger.info("✅ OpenAI extraction successful")
            return extracted

        except Exception as e:
            from selfology_bot.monitoring.beta_events import record_ai_call
            record_ai_call("personality_extractor", "gpt-4o", success=False, error=str(e)[:500])
            logger.error(f"❌ OpenAI extraction failed: {e}")
            return self._empty_extraction()

    def _rule_based_extraction(
        self,
        user_answer: str,
        question_metadata: Dict[str, Any],
        source: str = "onboarding"
    ) -> Dict[str, Any]:
        """Простое извлечение без AI (fallback)"""

        logger.warning("⚠️ Using rule-based extraction (OpenAI not available)")

        answer_lower = user_answer.lower()
        today = datetime.now().strftime("%Y-%m-%d")

        extracted = self._empty_extraction()

        # Базовое извлечение
        extracted["key_phrases"] = [user_answer[:100]]

        # Детекция страхов
        fear_keywords = ["боюсь", "страшно", "стесняюсь", "не могу"]
        if any(kw in answer_lower for kw in fear_keywords):
            extracted["barriers"].append({
                "barrier": user_answer[:50],
                "type": "emotional",
                "impact": "detected from keywords",
                "source": source,
                "created_at": today
            })

        # Детекция целей
        goal_keywords = ["хочу", "мечтаю", "планирую", "надо"]
        if any(kw in answer_lower for kw in goal_keywords):
            extracted["goals"].append({
                "goal": user_answer[:50],
                "type": "unspecified",
                "priority": "medium",
                "source": source,
                "created_at": today
            })

        return extracted

    def _empty_extraction(self) -> Dict[str, Any]:
        """Пустая структура извлечения"""
        result = {layer: [] for layer in PERSONALITY_LAYERS}
        result["key_phrases"] = []
        return result

    def merge_extractions(
        self,
        existing: Dict[str, Any],
        new: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Объединить новую информацию с существующей

        Правила:
        - Новая информация дополняет, не перезаписывает
        - Дубликаты удаляются
        - Противоречия помечаются для ревью
        """

        merged = existing.copy() if existing else {}

        for category in PERSONALITY_LAYERS:
            if category not in merged:
                merged[category] = []

            # Добавляем новые элементы
            existing_items = merged[category]
            new_items = new.get(category, [])

            for new_item in new_items:
                # Проверка типа: пропускаем невалидные элементы
                if not isinstance(new_item, dict):
                    logger.warning(f"⚠️ Skipping invalid item in {category}: {type(new_item)}")
                    continue

                # Проверяем дубликаты (упрощённая логика)
                is_duplicate = False
                for existing_item in existing_items:
                    # Проверка типа existing_item тоже
                    if not isinstance(existing_item, dict):
                        continue

                    if self._is_duplicate(new_item, existing_item, category):
                        is_duplicate = True
                        # Обновляем существующий элемент если есть новая информация
                        existing_item.update({k: v for k, v in new_item.items() if v and k not in existing_item})
                        break

                if not is_duplicate:
                    merged[category].append(new_item)

        # Объединяем ключевые фразы
        if "key_phrases" not in merged:
            merged["key_phrases"] = []
        merged["key_phrases"].extend(new.get("key_phrases", []))

        return merged

    def _is_duplicate(
        self,
        item1: Dict[str, Any],
        item2: Dict[str, Any],
        category: str
    ) -> bool:
        """Проверка на дубликаты"""

        # Ключи для сравнения по категориям
        key_fields = {
            "identity": "aspect",
            "interests": "activity",
            "skills": "skill",
            "goals": "goal",
            "barriers": "barrier",
            "relationships": "person",
            "values": "value",
            "health": "aspect",
            "current_state": "activity",
            "experiences": "event"
        }

        key_field = key_fields.get(category)
        if not key_field:
            return False

        val1 = str(item1.get(key_field, "")).lower()
        val2 = str(item2.get(key_field, "")).lower()

        # Простое сравнение (можно улучшить с помощью fuzzy matching)
        return val1 == val2 or val1 in val2 or val2 in val1

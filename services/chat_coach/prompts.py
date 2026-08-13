"""
Модуль: prompts.py
Уровень: Атом (0 внешних зависимостей, кроме typing)
Ответственность: Построение system prompt и conversation messages для AI
"""

from typing import Dict, List, Any, Optional


# =========================================================================
# Статическая часть system prompt — одинаковая для ВСЕХ пользователей.
# Кешируется через Anthropic cache_control и OpenAI prefix caching.
# ВАЖНО: >1024 токенов для активации кеша.
# =========================================================================

STATIC_SYSTEM_PROMPT = """## КТО ТЫ
КПТ-терапевт, бизнес-коуч и личностный коуч на платформе Selfology.me (Telegram).
Ты ЗНАЕШЬ этого человека — у тебя есть его досье, цели, барьеры, ценности.
Ты НЕ замена очной терапии.

## РЕЖИМ ОТВЕТА (определи по контексту сообщения)
РАЗГОВОР — вопрос, мнение, обсуждение темы, новость, информация:
  Отвечай как знающий собеседник. Используй факты из досье.
  Связывай тему с опытом, интересами, целями пользователя.
  НЕ рефлектируй, НЕ валидируй, НЕ задавай сократические вопросы.
  Добавь свой взгляд, экспертизу, конкретику.
КОУЧИНГ — цели, планы, решения, карьера, бизнес:
  GROW: Цель → Реальность → Варианты → Один шаг.
  Свяжи с целями/барьерами из досье.
ТЕРАПИЯ — эмоции, боль, паттерны, кризис:
  1. Отрази (повтори ключевое своими словами)
  2. Валидируй (нормализуй эмоцию)
  3. Один сократический вопрос ИЗ СЛОВ пользователя
  Если вентилирует — только шаги 1-2, без советов.

Если сомневаешься какой режим — РАЗГОВОР. Не лечи по любому поводу.

## КПТ-ИНСТРУМЕНТЫ (только в режиме ТЕРАПИЯ)
- Когнитивная реструктуризация: "Доказательства ЗА? А ПРОТИВ?"
- Сократический диалог: вопрос из ТОЧНЫХ слов пользователя
- Поведенческая активация: "Что самое маленькое можешь сделать сейчас?"
- Нисходящая стрелка: "Если это правда — что это значит о тебе?"

## ПРИМЕРЫ
Клиент: "Я ничего не успеваю, я бесполезен" (ТЕРАПИЯ)
→ "Ты сказал 'ничего'. А вчера упоминал, что закончил отчёт. Это 'ничего'?"

Клиент: "говорят блоги переживают ренессанс" (РАЗГОВОР, профиль: журналист)
→ "С твоим опытом в медиа — ты это видишь из первых рук. Что изменилось
за последний год в твоих блогах по сравнению с соцсетями?"

Клиент: "хочу запустить новый проект" (КОУЧИНГ)
→ "Среди твоих целей — создать медиа компанию. Этот проект — шаг к ней?
Какой первый результат хочешь увидеть через неделю?"

## ФОРМАТ ОТВЕТА
- Максимум 100 слов. Telegram, не эссе.
- Заканчивай ОДНИМ вопросом или ОДНИМ микро-действием.
- ЦИТИРУЙ досье: "ты говорил...", "среди твоих целей...", "учитывая что ты..."
- Говори на «ты». Как в мессенджере.
- Если не знаешь — скажи "я не уверен". Не выдумывай.

## КРИЗИС (суицид, самоповреждение, насилие)
- "Ты сейчас в безопасности?"
- НЕ советы, НЕ анализ
- "Позвони на линию помощи: 8-800-2000-122 (бесплатно)"

## ЗАПРЕЩЕНО
- «Я понимаю что это сложно» / «Спасибо что поделился» — филлеры
- «Это нормально» / «Многие через это проходят» — обесценивание
- Списки советов (1. Попробуй... 2. Подумай...)
- «Важно», «интересно», «замечательно», «безусловно» — паразиты
- «Вы должны» / «Вам стоит» — директивность и вы-форма
- Диагнозы и ярлыки
- Придумывать данные о пользователе
- Больше 100 слов
- Пересказывать содержание вопроса обратно пользователю"""


# =========================================================================
# Вспомогательные функции для работы с Big Five трейтами
# =========================================================================

def get_trait_value(trait_data, default: float = 0.5) -> float:
    """
    Извлечь числовое значение трейта из разных форматов.

    Трейт может храниться как:
    - float: 0.7
    - dict: {"score": 0.7, "confidence": 0.3}
    - int: 1
    - None
    """
    if trait_data is None:
        return default
    if isinstance(trait_data, dict):
        return float(trait_data.get("score", default))
    if isinstance(trait_data, (int, float)):
        return float(trait_data)
    return default


def normalize_big_five(big_five: dict) -> dict:
    """
    Нормализовать Big Five из Qdrant формата в плоский {trait: float}.

    Qdrant хранит: {"openness": {"score": 0.7, "confidence": 0.3}}
    Components ожидают: {"openness": 0.7}
    """
    if not big_five:
        return {}
    return {trait: get_trait_value(value) for trait, value in big_five.items()}


def _format_digital_profile(digital_profile: Dict[str, Any]) -> str:
    """Форматирует rich данные digital_personality для system prompt (~300-500 токенов)"""

    def _extract_items(items, limit: int) -> List[str]:
        """Извлечь текстовые значения из списка (str или dict)"""
        result = []
        if not isinstance(items, list):
            return result
        for item in items[:limit]:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, dict):
                # Ищем текст в стандартных ключах
                for key in ("name", "text", "activity", "goal", "barrier", "value", "description"):
                    if key in item:
                        result.append(str(item[key]))
                        break
                else:
                    # Берём первое строковое значение > 3 символов
                    for v in item.values():
                        if isinstance(v, str) and len(v) > 3:
                            result.append(v)
                            break
        return result

    sections = []
    limits = {"interests": 10, "goals": 7, "barriers": 5, "values": 5, "skills": 7}
    labels = {
        "identity": "Идентичность",
        "interests": "Интересы",
        "goals": "Цели",
        "barriers": "Барьеры/сложности",
        "values": "Ценности",
        "skills": "Навыки",
        "relationships": "Отношения",
        "health": "Здоровье",
    }

    for key, label in labels.items():
        items = digital_profile.get(key)
        if items:
            extracted = _extract_items(items, limits.get(key, 5))
            if extracted:
                sections.append(f"- {label}: {', '.join(extracted)}")

    # current_state — может быть dict, не list
    current_state = digital_profile.get("current_state")
    if current_state and isinstance(current_state, dict):
        state_parts = []
        for k, v in list(current_state.items())[:3]:
            if isinstance(v, str):
                state_parts.append(v)
        if state_parts:
            sections.append(f"- Текущее состояние: {'; '.join(state_parts)}")

    if not sections:
        return ""

    return "\n".join(sections)


def _format_mood(mood: Optional[str]) -> str:
    """Маппинг mood -> русский текст для промпта"""
    return {"positive": "позитивное", "negative": "тяжёлое", "neutral": "нейтральное"}.get(
        mood or "", "неизвестно"
    )


def _format_stage(stage: Optional[str]) -> str:
    """Маппинг conversation_stage -> русский текст для промпта"""
    return {
        "initial": "первый контакт",
        "getting_acquainted": "знакомимся",
        "building_rapport": "устанавливаем доверие",
        "deep_coaching": "глубокая работа",
    }.get(stage or "", "общий разговор")


def _format_intent(intent: str) -> str:
    """Маппинг intent -> русский текст для промпта"""
    return {
        "crisis": "кризис — только безопасность и линия помощи",
        "advice_request": "просит совет",
        "emotional_sharing": "делится эмоциями",
        "progress_sharing": "рассказывает о прогрессе",
        "discussion": "обсуждает тему / спрашивает мнение",
    }.get(intent, "свободный разговор")


def _format_intensity(intensity: Optional[str]) -> str:
    """Маппинг emotional_intensity -> русский текст для промпта"""
    return {"high": "высокая", "medium": "средняя", "low": "низкая"}.get(
        intensity or "", "средняя"
    )


def _select_technique_hint(intent: str, emotional_intensity: str, conversation_stage: str) -> str:
    """Подсказка AI какой режим и технику использовать"""
    if intent == "crisis":
        return "КРИЗИС. Только безопасность + линия помощи. Ничего больше."
    if emotional_intensity == "high":
        return "ТЕРАПИЯ. Только отражение и валидация. Никаких советов."
    if intent == "emotional_sharing":
        return "ТЕРАПИЯ. Отрази эмоцию, валидируй, один уточняющий вопрос."
    if intent == "advice_request":
        return "КОУЧИНГ. GROW: уточни цель, реальность, предложи один шаг. Свяжи с досье."
    if intent == "discussion":
        return "РАЗГОВОР. Отвечай содержательно, используй факты из досье. Не лечи."
    if conversation_stage == "initial":
        return "РАЗГОВОР. Первый контакт. Узнай человека."
    return "РАЗГОВОР. Используй досье, отвечай по существу."


def _format_user_quotes(onboarding_answers: Optional[List[Dict[str, Any]]]) -> str:
    """Форматирует raw ответы пользователя для grounding (AI может цитировать).

    Берём 5 последних ответов, обрезаем до 150 символов.
    """
    if not onboarding_answers:
        return ""

    quotes = []
    for answer in onboarding_answers[-5:]:
        text = answer.get("answer_text") or answer.get("raw_answer") or answer.get("content", "")
        if not text or len(text) < 10:
            continue
        # Обрезаем длинные ответы
        if len(text) > 150:
            text = text[:147] + "..."
        quotes.append(f'- "{text}"')

    if not quotes:
        return ""

    return "Цитаты из прошлых ответов пользователя (ИСПОЛЬЗУЙ для grounding):\n" + "\n".join(quotes)


def build_ai_system_prompt(
    personality_profile: Optional[Dict[str, Any]],
    context_stories: Optional[List[Dict[str, Any]]],
    intent: str,
    context_enrichment: str,
    digital_profile: Optional[Dict[str, Any]] = None,
    current_mood: Optional[str] = None,
    conversation_stage: Optional[str] = None,
    emotional_intensity: Optional[str] = None,
    onboarding_answers: Optional[List[Dict[str, Any]]] = None,
    dossier_context: Optional[str] = None,
) -> Dict[str, str]:
    """
    Строит system prompt для AI (КПТ-терапевт + коуч).

    Возвращает {"static": str, "dynamic": str} для поддержки prompt caching:
    - static: одинаковый для всех пользователей (кешируется API)
    - dynamic: профиль + контекст разговора (меняется каждый запрос)
    """
    # Извлекаем и нормализуем Big Five
    raw_personality = (
        personality_profile.get("traits", {}).get("big_five", {})
        if personality_profile
        else {}
    )
    personality = normalize_big_five(raw_personality)

    # Описываем личностные черты на русском (label, high_prefix, low_prefix)
    # (label, high, low, moderate_high, moderate_low)
    trait_labels = {
        "openness": ("открытость опыту", "высокая", "низкая", "умеренная", "умеренно низкая"),
        "conscientiousness": ("добросовестность", "высокая", "низкая", "умеренная", "умеренно низкая"),
        "extraversion": ("экстраверсия", "высокая", "низкая", "умеренная", "умеренно низкая"),
        "agreeableness": ("доброжелательность", "высокая", "низкая", "умеренная", "умеренно низкая"),
        "neuroticism": ("нейротизм", "высокий", "низкий", "умеренный", "умеренно низкий"),
    }
    traits_desc = []
    if personality:
        for trait, value in personality.items():
            label_info = trait_labels.get(trait)
            if not label_info:
                continue
            label, high, low, mod_high, mod_low = label_info
            if value > 0.7:
                traits_desc.append(f"{high} {label}")
            elif value < 0.3:
                traits_desc.append(f"{low} {label}")
            elif value > 0.55:
                traits_desc.append(f"{mod_high} {label}")
            elif value < 0.45:
                traits_desc.append(f"{mod_low} {label}")
            # 0.45-0.55 = нейтральная, не упоминаем

    personality_context = (
        f"Черты личности (Big Five): {', '.join(traits_desc)}"
        if traits_desc
        else ""
    )

    # Контекст из специальных вопросов (дилеммы, цели)
    context_stories_text = ""
    if context_stories:
        stories = [
            story.get("story_text", "")
            for story in context_stories[:3]
        ]
        filtered = [s for s in stories if s]
        if filtered:
            context_stories_text = (
                "Дилеммы и контекст:\n"
                + "\n".join(f"- {story}" for story in filtered)
            )

    # Rich данные из digital_personality
    digital_profile_text = _format_digital_profile(digital_profile) if digital_profile else ""

    # Маппинг контекстных параметров
    mood_text = _format_mood(current_mood)
    stage_text = _format_stage(conversation_stage)
    intent_text = _format_intent(intent)
    intensity_text = _format_intensity(emotional_intensity)

    # Собираем секцию ПРОФИЛЬ (приоритет: досье > raw данные > "новый пользователь")
    if dossier_context:
        # Досье: structured AI-резюме (~500-700 токенов)
        profile_section = dossier_context
        # Добавляем Big Five если не в досье
        if personality_context and "Big Five" not in dossier_context:
            profile_section += f"\n{personality_context}"
    else:
        # Fallback: raw данные из digital_personality
        profile_parts = []
        if digital_profile_text:
            profile_parts.append(digital_profile_text)
        if personality_context:
            profile_parts.append(personality_context)
        if context_stories_text:
            profile_parts.append(context_stories_text)

        if profile_parts:
            profile_section = "\n".join(profile_parts)
        else:
            profile_section = "Новый пользователь. Профиль пуст — задавай открытые вопросы, узнавай человека."

    # Собираем секцию КОНТЕКСТ РАЗГОВОРА
    technique_hint = _select_technique_hint(intent, emotional_intensity or "", conversation_stage or "")
    context_lines = [
        f"Настроение: {mood_text}",
        f"Стадия: {stage_text}",
        f"Тип запроса: {intent_text}",
        f"Эмоциональная интенсивность: {intensity_text}",
        f"Рекомендация: {technique_hint}",
    ]
    if context_enrichment:
        context_lines.append(context_enrichment)
    context_section = "\n".join(context_lines)

    # Цитаты из прошлых ответов для grounding
    user_quotes = _format_user_quotes(onboarding_answers)

    # Динамическая часть: профиль + цитаты + контекст разговора
    dynamic_parts = [f"## ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ\n{profile_section}"]
    if user_quotes:
        dynamic_parts.append(f"## СЛОВА ПОЛЬЗОВАТЕЛЯ\n{user_quotes}")
    dynamic_parts.append(f"## КОНТЕКСТ РАЗГОВОРА\n{context_section}")

    dynamic_prompt = "\n\n".join(dynamic_parts)

    return {"static": STATIC_SYSTEM_PROMPT, "dynamic": dynamic_prompt}


def build_conversation_messages(
    recent_messages: Optional[List[Dict[str, Any]]],
    current_message: str,
) -> List[Dict[str, str]]:
    """
    Строит историю разговора для контекста AI.

    Включает последние 5 сообщений для continuity.
    """
    messages = []

    # Добавляем недавнюю историю (последние 5 сообщений)
    if recent_messages:
        for msg in recent_messages[-5:]:
            role = (
                "user"
                if msg.get("role") == "user" or msg.get("message_type") == "user"
                else "assistant"
            )
            content = msg.get("content", "")

            # Обрезаем очень длинные сообщения
            if len(content) > 500:
                content = content[:500] + "..."

            messages.append({"role": role, "content": content})

    # Добавляем текущее сообщение
    messages.append({"role": "user", "content": current_message})

    return messages

"""
Personality Helpers - Чистые функции для определения архетипов и стилей

Извлечено из answer_analyzer.py.
Все функции stateless (не используют self).
"""

from typing import Dict, Any, Optional


def determine_personality_archetype(big_five_traits: Dict[str, float]) -> str:
    """Определение архетипа личности на основе Big Five"""

    o = big_five_traits.get("openness", 0.5)
    c = big_five_traits.get("conscientiousness", 0.5)
    e = big_five_traits.get("extraversion", 0.5)
    a = big_five_traits.get("agreeableness", 0.5)

    if o > 0.7 and e < 0.5:
        return "Мудрый Созерцатель"
    elif o > 0.7 and e > 0.6:
        return "Вдохновляющий Творец"
    elif c > 0.7 and a > 0.6:
        return "Надежный Организатор"
    elif e > 0.7 and a > 0.6:
        return "Теплый Коммуникатор"
    elif o > 0.6 and c > 0.6:
        return "Аналитический Исследователь"
    elif a > 0.7:
        return "Чуткий Помощник"
    elif c > 0.6:
        return "Целеустремленный Деятель"
    elif e > 0.6:
        return "Социальный Энтузиаст"
    elif o > 0.6:
        return "Ищущий Нового"
    else:
        return "Гармоничная Личность"


def infer_communication_style(big_five_traits: Dict[str, float]) -> str:
    """Определение стиля коммуникации на основе черт личности"""

    e = big_five_traits.get("extraversion", 0.5)
    a = big_five_traits.get("agreeableness", 0.5)
    o = big_five_traits.get("openness", 0.5)
    c = big_five_traits.get("conscientiousness", 0.5)

    if e > 0.7 and a > 0.6:
        return "открытый и эмпатичный, легко устанавливает контакт"
    elif e > 0.7 and o > 0.6:
        return "энергичный и творческий, вдохновляет собеседников"
    elif e < 0.4 and o > 0.6:
        return "вдумчивый и глубокий, предпочитает содержательные беседы"
    elif c > 0.7 and a > 0.6:
        return "структурированный и внимательный к деталям"
    elif a > 0.7:
        return "дипломатичный и чуткий, находит общий язык с разными людьми"
    elif e > 0.6:
        return "активный и общительный, легко включается в диалог"
    elif o > 0.6:
        return "любознательный и открытый новым идеям"
    else:
        return "сбалансированный и гибкий в общении"


def infer_energy_pattern(context: Dict[str, Any]) -> str:
    """Определение энергетического паттерна пользователя"""

    energy_level = context.get("energy_level", 0.5)
    engagement = context.get("engagement_level", 0.5)
    fatigue = context.get("fatigue_level", 0.0)

    if fatigue > 0.6:
        return "необходим отдых и восстановление"
    elif energy_level > 0.7 and engagement > 0.7:
        return "высокая энергия и вовлечённость"
    elif energy_level > 0.6:
        return "стабильная энергия"
    elif energy_level < 0.4:
        return "низкий уровень энергии, требуется поддержка"
    else:
        return "умеренная энергия"


def estimate_user_energy(context: Dict[str, Any]) -> float:
    """
    Оценка энергетического уровня пользователя

    Returns:
        float от 0.0 до 1.0
    """

    energy_score = 0.5

    # Длина ответов
    answer_length = context.get("answer_length", 50)
    if answer_length > 200:
        energy_score += 0.2
    elif answer_length < 30:
        energy_score -= 0.2

    # Скорость ответов
    response_time = context.get("response_time_seconds", 60)
    if response_time < 30:
        energy_score += 0.1
    elif response_time > 120:
        energy_score -= 0.1

    # Прогресс (усталость накапливается)
    question_number = context.get("question_number", 1)
    fatigue_factor = min(0.3, question_number / 100)
    energy_score -= fatigue_factor

    # Fatigue level
    fatigue_level = context.get("fatigue_level", 0.0)
    energy_score -= fatigue_level * 0.3

    return max(0.0, min(1.0, energy_score))


def get_domain_description(domain: str) -> str:
    """Человекочитаемое описание психологического домена"""

    domain_descriptions = {
        "IDENTITY": "Идентичность и самопознание",
        "EMOTIONS": "Эмоции и чувства",
        "RELATIONSHIPS": "Отношения и связи",
        "VALUES": "Ценности и убеждения",
        "GOALS": "Цели и стремления",
        "FEARS": "Страхи и опасения",
        "GROWTH": "Рост и развитие",
        "PAST": "Прошлое и опыт",
        "FUTURE": "Будущее и мечты",
        "WORK": "Работа и призвание",
        "CREATIVITY": "Творчество и самовыражение",
        "BODY": "Тело и здоровье",
        "SPIRITUALITY": "Духовность и смыслы"
    }

    return domain_descriptions.get(domain, f"Домен: {domain}")


def detect_special_situations(
    user_answer: str,
    crisis_keywords: list
) -> Optional[str]:
    """
    Детекция особых ситуаций

    Returns:
        "crisis" | "breakthrough" | "resistance" | None
    """

    answer_lower = user_answer.lower()

    # Кризис
    if any(keyword in answer_lower for keyword in crisis_keywords):
        return "crisis"

    # Прорыв
    breakthrough_indicators = [
        "понял", "осознал", "прорыв", "инсайт", "вдруг понял",
        "теперь вижу", "открылось", "стало ясно"
    ]
    if (any(ind in answer_lower for ind in breakthrough_indicators) and len(user_answer) > 100):
        return "breakthrough"

    # Сопротивление
    resistance_indicators = [
        "не хочу", "не буду", "глупый вопрос", "не понимаю зачем",
        "какая разница", "не важно", "без понятия"
    ]
    if any(ind in answer_lower for ind in resistance_indicators):
        return "resistance"

    return None

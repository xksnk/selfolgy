"""
Deep Question Generator - Генератор мощных вопросов для AI-коуча

Этот компонент создает вопросы, которые ведут к глубоким инсайтам и трансформации.
Использует психологический контекст пользователя для создания персонализированных вопросов.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def _get_trait(big_five: dict, trait: str, default: float = 0.5) -> float:
    """Извлечь float из Big Five (поддержка dict и float форматов)"""
    val = big_five.get(trait, default)
    if isinstance(val, dict):
        return float(val.get("score", default))
    if isinstance(val, (int, float)):
        return float(val)
    return default


class DeepQuestionGenerator:
    """
    Генератор мощных вопросов для коучинга

    Основные категории вопросов:
    1. Вопросы для выявления истинных желаний
    2. Вопросы для работы с паттернами
    3. Вопросы для углубления осознанности
    4. Вопросы о противоречиях
    5. Вопросы о сопротивлении
    6. Провокационные вопросы роста
    """

    def __init__(self):
        self.question_templates = self._initialize_templates()

    def generate_questions(
        self,
        user_context: Dict[str, Any],
        message_context: Dict[str, Any],
        count: int = 2
    ) -> List[str]:
        """
        Генерирует мощные вопросы на основе контекста

        Args:
            user_context: Контекст пользователя (личность, история)
            message_context: Контекст текущего сообщения
            count: Количество вопросов

        Returns:
            List персонализированных мощных вопросов
        """
        questions = []

        # 1. Проверяем наличие противоречий
        if message_context.get('contradictions_detected'):
            q = self._generate_contradiction_question(user_context, message_context)
            if q:
                questions.append(q)

        # 2. Проверяем паттерны
        if message_context.get('recurring_pattern'):
            q = self._generate_pattern_question(user_context, message_context)
            if q:
                questions.append(q)

        # 3. Проверяем сопротивление
        if message_context.get('resistance_detected'):
            q = self._generate_resistance_question(user_context, message_context)
            if q:
                questions.append(q)

        # 4. Вопросы для углубления (если нет специфических триггеров)
        if len(questions) < count:
            questions.extend(
                self._generate_deepening_questions(user_context, message_context, count - len(questions))
            )

        # 5. Вопросы о желаниях и целях
        if message_context.get('goal_related') and len(questions) < count:
            q = self._generate_desire_question(user_context, message_context)
            if q:
                questions.append(q)

        return questions[:count]

    def _generate_contradiction_question(
        self,
        user_context: Dict[str, Any],
        message_context: Dict[str, Any]
    ) -> Optional[str]:
        """Вопросы о противоречиях между словами и действиями"""

        stated_desire = message_context.get('stated_desire', 'изменения')
        actual_behavior = message_context.get('actual_behavior', 'сохранять статус-кво')

        templates = [
            f"Замечаю: ты говоришь о желании {stated_desire}, "
            f"но твои действия указывают на {actual_behavior}. "
            f"Что происходит в этом пространстве между желанием и действием?",

            f"Возможно, есть причина, почему часть тебя хочет {stated_desire}, "
            f"а другая часть выбирает {actual_behavior}? Какая мудрость может быть в этом противоречии?",

            f"Что если это противоречие — не проблема, а ценная информация? "
            f"О какой внутренней потребности оно может говорить?"
        ]

        # Адаптируем под тип личности
        big_five = user_context.get('personality_profile', {}).get('traits', {}).get('big_five', {})
        openness = _get_trait(big_five, 'openness')

        if openness > 0.7:
            # Для открытых - более абстрактный вопрос
            return templates[2]
        else:
            # Для менее открытых - более конкретный
            return templates[0]

    def _generate_pattern_question(
        self,
        user_context: Dict[str, Any],
        message_context: Dict[str, Any]
    ) -> Optional[str]:
        """Вопросы о повторяющихся паттернах"""

        pattern_description = message_context.get('pattern_description', 'эта ситуация')
        pattern_dates = message_context.get('pattern_dates', 'раньше')

        templates = [
            f"Эта ситуация напоминает то, что происходило {pattern_dates}. "
            f"Если бы этот паттерн был учителем, чему он пытается тебя научить?",

            f"Ты замечал, что {pattern_description} повторяется? "
            f"Какая часть тебя продолжает создавать эту ситуацию, и зачем?",

            f"{pattern_description} повторяется уже несколько раз. "
            f"Что станет возможным в твоей жизни, когда ты освободишься от этого паттерна?",

            f"Какую потребность обслуживает этот паттерн? "
            f"И как ещё можно удовлетворить эту потребность?",
        ]

        # Адаптируем под эмоциональное состояние
        current_mood = user_context.get('current_mood', 'neutral')

        if current_mood == 'negative':
            # Более мягкий подход при негативном настроении
            return templates[0]  # Учитель - менее вызывающий образ
        else:
            # Можно быть более direct
            return templates[1]

    def _generate_resistance_question(
        self,
        user_context: Dict[str, Any],
        message_context: Dict[str, Any]
    ) -> Optional[str]:
        """Вопросы о сопротивлении и страхах"""

        resistance_topic = message_context.get('resistance_topic', 'этого')

        templates = [
            f"Когда ты думаешь о {resistance_topic}, что самое страшное могло бы произойти? "
            f"И что самое прекрасное?",

            f"Часть тебя сопротивляется {resistance_topic}. "
            f"Если бы ты мог поговорить с этой частью — что она пытается защитить?",

            f"Что ты теряешь, если сделаешь шаг к {resistance_topic}? "
            f"И что обретаешь?",

            f"Представь, что ты уже прошёл через {resistance_topic} и оглядываешься назад. "
            f"Что бы ты сказал себе сегодняшнему?"
        ]

        # Адаптируем под уровень доверия
        trust_level = user_context.get('trust_level', 0.5)

        if trust_level < 0.5:
            # Низкое доверие - мягче
            return templates[3]  # Будущая перспектива безопаснее
        elif trust_level > 0.7:
            # Высокое доверие - можем быть direct
            return templates[1]  # Work с частями личности
        else:
            return templates[0]

    def _generate_deepening_questions(
        self,
        user_context: Dict[str, Any],
        message_context: Dict[str, Any],
        count: int
    ) -> List[str]:
        """Вопросы для углубления осознанности - адаптированные под domain"""

        # 🔥 FIX: Адаптируем вопросы под domain и intent
        domain = message_context.get('domain', 'general')
        intent = message_context.get('intent', 'general_conversation')
        goal_related = message_context.get('goal_related', False)

        # Вопросы для БИЗНЕСА / РАБОТЫ / ЦЕЛЕЙ
        if domain == 'work' or goal_related or intent == 'advice_request':
            templates = [
                "Какой конкретный результат ты хочешь получить?",
                "Что будет для тебя маркером успеха в этом?",
                "Какие ресурсы у тебя уже есть для движения вперёд?",
                "Что произойдёт через полгода, если ничего не изменится?",
                "Какой первый маленький шаг можно сделать уже сегодня?",
            ]
        # Вопросы для ОТНОШЕНИЙ
        elif domain == 'relationships':
            templates = [
                "Что для тебя важнее всего в этих отношениях?",
                "Как ты хочешь, чтобы другой человек чувствовал себя рядом с тобой?",
                "Что ты готов изменить в своём поведении?",
                "Какую потребность удовлетворяет эта динамика отношений?",
            ]
        # Вопросы для ЭМОЦИЙ (оригинальные глубокие вопросы)
        elif domain == 'emotions':
            templates = [
                "Что ещё здесь есть?",
                "Если углубиться в это чувство, что за ним?",
                "Какая часть тебя сопротивляется, и чего она боится?",
                "Что становится возможным, когда ты позволяешь себе это почувствовать?",
            ]
        # Общие вопросы
        else:
            templates = [
                "Что ещё здесь есть?",
                "Что становится возможным, когда ты позволяешь себе увидеть это?",
                "Если бы это было сообщением от твоей мудрой части, что бы оно говорило?",
            ]

        # Адаптируем под тип личности
        big_five = user_context.get('personality_profile', {}).get('traits', {}).get('big_five', {})
        openness = _get_trait(big_five, 'openness')
        neuroticism = _get_trait(big_five, 'neuroticism')

        selected = []

        # Для открытых - абстрактные вопросы (НО НЕ для бизнеса!)
        if openness > 0.7 and domain != 'work' and intent != 'advice_request':
            selected.append("Если бы это было сообщением от твоей мудрой части, что бы оно говорило?")

        # Для тревожных - заземляющие вопросы
        if neuroticism > 0.6:
            if domain == 'work' or intent == 'advice_request':
                selected.append("Что у тебя уже получалось раньше в похожих ситуациях?")
            else:
                selected.append("Что становится возможным, когда ты это реализуешь?")

        # Добавляем domain-specific вопросы
        if len(selected) < count:
            remaining = count - len(selected)
            selected.extend(templates[:remaining])

        return selected[:count]

    def _generate_desire_question(
        self,
        user_context: Dict[str, Any],
        message_context: Dict[str, Any]
    ) -> Optional[str]:
        """Вопросы для выявления истинных желаний"""

        templates = [
            "Если бы не было никаких ограничений — ни денег, ни мнения других, ни страхов — что бы ты делал?",
            "Какая жизнь заставила бы тебя просыпаться с предвкушением?",
            "Что ты делаешь так естественно, что даже не замечаешь этого как талант?",
            "В какие моменты ты чувствуешь себя наиболее собой?",
            "Чем бы ты занимался, если бы точно знал, что не провалишься?",
        ]

        # Адаптируем под стадию развития
        personality_profile = user_context.get('personality_profile', {})

        # Если есть траектория роста - используем вопрос про таланты
        if personality_profile.get('trajectory_insights'):
            return templates[2]

        # Если высокая тревожность - вопрос про страх провала
        big_five = personality_profile.get('traits', {}).get('big_five', {})
        if _get_trait(big_five, 'neuroticism', 0) > 0.6:
            return templates[4]

        # По умолчанию - классический вопрос
        return templates[0]

    def generate_follow_up_question(
        self,
        user_answer: str,
        original_question: str,
        user_context: Dict[str, Any]
    ) -> Optional[str]:
        """
        Генерирует follow-up вопрос на основе ответа пользователя

        Используется для углубления диалога после первого мощного вопроса.
        """

        # Детектим ключевые слова в ответе
        answer_lower = user_answer.lower()

        # Если пользователь упоминает страх
        if any(word in answer_lower for word in ['боюсь', 'страшно', 'страх', 'опасаюсь']):
            return "Что если этот страх — голос части тебя, которая пытается защитить? Что именно она защищает?"

        # Если упоминает других людей
        if any(word in answer_lower for word in ['люди', 'они', 'родители', 'друзья', 'партнер']):
            return "Ты упомянул других людей. А если убрать их мнения — что бы сказал только твой внутренний голос?"

        # Если дает поверхностный ответ (короткий)
        if len(user_answer) < 50:
            return "Что ещё там есть? Позволь себе углубиться..."

        # Если ответ длинный и детальный
        if len(user_answer) > 200:
            return "Глубокое осознание. Что меняется в тебе, когда ты это видишь так ясно?"

        # По умолчанию - углубляем
        return "Если идти еще глубже в это ощущение - что открывается?"

    def _initialize_templates(self) -> Dict[str, List[str]]:
        """Инициализация всех шаблонов вопросов"""

        return {
            'contradictions': [
                "Что происходит в пространстве между желанием и действием?",
                "Какая мудрость может быть в этом противоречии?",
                "О какой внутренней потребности это может говорить?",
            ],
            'patterns': [
                "Если бы этот паттерн был учителем, чему он пытается тебя научить?",
                "Какая часть тебя продолжает создавать эту ситуацию?",
                "Что станет возможным, когда ты освободишься от этого паттерна?",
            ],
            'resistance': [
                "Что самое страшное могло бы произойти? И что самое прекрасное?",
                "Что эта часть тебя пытается защитить?",
                "Что ты теряешь и что обретаешь?",
            ],
            'desires': [
                "Если бы не было ограничений — что бы ты делал?",
                "Какая жизнь заставила бы тебя просыпаться с предвкушением?",
                "В какие моменты ты чувствуешь себя наиболее собой?",
            ],
            'deepening': [
                "Что ещё здесь есть?",
                "Что за этим чувством?",
                "Что становится возможным?",
            ]
        }


# === ПРИМЕР ИСПОЛЬЗОВАНИЯ ===

if __name__ == "__main__":
    # Пример контекста пользователя
    user_context = {
        'personality_profile': {
            'traits': {
                'big_five': {
                    'openness': 0.85,
                    'conscientiousness': 0.72,
                    'extraversion': 0.68,
                    'agreeableness': 0.79,
                    'neuroticism': 0.34
                }
            },
            'trajectory_insights': {
                'trends': {
                    'openness': {'change': 0.25, 'direction': 'growing'}
                }
            }
        },
        'current_mood': 'neutral',
        'trust_level': 0.7
    }

    # Пример контекста сообщения
    message_context = {
        'contradictions_detected': True,
        'stated_desire': 'найти любимую работу',
        'actual_behavior': 'оставаться в текущей компании',
        'recurring_pattern': True,
        'pattern_description': 'недовольство работой',
        'pattern_dates': '3 месяца назад и 6 месяцев назад'
    }

    # Создаем генератор
    generator = DeepQuestionGenerator()

    # Генерируем вопросы
    questions = generator.generate_questions(user_context, message_context, count=2)

    print("=== СГЕНЕРИРОВАННЫЕ МОЩНЫЕ ВОПРОСЫ ===\n")
    for i, q in enumerate(questions, 1):
        print(f"{i}. {q}\n")

    # Пример follow-up
    user_answer = "Боюсь что если уйду с текущей работы, то не смогу найти ничего лучшего"
    follow_up = generator.generate_follow_up_question(
        user_answer,
        questions[0],
        user_context
    )

    print(f"=== FOLLOW-UP ВОПРОС ===\n{follow_up}")

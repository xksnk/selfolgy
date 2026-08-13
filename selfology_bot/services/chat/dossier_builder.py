"""
DossierBuilderMixin - генерация досье из данных пользователя.

Уровень: Организм (композиция DB + AI)
Ответственность: загрузка сырых данных, AI-генерация, парсинг, fallback
"""

import logging
import json
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class DossierBuilderMixin:
    """
    Миксин для построения досье из данных пользователя.

    Два режима:
    1. AI-генерация (Claude/GPT-4o) -- основной
    2. Простое извлечение топ-N -- fallback без AI
    """

    async def _generate_dossier(self, user_id: int):
        """
        Сгенерировать досье через AI.

        ГЛАВНАЯ ЛОГИКА:
        1. Загружаем ВСЕ данные из digital_personality
        2. Формируем промпт
        3. Генерируем через Claude/GPT-4o
        4. Парсим результат
        """
        from .user_dossier_service import UserDossier

        dossier = UserDossier(user_id=user_id)

        # Загружаем данные
        raw_data = await self._load_raw_data(user_id)

        if not raw_data or not any(raw_data.values()):
            logger.warning(f"No data for user {user_id}, returning empty dossier")
            return dossier

        # Генерируем через AI
        if self.ai_client:
            ai_dossier = await self._generate_via_ai(raw_data)
            if ai_dossier:
                dossier = ai_dossier
                dossier.user_id = user_id
        else:
            # Fallback: простое извлечение топ-N
            dossier = self._extract_simple_dossier(user_id, raw_data)

        # Добавляем метаданные
        dossier.generated_at = datetime.now()
        dossier.answers_count_at_generation = raw_data.get('answers_count', 0)
        dossier.raw_data_hash = await self._compute_data_hash(user_id)

        # Добавляем style hints из Big Five
        big_five = raw_data.get('big_five', {})
        dossier.style_hints = self._compute_style_hints(big_five)

        logger.info(f"Generated dossier for user {user_id}")
        return dossier

    async def _load_raw_data(self, user_id: int) -> Dict[str, Any]:
        """Загрузить все сырые данные о пользователе из БД"""
        data = {
            'goals': [],
            'barriers': [],
            'values': [],
            'identity': [],
            'current_state': [],
            'interests': [],
            'recent_answers': [],
            'big_five': {},
            'answers_count': 0
        }

        if not self.db_pool:
            return data

        try:
            async with self.db_pool.acquire() as conn:
                # 1. Digital personality
                row = await conn.fetchrow("""
                    SELECT identity, interests, goals, barriers, relationships,
                           values, current_state, skills, experiences, health,
                           total_answers_analyzed
                    FROM selfology.digital_personality
                    WHERE user_id = $1
                """, user_id)

                if row:
                    for field_name in ['goals', 'barriers', 'values', 'identity',
                                  'current_state', 'interests']:
                        field_data = row.get(field_name)
                        if field_data:
                            if isinstance(field_data, str):
                                try:
                                    field_data = json.loads(field_data)
                                except (json.JSONDecodeError, ValueError):
                                    field_data = []
                            data[field_name] = field_data if isinstance(field_data, list) else []

                    data['answers_count'] = row['total_answers_analyzed'] or 0

                # 2. Big Five профиль
                big_five_row = await conn.fetchrow("""
                    SELECT openness, conscientiousness, extraversion,
                           agreeableness, neuroticism
                    FROM selfology.personality_profiles
                    WHERE user_id = $1
                """, user_id)

                if big_five_row:
                    data['big_five'] = {
                        'openness': self._extract_score(big_five_row['openness']),
                        'conscientiousness': self._extract_score(big_five_row['conscientiousness']),
                        'extraversion': self._extract_score(big_five_row['extraversion']),
                        'agreeableness': self._extract_score(big_five_row['agreeableness']),
                        'neuroticism': self._extract_score(big_five_row['neuroticism'])
                    }

                # 3. Последние ответы
                answers = await conn.fetch("""
                    SELECT question_id, answer_text, answered_at
                    FROM selfology.user_answers_v2
                    WHERE user_id = $1
                    ORDER BY answered_at DESC
                    LIMIT 10
                """, user_id)

                data['recent_answers'] = [
                    {
                        'question_id': a['question_id'],
                        'answer': a['answer_text'][:300] if a['answer_text'] else ''
                    }
                    for a in answers
                ]

        except Exception as e:
            logger.error(f"Failed to load raw data: {e}")

        return data

    def _extract_score(self, value) -> float:
        """Извлечь числовое значение трейта (dict/float/None -> float)"""
        if value is None:
            return 0.5
        if isinstance(value, dict):
            return float(value.get('score', 0.5))
        if isinstance(value, (int, float)):
            return float(value)
        return 0.5

    async def _generate_via_ai(self, raw_data: Dict[str, Any]):
        """Сгенерировать досье через AI клиент"""
        from .user_dossier_service import UserDossier  # noqa: F811

        try:
            # Форматируем данные для промпта
            prompt = self.DOSSIER_PROMPT.format(
                goals_count=len(raw_data.get('goals', [])),
                goals=self._format_items(raw_data.get('goals', []), 'goal', limit=20),
                barriers_count=len(raw_data.get('barriers', [])),
                barriers=self._format_items(raw_data.get('barriers', []), 'barrier', limit=20),
                values_count=len(raw_data.get('values', [])),
                values=self._format_items(raw_data.get('values', []), 'value', limit=15),
                identity=self._format_items(raw_data.get('identity', []), 'description', limit=10),
                current_state=self._format_items(raw_data.get('current_state', []), 'activity', limit=10),
                recent_answers=self._format_answers(raw_data.get('recent_answers', [])),
                big_five=self._format_big_five(raw_data.get('big_five', {}))
            )

            # Генерируем через AI
            response = await self.ai_client.generate(prompt)

            # Парсим результат
            return self._parse_ai_response(response)

        except Exception as e:
            logger.error(f"AI generation failed: {e}")
            return None

    def _format_items(self, items: List[Dict], key: str, limit: int = 10) -> str:
        """Форматировать список элементов для промпта"""
        if not items:
            return "Нет данных"

        lines = []
        for item in items[:limit]:
            if isinstance(item, dict):
                value = item.get(key) or item.get('description') or str(item)
            else:
                value = str(item)
            lines.append(f"- {value[:200]}")

        if len(items) > limit:
            lines.append(f"... и ещё {len(items) - limit}")

        return "\n".join(lines)

    def _format_answers(self, answers: List[Dict]) -> str:
        """Форматировать последние ответы для промпта"""
        if not answers:
            return "Нет ответов"

        lines = []
        for ans in answers[:5]:
            lines.append(f"- {ans.get('answer', '')[:200]}...")

        return "\n".join(lines)

    def _format_big_five(self, big_five: Dict[str, float]) -> str:
        """Форматировать Big Five профиль для промпта"""
        if not big_five:
            return "Профиль не определён"

        traits = {
            'openness': 'Открытость',
            'conscientiousness': 'Добросовестность',
            'extraversion': 'Экстраверсия',
            'agreeableness': 'Доброжелательность',
            'neuroticism': 'Нейротизм'
        }

        lines = []
        for key, name in traits.items():
            score = big_five.get(key, 0.5)
            level = "высокий" if score > 0.7 else "низкий" if score < 0.3 else "средний"
            lines.append(f"- {name}: {score:.2f} ({level})")

        return "\n".join(lines)

    def _parse_ai_response(self, response: str):
        """Парсить ответ AI в UserDossier"""
        from .user_dossier_service import UserDossier

        try:
            dossier = UserDossier(user_id=0)  # user_id заполнится позже

            # Парсим секции
            lines = response.split('\n')
            current_section = None

            for line in lines:
                line = line.strip()
                if not line:
                    continue

                # Определяем секцию
                if line.startswith('WHO:'):
                    dossier.who = line.replace('WHO:', '').strip()
                elif line.startswith('TOP_GOALS:'):
                    current_section = 'goals'
                elif line.startswith('TOP_BARRIERS:'):
                    current_section = 'barriers'
                elif line.startswith('PATTERNS:'):
                    current_section = 'patterns'
                elif line.startswith('CONTRADICTIONS:'):
                    current_section = 'contradictions'
                elif line.startswith('HYPOTHESIS:'):
                    dossier.hypothesis = line.replace('HYPOTHESIS:', '').strip()
                    current_section = 'hypothesis'
                elif line.startswith(('1.', '2.', '3.', '\u2022', '-')):
                    # Элемент списка
                    item = line.lstrip('0123456789.\u2022- ').strip()
                    if current_section == 'goals':
                        dossier.top_goals.append(item)
                    elif current_section == 'barriers':
                        dossier.top_barriers.append(item)
                    elif current_section == 'patterns':
                        dossier.patterns.append(item)
                    elif current_section == 'contradictions':
                        dossier.contradictions.append(item)
                elif current_section == 'hypothesis' and not line.startswith(('TOP', 'PATTERNS', 'CONTRADICTIONS')):
                    # Продолжение гипотезы
                    dossier.hypothesis += ' ' + line

            return dossier

        except Exception as e:
            logger.error(f"Failed to parse AI response: {e}")
            return None

    def _extract_simple_dossier(self, user_id: int, raw_data: Dict[str, Any]):
        """
        Fallback: Простое извлечение топ-N без AI.

        Используется если нет AI клиента.
        """
        from .user_dossier_service import UserDossier

        dossier = UserDossier(user_id=user_id)

        # Топ-3 цели
        goals = raw_data.get('goals', [])
        for goal in goals[:3]:
            if isinstance(goal, dict):
                dossier.top_goals.append(goal.get('goal', str(goal)))
            else:
                dossier.top_goals.append(str(goal))

        # Топ-3 барьера
        barriers = raw_data.get('barriers', [])
        for barrier in barriers[:3]:
            if isinstance(barrier, dict):
                dossier.top_barriers.append(barrier.get('barrier', str(barrier)))
            else:
                dossier.top_barriers.append(str(barrier))

        # Идентичность -> who
        identity = raw_data.get('identity', [])
        if identity:
            who_parts = []
            for item in identity[:2]:
                if isinstance(item, dict):
                    who_parts.append(item.get('description', ''))
                else:
                    who_parts.append(str(item))
            dossier.who = '. '.join(filter(None, who_parts))

        return dossier

    def _compute_style_hints(self, big_five: Dict[str, float]) -> Dict[str, str]:
        """
        Вычислить подсказки по стилю общения из Big Five.

        Используется в промпте коуча для персонализации.
        """
        hints = {}

        # Openness
        openness = big_five.get('openness', 0.5)
        if openness > 0.7:
            hints['подход'] = 'творческий, философский'
        elif openness < 0.3:
            hints['подход'] = 'практичный, конкретный'

        # Conscientiousness
        conscient = big_five.get('conscientiousness', 0.5)
        if conscient > 0.7:
            hints['структура'] = 'пошаговая, организованная'
        elif conscient < 0.3:
            hints['структура'] = 'гибкая, свободная'

        # Extraversion
        extraversion = big_five.get('extraversion', 0.5)
        if extraversion > 0.7:
            hints['энергия'] = 'активная, выразительная'
        elif extraversion < 0.3:
            hints['энергия'] = 'спокойная, рефлексивная'

        # Agreeableness
        agreeableness = big_five.get('agreeableness', 0.5)
        if agreeableness > 0.7:
            hints['тон'] = 'тёплый, поддерживающий'
        elif agreeableness < 0.3:
            hints['тон'] = 'прямой, честный'

        # Neuroticism
        neuroticism = big_five.get('neuroticism', 0.5)
        if neuroticism > 0.7:
            hints['безопасность'] = 'высокая, много reassurance'
        elif neuroticism < 0.3:
            hints['безопасность'] = 'можно углубляться быстрее'

        return hints

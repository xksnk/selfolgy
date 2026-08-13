"""
ResponseProcessorMixin - Обработка ответов и управление реакциями.

Уровень: Молекула (зависит от SessionManager, ChatResponse)
Ответственность: Детекция сопротивления, обработка переходов, завершение программы
"""

import logging
from typing import Dict, Any

from .session_manager import SessionState

logger = logging.getLogger(__name__)


class ResponseProcessorMixin:
    """
    Миксин для обработки ответов и реакций пользователя.

    Методы:
    - _detect_resistance: Детектирование сопротивления в сообщении
    - _handle_resistance: Предложение альтернатив при сопротивлении
    - _generate_program_welcome: Приветствие при старте программы
    - _finish_program: Завершение программы с итогами
    """

    def _detect_resistance(self, message: str) -> bool:
        """
        Детектировать сопротивление в сообщении.

        Признаки сопротивления:
        - "не хочу об этом"
        - "давай о другом"
        - "сложно отвечать"
        - слишком короткие ответы на глубокие вопросы
        """
        resistance_markers = [
            'не хочу', 'не готов', 'сложно', 'тяжело',
            'давай о другом', 'пропустить', 'пропустим',
            'не знаю', 'не могу ответить', 'трудно сказать'
        ]

        message_lower = message.lower()
        return any(marker in message_lower for marker in resistance_markers)

    async def _handle_resistance(self, user_id: int, message: str):
        """
        Обработать сопротивление пользователя.

        По архитектуре из исследований:
        - Предложить перейти в другой Exploration блок
        - Или сделать паузу
        """
        # Импортируем ChatResponse здесь чтобы избежать циклического импорта
        from .chat_mvp import ChatResponse

        resistance_info = self.session_manager.handle_resistance(user_id)

        # Формируем сообщение
        response_text = "Понимаю, что это непростая тема. "

        if resistance_info['alternatives']:
            response_text += "Хочешь перейти к другой теме?\n\n"
            for alt in resistance_info['alternatives']:
                response_text += f"\u2022 {alt['block_name']}\n"
            response_text += "\nИли можем сделать паузу и вернуться позже."
        else:
            response_text += "Можем сделать паузу и вернуться к этому позже."

        return ChatResponse(
            success=True,
            message=response_text,
            resistance_options=resistance_info,
            session_summary=self.session_manager.get_session_summary(user_id)
        )

    def _generate_program_welcome(self, session: SessionState) -> str:
        """Приветственное сообщение при старте программы"""
        return f"""Отлично, начинаем программу "{session.program_name}"!

Эта программа поможет тебе глубже понять себя через серию вопросов.

Правила:
- Отвечай честно и развёрнуто
- Если какой-то вопрос сложен - скажи, и мы перейдём к другой теме
- Нет правильных или неправильных ответов

Готов начать?"""

    async def _finish_program(self, user_id: int):
        """Завершение программы с итогами"""
        # Импортируем ChatResponse здесь чтобы избежать циклического импорта
        from .chat_mvp import ChatResponse

        summary = self.session_manager.get_session_summary(user_id)

        message = f"""Поздравляю! Ты прошёл программу "{summary['program_name']}"!

Статистика:
- Отвечено вопросов: {summary['answered_questions']}/{summary['total_questions']}
- Пройдено блоков: {summary['completed_blocks']}/{summary['total_blocks']}
- Сообщений в сессии: {summary['messages_count']}

Хочешь начать новую программу или сделать перерыв?"""

        return ChatResponse(
            success=True,
            message=message,
            session_summary=summary,
            needs_program_selection=True,
            available_programs=self.cluster_router.get_all_programs()
        )

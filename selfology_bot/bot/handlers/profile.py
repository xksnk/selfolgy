"""
Handler for /profile command — показывает цифровую личность пользователя
"""

import json
import logging
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from selfology_bot.analysis.personality_extractor import PERSONALITY_LAYERS

logger = logging.getLogger(__name__)

router = Router()

# Русские названия слоёв для отображения
LAYER_LABELS = {
    "identity": "🪪 Идентичность",
    "interests": "🎨 Интересы",
    "goals": "🎯 Цели",
    "barriers": "🧱 Барьеры",
    "relationships": "👥 Отношения",
    "values": "💎 Ценности",
    "current_state": "📍 Текущее состояние",
    "skills": "🛠 Навыки",
    "experiences": "📖 Опыт",
    "health": "❤️ Здоровье",
}


@router.message(Command("profile"))
async def cmd_profile(message: Message):
    """Показать цифровую личность — прямой запрос к digital_personality"""

    user_id = message.from_user.id

    try:
        import asyncpg
        import os

        conn = await asyncpg.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5434")),
            user="selfology_user",
            password=os.getenv("DB_PASSWORD", ""),
            database="selfology",
        )

        row = await conn.fetchrow(
            """SELECT identity, interests, goals, barriers, relationships,
                      values, current_state, skills, experiences, health,
                      total_answers_analyzed, completeness_score, last_updated
               FROM selfology.digital_personality WHERE user_id = $1""",
            user_id,
        )
        await conn.close()

        if not row:
            await message.answer("📊 Профиль пока пуст. Пройдите /onboarding чтобы начать.")
            return

        # Формируем текст профиля
        completeness = row["completeness_score"] or 0
        total = row["total_answers_analyzed"] or 0
        bar = "█" * int(completeness * 10) + "░" * (10 - int(completeness * 10))

        lines = [
            f"<b>📊 Ваша цифровая личность</b>",
            f"",
            f"Полнота: [{bar}] {completeness:.0%}",
            f"Проанализировано ответов: {total}",
            f"",
        ]

        for layer in PERSONALITY_LAYERS:
            data = row[layer]
            if isinstance(data, str):
                data = json.loads(data)

            count = len(data) if data else 0
            label = LAYER_LABELS.get(layer, layer)

            if count == 0:
                lines.append(f"{label}: <i>пусто</i>")
            else:
                lines.append(f"{label}: <b>{count}</b> записей")
                # Показать первые 3 элемента
                for item in data[:3]:
                    if isinstance(item, dict):
                        # Берём первое текстовое значение из dict
                        text = next(
                            (str(v) for k, v in item.items()
                             if k not in ("source", "created_at", "confidence") and v),
                            ""
                        )
                        if text:
                            lines.append(f"  • {text[:60]}")

        if row["last_updated"]:
            lines.append(f"\n<i>Обновлено: {row['last_updated'].strftime('%d.%m.%Y %H:%M')}</i>")

        await message.answer("\n".join(lines), parse_mode="HTML")

    except Exception as e:
        logger.error(f"❌ Profile error for user {user_id}: {e}")
        await message.answer("Не удалось загрузить профиль. Попробуйте позже.")

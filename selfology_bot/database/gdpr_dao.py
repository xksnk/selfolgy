"""
GDPR Data Access Object — каскадное удаление и экспорт данных пользователя.
Уровень: Молекула (1 зависимость — PostgreSQL).
Максимум строк: 250

GDPR Art. 17 (Right to Erasure) + Art. 20 (Right to Portability)
Психологические данные = Special Category (Art. 9) → строгие требования.
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from .service import DatabaseService

logger = logging.getLogger(__name__)

# Таблицы с данными пользователя (порядок удаления: дети → родители)
USER_TABLES_DELETE_ORDER = [
    # Зависимые таблицы (удаляем первыми)
    ("answer_analysis", "SELECT id FROM user_answers_new WHERE session_id IN (SELECT id FROM onboarding_sessions WHERE user_id = (SELECT user_id FROM users WHERE telegram_id = $1))"),
    ("user_answers_new", "session_id IN (SELECT id FROM onboarding_sessions WHERE user_id = (SELECT user_id FROM users WHERE telegram_id = $1))"),
    ("user_context_stories", "session_id IN (SELECT id FROM onboarding_sessions WHERE user_id = (SELECT user_id FROM users WHERE telegram_id = $1))"),
    ("onboarding_sessions", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    # Таблицы без FK (связь через user_id/telegram_id)
    ("digital_personality", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("personality_profiles", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("trait_history", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("unique_signatures", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("user_stats", "telegram_id = $1::text"),
    ("selfology_chat_messages", "user_id = $1::text"),
    ("selfology_chat_insights", "user_id = $1::text"),
    ("selfology_personality_vectors", "user_id = $1::text"),
    ("selfology_user_activity_log", "user_id = $1::text"),
    ("selfology_question_answers", "user_id = $1::text"),
    ("selfology_questionnaires", "user_id = $1::text"),
    ("event_outbox", "user_id = $1::text"),
    # Корневая таблица (удаляем последней)
    ("users", "telegram_id = $1"),
]

# Таблицы для экспорта
USER_TABLES_EXPORT = [
    ("users", "telegram_id = $1"),
    ("onboarding_sessions", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("user_answers_new", "session_id IN (SELECT id FROM onboarding_sessions WHERE user_id = (SELECT user_id FROM users WHERE telegram_id = $1))"),
    ("answer_analysis", "answer_id IN (SELECT id FROM user_answers_new WHERE session_id IN (SELECT id FROM onboarding_sessions WHERE user_id = (SELECT user_id FROM users WHERE telegram_id = $1)))"),
    ("digital_personality", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("personality_profiles", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("trait_history", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("unique_signatures", "user_id = (SELECT user_id FROM users WHERE telegram_id = $1)"),
    ("selfology_chat_messages", "user_id = $1::text"),
    ("selfology_chat_insights", "user_id = $1::text"),
]


class GDPRDao:
    """Каскадное удаление и экспорт данных пользователя (GDPR Art. 17 + Art. 20)."""

    def __init__(self, db_service: DatabaseService):
        self.db = db_service

    async def delete_all_user_data(self, telegram_id: int) -> Dict[str, Any]:
        """Каскадное удаление ВСЕХ данных пользователя из PostgreSQL.

        Возвращает отчёт: {table: rows_deleted} для audit log.
        """
        report = {}

        async with self.db.get_connection() as conn:
            async with conn.transaction():
                for table_name, condition in USER_TABLES_DELETE_ORDER:
                    try:
                        query = f"DELETE FROM {table_name} WHERE {condition}"
                        result = await conn.execute(query, telegram_id)
                        # result = "DELETE N"
                        count = int(result.split()[-1]) if result else 0
                        report[table_name] = count
                        if count > 0:
                            logger.info(f"GDPR DELETE: {table_name} — {count} строк")
                    except Exception as e:
                        # Таблица может не существовать — пропускаем
                        logger.warning(f"GDPR DELETE skip {table_name}: {e}")
                        report[table_name] = f"skip: {e}"

        logger.info(f"GDPR: Все данные пользователя {telegram_id} удалены из PostgreSQL")
        return report

    async def export_user_data(self, telegram_id: int) -> Dict[str, Any]:
        """Экспорт ВСЕХ данных пользователя в JSON (GDPR Art. 20).

        Возвращает dict со всеми таблицами и записями.
        """
        export = {
            "export_date": datetime.utcnow().isoformat(),
            "telegram_id": telegram_id,
            "data": {},
        }

        async with self.db.get_connection() as conn:
            for table_name, condition in USER_TABLES_EXPORT:
                try:
                    query = f"SELECT * FROM {table_name} WHERE {condition}"
                    rows = await conn.fetch(query, telegram_id)
                    export["data"][table_name] = [
                        _record_to_dict(row) for row in rows
                    ]
                except Exception as e:
                    logger.warning(f"GDPR EXPORT skip {table_name}: {e}")
                    export["data"][table_name] = []

        logger.info(f"GDPR: Данные пользователя {telegram_id} экспортированы")
        return export

    async def log_gdpr_action(
        self, telegram_id: int, action: str, details: Optional[str] = None
    ) -> None:
        """Записывает GDPR действие в audit log."""
        query = """
        INSERT INTO gdpr_audit_log (telegram_id, action, details, created_at)
        VALUES ($1, $2, $3, $4)
        """
        try:
            await self.db.execute(
                query, telegram_id, action, details, datetime.utcnow()
            )
        except Exception:
            # Таблица может не существовать — создаём на лету
            try:
                await self.db.execute("""
                    CREATE TABLE IF NOT EXISTS gdpr_audit_log (
                        id SERIAL PRIMARY KEY,
                        telegram_id BIGINT NOT NULL,
                        action VARCHAR(50) NOT NULL,
                        details TEXT,
                        created_at TIMESTAMP NOT NULL DEFAULT NOW()
                    )
                """)
                await self.db.execute(
                    query, telegram_id, action, details, datetime.utcnow()
                )
            except Exception as e:
                logger.error(f"GDPR audit log failed: {e}")

    async def check_user_data_exists(self, telegram_id: int) -> bool:
        """Проверяет, есть ли данные пользователя в БД."""
        result = await self.db.fetch_one(
            "SELECT id FROM users WHERE telegram_id = $1", telegram_id
        )
        return result is not None


def _record_to_dict(record) -> dict:
    """Конвертирует asyncpg.Record в JSON-сериализуемый dict."""
    d = dict(record)
    for key, value in d.items():
        if isinstance(value, datetime):
            d[key] = value.isoformat()
        elif isinstance(value, (bytes, bytearray)):
            d[key] = value.hex()
    return d

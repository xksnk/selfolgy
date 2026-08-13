"""Row-Level Security и GDPR audit log

Revision ID: 009
Revises: 008
Create Date: 2026-03-16

Добавляет:
1. RLS политики для изоляции данных пользователей (defence-in-depth)
2. Таблицу gdpr_audit_log для отслеживания GDPR запросов
"""
from alembic import op
import sqlalchemy as sa

revision = '009'
down_revision = '008'
branch_labels = None
depends_on = None

# Таблицы с user_id, на которые ставим RLS
RLS_TABLES_USER_ID = [
    "onboarding_sessions",
    "digital_personality",
    "personality_profiles",
    "trait_history",
    "unique_signatures",
]

RLS_TABLES_TELEGRAM_ID = [
    "user_stats",
    "selfology_chat_messages",
    "selfology_chat_insights",
    "selfology_user_activity_log",
]


def upgrade():
    # 1. Создаём GDPR audit log
    op.execute("""
        CREATE TABLE IF NOT EXISTS gdpr_audit_log (
            id SERIAL PRIMARY KEY,
            telegram_id BIGINT NOT NULL,
            action VARCHAR(50) NOT NULL,
            details TEXT,
            created_at TIMESTAMP NOT NULL DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS idx_gdpr_audit_telegram ON gdpr_audit_log(telegram_id);
    """)

    # 2. Включаем RLS на таблицах с user_id
    for table in RLS_TABLES_USER_ID:
        op.execute(f"""
            ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            DROP POLICY IF EXISTS {table}_user_isolation ON {table};
            CREATE POLICY {table}_user_isolation ON {table}
                USING (
                    user_id = current_setting('app.current_user_id', true)
                    OR current_setting('app.current_user_id', true) IS NULL
                );
        """)

    # 3. RLS для таблиц с telegram_id
    for table in RLS_TABLES_TELEGRAM_ID:
        op.execute(f"""
            ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            DROP POLICY IF EXISTS {table}_user_isolation ON {table};
            CREATE POLICY {table}_user_isolation ON {table}
                USING (
                    user_id = current_setting('app.current_user_id', true)
                    OR current_setting('app.current_user_id', true) IS NULL
                );
        """)

    # 4. RLS на users (по telegram_id)
    op.execute("""
        ALTER TABLE users ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS users_self_access ON users;
        CREATE POLICY users_self_access ON users
            USING (
                telegram_id::text = current_setting('app.current_user_id', true)
                OR current_setting('app.current_user_id', true) IS NULL
            );
    """)

    # 5. Суперюзер (selfology_user) обходит RLS
    op.execute("""
        ALTER ROLE selfology_user BYPASSRLS;
    """)


def downgrade():
    # Снимаем RLS
    all_tables = RLS_TABLES_USER_ID + RLS_TABLES_TELEGRAM_ID + ["users"]
    for table in all_tables:
        op.execute(f"""
            ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;
        """)

    op.execute("DROP TABLE IF EXISTS gdpr_audit_log;")

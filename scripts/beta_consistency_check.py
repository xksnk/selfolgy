#!/usr/bin/env python3
"""
Beta Consistency Check — проверка согласованности PG, Qdrant, Redis.

Находит:
1. Users с personality но без Qdrant vectors
2. Answers без analysis records
3. Pipeline runs с частичным completion
4. Redis cache staleness

Использование:
    python scripts/beta_consistency_check.py
    python scripts/beta_consistency_check.py --user-id 12345
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from selfology_bot.monitoring.beta_events import BETA_TABLE

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5434"))
DB_USER = os.getenv("DB_USER", "selfology_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "selfology")
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
REDIS_HOST = os.getenv("REDIS_FSM_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_FSM_PORT", "6379"))


async def get_pg_connection():
    import asyncpg
    return await asyncpg.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER,
        password=DB_PASSWORD, database=DB_NAME,
        server_settings={"search_path": "selfology"},
    )


def get_qdrant_client():
    try:
        from qdrant_client import QdrantClient
        return QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT, timeout=5)
    except Exception as e:
        print(f"  ⚠️ Qdrant недоступен: {e}")
        return None


async def get_redis_client():
    try:
        import redis.asyncio as aioredis
        r = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=1)
        await r.ping()
        return r
    except Exception as e:
        print(f"  ⚠️ Redis недоступен: {e}")
        return None


async def check_pg_vs_qdrant(conn, qdrant, user_filter):
    """Check 1: Users с personality но без Qdrant vectors."""
    print("─" * 50)
    print("1️⃣  PG digital_personality ↔ Qdrant vectors")
    print("─" * 50)

    where = "WHERE 1=1"
    params = []
    if user_filter:
        where += " AND user_id = $1"
        params.append(user_filter)

    users = await conn.fetch(f"""
        SELECT user_id, completeness_score, last_updated, total_answers_analyzed
        FROM selfology.digital_personality {where}
    """, *params)

    if not users:
        print("  (нет personality records)")
        return

    if not qdrant:
        print("  ⚠️ Qdrant недоступен — skip")
        return

    missing = []
    for u in users:
        uid = u['user_id']
        try:
            # Ищем vectors для этого user_id в personality_profiles
            results = qdrant.scroll(
                collection_name="personality_profiles",
                scroll_filter={"must": [{"key": "user_id", "match": {"value": str(uid)}}]},
                limit=1,
            )
            points = results[0] if results else []
            if not points:
                missing.append(u)
        except Exception:
            missing.append(u)

    if missing:
        print(f"  ❌ {len(missing)} users с personality но БЕЗ Qdrant vectors:")
        for u in missing[:10]:
            print(f"     user={u['user_id']}, answers={u['total_answers_analyzed']}, "
                  f"completeness={u['completeness_score']}, updated={u['last_updated']}")
    else:
        print(f"  ✅ Все {len(users)} users имеют Qdrant vectors")
    print()


async def check_answers_vs_analysis(conn, user_filter):
    """Check 2: Answers без analysis records."""
    print("─" * 50)
    print("2️⃣  user_answers_v2 ↔ answer_analysis")
    print("─" * 50)

    where = ""
    params = []
    if user_filter:
        where = "AND a.user_id = $1"
        params.append(user_filter)

    row = await conn.fetchrow(f"""
        SELECT
            (SELECT COUNT(*) FROM selfology.user_answers_v2 a WHERE 1=1 {where}) as total_answers,
            (SELECT COUNT(*) FROM selfology.answer_analysis) as total_analyses
    """, *params)

    orphans = await conn.fetch(f"""
        SELECT a.id, a.user_id, a.question_id, a.answered_at
        FROM selfology.user_answers_v2 a
        LEFT JOIN selfology.answer_analysis aa ON aa.user_answer_id = a.id
        WHERE aa.id IS NULL {where}
        ORDER BY a.answered_at DESC
        LIMIT 10
    """, *params)

    print(f"  Answers: {row['total_answers']}, Analyses: {row['total_analyses']}")
    if orphans:
        print(f"  ❌ {len(orphans)} answers БЕЗ analysis:")
        for o in orphans:
            print(f"     answer_id={o['id']}, user={o['user_id']}, "
                  f"question={o['question_id']}, at={o['answered_at']}")
    else:
        print("  ✅ Все answers имеют analysis records")
    print()


async def check_pipeline_completions(conn, user_filter):
    """Check 3: Pipeline runs с частичным completion."""
    print("─" * 50)
    print("3️⃣  Pipeline completeness (из beta_events)")
    print("─" * 50)

    try:
        await conn.fetchval(f"SELECT 1 FROM {BETA_TABLE} LIMIT 0")
    except Exception:
        print("  ⚠️ Таблица beta_events не существует — skip")
        return

    where = "AND metadata->>'run_id' IS NOT NULL AND metadata->>'run_id' != 'bg'"
    params = []
    if user_filter:
        where += " AND user_id = $1"
        params.append(user_filter)

    stats = await conn.fetchrow(f"""
        SELECT
            COUNT(DISTINCT metadata->>'run_id') as total_runs,
            COUNT(DISTINCT metadata->>'run_id') FILTER (
                WHERE event_name = 'pipeline:completed' AND success
            ) as completed_ok,
            COUNT(DISTINCT metadata->>'run_id') FILTER (
                WHERE event_name = 'pipeline:completed' AND NOT success
            ) as completed_fail
        FROM {BETA_TABLE}
        WHERE event_type = 'pipeline_step' {where}
    """, *params)

    if not stats or stats['total_runs'] == 0:
        print("  (нет pipeline runs в beta_events)")
        return

    incomplete = stats['total_runs'] - stats['completed_ok'] - stats['completed_fail']
    print(f"  Total runs: {stats['total_runs']}")
    print(f"  ✅ Completed OK: {stats['completed_ok']}")
    print(f"  ❌ Completed FAIL: {stats['completed_fail']}")
    if incomplete > 0:
        print(f"  ⚠️ Incomplete (no step 99): {incomplete}")
    print()


async def check_redis_staleness(conn, redis_client, user_filter):
    """Check 4: Redis cache staleness."""
    print("─" * 50)
    print("4️⃣  Redis cache staleness")
    print("─" * 50)

    if not redis_client:
        print("  ⚠️ Redis недоступен — skip")
        return

    where = ""
    params = []
    if user_filter:
        where = "WHERE user_id = $1"
        params.append(user_filter)

    users = await conn.fetch(f"""
        SELECT user_id, last_updated FROM selfology.digital_personality {where}
    """, *params)

    stale = []
    for u in users:
        uid = u['user_id']
        cache_key = f"profile_cache:{uid}"
        ttl = await redis_client.ttl(cache_key)
        if ttl > 0:
            # Cache exists — проверяем не устарел ли
            stale.append({"user_id": uid, "pg_updated": u['last_updated'], "cache_ttl": ttl})

    if stale:
        print(f"  ⚠️ {len(stale)} users с активным profile_cache (может быть stale):")
        for s in stale[:10]:
            print(f"     user={s['user_id']}, PG updated={s['pg_updated']}, cache TTL={s['cache_ttl']}s")
    else:
        print("  ✅ Нет активных profile_cache записей (или все инвалидированы)")
    print()


async def main():
    parser = argparse.ArgumentParser(description="Beta Consistency Check")
    parser.add_argument("--user-id", type=int, default=None, help="Фильтр по user_id")
    args = parser.parse_args()

    print()
    print("=" * 50)
    print("🔍 BETA CONSISTENCY CHECK")
    print("=" * 50)
    print()

    conn = await get_pg_connection()
    qdrant = get_qdrant_client()
    redis_client = await get_redis_client()

    try:
        await check_pg_vs_qdrant(conn, qdrant, args.user_id)
        await check_answers_vs_analysis(conn, args.user_id)
        await check_pipeline_completions(conn, args.user_id)
        await check_redis_staleness(conn, redis_client, args.user_id)
        print("=" * 50)
    finally:
        await conn.close()
        if redis_client:
            await redis_client.aclose()


if __name__ == "__main__":
    asyncio.run(main())

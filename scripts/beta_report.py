#!/usr/bin/env python3
"""
Beta Testing Report — отчёт по бета-тестированию из таблицы beta_events.

Использование:
    python scripts/beta_report.py                    # за 24ч
    python scripts/beta_report.py --hours 168        # за неделю
    python scripts/beta_report.py --user-id 12345    # по юзеру
    python scripts/beta_report.py --errors           # только ошибки
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Добавляем корень проекта в sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

# Используем BETA_TABLE из единой точки правды
from selfology_bot.monitoring.beta_events import BETA_TABLE

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5434"))
DB_USER = os.getenv("DB_USER", "selfology_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "selfology")


async def get_connection():
    import asyncpg
    return await asyncpg.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER,
        password=DB_PASSWORD, database=DB_NAME,
        server_settings={"search_path": "selfology"},
    )


async def report_summary(conn, since, user_filter):
    """Раздел 1: Общая сводка."""
    where = f"WHERE created_at >= $1"
    params = [since]
    if user_filter:
        where += " AND user_id = $2"
        params.append(user_filter)

    row = await conn.fetchrow(f"""
        SELECT
            COUNT(*) as total_events,
            COUNT(DISTINCT user_id) as unique_users,
            COUNT(*) FILTER (WHERE NOT success) as errors,
            MIN(created_at) as first_event,
            MAX(created_at) as last_event
        FROM {BETA_TABLE} {where}
    """, *params)

    total = row['total_events']
    errors = row['errors']
    error_rate = (errors / total * 100) if total > 0 else 0

    print("\n" + "=" * 60)
    print("📊 BETA TESTING REPORT")
    print("=" * 60)
    print(f"  Период:       {row['first_event']} — {row['last_event']}")
    print(f"  Всего событий: {total}")
    print(f"  Уникальных юзеров: {row['unique_users']}")
    print(f"  Ошибок:       {errors} ({error_rate:.1f}%)")
    if user_filter:
        print(f"  Фильтр:       user_id={user_filter}")
    print()


async def report_handler_timing(conn, since, user_filter):
    """Раздел 2: Timing хендлеров."""
    where = "WHERE created_at >= $1 AND event_type = 'handler'"
    params = [since]
    if user_filter:
        where += " AND user_id = $2"
        params.append(user_filter)

    rows = await conn.fetch(f"""
        SELECT
            event_name,
            COUNT(*) as calls,
            ROUND(AVG(duration_ms)::numeric, 1) as avg_ms,
            ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY duration_ms)::numeric, 1) as p50,
            ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_ms)::numeric, 1) as p95,
            ROUND(MAX(duration_ms)::numeric, 1) as max_ms,
            COUNT(*) FILTER (WHERE NOT success) as errors
        FROM {BETA_TABLE} {where}
        GROUP BY event_name
        ORDER BY calls DESC
    """, *params)

    if not rows:
        print("  (нет данных по хендлерам)")
        return

    print("─" * 60)
    print("⏱️  HANDLER TIMING")
    print("─" * 60)
    print(f"  {'Handler':<35} {'Calls':>6} {'p50':>7} {'p95':>7} {'Max':>7} {'Err':>4}")
    print(f"  {'─'*35} {'─'*6} {'─'*7} {'─'*7} {'─'*7} {'─'*4}")
    for r in rows:
        err = f"{r['errors']}" if r['errors'] else ""
        print(f"  {r['event_name']:<35} {r['calls']:>6} {r['p50']:>6.0f}ms {r['p95']:>6.0f}ms {r['max_ms']:>6.0f}ms {err:>4}")
    print()


async def report_ai_calls(conn, since, user_filter):
    """Раздел 3: AI вызовы."""
    where = "WHERE created_at >= $1 AND event_type = 'ai_call'"
    params = [since]
    if user_filter:
        where += " AND user_id = $2"
        params.append(user_filter)

    rows = await conn.fetch(f"""
        SELECT
            event_name,
            ai_model,
            COUNT(*) as calls,
            ROUND(AVG(duration_ms)::numeric, 0) as avg_ms,
            ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_ms)::numeric, 0) as p95_ms,
            SUM(ai_tokens_input) as total_in,
            SUM(ai_tokens_output) as total_out,
            SUM(ai_tokens_cached) as total_cached,
            COUNT(*) FILTER (WHERE NOT success) as failures
        FROM {BETA_TABLE} {where}
        GROUP BY event_name, ai_model
        ORDER BY calls DESC
    """, *params)

    if not rows:
        print("  (нет данных по AI)")
        return

    print("─" * 60)
    print("🤖 AI CALLS")
    print("─" * 60)
    total_in = sum(r['total_in'] or 0 for r in rows)
    total_out = sum(r['total_out'] or 0 for r in rows)
    total_cached = sum(r['total_cached'] or 0 for r in rows)
    cache_rate = (total_cached / total_in * 100) if total_in > 0 else 0

    print(f"  Всего токенов: {total_in:,} in / {total_out:,} out / {total_cached:,} cached ({cache_rate:.0f}%)")
    print()
    print(f"  {'Call Site':<25} {'Model':<18} {'Calls':>6} {'Avg':>7} {'p95':>7} {'Fail':>5}")
    print(f"  {'─'*25} {'─'*18} {'─'*6} {'─'*7} {'─'*7} {'─'*5}")
    for r in rows:
        fail = f"{r['failures']}" if r['failures'] else ""
        model = (r['ai_model'] or "?")[:17]
        print(f"  {r['event_name']:<25} {model:<18} {r['calls']:>6} {r['avg_ms']:>6.0f}ms {r['p95_ms']:>6.0f}ms {fail:>5}")
    print()


async def report_user_journey(conn, since, user_filter):
    """Раздел 4: User journey — state transitions и drop-off."""
    where = "WHERE created_at >= $1 AND event_type = 'state_change'"
    params = [since]
    if user_filter:
        where += " AND user_id = $2"
        params.append(user_filter)

    rows = await conn.fetch(f"""
        SELECT
            event_name,
            COUNT(*) as transitions,
            COUNT(DISTINCT user_id) as users
        FROM {BETA_TABLE} {where}
        GROUP BY event_name
        ORDER BY transitions DESC
        LIMIT 15
    """, *params)

    if not rows:
        print("  (нет данных по state transitions)")
        return

    print("─" * 60)
    print("🗺️  USER JOURNEY (State Transitions)")
    print("─" * 60)
    for r in rows:
        print(f"  {r['event_name']:<50} {r['transitions']:>4}x ({r['users']} users)")
    print()


async def report_errors(conn, since, user_filter):
    """Раздел 5: Ошибки по категориям."""
    where = "WHERE created_at >= $1 AND NOT success"
    params = [since]
    if user_filter:
        where += " AND user_id = $2"
        params.append(user_filter)

    rows = await conn.fetch(f"""
        SELECT
            error_category,
            COUNT(*) as count,
            COUNT(DISTINCT user_id) as affected_users,
            MAX(created_at) as last_seen,
            (array_agg(error_message ORDER BY created_at DESC))[1] as last_error
        FROM {BETA_TABLE} {where}
        GROUP BY error_category
        ORDER BY count DESC
    """, *params)

    if not rows:
        print("  ✅ Ошибок нет!")
        return

    print("─" * 60)
    print("❌ ERRORS")
    print("─" * 60)
    for r in rows:
        cat = r['error_category'] or "unknown"
        last_err = (r['last_error'] or "")[:80]
        print(f"  [{cat}] {r['count']}x, {r['affected_users']} users, last: {r['last_seen']}")
        if last_err:
            print(f"    → {last_err}")
    print()


async def report_pipeline_health(conn, since, user_filter):
    """Раздел 6: Pipeline Health — success rate по каждому шагу."""
    where = "WHERE created_at >= $1 AND event_type = 'pipeline_step'"
    params = [since]
    if user_filter:
        where += " AND user_id = $2"
        params.append(user_filter)

    # Step success rates
    rows = await conn.fetch(f"""
        SELECT
            event_name,
            COUNT(*) as total,
            COUNT(*) FILTER (WHERE success) as ok,
            COUNT(*) FILTER (WHERE NOT success AND error_message IS NOT NULL) as failed,
            COUNT(*) FILTER (WHERE (metadata->>'skipped')::boolean IS TRUE) as skipped,
            ROUND(AVG(duration_ms) FILTER (WHERE duration_ms > 0)::numeric, 0) as avg_ms
        FROM {BETA_TABLE} {where}
        GROUP BY event_name
        ORDER BY event_name
    """, *params)

    if not rows:
        print("  (нет данных по pipeline)")
        return

    print("─" * 60)
    print("🔬 PIPELINE HEALTH")
    print("─" * 60)
    for r in rows:
        total = r['total']
        ok_pct = (r['ok'] / total * 100) if total > 0 else 0
        status = "✅" if ok_pct >= 95 else "⚠️" if ok_pct >= 80 else "❌"
        avg = f"{r['avg_ms']}ms" if r['avg_ms'] else "-"
        print(f"  {status} {r['event_name']:<35} {r['ok']}/{total} ok ({ok_pct:.0f}%)  "
              f"fail={r['failed']}  skip={r['skipped']}  avg={avg}")

    # Incomplete pipeline runs
    incomplete = await conn.fetch(f"""
        SELECT metadata->>'run_id' as run_id, user_id,
               array_agg(event_name ORDER BY (metadata->>'step_number')::int) as steps
        FROM {BETA_TABLE} {where}
            AND metadata->>'run_id' IS NOT NULL
            AND metadata->>'run_id' != 'bg'
        GROUP BY metadata->>'run_id', user_id
        HAVING MAX(CASE WHEN event_name = 'pipeline:completed' THEN 1 ELSE 0 END) = 0
        LIMIT 5
    """, *params)

    if incomplete:
        print()
        print(f"  ⚠️ Incomplete pipeline runs: {len(incomplete)}")
        for r in incomplete:
            print(f"    run={r['run_id']} user={r['user_id']} steps={r['steps']}")

    # Data quality
    quality = await conn.fetchrow(f"""
        SELECT
            COUNT(*) as total,
            COUNT(*) FILTER (WHERE (metadata->>'response_fixed')::boolean) as fixed,
            ROUND(AVG((metadata->>'layers_filled')::int)::numeric, 1) as avg_layers,
            SUM((metadata->>'big_five_clamped')::int) as clamped,
            COUNT(*) FILTER (WHERE (metadata->>'extraction_empty')::boolean) as empty
        FROM {BETA_TABLE}
        WHERE created_at >= $1 AND event_type = 'data_quality'
    """, since)

    if quality and quality['total'] > 0:
        print()
        print(f"  📊 Data Quality ({quality['total']} checks):")
        print(f"     Avg layers filled: {quality['avg_layers']}/10")
        print(f"     AI responses fixed: {quality['fixed']}")
        print(f"     Big Five clamped:   {quality['clamped']} values")
        print(f"     Empty extractions:  {quality['empty']}")
    print()


async def main():
    parser = argparse.ArgumentParser(description="Beta Testing Report")
    parser.add_argument("--hours", type=int, default=24, help="Период в часах (default: 24)")
    parser.add_argument("--user-id", type=int, default=None, help="Фильтр по user_id")
    parser.add_argument("--errors", action="store_true", help="Показать только ошибки")
    args = parser.parse_args()

    since = datetime.now(tz=__import__('datetime').timezone.utc) - timedelta(hours=args.hours)

    try:
        conn = await get_connection()
    except Exception as e:
        print(f"❌ Не удалось подключиться к БД: {e}")
        sys.exit(1)

    try:
        await report_summary(conn, since, args.user_id)

        if args.errors:
            await report_errors(conn, since, args.user_id)
        else:
            await report_handler_timing(conn, since, args.user_id)
            await report_ai_calls(conn, since, args.user_id)
            await report_pipeline_health(conn, since, args.user_id)
            await report_user_journey(conn, since, args.user_id)
            await report_errors(conn, since, args.user_id)

        print("=" * 60)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())

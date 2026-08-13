"""
Personality Health Check — диагностика цифровой личности пользователя.

Проверяет:
- digital_personality: слои, completeness, последнее обновление
- Qdrant: наличие векторов в 3 коллекциях, payload
- Консистентность: совпадение Big Five между PostgreSQL и Qdrant
- История: ответы, анализы, процент emergency fallback

Запуск:
    source venv/bin/activate && python scripts/debug/personality_health_check.py [user_id]
"""

import asyncio
import sys
import os
import json
from pathlib import Path
from datetime import datetime

# Путь к корню проекта
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from dotenv import load_dotenv
load_dotenv()

import asyncpg


async def check_digital_personality(conn, user_id: int) -> dict:
    """Проверка digital_personality в PostgreSQL"""
    print("\n═══ 1. DIGITAL PERSONALITY (PostgreSQL) ═══")

    row = await conn.fetchrow("""
        SELECT id, user_id,
               identity, interests, goals, barriers,
               relationships, values, current_state,
               skills, experiences, health,
               total_answers_analyzed, last_updated,
               personality_version, completeness_score
        FROM selfology.digital_personality
        WHERE user_id = $1
    """, user_id)

    if not row:
        print("  ❌ Нет записи в digital_personality")
        return {"exists": False}

    result = dict(row)

    # Анализируем слои
    layers = ["identity", "interests", "goals", "barriers",
              "relationships", "values", "current_state",
              "skills", "experiences", "health"]

    filled = 0
    layer_stats = {}
    for layer in layers:
        data = result.get(layer)
        if data:
            if isinstance(data, str):
                try:
                    data = json.loads(data)
                except (json.JSONDecodeError, TypeError):
                    data = None

            if data and (isinstance(data, list) and len(data) > 0 or
                        isinstance(data, dict) and len(data) > 0):
                items = len(data) if isinstance(data, list) else len(data)
                layer_stats[layer] = f"✅ {items} элементов"
                filled += 1
            else:
                layer_stats[layer] = "⬜ пусто"
        else:
            layer_stats[layer] = "⬜ пусто"

    print(f"  Версия: {result.get('personality_version', '?')}")
    print(f"  Completeness: {result.get('completeness_score', 0):.2f}")
    print(f"  Ответов проанализировано: {result.get('total_answers_analyzed', 0)}")
    print(f"  Последнее обновление: {result.get('last_updated', '?')}")
    print(f"  Заполненность слоёв: {filled}/{len(layers)}")
    for layer, status in layer_stats.items():
        print(f"    {layer}: {status}")

    return {
        "exists": True,
        "completeness": result.get("completeness_score", 0),
        "total_answers": result.get("total_answers_analyzed", 0),
        "filled_layers": filled,
        "total_layers": len(layers),
        "last_updated": str(result.get("last_updated", "")),
    }


async def check_personality_profile(conn, user_id: int) -> dict:
    """Проверка personality_profile в PostgreSQL (Big Five)"""
    print("\n═══ 2. PERSONALITY PROFILE (PostgreSQL) ═══")

    # Проверяем есть ли таблица personality_profile
    table_exists = await conn.fetchval("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_schema = 'selfology'
            AND table_name = 'personality_profile'
        )
    """)

    if not table_exists:
        print("  ⚠️ Таблица personality_profile не существует")
        return {"exists": False, "table_exists": False}

    row = await conn.fetchrow("""
        SELECT * FROM selfology.personality_profile
        WHERE user_id = $1
    """, user_id)

    if not row:
        print("  ❌ Нет записи в personality_profile")
        return {"exists": False, "table_exists": True}

    result = dict(row)
    print(f"  Big Five scores:")
    big_five = {}
    for trait in ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]:
        val = result.get(trait)
        if val is not None:
            print(f"    {trait}: {val:.3f}")
            big_five[trait] = float(val)
        else:
            print(f"    {trait}: не задано")

    return {"exists": True, "big_five": big_five}


async def check_qdrant(user_id: int) -> dict:
    """Проверка Qdrant коллекций"""
    print("\n═══ 3. QDRANT VECTORS ═══")

    try:
        from qdrant_client import QdrantClient
        from qdrant_client.http import models
    except ImportError:
        print("  ❌ qdrant_client не установлен")
        return {"available": False}

    try:
        qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
        if "qdrant:6333" in qdrant_url:
            qdrant_url = "http://localhost:6333"
        client = QdrantClient(url=qdrant_url)
    except Exception as e:
        print(f"  ❌ Не удалось подключиться к Qdrant: {e}")
        return {"available": False}

    collections = ["personality_profiles", "quick_match", "personality_evolution"]
    qdrant_data = {}

    for collection in collections:
        try:
            # Ищем вектор пользователя (scroll не требует get_collection)
            results = client.scroll(
                collection_name=collection,
                scroll_filter=models.Filter(
                    must=[models.FieldCondition(
                        key="user_id",
                        match=models.MatchValue(value=user_id)
                    )]
                ),
                limit=5,
                with_vectors=False,
                with_payload=True
            )
            points, _ = results

            if points:
                point = points[0]
                payload = point.payload or {}
                traits = payload.get("traits", {})
                big_five = traits.get("big_five", {})

                print(f"\n  📦 {collection}:")
                print(f"    Точек пользователя: {len(points)}")
                print(f"    Point ID: {point.id}")

                # Big Five из payload
                if big_five:
                    print(f"    Big Five в payload:")
                    for t, v in big_five.items():
                        if isinstance(v, dict):
                            print(f"      {t}: {v.get('score', '?')}")
                        else:
                            print(f"      {t}: {v}")

                # Indexed Big Five fields (Фаза 3)
                indexed_fields = ["openness", "conscientiousness", "extraversion",
                                  "agreeableness", "neuroticism"]
                indexed_present = [f for f in indexed_fields if f in payload]
                if indexed_present:
                    print(f"    Indexed Big Five: ✅ ({len(indexed_present)}/5)")
                    for f in indexed_present:
                        print(f"      {f}: {payload[f]:.3f}")
                else:
                    print(f"    Indexed Big Five: ❌ отсутствуют")

                # Стратегия обновления
                strategy = payload.get("update_strategy", payload.get("vector_type", "unknown"))
                print(f"    Стратегия: {strategy}")
                print(f"    Дата: {payload.get('updated_at', payload.get('created_at', '?'))}")

                qdrant_data[collection] = {
                    "exists": True,
                    "points_count": len(points),
                    "big_five": big_five,
                    "strategy": strategy,
                }
            else:
                print(f"\n  📦 {collection}:")
                print(f"    Точек пользователя: 0 ❌")
                qdrant_data[collection] = {"exists": False}

        except Exception as e:
            error_msg = str(e)
            if "Not found" in error_msg:
                print(f"\n  📦 {collection}: ⬜ коллекция не существует")
                qdrant_data[collection] = {"exists": False, "collection_missing": True}
            else:
                print(f"\n  📦 {collection}: ❌ Ошибка: {error_msg[:100]}")
                qdrant_data[collection] = {"error": error_msg}

    return {"available": True, "collections": qdrant_data}


async def check_consistency(pg_data: dict, qdrant_data: dict):
    """Проверка консистентности между PostgreSQL и Qdrant"""
    print("\n═══ 4. КОНСИСТЕНТНОСТЬ ═══")

    # Сравниваем Big Five из personality_profile и Qdrant personality_profiles
    pg_big_five = pg_data.get("big_five", {})
    qdrant_collections = qdrant_data.get("collections", {})
    qdrant_profile = qdrant_collections.get("personality_profiles", {})
    qdrant_big_five = qdrant_profile.get("big_five", {})

    if not pg_big_five and not qdrant_big_five:
        print("  ⚠️ Big Five отсутствует и в PostgreSQL, и в Qdrant")
        return

    if not pg_big_five:
        print("  ⚠️ Big Five есть только в Qdrant (нет в PostgreSQL personality_profile)")
        return

    if not qdrant_big_five:
        print("  ⚠️ Big Five есть только в PostgreSQL (нет в Qdrant)")
        return

    # Сравниваем значения
    print("  Сравнение Big Five (PostgreSQL vs Qdrant):")
    max_diff = 0
    for trait in ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]:
        pg_val = pg_big_five.get(trait, 0.5)
        q_raw = qdrant_big_five.get(trait, 0.5)
        q_val = q_raw.get("score", 0.5) if isinstance(q_raw, dict) else q_raw
        diff = abs(pg_val - q_val)
        max_diff = max(max_diff, diff)
        status = "✅" if diff < 0.1 else "⚠️" if diff < 0.3 else "❌"
        print(f"    {trait}: PG={pg_val:.3f} | Qdrant={q_val:.3f} | diff={diff:.3f} {status}")

    if max_diff < 0.1:
        print("  ✅ Данные консистентны")
    elif max_diff < 0.3:
        print("  ⚠️ Небольшие расхождения (нормально при эволюции)")
    else:
        print("  ❌ Значительные расхождения! Данные рассинхронизированы")


async def check_answer_history(conn, user_id: int):
    """Проверка истории ответов и анализов"""
    print("\n═══ 5. ИСТОРИЯ ОТВЕТОВ ═══")

    # Количество ответов
    answers_count = await conn.fetchval("""
        SELECT COUNT(*) FROM selfology.user_answers_v2
        WHERE user_id = $1
    """, user_id)
    print(f"  Всего ответов (user_answers_v2): {answers_count}")

    # Количество анализов (через join с user_answers_v2)
    analyses_count = await conn.fetchval("""
        SELECT COUNT(*)
        FROM selfology.answer_analysis aa
        JOIN selfology.user_answers_v2 ua ON ua.id = aa.user_answer_id
        WHERE ua.user_id = $1
    """, user_id)
    print(f"  Всего анализов: {analyses_count}")

    if answers_count > 0:
        ratio = analyses_count / answers_count * 100
        print(f"  Покрытие: {ratio:.1f}%")

    # Emergency fallbacks (по ai_model_used)
    if analyses_count > 0:
        emergency_count = await conn.fetchval("""
            SELECT COUNT(*)
            FROM selfology.answer_analysis aa
            JOIN selfology.user_answers_v2 ua ON ua.id = aa.user_answer_id
            WHERE ua.user_id = $1
            AND aa.ai_model_used = 'emergency_handler'
        """, user_id)
        emergency_pct = emergency_count / analyses_count * 100 if analyses_count > 0 else 0
        print(f"  Emergency fallback: {emergency_count} ({emergency_pct:.1f}%)")

    # Последние 3 анализа
    recent = await conn.fetch("""
        SELECT aa.id, aa.processed_at, aa.ai_model_used,
               aa.special_situation, aa.quality_score
        FROM selfology.answer_analysis aa
        JOIN selfology.user_answers_v2 ua ON ua.id = aa.user_answer_id
        WHERE ua.user_id = $1
        ORDER BY aa.processed_at DESC
        LIMIT 3
    """, user_id)

    if recent:
        print(f"\n  Последние анализы:")
        for r in recent:
            print(f"    [{r['processed_at']}] model={r['ai_model_used']}, "
                  f"situation={r['special_situation']}, quality={r['quality_score']}")


async def main():
    """Основная функция диагностики"""
    # Определяем user_id
    user_id = int(sys.argv[1]) if len(sys.argv) > 1 else 98005572
    print(f"🏥 PERSONALITY HEALTH CHECK — user_id: {user_id}")
    print(f"   Дата: {datetime.now().isoformat()}")
    print("=" * 60)

    # Подключение к PostgreSQL
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", "5434"))
    db_name = os.getenv("DB_NAME", "selfology")
    db_user = os.getenv("DB_USER", "selfology_user")
    db_password = os.getenv("DB_PASSWORD", "")

    try:
        conn = await asyncpg.connect(
            host=db_host, port=db_port,
            database=db_name, user=db_user, password=db_password
        )
    except Exception as e:
        print(f"❌ Не удалось подключиться к PostgreSQL: {e}")
        return

    try:
        # 1. Digital Personality
        dp_data = await check_digital_personality(conn, user_id)

        # 2. Personality Profile (Big Five)
        pp_data = await check_personality_profile(conn, user_id)

        # 3. Qdrant Vectors
        qdrant_data = await check_qdrant(user_id)

        # 4. Консистентность
        await check_consistency(pp_data, qdrant_data)

        # 5. История ответов
        await check_answer_history(conn, user_id)

        # Итоговая оценка
        print("\n═══ ИТОГ ═══")
        issues = []
        if not dp_data.get("exists"):
            issues.append("Нет digital_personality")
        elif dp_data.get("filled_layers", 0) < 3:
            issues.append(f"Мало заполненных слоёв: {dp_data['filled_layers']}")

        if not pp_data.get("exists"):
            issues.append("Нет personality_profile (Big Five)")

        if qdrant_data.get("available"):
            for coll, data in qdrant_data.get("collections", {}).items():
                if not data.get("exists") and "error" not in data:
                    issues.append(f"Нет вектора в {coll}")

        if issues:
            print(f"  ⚠️ Найдено проблем: {len(issues)}")
            for issue in issues:
                print(f"    • {issue}")
        else:
            print("  ✅ Все системы работают корректно")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())

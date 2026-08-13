#!/usr/bin/env python3
"""
Integration test — полный пайплайн Selfology бота.

Проверяет:
1. UnifiedQuestionEngine загружает 657 вопросов
2. ClusterRouter загружает per-question metadata
3. AnalysisPipeline инициализируется
4. ChatCoachService импортируется и инициализируется
5. Follow-up routing работает
6. Connections доступны
7. SelfologyController инициализируется без ошибок
"""

import sys
import asyncio
from pathlib import Path

# Project root
sys.path.insert(0, str(Path(__file__).parent.parent))


def test_unified_engine():
    """1. UnifiedQuestionEngine загружает 657 вопросов"""
    from intelligent_question_core.api.unified_engine import UnifiedQuestionEngine

    engine = UnifiedQuestionEngine()
    stats = engine.get_stats()

    assert stats["total_questions"] == 657, f"Expected 657, got {stats['total_questions']}"
    assert stats["total_programs"] == 29, f"Expected 29, got {stats['total_programs']}"
    assert stats["total_clusters"] == 190, f"Expected 190, got {stats['total_clusters']}"
    assert stats["questions_with_connections"] > 0, "No connections found"

    # Проверяем per-question metadata
    q = engine.get_question("q_podumat_o_zhiznib1q1")
    assert q is not None, "First question not found"
    assert "classification" in q, "No classification"
    assert "psychology" in q, "No psychology"
    assert q["classification"]["domain"] == "IDENTITY"

    print("✅ 1. UnifiedQuestionEngine: 657 вопросов, метаданные OK")
    return engine


def test_cluster_router():
    """2. ClusterRouter загружает per-question metadata из unified_v3"""
    from selfology_bot.services.onboarding.cluster_router import ClusterRouter

    router = ClusterRouter()

    assert len(router.programs) == 29, f"Expected 29 programs, got {len(router.programs)}"
    assert len(router.clusters) == 190, f"Expected 190 clusters"
    assert len(router.questions) == 657, f"Expected 657 questions"

    # Проверяем metadata_source
    sources = {}
    for q in router.questions.values():
        src = q.get("metadata_source", "unknown")
        sources[src] = sources.get(src, 0) + 1

    assert "intelligent_core" in sources, "No intelligent_core metadata"
    assert sources.get("intelligent_core", 0) >= 300, "Too few intelligent_core questions"

    # Проверяем что classification доступна
    q = router.get_question("q_podumat_o_zhiznib1q1")
    assert q is not None
    assert q.get("classification", {}).get("domain") == "IDENTITY"
    assert "processing_hints" in q

    print(f"✅ 2. ClusterRouter: per-question metadata OK (sources: {sources})")
    return router


def test_analysis_pipeline():
    """3. AnalysisPipeline инициализируется (без DB)"""
    from selfology_bot.services.onboarding.analysis_pipeline import AnalysisPipeline

    pipeline = AnalysisPipeline(db_pool=None)
    # Не вызываем initialize() — это требует AI API ключей
    assert pipeline is not None

    print("✅ 3. AnalysisPipeline: создан (без DB/AI)")


def test_chat_coach_import():
    """4. ChatCoachService импортируется"""
    from services.chat_coach import ChatCoachService

    # Не инициализируем — требует DB pool
    assert ChatCoachService is not None

    print("✅ 4. ChatCoachService: импорт OK")


def test_follow_up_routing(engine):
    """5. Follow-up routing работает"""
    # После good answer — следующий в кластере
    follow_up = engine.get_follow_up("q_podumat_o_zhiznib1q1", "good")
    assert follow_up is not None, "No follow-up for good answer"

    # После poor answer — тот же вопрос
    repeat = engine.get_follow_up("q_podumat_o_zhiznib1q1", "poor")
    assert repeat == "q_podumat_o_zhiznib1q1", "Poor answer should repeat question"

    # HEAVY → HEALING
    heavy_qs = engine.search(energy="HEAVY", limit=3)
    if heavy_qs:
        fu = engine.get_follow_up(heavy_qs[0]["id"], "good")
        if fu:
            fu_q = engine.get_question(fu)
            energy = fu_q.get("classification", {}).get("energy_dynamic", "")
            assert energy in ("HEALING", "OPENING"), f"HEAVY follow-up should be HEALING/OPENING, got {energy}"

    print("✅ 5. Follow-up routing: good/poor/HEAVY→HEALING OK")


def test_connections(engine):
    """6. Connections доступны"""
    conns = engine.get_connections("q_podumat_o_zhiznib1q1")

    assert conns["next_in_cluster"] is not None, "No next_in_cluster"
    assert conns["prev_in_cluster"] is None, "First question should have no prev"
    assert len(conns["related"]) > 0, "No related connections"

    # Проверяем second question — должен иметь prev
    conns2 = engine.get_connections("q_podumat_o_zhiznib1q2")
    assert conns2["prev_in_cluster"] == "q_podumat_o_zhiznib1q1"

    print(f"✅ 6. Connections: next/prev/related OK ({len(conns['related'])} related)")


def test_orchestrator_v2():
    """7. OrchestratorV2 с get_background_tasks_status"""
    from selfology_bot.services.onboarding.orchestrator_v2 import OnboardingOrchestratorV2

    orch = OnboardingOrchestratorV2()
    status = orch.get_background_tasks_status()

    assert "total_tasks" in status
    assert "active_tasks" in status
    assert status["total_tasks"] == 0

    # Проверяем stats
    stats = orch.get_stats()
    assert stats["router_stats"]["questions_count"] == 657

    print("✅ 7. OrchestratorV2: background tasks status OK")


def test_controller_init():
    """8. SelfologyController инициализируется без ошибок"""
    from selfology_controller import SelfologyController

    controller = SelfologyController()
    assert controller is not None
    assert controller.onboarding_orchestrator is not None

    print("✅ 8. SelfologyController: инициализация OK")


def main():
    print("=" * 60)
    print("🧪 INTEGRATION TEST — Selfology Full Pipeline")
    print("=" * 60)

    passed = 0
    failed = 0
    errors = []

    tests = [
        ("UnifiedQuestionEngine", lambda: test_unified_engine()),
        ("ClusterRouter", lambda: test_cluster_router()),
        ("AnalysisPipeline", lambda: test_analysis_pipeline()),
        ("ChatCoachService import", lambda: test_chat_coach_import()),
        ("OrchestratorV2", lambda: test_orchestrator_v2()),
        ("Controller init", lambda: test_controller_init()),
    ]

    engine = None

    for name, test_fn in tests:
        try:
            result = test_fn()
            if name == "UnifiedQuestionEngine":
                engine = result
            passed += 1
        except Exception as e:
            failed += 1
            errors.append((name, str(e)))
            print(f"❌ {name}: {e}")

    # Тесты зависящие от engine
    if engine:
        for name, test_fn in [
            ("Follow-up routing", lambda: test_follow_up_routing(engine)),
            ("Connections", lambda: test_connections(engine)),
        ]:
            try:
                test_fn()
                passed += 1
            except Exception as e:
                failed += 1
                errors.append((name, str(e)))
                print(f"❌ {name}: {e}")

    print(f"\n{'=' * 60}")
    print(f"📊 РЕЗУЛЬТАТ: {passed} passed, {failed} failed")
    if errors:
        print(f"\n❌ Ошибки:")
        for name, err in errors:
            print(f"  - {name}: {err}")
    print(f"{'=' * 60}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

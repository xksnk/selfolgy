# Test Coverage Map

Generated: 2026-02-22 | Project: selfology-bot

---

## CRITICAL FINDING: Tests Reference Deleted `systems/` Directory

The `systems/` directory was **deleted** from the codebase, but **10 test files** still import from it.
These tests are 100% broken and cannot run.

### Affected test files importing from `systems/`:

| Test File | Dead Import |
|-----------|-------------|
| `tests/unit/test_ai_router.py` | `systems.analysis.ai_router` |
| `tests/unit/test_profile_storage_service.py` | `systems.profile.profile_storage_service` |
| `tests/unit/test_session_management_service.py` | `systems.onboarding.session_management_service` |
| `tests/unit/test_trait_evolution_service.py` | `systems.profile.trait_evolution_service` |
| `tests/unit/test_question_selection_service.py` | `systems.onboarding.question_selection_service` |
| `tests/unit/test_telegram_gateway_service.py` | `systems.telegram.telegram_gateway_service` |
| `tests/e2e/test_onboarding_flow.py` | `systems.onboarding.*` |
| `tests/e2e/test_complete_user_journey.py` | `systems.onboarding.*`, `systems.analysis.*`, `systems.profile.*` |
| `tests/performance/profiling_tests.py` | `systems.analysis.*` |
| `tests/chaos/chaos_engineering_tests.py` | `systems.analysis.ai_router` |

### Also stale:

| Test File | Dead Import | Reason |
|-----------|-------------|--------|
| `tests/test_program_router.py` | `selfology_bot.services.onboarding.program_router` | File deleted (git status shows `D`) |

---

## Coverage Matrix

### A. Bot Handlers (BUSINESS-CRITICAL, user-facing)

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `selfology_bot/bot/handlers/onboarding.py` | 724 | none | **NONE** |
| `selfology_bot/bot/handlers/program.py` | 630 | `test_program_router.py` (STALE) | **STALE** |
| `selfology_bot/bot/handlers/menu_chat.py` | ~340 | none | **NONE** |
| `selfology_bot/bot/handlers/profile.py` | ~170 | none | **NONE** |
| `selfology_bot/bot/handlers/start.py` | ~50 | none | **NONE** |

### B. Onboarding Pipeline

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `selfology_bot/services/onboarding/orchestrator_v2.py` | ~350 | none (e2e tests are STALE) | **NONE** |
| `selfology_bot/services/onboarding/cluster_router.py` | 422 | `test_chat_mvp.py` (partial) | **PARTIAL** |
| `selfology_bot/services/onboarding/analysis_pipeline.py` | ~280 | none | **NONE** |
| `selfology_bot/services/onboarding/question_router.py` | ~280 | none | **NONE** |
| `selfology_bot/services/onboarding/fatigue_detector.py` | ~170 | none | **NONE** |
| `selfology_bot/services/onboarding/router_strategies.py` | ~270 | none | **NONE** |

### C. AI Coach (services/)

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `services/chat_coach.py` | 873 | `test_chat_mvp.py` (partial) | **PARTIAL** |
| `services/vector_service.py` | 796 | none | **NONE** |
| `services/user_profile_service.py` | 764 | none | **NONE** |
| `services/statistics_service.py` | 707 | none | **NONE** |
| `services/assessment_engine.py` | 580 | none | **NONE** |
| `services/message_analyzer.py` | ~230 | none | **NONE** |

### D. Coach Components

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `coach/components/deep_question_generator.py` | 414 | `test_phase2_3_integration.py` | **PARTIAL** |
| `coach/components/enhanced_ai_router.py` | ~250 | `test_phase2_3_integration.py` | **PARTIAL** |
| `coach/components/adaptive_communication_style.py` | ~200 | `test_phase2_3_integration.py` | **PARTIAL** |
| `coach/components/vector_storytelling.py` | ~250 | `test_phase2_3_integration.py` | **PARTIAL** |
| `coach/components/confidence_calculator.py` | ~180 | `test_phase2_3_integration.py` | **PARTIAL** |
| `coach/components/micro_interventions.py` | ~200 | `test_phase2_3_integration.py` | **PARTIAL** |

### E. Database Layer

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `selfology_bot/database/onboarding_dao.py` | 634 | none | **NONE** |
| `selfology_bot/database/digital_personality_dao.py` | 446 | none | **NONE** |
| `selfology_bot/database/user_dao.py` | ~310 | none | **NONE** |
| `selfology_bot/database/analysis_dao.py` | ~240 | none | **NONE** |
| `selfology_bot/database/context_stories_dao.py` | ~280 | none | **NONE** |
| `selfology_bot/database/service.py` | ~120 | none | **NONE** |

### F. Analysis Pipeline

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `selfology_bot/analysis/answer_analyzer.py` | 769 | none | **NONE** |
| `selfology_bot/analysis/embedding_creator.py` | 518 | none | **NONE** |
| `selfology_bot/analysis/ai_model_router.py` | 423 | none (unit/test_ai_router.py is STALE) | **NONE** |
| `selfology_bot/analysis/personality_extractor.py` | ~280 | none | **NONE** |
| `selfology_bot/analysis/personality_evolution.py` | ~300 | none | **NONE** |
| `selfology_bot/analysis/trait_extractor.py` | ~150 | none | **NONE** |

### G. Core Infrastructure

| Module | Lines | Test Files | Status |
|--------|-------|------------|--------|
| `core/circuit_breaker.py` | 412 | `tests/unit/test_circuit_breaker.py` | **TESTED** |
| `core/retry.py` | 451 | `tests/unit/test_retry.py` | **TESTED** |
| `core/event_bus.py` | 558 | `tests/integration/test_event_bus_with_outbox.py` | **TESTED** |
| `core/outbox_pattern.py` | 502 | `tests/integration/test_event_bus_with_outbox.py` | **TESTED** |
| `core/health_monitoring.py` | 938 | none | **NONE** |
| `core/log_aggregation.py` | 985 | none | **NONE** |
| `core/monitoring_orchestrator.py` | 438 | none | **NONE** |

### H. Working Tests (not stale)

| Test File | Lines | Tests | Status |
|-----------|-------|-------|--------|
| `tests/test_full_pipeline.py` | ~210 | 8 integration tests | **WORKING** |
| `tests/test_chat_mvp.py` | 416 | ChatMVP tests | **WORKING** |
| `tests/test_phase2_3_integration.py` | ~280 | Coach component tests | **WORKING** |
| `tests/unit/test_circuit_breaker.py` | 555 | Circuit breaker unit | **WORKING** |
| `tests/unit/test_retry.py` | 629 | Retry mechanism unit | **WORKING** |
| `tests/integration/test_event_bus_with_outbox.py` | ~350 | Event bus integration | **WORKING** |

---

## Summary

- **Total test files**: 17
- **Working tests**: 6
- **Stale tests** (import from deleted `systems/`): **11**
- **Production modules with 0 test coverage**: **~30**
- **Production modules with partial coverage**: ~8
- **Production modules fully tested**: 4 (all in `core/`)

---

## Priority Recommendations

### P0 — Delete Stale Tests (immediate)

These files cannot import, cannot run, and give false confidence:

1. `tests/unit/test_ai_router.py` (imports `systems.analysis.ai_router`)
2. `tests/unit/test_profile_storage_service.py` (imports `systems.profile.profile_storage_service`)
3. `tests/unit/test_session_management_service.py` (imports `systems.onboarding.session_management_service`)
4. `tests/unit/test_trait_evolution_service.py` (imports `systems.profile.trait_evolution_service`)
5. `tests/unit/test_question_selection_service.py` (imports `systems.onboarding.question_selection_service`)
6. `tests/unit/test_telegram_gateway_service.py` (imports `systems.telegram.telegram_gateway_service`)
7. `tests/e2e/test_onboarding_flow.py` (imports `systems.onboarding.*`)
8. `tests/e2e/test_complete_user_journey.py` (imports 6 `systems.*` modules)
9. `tests/performance/profiling_tests.py` (imports `systems.analysis.*`)
10. `tests/chaos/chaos_engineering_tests.py` (imports `systems.analysis.ai_router`)
11. `tests/test_program_router.py` (imports deleted `program_router.py`)

### P1 — Write Tests for Business-Critical Paths

1. **Onboarding flow** (`orchestrator_v2.py` + `cluster_router.py` + `analysis_pipeline.py`)
   - Strategy: Mock DB+Redis, test question selection logic and state transitions
   - Estimated: 200-300 lines of tests

2. **Answer analysis pipeline** (`answer_analyzer.py` + `embedding_creator.py`)
   - Strategy: Mock OpenAI API, test prompt construction and response parsing
   - Estimated: 150-200 lines of tests

3. **Chat coach** (`services/chat_coach.py`)
   - Strategy: Mock AI clients, test model routing decisions and personality integration
   - Estimated: 200 lines of tests

### P2 — Database Layer Tests

4. **OnboardingDAO** (18 generic catches, 634 lines, 0 tests)
   - Strategy: Test against real DB in Docker, verify SQL correctness
   - Estimated: 300 lines of tests

5. **UserDAO** (7 generic catches, ~310 lines, 0 tests)
   - Strategy: Same as OnboardingDAO, CRUD operations
   - Estimated: 150 lines of tests

### P3 — Nice to Have

6. Handler integration tests (mock Telegram API, test callback routing)
7. Coach component unit tests (replace test_phase2_3_integration with focused unit tests)
8. Vector service tests (mock Qdrant client)

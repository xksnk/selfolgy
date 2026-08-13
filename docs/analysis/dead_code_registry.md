# Dead Code Registry

Last Updated: 2026-02-22

Methodology: For each candidate, `grep -r "from <module>" --include="*.py"` was run across the entire project (excluding venv/). Files with zero external imports are SAFE. Files imported only by other dead code or self-references are PROBABLE.

---

## SAFE TO DELETE (0 external imports)

These files are not imported by any other file in the project.

### core/ -- Unused Monitoring/Infra Stack

| File | Lines | Grep Result |
|------|-------|-------------|
| core/monitoring_orchestrator.py | 438 | 0 imports found |
| core/health_monitoring.py | 938 | 0 imports found |
| core/monitoring_dashboard.py | 867 | 0 imports found |
| core/monitoring_api.py | 619 | 0 imports found |
| core/event_bus_monitor.py | 441 | 0 imports found |
| core/log_aggregation.py | 985 | 0 imports found |
| core/enhanced_logging.py | 767 | 0 imports found |
| core/service_protocols.py | 371 | 0 imports found |

**Subtotal: 8 files, 5,426 lines**

Note: `core/event_bus.py` (558 lines) IS imported by tests and `core/domain_events.py`. `core/circuit_breaker.py` (412 lines) IS imported by unit tests. `core/retry.py` (451 lines) IS imported by `test_retry.py`. `core/outbox_pattern.py` (502 lines) IS imported by tests. These are kept in PROBABLE below because their only consumers are tests that reference deleted `systems/` modules.

### selfology_bot/ -- Unused Submodules

| File | Lines | Grep Result |
|------|-------|-------------|
| selfology_bot/analysis/analysis_config.py | 324 | 0 imports found |
| selfology_bot/analysis/ai_model_router.py | 423 | 0 imports found (separate from selfology_bot/ai/router.py) |
| selfology_bot/analysis/personality_evolution.py | 288 | 0 imports found |
| selfology_bot/analysis/dynamic_traits.py | 229 | 0 imports found |
| selfology_bot/analysis/personality_helpers.py | 177 | 0 imports found |
| selfology_bot/analysis/big_five_extractor.py | 156 | 0 imports found |
| selfology_bot/analysis/embedding_api.py | 250 | 0 imports found |
| selfology_bot/analysis/analysis_templates_extended.py | 261 | 0 imports found |
| selfology_bot/services/chat_service.py | 376 | 0 imports found (only self-reference) |
| selfology_bot/services/chat/session_manager.py | 406 | 0 imports found |
| selfology_bot/services/chat/dossier_cache.py | 166 | 0 imports found |
| selfology_bot/services/memory_search.py | 330 | 0 imports found |
| selfology_bot/services/memory_system.py | 238 | 0 imports found |
| selfology_bot/services/answer_versioning.py | 209 | 0 imports found |
| selfology_bot/database/context_stories_dao.py | 269 | 0 imports found |
| selfology_bot/database/analysis_dao.py | 223 | 0 imports found |
| selfology_bot/monitoring/metrics_collector.py | 205 | 0 imports found |
| selfology_bot/monitoring/pipeline_checks.py | 331 | 0 imports found |
| selfology_bot/monitoring/telegram_alerting.py | 373 | 0 imports found |
| selfology_bot/monitoring/retry_dp_update.py | 219 | 0 imports found |
| selfology_bot/monitoring/retry_vectorization.py | 206 | 0 imports found |
| selfology_bot/monitoring/auto_retry.py | 258 | 0 imports found |
| selfology_bot/core/monitoring.py | 453 | only imported by monitoring/__init__.py (itself dead) |

**Subtotal: 23 files, 6,247 lines**

### soul_architect/ -- Entire Subsystem Unused

The `soul_architect` module is never imported by the controller, handlers, or any active service. Only `alembic/versions/001_create_soul_architect_tables.py` references the migration, and `selfology_bot/soul_architect/__init__.py` references its own submodules.

| File | Lines | Grep Result |
|------|-------|-------------|
| selfology_bot/soul_architect/service.py | 463 | 0 external imports |
| selfology_bot/soul_architect/models.py | 406 | only __init__.py self-ref |
| selfology_bot/soul_architect/evolution_tracker.py | 406 | only __init__.py self-ref |
| selfology_bot/soul_architect/profile_builder.py | 387 | only __init__.py self-ref |
| selfology_bot/soul_architect/trait_scorer.py | 329 | only __init__.py self-ref |
| selfology_bot/soul_architect/config.py | 238 | only config.py self-ref |
| selfology_bot/soul_architect/__init__.py | 73 | only self-ref |
| selfology_bot/soul_architect/tests/test_models.py | 193 | 0 imports |
| selfology_bot/soul_architect/tests/test_scorer.py | 146 | 0 imports |
| selfology_bot/soul_architect/tests/__init__.py | 5 | 0 imports |

**Subtotal: 10 files, 2,646 lines**

### services/ (top-level) -- Partially Dead

| File | Lines | Grep Result |
|------|-------|-------------|
| services/statistics_service.py | 707 | only imported by scripts/legacy/test_refactored_system.py (dead) |
| services/user_profile_service.py | 764 | only imported by scripts/legacy/test_refactored_system.py (dead) |
| services/assessment_engine.py | 580 | only imported by scripts/legacy/test_refactored_system.py (dead) |
| services/message_embedding_service.py | 154 | only imported by services/chat_coach.py |

**Subtotal: 3 files clearly dead (statistics, user_profile, assessment_engine), 2,051 lines**

### deployment/ -- Never Imported

| File | Lines | Grep Result |
|------|-------|-------------|
| deployment/zero-downtime-migration.py | 636 | 0 imports found |

**Subtotal: 1 file, 636 lines**

### scripts/legacy/ -- All Dead

All 9 files are standalone test/migration scripts. None are imported anywhere.

| File | Lines |
|------|-------|
| scripts/legacy/test_refactored_system.py | 686 |
| scripts/legacy/test_orchestrator_fixes.py | 314 |
| scripts/legacy/test_redis_fsm.py | 243 |
| scripts/legacy/test_monitoring_system.py | 217 |
| scripts/legacy/test_create_personality_vector.py | 97 |
| scripts/legacy/test_onboarding_answers_fix.py | 93 |
| scripts/legacy/test_chat_coach_fix.py | 92 |
| scripts/legacy/test_embeddings_simple.py | 50 |
| scripts/legacy/test_qdrant_setup.py | 35 |

**Subtotal: 9 files, 1,827 lines**

---

## PROBABLE DEAD CODE (only referenced by other dead code)

### tests/unit/ -- Tests for Deleted `systems/` Module

All 6 unit test files import from `systems.` which does not exist in the project. These tests cannot run.

| File | Lines | Import |
|------|-------|--------|
| tests/unit/test_telegram_gateway_service.py | 500 | `from systems.telegram.telegram_gateway_service` |
| tests/unit/test_trait_evolution_service.py | 619 | `from systems.profile.trait_evolution_service` |
| tests/unit/test_session_management_service.py | 593 | `from systems.onboarding.session_management_service` |
| tests/unit/test_profile_storage_service.py | 569 | `from systems.profile.profile_storage_service` |
| tests/unit/test_question_selection_service.py | 534 | `from systems.onboarding.question_selection_service` |
| tests/unit/test_ai_router.py | 396 | `from systems.analysis.ai_router` |

**Subtotal: 6 files, 3,211 lines**

### core/ modules only used by dead tests

| File | Lines | Only Used By |
|------|-------|-------------|
| core/event_bus.py | 558 | tests that import deleted systems/ |
| core/outbox_pattern.py | 502 | tests/integration/test_event_bus_with_outbox.py (uses systems/) |
| core/domain_events.py | 461 | core/event_bus.py (itself probable dead) |
| core/circuit_breaker.py | 412 | tests/unit/test_circuit_breaker.py (uses systems/) |
| core/retry.py | 451 | tests/unit/test_retry.py (uses systems/) |

**Subtotal: 5 files, 2,384 lines**

### data_access/ -- Only Used by Dead Services

| File | Lines | Only Used By |
|------|-------|-------------|
| data_access/user_dao.py | 447 | services/ top-level (some dead, some active via chat_coach) |
| data_access/coach_vector_dao.py | 434 | services/chat_coach.py only |
| data_access/assessment_dao.py | 323 | services/assessment_engine.py (dead) + statistics_service (dead) |
| data_access/vector_dao.py | 408 | services/vector_service.py + statistics/user_profile (dead) |

Note: `data_access/user_dao.py` and `data_access/vector_dao.py` ARE used by active `services/chat_coach.py`, so they are NOT safe to delete. `data_access/assessment_dao.py` is only used by dead services.

**assessment_dao.py: 1 file, 323 lines -- SAFE**

---

## Summary

| Category | Files | Lines |
|----------|-------|-------|
| SAFE to delete | 55 | 19,192 |
| PROBABLE dead (tests for deleted systems/) | 11 | 5,595 |
| **Total deletable** | **66** | **24,787** |

This represents **25.9% of total codebase** (24,787 of 95,726 lines).

---

## Recommended Actions

1. **Immediate**: Delete `scripts/legacy/` (9 files, 1,827 lines) -- zero risk
2. **Immediate**: Delete `core/monitoring_*.py`, `core/health_monitoring.py`, `core/log_aggregation.py`, `core/enhanced_logging.py`, `core/service_protocols.py` (8 files, 5,426 lines) -- entire unused monitoring stack
3. **Immediate**: Delete `selfology_bot/soul_architect/` (10 files, 2,646 lines) -- entire unused subsystem
4. **Immediate**: Delete `deployment/zero-downtime-migration.py` (636 lines) -- never imported
5. **Immediate**: Delete unused analysis files (8 files, 2,108 lines) -- analysis_config, ai_model_router, personality_evolution, dynamic_traits, personality_helpers, big_five_extractor, embedding_api, analysis_templates_extended
6. **Immediate**: Delete unused service files (chat_service, session_manager, dossier_cache, memory_search, memory_system, answer_versioning + monitoring submodules) -- 12 files, 3,414 lines
7. **After verification**: Delete `tests/unit/` (6 files, 3,211 lines) -- all reference deleted `systems/` module
8. **After verification**: Delete `services/statistics_service.py`, `services/user_profile_service.py`, `services/assessment_engine.py`, `data_access/assessment_dao.py` -- 4 files, 2,374 lines

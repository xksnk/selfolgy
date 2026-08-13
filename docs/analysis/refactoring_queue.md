# Refactoring Queue

Generated: 2026-02-22 | Project: selfology-bot

---

## Overview

| Priority | Items | Lines Saved | Risk |
|----------|-------|-------------|------|
| **P0 Safety** (delete dead code) | 9 | ~6,800 | ZERO |
| **P1 Split** (oversized files) | 10 | 0 (restructure) | LOW |
| **P2 Exceptions** (fix catches) | 8 | 0 (quality) | LOW |
| **P3 Structure** (architectural) | 5 | ~500 | MEDIUM |

---

## P0 Safety — Zero-Risk Deletions

### RQ-001: Delete stale unit tests (systems/ imports)

- **Files**:
  - `tests/unit/test_ai_router.py` (534 lines)
  - `tests/unit/test_profile_storage_service.py` (569 lines)
  - `tests/unit/test_session_management_service.py` (593 lines)
  - `tests/unit/test_trait_evolution_service.py` (619 lines)
  - `tests/unit/test_question_selection_service.py` (534 lines)
  - `tests/unit/test_telegram_gateway_service.py` (500 lines)
- **Lines saved**: 3,349
- **Risk**: ZERO — all import from deleted `systems/` directory, cannot execute
- **Action**: `rm tests/unit/test_ai_router.py tests/unit/test_profile_storage_service.py tests/unit/test_session_management_service.py tests/unit/test_trait_evolution_service.py tests/unit/test_question_selection_service.py tests/unit/test_telegram_gateway_service.py`

### RQ-002: Delete stale e2e tests (systems/ imports)

- **Files**:
  - `tests/e2e/test_onboarding_flow.py` (473 lines)
  - `tests/e2e/test_complete_user_journey.py` (468 lines)
- **Lines saved**: 941
- **Risk**: ZERO — import from deleted `systems/` directory
- **Action**: `rm tests/e2e/test_onboarding_flow.py tests/e2e/test_complete_user_journey.py`

### RQ-003: Delete stale performance/chaos tests

- **Files**:
  - `tests/performance/profiling_tests.py` (680 lines)
  - `tests/chaos/chaos_engineering_tests.py` (678 lines)
- **Lines saved**: 1,358
- **Risk**: ZERO — import from deleted `systems/` directory
- **Action**: `rm tests/performance/profiling_tests.py tests/chaos/chaos_engineering_tests.py`

### RQ-004: Delete stale test_program_router.py

- **File**: `tests/test_program_router.py` (~350 lines)
- **Lines saved**: ~350
- **Risk**: ZERO — imports from deleted `selfology_bot/services/onboarding/program_router.py`
- **Action**: `rm tests/test_program_router.py`

### RQ-005: Delete legacy test scripts

- **Files**:
  - `scripts/legacy/test_refactored_system.py` (686 lines)
  - `scripts/legacy/test_monitoring_system.py` (~220 lines)
  - `scripts/legacy/test_orchestrator_fixes.py` (~280 lines)
  - `scripts/legacy/test_embeddings_simple.py` (~50 lines)
  - `scripts/legacy/test_chat_coach_fix.py` (~80 lines)
  - `scripts/legacy/test_redis_fsm.py` (~210 lines)
  - `scripts/legacy/test_onboarding_answers_fix.py` (~90 lines)
  - `scripts/legacy/test_create_personality_vector.py` (~100 lines)
  - `scripts/legacy/test_qdrant_setup.py` (~80 lines)
- **Lines saved**: ~1,796
- **Risk**: ZERO — in `legacy/` directory, explicitly obsolete
- **Action**: `rm -rf scripts/legacy/`

### RQ-006: Delete deleted-but-tracked orchestrator.py

- **File**: `selfology_bot/services/onboarding/orchestrator.py` (git status shows `D`)
- **Lines saved**: already deleted from disk
- **Risk**: ZERO
- **Action**: `git rm selfology_bot/services/onboarding/orchestrator.py`

### RQ-007: Delete deleted-but-tracked program_router.py

- **File**: `selfology_bot/services/onboarding/program_router.py` (git status shows `D`)
- **Lines saved**: already deleted from disk
- **Risk**: ZERO
- **Action**: `git rm selfology_bot/services/onboarding/program_router.py`

### RQ-008: Clean up .aux/.toc LaTeX artifacts

- **Files**: `products/book/latex/*.aux`, `products/book/latex/*.toc`
- **Risk**: ZERO — build artifacts
- **Action**: Add `*.aux`, `*.toc` to `.gitignore`, remove from tracking

### RQ-009: Verify and delete unused scripts in scripts/debug/

- **Candidates** (all >600 lines, debug-only):
  - `scripts/debug/workflow_optimizer.py` (1417 lines)
  - `scripts/debug/performance_profiler.py` (1217 lines)
  - `scripts/debug/production_guardian.py` (1146 lines)
  - `scripts/debug/integration_tester.py` (1057 lines)
  - `scripts/debug/question_core_validator.py` (976 lines)
  - `scripts/debug/chat_manager_debugger.py` (962 lines)
  - `scripts/debug/system_diagnostics.py` (638 lines)
  - `scripts/debug/onboarding_profiler.py` (700 lines)
  - `scripts/debug/ai_system_analyzer.py` (785 lines)
- **Lines saved**: ~8,898 (if all are unused)
- **Risk**: LOW — verify with `grep -r "import.*workflow_optimizer\|from.*workflow_optimizer" .` for each
- **Action**: Check if any are imported by production code. Delete those that are not.
- **Note**: These are massive files (each >600 lines) with 10-30 generic exception catches each. If still needed, they should be in a separate `tools/` repo, not polluting the main codebase.

---

## P1 Split — Oversized Files (>300 lines)

### RQ-010: Split selfology_controller.py (926 lines)

- **Current**: Main bot controller with handler registration, startup/shutdown, health API
- **Split plan**:
  - `selfology_controller.py` (300 lines) — startup, shutdown, handler registration
  - `selfology_bot/bot/health_api.py` (~150 lines) — health/metrics endpoints
  - `selfology_bot/bot/startup.py` (~200 lines) — DB/Redis/Qdrant initialization
  - `selfology_bot/bot/background_tasks.py` (~200 lines) — monitoring, cleanup tasks
- **Risk**: LOW — clear separation boundaries at class methods
- **Lines**: 926 -> 4 files, each under 300

### RQ-011: Split services/chat_coach.py (873 lines)

- **Current**: ChatCoachService with init, message handling, personality loading, response generation
- **Split plan**:
  - `services/chat_coach.py` (300 lines) — main service, dispatch
  - `services/chat_coach_personality.py` (~200 lines) — personality loading, dossier building
  - `services/chat_coach_response.py` (~250 lines) — response generation, model calls
  - `services/chat_coach_context.py` (~150 lines) — context assembly, vector search
- **Risk**: LOW — methods are already logically grouped
- **Lines**: 873 -> 4 files

### RQ-012: Split services/vector_service.py (796 lines)

- **Current**: VectorService handling all Qdrant CRUD operations
- **Split plan**:
  - `services/vector_service.py` (250 lines) — search operations
  - `services/vector_writer.py` (~250 lines) — create/update/delete operations
  - `services/vector_collections.py` (~200 lines) — collection management
- **Risk**: LOW
- **Lines**: 796 -> 3 files

### RQ-013: Split selfology_bot/analysis/answer_analyzer.py (769 lines)

- **Current**: AI-powered answer analysis with prompt construction and result parsing
- **Split plan**:
  - `selfology_bot/analysis/answer_analyzer.py` (250 lines) — main analysis flow
  - `selfology_bot/analysis/analysis_prompts.py` (~250 lines) — prompt templates and construction
  - `selfology_bot/analysis/analysis_parser.py` (~200 lines) — response parsing and validation
- **Risk**: LOW
- **Lines**: 769 -> 3 files

### RQ-014: Split services/user_profile_service.py (764 lines)

- **Current**: User profile aggregation from multiple sources
- **Split plan**:
  - `services/user_profile_service.py` (250 lines) — profile assembly/API
  - `services/profile_data_loader.py` (~250 lines) — DB queries and data loading
  - `services/profile_formatter.py` (~200 lines) — formatting for different outputs
- **Risk**: LOW
- **Lines**: 764 -> 3 files

### RQ-015: Split selfology_bot/bot/handlers/onboarding.py (724 lines)

- **Current**: All onboarding callbacks and command handlers
- **Split plan**:
  - `selfology_bot/bot/handlers/onboarding.py` (300 lines) — main flow handlers
  - `selfology_bot/bot/handlers/onboarding_modes.py` (~250 lines) — mode selection (auto/program/resume)
  - `selfology_bot/bot/handlers/onboarding_answers.py` (~200 lines) — answer processing callbacks
- **Risk**: LOW — handlers are independent functions
- **Lines**: 724 -> 3 files

### RQ-016: Split services/statistics_service.py (707 lines)

- **Current**: Statistics aggregation and reporting
- **Split plan**:
  - `services/statistics_service.py` (250 lines) — public API
  - `services/statistics_queries.py` (~250 lines) — SQL queries
  - `services/statistics_formatter.py` (~200 lines) — formatting
- **Risk**: LOW
- **Lines**: 707 -> 3 files

### RQ-017: Split selfology_bot/database/onboarding_dao.py (634 lines)

- **Current**: All onboarding SQL operations in one file
- **Split plan**:
  - `selfology_bot/database/onboarding_dao.py` (250 lines) — session CRUD
  - `selfology_bot/database/onboarding_progress_dao.py` (~200 lines) — progress tracking queries
  - `selfology_bot/database/onboarding_stats_dao.py` (~200 lines) — statistics queries
- **Risk**: LOW — methods are independent
- **Lines**: 634 -> 3 files

### RQ-018: Split selfology_bot/bot/handlers/program.py (630 lines)

- **Current**: Program selection and answer handling
- **Split plan**:
  - `selfology_bot/bot/handlers/program.py` (250 lines) — program selection
  - `selfology_bot/bot/handlers/program_answers.py` (~250 lines) — answer submission handlers
  - `selfology_bot/bot/handlers/program_display.py` (~150 lines) — program info display
- **Risk**: LOW
- **Lines**: 630 -> 3 files

### RQ-019: Split selfology_bot/analysis/embedding_creator.py (518 lines)

- **Current**: Embedding creation for answers and personality data
- **Split plan**:
  - `selfology_bot/analysis/embedding_creator.py` (250 lines) — main embedding flow
  - `selfology_bot/analysis/embedding_batch.py` (~200 lines) — batch operations and retries
- **Risk**: LOW
- **Lines**: 518 -> 2 files

---

## P2 Exceptions — Fix Generic Catches

### RQ-020: Fix bare `except:` in scripts/migrate.py:50

- **File**: `scripts/migrate.py`
- **Line**: 50
- **Current**: `except:` in migration rollback
- **Recommended**: `except Exception as e:` with logging
- **Risk**: LOW but high impact — data migration errors should never be swallowed
- **Steps**:
  1. Read `scripts/migrate.py` lines 45-55
  2. Replace `except:` with `except Exception as e: logger.error(f"Migration rollback error: {e}")`

### RQ-021: Fix bare `except:` in core/monitoring_orchestrator.py:436

- **File**: `core/monitoring_orchestrator.py`
- **Line**: 436
- **Current**: `except:` — fallback to sync metrics
- **Recommended**: `except Exception:`
- **Risk**: LOW
- **Steps**: Replace bare except with `except Exception:`

### RQ-022: Fix DAO layer exceptions (5 files, 37 catches)

- **Files**:
  - `selfology_bot/database/onboarding_dao.py` (18 catches)
  - `selfology_bot/database/user_dao.py` (7 catches)
  - `selfology_bot/database/analysis_dao.py` (6 catches)
  - `selfology_bot/database/context_stories_dao.py` (6 catches)
  - `selfology_bot/database/service.py` (3 catches)
- **Current**: `except Exception as e`
- **Recommended**: `except asyncpg.PostgresError as e` (+ `except asyncpg.InterfaceError` for connection issues)
- **Risk**: LOW — all are DB operations
- **Steps**:
  1. Add `import asyncpg` to each file
  2. Replace `except Exception as e` with `except (asyncpg.PostgresError, asyncpg.InterfaceError) as e`
  3. Keep the existing logging and return patterns

### RQ-023: Fix vector service exceptions (2 files, 16 catches)

- **Files**:
  - `services/vector_service.py` (7 catches)
  - `selfology_bot/analysis/embedding_creator.py` (9 catches)
- **Current**: `except Exception as e`
- **Recommended**: `except (qdrant_client.http.exceptions.UnexpectedResponse, ConnectionError) as e`
- **Risk**: LOW
- **Steps**:
  1. Import Qdrant exceptions
  2. Replace generic catches on Qdrant operations
  3. Keep `except Exception` as outer fallback only for init (graceful degradation)

### RQ-024: Fix AI client exceptions (4 files, ~10 catches)

- **Files**:
  - `selfology_bot/analysis/answer_analyzer.py` (3 catches)
  - `selfology_bot/analysis/personality_extractor.py` (2 catches)
  - `selfology_bot/analysis/ai_model_router.py` (1 catch)
  - `selfology_bot/ai/clients.py` (4 catches)
- **Current**: `except Exception as e`
- **Recommended**: `except openai.APIError as e` / `except anthropic.APIError as e`
- **Risk**: LOW
- **Steps**:
  1. Import `openai` and `anthropic` exception classes
  2. Replace on AI API call sites
  3. Keep generic catch only for unexpected errors

### RQ-025: Fix services/chat_coach.py exceptions (7 non-init catches)

- **File**: `services/chat_coach.py`
- **Lines**: 239, 317, 435, 469, 501, 510, 715
- **Current**: `except Exception as e` on mixed AI + DB operations
- **Recommended**: Split into specific catches per operation type
- **Risk**: LOW
- **Steps**:
  1. For AI calls: `except openai.APIError`
  2. For DB calls: `except asyncpg.PostgresError`
  3. For Qdrant: `except (ConnectionError, UnexpectedResponse)`
  4. Keep outer `except Exception` only at response generation boundary

### RQ-026: Fix services/user_profile_service.py (6 catches)

- **File**: `services/user_profile_service.py`
- **Current**: `except Exception as e` on DB reads
- **Recommended**: `except asyncpg.PostgresError as e`
- **Risk**: LOW

### RQ-027: Fix services/statistics_service.py (4 catches)

- **File**: `services/statistics_service.py`
- **Current**: `except Exception as e` on DB reads
- **Recommended**: `except asyncpg.PostgresError as e`
- **Risk**: LOW

---

## P3 Structure — Architectural Improvements

### RQ-030: Consolidate duplicate vector DAOs

- **Files**:
  - `data_access/vector_dao.py` (408 lines)
  - `selfology_bot/services/vector_service.py` (~200 lines with vector ops)
  - `services/vector_service.py` (796 lines)
- **Issue**: Three places handle Qdrant operations with overlapping functionality
- **Recommended**: Single `data_access/vector_dao.py` as the only Qdrant interface, services call it
- **Risk**: MEDIUM — need to trace all callers
- **Lines affected**: ~1,400
- **Steps**:
  1. Audit which methods are unique to each file
  2. Merge unique methods into `data_access/vector_dao.py`
  3. Update imports in all callers
  4. Delete redundant code from services

### RQ-031: Consolidate duplicate user DAOs

- **Files**:
  - `data_access/user_dao.py` (447 lines)
  - `selfology_bot/database/user_dao.py` (~310 lines)
- **Issue**: Two user DAO implementations with overlapping queries
- **Recommended**: Single canonical DAO
- **Risk**: MEDIUM — need to check which is used where
- **Steps**:
  1. Compare method signatures and SQL queries
  2. Keep one, migrate callers from the other
  3. Delete duplicate

### RQ-032: Move scripts/agile_debug/ to separate tooling repo

- **Files**: 6 files, ~6,200 lines total
  - `scripts/agile_debug/surgical_debugger.py` (1206 lines)
  - `scripts/agile_debug/system_feedback_collector.py` (1177 lines)
  - `scripts/agile_debug/debug_learning_engine.py` (1093 lines)
  - `scripts/agile_debug/refactoring_agent.py` (988 lines)
  - `scripts/agile_debug/question_approval_workflow.py` (945 lines)
  - `scripts/agile_debug/monitoring_integration.py` (806 lines)
- **Issue**: Debug tooling (6,200+ lines) pollutes the main repo. Each file is 3-4x over the 300-line limit.
- **Risk**: MEDIUM — verify nothing in production imports these
- **Steps**:
  1. `grep -r "agile_debug" selfology_bot/ services/ core/` to verify no production imports
  2. Move to `tools/` directory or separate repo
  3. Add to `.gitignore` if local-only tooling

### RQ-033: Consolidate core/ monitoring files

- **Files**:
  - `core/health_monitoring.py` (938 lines)
  - `core/monitoring_dashboard.py` (867 lines)
  - `core/monitoring_api.py` (619 lines)
  - `core/monitoring_orchestrator.py` (438 lines)
  - `core/log_aggregation.py` (985 lines)
  - `core/event_bus_monitor.py` (441 lines)
  - `core/enhanced_logging.py` (767 lines)
- **Issue**: 7 monitoring files totaling ~5,055 lines. Most are not imported by production bot code.
- **Risk**: MEDIUM — verify usage first
- **Steps**:
  1. Check which are imported by `selfology_controller.py` or `selfology_bot/`
  2. Keep only those actively used
  3. Archive the rest to `tools/monitoring/`

### RQ-034: Clean up core/ unused infrastructure

- **Files to verify**:
  - `core/service_protocols.py` (~230 lines)
  - `core/domain_events.py` (461 lines)
  - `core/outbox_pattern.py` (502 lines)
  - `core/event_bus.py` (558 lines)
- **Issue**: Event-driven infrastructure was built but the bot uses direct calls. These may be unused.
- **Risk**: MEDIUM — check if any production code imports them
- **Steps**:
  1. `grep -r "from core.event_bus\|from core.outbox_pattern\|from core.domain_events" selfology_bot/ services/`
  2. If no production imports, move to `archive/` or delete
  3. Keep `core/circuit_breaker.py` and `core/retry.py` (tested and likely used)

---

## Execution Order

Recommended order for minimal risk:

1. **RQ-001 to RQ-004** (delete stale tests) — 10 minutes, zero risk
2. **RQ-005** (delete legacy scripts) — 5 minutes, zero risk
3. **RQ-006, RQ-007** (git rm deleted files) — 2 minutes, zero risk
4. **RQ-020, RQ-021** (fix bare except) — 10 minutes, low risk
5. **RQ-022** (fix DAO exceptions) — 30 minutes, low risk
6. **RQ-010 to RQ-015** (split largest files) — 2-3 hours, low risk
7. **RQ-030, RQ-031** (consolidate duplicates) — 1-2 hours, medium risk
8. **RQ-032 to RQ-034** (structural cleanup) — requires usage audit first

---

## Metrics After Full Execution

| Metric | Before | After P0 | After All |
|--------|--------|----------|-----------|
| Total .py files | ~200 | ~180 | ~170 |
| Total lines | 95,726 | ~87,000 | ~75,000 |
| Files > 300 lines | ~75 | ~65 | ~20 |
| Files > 600 lines | ~40 | ~30 | 0 |
| Stale test files | 11 | 0 | 0 |
| Generic exception catches | ~716 | ~700 | ~600 |
| Bare `except:` | 30 | 28 | 0 |

# Codebase Census

Last Updated: 2026-02-22

## Summary Statistics

| Metric | Value |
|--------|-------|
| Total .py files | 290 |
| Total lines of code | 95,726 |
| Average file size | 330 lines |
| Median file size | ~220 lines (estimated) |
| Files <= 150 lines (OK) | 73 |
| Files 151-300 lines (WARN) | 88 |
| Files 301-600 lines (OVERSIZED) | 82 |
| Files 601+ lines (CRITICAL) | 47 |

---

## Files by Directory

### selfology_controller.py (root)

| File | Lines | Status |
|------|-------|--------|
| selfology_controller.py | 926 | CRITICAL |

**Subtotal: 1 file, 926 lines**

---

### core/ (16 files)

| File | Lines | Status |
|------|-------|--------|
| core/log_aggregation.py | 985 | CRITICAL |
| core/health_monitoring.py | 938 | CRITICAL |
| core/monitoring_dashboard.py | 867 | CRITICAL |
| core/enhanced_logging.py | 767 | CRITICAL |
| core/monitoring_api.py | 619 | CRITICAL |
| core/event_bus.py | 558 | OVERSIZED |
| core/outbox_pattern.py | 502 | OVERSIZED |
| core/domain_events.py | 461 | OVERSIZED |
| core/monitoring_orchestrator.py | 438 | OVERSIZED |
| core/event_bus_monitor.py | 441 | OVERSIZED |
| core/retry.py | 451 | OVERSIZED |
| core/circuit_breaker.py | 412 | OVERSIZED |
| core/service_protocols.py | 371 | OVERSIZED |
| core/logging.py | 175 | WARN |
| core/config.py | 132 | OK |
| core/__init__.py | 7 | OK |

**Subtotal: 16 files, 7,124 lines, avg 445**

---

### selfology_bot/bot/handlers/ (6 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/bot/handlers/onboarding.py | 724 | CRITICAL |
| selfology_bot/bot/handlers/program.py | 630 | CRITICAL |
| selfology_bot/bot/handlers/menu_chat.py | 350 | OVERSIZED |
| selfology_bot/bot/handlers/start.py | 212 | WARN |
| selfology_bot/bot/handlers/__init__.py | 0 | OK |

Plus parent files:

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/bot/states.py | 34 | OK |
| selfology_bot/bot/__init__.py | 7 | OK |

**Subtotal: 7 files, 1,957 lines, avg 280**

---

### selfology_bot/analysis/ (14 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/analysis/answer_analyzer.py | 769 | CRITICAL |
| selfology_bot/analysis/embedding_creator.py | 518 | OVERSIZED |
| selfology_bot/analysis/ai_model_router.py | 423 | OVERSIZED |
| selfology_bot/analysis/personality_extractor.py | 384 | OVERSIZED |
| selfology_bot/analysis/analysis_config.py | 324 | OVERSIZED |
| selfology_bot/analysis/trait_extractor.py | 294 | WARN |
| selfology_bot/analysis/analysis_templates.py | 290 | WARN |
| selfology_bot/analysis/personality_evolution.py | 288 | WARN |
| selfology_bot/analysis/analysis_templates_extended.py | 261 | WARN |
| selfology_bot/analysis/embedding_api.py | 250 | WARN |
| selfology_bot/analysis/dynamic_traits.py | 229 | WARN |
| selfology_bot/analysis/personality_helpers.py | 177 | WARN |
| selfology_bot/analysis/big_five_extractor.py | 156 | WARN |
| selfology_bot/analysis/__init__.py | 35 | OK |

**Subtotal: 14 files, 4,398 lines, avg 314**

---

### selfology_bot/services/ (7 top-level files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/services/personality_service.py | 366 | OVERSIZED |
| selfology_bot/services/vector_service.py | 379 | OVERSIZED |
| selfology_bot/services/chat_service.py | 376 | OVERSIZED |
| selfology_bot/services/memory_search.py | 330 | OVERSIZED |
| selfology_bot/services/memory_system.py | 238 | WARN |
| selfology_bot/services/answer_versioning.py | 209 | WARN |
| selfology_bot/services/user_service.py | 207 | WARN |

**Subtotal: 7 files, 2,105 lines, avg 301**

---

### selfology_bot/services/chat/ (9 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/services/chat/chat_mvp.py | 474 | OVERSIZED |
| selfology_bot/services/chat/dossier_validator.py | 435 | OVERSIZED |
| selfology_bot/services/chat/session_manager.py | 406 | OVERSIZED |
| selfology_bot/services/chat/dossier_builder.py | 371 | OVERSIZED |
| selfology_bot/services/chat/user_dossier_service.py | 229 | WARN |
| selfology_bot/services/chat/prompt_builder.py | 182 | WARN |
| selfology_bot/services/chat/dossier_cache.py | 166 | WARN |
| selfology_bot/services/chat/response_processor.py | 112 | OK |
| selfology_bot/services/chat/__init__.py | 40 | OK |

**Subtotal: 9 files, 2,415 lines, avg 268**

---

### selfology_bot/services/onboarding/ (13 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/services/onboarding/cluster_router.py | 422 | OVERSIZED |
| selfology_bot/services/onboarding/fatigue_detector.py | 404 | OVERSIZED |
| selfology_bot/services/onboarding/session_reporter.py | 391 | OVERSIZED |
| selfology_bot/services/onboarding/router_personalization.py | 387 | OVERSIZED |
| selfology_bot/services/onboarding/orchestrator_v2.py | 343 | OVERSIZED |
| selfology_bot/services/onboarding/analysis_pipeline.py | 277 | WARN |
| selfology_bot/services/onboarding/orchestrator_analysis.py | 271 | WARN |
| selfology_bot/services/onboarding/question_router.py | 267 | WARN |
| selfology_bot/services/onboarding/router_strategies.py | 255 | WARN |
| selfology_bot/services/onboarding/fatigue_responses.py | 193 | WARN |
| selfology_bot/services/onboarding/orchestrator_state.py | 145 | OK |
| selfology_bot/services/onboarding/report_formatter.py | 130 | OK |
| selfology_bot/services/onboarding/__init__.py | 12 | OK |

**Subtotal: 13 files, 3,497 lines, avg 269**

---

### selfology_bot/database/ (7 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/database/onboarding_dao.py | 634 | CRITICAL |
| selfology_bot/database/digital_personality_dao.py | 446 | OVERSIZED |
| selfology_bot/database/user_dao.py | 311 | OVERSIZED |
| selfology_bot/database/context_stories_dao.py | 269 | WARN |
| selfology_bot/database/analysis_dao.py | 223 | WARN |
| selfology_bot/database/service.py | 116 | OK |
| selfology_bot/database/__init__.py | 11 | OK |

**Subtotal: 7 files, 2,010 lines, avg 287**

---

### selfology_bot/monitoring/ (8 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/monitoring/telegram_alerting.py | 373 | OVERSIZED |
| selfology_bot/monitoring/onboarding_monitor.py | 364 | OVERSIZED |
| selfology_bot/monitoring/pipeline_checks.py | 331 | OVERSIZED |
| selfology_bot/monitoring/__init__.py | 296 | WARN |
| selfology_bot/monitoring/auto_retry.py | 258 | WARN |
| selfology_bot/monitoring/retry_dp_update.py | 219 | WARN |
| selfology_bot/monitoring/retry_vectorization.py | 206 | WARN |
| selfology_bot/monitoring/metrics_collector.py | 205 | WARN |

**Subtotal: 8 files, 2,252 lines, avg 282**

---

### selfology_bot/messages/ (6 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/messages/service.py | 306 | OVERSIZED |
| selfology_bot/messages/formatters.py | 293 | WARN |
| selfology_bot/messages/validators.py | 261 | WARN |
| selfology_bot/messages/human_names.py | 211 | WARN |
| selfology_bot/messages/constants.py | 140 | OK |
| selfology_bot/messages/__init__.py | 52 | OK |

**Subtotal: 6 files, 1,263 lines, avg 211**

---

### selfology_bot/soul_architect/ (10 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/soul_architect/service.py | 463 | OVERSIZED |
| selfology_bot/soul_architect/models.py | 406 | OVERSIZED |
| selfology_bot/soul_architect/evolution_tracker.py | 406 | OVERSIZED |
| selfology_bot/soul_architect/profile_builder.py | 387 | OVERSIZED |
| selfology_bot/soul_architect/trait_scorer.py | 329 | OVERSIZED |
| selfology_bot/soul_architect/config.py | 238 | WARN |
| selfology_bot/soul_architect/tests/test_models.py | 193 | WARN |
| selfology_bot/soul_architect/tests/test_scorer.py | 146 | OK |
| selfology_bot/soul_architect/__init__.py | 73 | OK |
| selfology_bot/soul_architect/tests/__init__.py | 5 | OK |

**Subtotal: 10 files, 2,646 lines, avg 265**

---

### selfology_bot/core/ (5 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/core/monitoring.py | 453 | OVERSIZED |
| selfology_bot/core/error_handling.py | 343 | OVERSIZED |
| selfology_bot/core/logging.py | 323 | OVERSIZED |
| selfology_bot/core/config.py | 52 | OK |
| selfology_bot/core/database.py | 29 | OK |

**Subtotal: 5 files, 1,200 lines, avg 240**

---

### selfology_bot/ai/ (2 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/ai/clients.py | 168 | WARN |
| selfology_bot/ai/router.py | 156 | WARN |

**Subtotal: 2 files, 324 lines, avg 162**

---

### selfology_bot/models/ (2 files)

| File | Lines | Status |
|------|-------|--------|
| selfology_bot/models/user.py | 91 | OK |
| selfology_bot/models/__init__.py | 2 | OK |

**Subtotal: 2 files, 93 lines, avg 47**

---

### services/ (top-level, 8 files)

| File | Lines | Status |
|------|-------|--------|
| services/chat_coach.py | 873 | CRITICAL |
| services/vector_service.py | 796 | CRITICAL |
| services/user_profile_service.py | 764 | CRITICAL |
| services/statistics_service.py | 707 | CRITICAL |
| services/assessment_engine.py | 580 | OVERSIZED |
| services/message_analyzer.py | 227 | WARN |
| services/message_embedding_service.py | 154 | WARN |
| services/__init__.py | 16 | OK |

**Subtotal: 8 files, 4,117 lines, avg 515**

---

### data_access/ (5 files)

| File | Lines | Status |
|------|-------|--------|
| data_access/user_dao.py | 447 | OVERSIZED |
| data_access/coach_vector_dao.py | 434 | OVERSIZED |
| data_access/assessment_dao.py | 323 | OVERSIZED |
| data_access/vector_dao.py | 408 | OVERSIZED |
| data_access/__init__.py | 8 | OK |

**Subtotal: 5 files, 1,620 lines, avg 324**

---

### coach/components/ (6 files)

| File | Lines | Status |
|------|-------|--------|
| coach/components/deep_question_generator.py | 414 | OVERSIZED |
| coach/components/confidence_calculator.py | 282 | WARN |
| coach/components/adaptive_communication_style.py | 247 | WARN |
| coach/components/vector_storytelling.py | 201 | WARN |
| coach/components/micro_interventions.py | 62 | OK |
| coach/components/enhanced_ai_router.py | 44 | OK |

**Subtotal: 6 files, 1,250 lines, avg 208**

---

### intelligent_question_core/ (8 files)

| File | Lines | Status |
|------|-------|--------|
| intelligent_question_core/metadata_generator.py | 469 | OVERSIZED |
| intelligent_question_core/api/master_api.py | 365 | OVERSIZED |
| intelligent_question_core/api/ai_model_router.py | 350 | OVERSIZED |
| intelligent_question_core/api/unified_engine.py | 272 | WARN |
| intelligent_question_core/api/core_api.py | 217 | WARN |
| intelligent_question_core/core/follow_up_router.py | 169 | WARN |
| intelligent_question_core/api/search_api_demo.py | 62 | OK |
| intelligent_question_core/api/__init__.py | 1 | OK |
| intelligent_question_core/core/__init__.py | 1 | OK |

**Subtotal: 9 files (incl. root __init__), 1,906 lines, avg 212**

---

### scripts/ (77 top-level files)

Top 10 largest scripts:

| File | Lines | Status |
|------|-------|--------|
| scripts/manual_question_review.py | 1,034 | CRITICAL |
| scripts/telegram_question_reviewer.py | 790 | CRITICAL |
| scripts/full_reanalysis.py | 428 | OVERSIZED |
| scripts/sync_questions_json_to_db.py | 417 | OVERSIZED |
| scripts/agile_debug_system.py | 416 | OVERSIZED |
| scripts/sequence_all_programs.py | 410 | OVERSIZED |
| scripts/log_viewer.py | 409 | OVERSIZED |
| scripts/create_digital_personality_vectors.py | 403 | OVERSIZED |
| scripts/export_programs_book.py | 401 | OVERSIZED |
| scripts/migrate_to_selfology_schema.py | 397 | OVERSIZED |

**Subtotal: 77 files, 17,474 lines, avg 227**

---

### scripts/debug/ (19 files)

| File | Lines | Status |
|------|-------|--------|
| scripts/debug/workflow_optimizer.py | 1,417 | CRITICAL |
| scripts/debug/performance_profiler.py | 1,217 | CRITICAL |
| scripts/debug/production_guardian.py | 1,146 | CRITICAL |
| scripts/debug/integration_tester.py | 1,057 | CRITICAL |
| scripts/debug/question_core_validator.py | 976 | CRITICAL |
| scripts/debug/chat_manager_debugger.py | 962 | CRITICAL |
| scripts/debug/system_diagnostics.py | 638 | CRITICAL |
| scripts/debug/onboarding_profiler.py | 700 | CRITICAL |
| scripts/debug/ai_system_analyzer.py | 785 | CRITICAL |
| scripts/debug/monitor_onboarding.py | 359 | OVERSIZED |
| scripts/debug/process_orphaned_answers.py | 270 | WARN |
| scripts/debug/reprocess_missing_vectors.py | 236 | WARN |
| scripts/debug/reprocess_vectors_simple.py | 220 | WARN |
| scripts/debug/process_single_answer.py | 153 | WARN |
| scripts/debug/diagnose_onboarding.py | 123 | OK |
| scripts/debug/debug_user_data.py | 72 | OK |
| scripts/debug/check_analysis.py | 40 | OK |
| scripts/debug/check_sessions.py | 38 | OK |
| scripts/debug/__init__.py | 3 | OK |

**Subtotal: 19 files, 8,412 lines, avg 443**

---

### scripts/agile_debug/ (7 files)

| File | Lines | Status |
|------|-------|--------|
| scripts/agile_debug/surgical_debugger.py | 1,206 | CRITICAL |
| scripts/agile_debug/system_feedback_collector.py | 1,177 | CRITICAL |
| scripts/agile_debug/debug_learning_engine.py | 1,093 | CRITICAL |
| scripts/agile_debug/refactoring_agent.py | 988 | CRITICAL |
| scripts/agile_debug/question_approval_workflow.py | 945 | CRITICAL |
| scripts/agile_debug/monitoring_integration.py | 806 | CRITICAL |
| scripts/agile_debug/__init__.py | 3 | OK |

**Subtotal: 7 files, 6,218 lines, avg 888**

---

### scripts/legacy/ (9 files)

| File | Lines | Status |
|------|-------|--------|
| scripts/legacy/test_refactored_system.py | 686 | CRITICAL |
| scripts/legacy/test_orchestrator_fixes.py | 314 | OVERSIZED |
| scripts/legacy/test_redis_fsm.py | 243 | WARN |
| scripts/legacy/test_monitoring_system.py | 217 | WARN |
| scripts/legacy/test_create_personality_vector.py | 97 | OK |
| scripts/legacy/test_onboarding_answers_fix.py | 93 | OK |
| scripts/legacy/test_chat_coach_fix.py | 92 | OK |
| scripts/legacy/test_embeddings_simple.py | 50 | OK |
| scripts/legacy/test_qdrant_setup.py | 35 | OK |

**Subtotal: 9 files, 1,827 lines, avg 203**

---

### tests/ (15 files total)

| File | Lines | Status |
|------|-------|--------|
| tests/performance/profiling_tests.py | 680 | CRITICAL |
| tests/chaos/chaos_engineering_tests.py | 678 | CRITICAL |
| tests/unit/test_retry.py | 629 | CRITICAL |
| tests/unit/test_trait_evolution_service.py | 619 | CRITICAL |
| tests/unit/test_session_management_service.py | 593 | OVERSIZED |
| tests/unit/test_profile_storage_service.py | 569 | OVERSIZED |
| tests/unit/test_circuit_breaker.py | 555 | OVERSIZED |
| tests/unit/test_question_selection_service.py | 534 | OVERSIZED |
| tests/unit/test_telegram_gateway_service.py | 500 | OVERSIZED |
| tests/e2e/test_onboarding_flow.py | 473 | OVERSIZED |
| tests/e2e/test_complete_user_journey.py | 468 | OVERSIZED |
| tests/test_chat_mvp.py | 416 | OVERSIZED |
| tests/integration/test_event_bus_with_outbox.py | 405 | OVERSIZED |
| tests/unit/test_ai_router.py | 396 | OVERSIZED |
| tests/test_phase2_3_integration.py | 279 | WARN |
| tests/test_program_router.py | 256 | WARN |
| tests/test_full_pipeline.py | 219 | WARN |

**Subtotal: 17 files, 7,269 lines, avg 428**

---

### products/book/ (14 .py files)

| File | Lines | Status |
|------|-------|--------|
| products/book/scripts/validate_questions.py | 795 | CRITICAL |
| products/book/latex/generate_book2.py | 723 | CRITICAL |
| products/book/scripts/translate_database.py | 737 | CRITICAL |
| products/book/scripts/generate_notion_templates.py | 687 | CRITICAL |
| products/book/latex/generate_book1.py | 591 | OVERSIZED |
| products/book/scripts/generate_books.py | 405 | OVERSIZED |
| products/book/scripts/merge_databases.py | 391 | OVERSIZED |
| products/book/latex/generate_test.py | 275 | WARN |
| products/book/scripts/sync_questions.py | 211 | WARN |
| products/book/scripts/rewrite_descriptions.py | 212 | WARN |
| products/book/scripts/add_watermark.py | 207 | WARN |
| products/book/scripts/update_notion_copyright.py | 167 | WARN |
| products/book/scripts/apply_all_changes.py | 103 | OK |
| products/book/scripts/update_notion_icons.py | 62 | OK |

**Subtotal: 14 files, 5,566 lines, avg 398**

---

### deployment/ (1 file)

| File | Lines | Status |
|------|-------|--------|
| deployment/zero-downtime-migration.py | 636 | CRITICAL |

**Subtotal: 1 file, 636 lines**

---

### alembic/ (8 files)

| File | Lines | Status |
|------|-------|--------|
| alembic/versions/008_complete_answer_counter_sync.py | 402 | OVERSIZED |
| alembic/versions/007_optimize_counter_triggers.py | 243 | WARN |
| alembic/versions/004_create_user_stats_table.py | 194 | WARN |
| alembic/versions/001_create_soul_architect_tables.py | 135 | OK |
| alembic/versions/003_add_global_answer_counter_trigger.py | 119 | OK |
| alembic/versions/002_create_event_outbox_table.py | 106 | OK |
| alembic/versions/006_digital_personality.py | 98 | OK |
| alembic/env.py | 66 | OK |

**Subtotal: 8 files, 1,363 lines, avg 170**

---

## Size Distribution

```
OK       (0-150):    ████████████████ 73 files  (25.2%)
WARN   (151-300):    ████████████████████ 88 files  (30.3%)
OVERSIZED (301-600): ██████████████████ 82 files  (28.3%)
CRITICAL   (601+):   ██████████████ 47 files  (16.2%)
```

---

## Top 20 Largest Files

| Rank | File | Lines | Status |
|------|------|-------|--------|
| 1 | scripts/debug/workflow_optimizer.py | 1,417 | CRITICAL |
| 2 | scripts/debug/performance_profiler.py | 1,217 | CRITICAL |
| 3 | scripts/agile_debug/surgical_debugger.py | 1,206 | CRITICAL |
| 4 | scripts/agile_debug/system_feedback_collector.py | 1,177 | CRITICAL |
| 5 | scripts/debug/production_guardian.py | 1,146 | CRITICAL |
| 6 | scripts/agile_debug/debug_learning_engine.py | 1,093 | CRITICAL |
| 7 | scripts/debug/integration_tester.py | 1,057 | CRITICAL |
| 8 | scripts/manual_question_review.py | 1,034 | CRITICAL |
| 9 | core/log_aggregation.py | 985 | CRITICAL |
| 10 | scripts/agile_debug/refactoring_agent.py | 988 | CRITICAL |
| 11 | scripts/debug/question_core_validator.py | 976 | CRITICAL |
| 12 | scripts/debug/chat_manager_debugger.py | 962 | CRITICAL |
| 13 | scripts/agile_debug/question_approval_workflow.py | 945 | CRITICAL |
| 14 | core/health_monitoring.py | 938 | CRITICAL |
| 15 | selfology_controller.py | 926 | CRITICAL |
| 16 | services/chat_coach.py | 873 | CRITICAL |
| 17 | core/monitoring_dashboard.py | 867 | CRITICAL |
| 18 | scripts/agile_debug/monitoring_integration.py | 806 | CRITICAL |
| 19 | services/vector_service.py | 796 | CRITICAL |
| 20 | products/book/scripts/validate_questions.py | 795 | CRITICAL |

---

## Key Observations

1. **129 files (44.5%) exceed the 300-line limit** defined in the project's atomic architecture rules
2. **scripts/debug/** and **scripts/agile_debug/** contain the largest files, averaging 443 and 888 lines respectively
3. **core/** module (intended for atomic components <= 150 lines) averages 445 lines per file -- the worst-offending core module
4. **services/** (top-level) averages 515 lines -- every file except `__init__.py` is CRITICAL or OVERSIZED
5. **tests/unit/** files all reference a deleted `systems/` directory -- they cannot pass

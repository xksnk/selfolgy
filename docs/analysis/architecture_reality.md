# Architecture: Planned vs Reality

> Generated: 2026-02-22 | Comparison of docs/architecture/ plans with actual codebase

---

## Planned vs Reality Comparison

The documentation in `docs/architecture/ARCHITECTURE.md` (dated 2025-10-01) describes
an **event-driven microservices architecture** with 8 independent services. The actual
codebase is a **monolithic Telegram bot** with modular internal structure.

| Planned (ARCHITECTURE.md) | Actually Exists | Status |
|---------------------------|-----------------|--------|
| Telegram Gateway Service (pure event-driven) | `selfology_controller.py` (927 lines, monolithic) | NOT IMPLEMENTED as service |
| Event Bus (Redis Streams) | `core/event_bus.py` exists but NOT used by bot | CODE EXISTS, UNUSED |
| Outbox Pattern (guaranteed delivery) | `core/outbox_pattern.py` exists but NOT used | CODE EXISTS, UNUSED |
| `systems/analysis/` (analysis worker) | `selfology_bot/services/onboarding/analysis_pipeline.py` | DIFFERENT LOCATION |
| `systems/profile/` (profile storage) | `selfology_bot/database/digital_personality_dao.py` | DIFFERENT LOCATION |
| `systems/onboarding/` (question selection) | `selfology_bot/services/onboarding/cluster_router.py` | DIFFERENT LOCATION |
| `systems/telegram/` (telegram gateway) | Does not exist | NOT IMPLEMENTED |
| `systems/coach/` (coaching service) | `services/chat_coach.py` | DIFFERENT LOCATION |
| Circuit Breaker pattern | `core/circuit_breaker.py` exists | CODE EXISTS, UNUSED by bot |
| Retry pattern | `core/retry.py` exists | CODE EXISTS, UNUSED by bot |
| Blue-Green deployment | No `deployment/` directory | NOT IMPLEMENTED |
| Prometheus + Grafana + Alertmanager | No monitoring infrastructure | NOT IMPLEMENTED |
| Domain events (23 types) | `core/domain_events.py` has event definitions | CODE EXISTS, UNUSED |
| `gateway/` directory | Does not exist | NOT IMPLEMENTED |
| `shared/` directory | Does not exist | NOT IMPLEMENTED |
| `systems/` directory | Does not exist | NOT IMPLEMENTED |

### Documentation vs Reality (PROJECT_STRUCTURE.md)

`docs/architecture/PROJECT_STRUCTURE.md` references path:
```
/home/ksnk/n8n-enterprise/projects/selfology/
```
Actual project is at:
```
/home/ksnk/microservices/critical/selfology-bot/
```
The documented structure describes a planned migration that was never executed.

---

## Actual Architecture (What Actually Runs)

```
selfology_controller.py (Layer 4: Entry Point, 927 lines)
  |
  |-- Inherits from 3 handler mixins:
  |     OnboardingHandlersMixin  (selfology_bot/bot/handlers/onboarding.py, ~725 lines)
  |     ProgramHandlersMixin     (selfology_bot/bot/handlers/program.py, ~600 lines)
  |     MenuChatHandlersMixin    (selfology_bot/bot/handlers/menu_chat.py, ~350 lines)
  |
  |-- Composes:
  |     OnboardingOrchestratorV2 (selfology_bot/services/onboarding/orchestrator_v2.py)
  |       |-- ClusterRouter      (cluster_router.py, reads JSON files)
  |       |-- AnalysisPipeline   (analysis_pipeline.py, lazy-init components)
  |       |     |-- AnswerAnalyzer      (selfology_bot/analysis/answer_analyzer.py)
  |       |     |-- PersonalityExtractor (selfology_bot/analysis/personality_extractor.py)
  |       |     |-- EmbeddingCreator    (selfology_bot/analysis/embedding_creator.py)
  |       |     |-- DigitalPersonalityDAO (selfology_bot/database/digital_personality_dao.py)
  |       |-- OrchestratorStateMixin  (orchestrator_state.py, DB operations)
  |       |-- OrchestratorAnalysisMixin (orchestrator_analysis.py, answer processing)
  |
  |     ChatCoachService (services/chat_coach.py, 873 lines)
  |       |-- UserDAO            (data_access/user_dao.py)
  |       |-- VectorDAO          (data_access/vector_dao.py)
  |       |-- CoachVectorDAO     (data_access/coach_vector_dao.py)
  |       |-- MessageEmbeddingService (services/message_embedding_service.py)
  |       |-- MessageAnalyzer    (services/message_analyzer.py)
  |       |-- EnhancedAIRouter   (coach/components/enhanced_ai_router.py)
  |       |-- AdaptiveCommunicationStyle (coach/components/adaptive_communication_style.py)
  |       |-- DeepQuestionGenerator (coach/components/deep_question_generator.py)
  |       |-- MicroInterventions (coach/components/micro_interventions.py)
  |       |-- ConfidenceCalculator (coach/components/confidence_calculator.py)
  |       |-- VectorStorytelling (coach/components/vector_storytelling.py)
  |       |-- ai_client_manager  (selfology_bot/ai/clients.py)
  |
  |     DatabaseService    (selfology_bot/database/service.py)
  |     UserDAO            (selfology_bot/database/user_dao.py)
  |     OnboardingDAO      (selfology_bot/database/onboarding_dao.py)
  |     MessageService     (selfology_bot/messages/)
  |     MonitoringSystem   (selfology_bot/monitoring/)
```

---

## Infrastructure: What is Running

### Active (used by bot in production)

| Service | Container/Process | Port | Used By |
|---------|------------------|------|---------|
| PostgreSQL | `selfology-postgres` | 5434 | All DB operations (selfology schema) |
| Redis | system Redis | 6379 (DB=1) | FSM state storage, instance locking |
| Qdrant | Qdrant container | 6333-6334 | Personality vectors, coach vectors |
| Bot process | `python selfology_controller.py` | N/A (polling) | Telegram long-polling |

### Available but NOT used by bot

| Service | Container | Port | Notes |
|---------|-----------|------|-------|
| n8n | n8n container | 5678 | Workflow automation, separate system |
| Chromadb | chromadb container | 8000 | Vector DB, NOT used (Qdrant is used instead) |
| Ollama | ollama | 11434 | Local LLM, NOT used (OpenAI/Anthropic are used) |

### Planned but NOT deployed

| Service | Status | Notes |
|---------|--------|-------|
| Redis Streams (event bus) | Code exists at `core/event_bus.py` | Never integrated |
| Prometheus | Not deployed | Monitoring uses custom `selfology_bot/monitoring/` |
| Grafana | Not deployed | No dashboards |
| Alertmanager | Not deployed | Alerts go via Telegram bot to admin |
| Blue-Green deployment | Not implemented | Single instance with hot reload |

---

## Startup Sequence

Traced from `run-local.sh` and `selfology_controller.py`:

```
1. run-local.sh
   [1a] Activate venv                    (line 33)
   [1b] pip install -r requirements.txt  (line 37)
   [1c] Load .env.development or .env    (lines 40-46)
   [1d] Override DATABASE_URL, REDIS_URL, QDRANT_URL for localhost  (lines 49-51)
   [1e] Start watchmedo auto-restart monitoring *.py files  (lines 62-67)
   [1f] Execute: python selfology_controller.py

2. selfology_controller.py
   [2a] load_dotenv()                    (line 30)
   [2b] Validate BOT_TOKEN, DB_PASSWORD  (lines 67-77)
   [2c] SelfologyController.__init__()   (line 917 -> line 102)
     [2c1] Create Bot(token)             (line 109)
     [2c2] Create RedisStorage           (lines 113-116)
     [2c3] Create Dispatcher             (line 116)
     [2c4] Create MessageService         (line 117)
     [2c5] Create OrchestratorV2         (line 131)
     [2c6] _register_handlers()          (line 141) -- 40+ handlers registered

3. controller.start_polling()            (line 523)
   [3a] Acquire Redis instance lock (SET NX)  (line 528)
   [3b] Start lock refresh task               (line 534)
   [3c] Setup signal handlers (SIGINT, SIGTERM) (line 537)
   [3d] Initialize DatabaseService            (lines 540-548)
   [3e] Create DAO objects (UserDAO, OnboardingDAO) (lines 556-557)
   [3f] Connect OrchestratorV2 to DB pool     (line 560)
     -> Initializes AnalysisPipeline          (orchestrator_v2.py:76)
     -> Lazy imports: AnswerAnalyzer, PersonalityExtractor, EmbeddingCreator
     -> Sets up Qdrant collections (graceful degradation)
   [3g] Initialize ChatCoachService           (line 564)
     -> Creates VectorDAO, CoachVectorDAO (graceful if Qdrant down)
     -> Creates 6 AI coach components
     -> Creates ai_client_manager
   [3h] Initialize Monitoring System          (lines 568-588)
   [3i] Create onboarding tables if needed    (line 591)
   [3j] Start monitoring as background task   (line 610)
   [3k] Start Telegram polling                (line 614)
   [3l] Wait for shutdown event               (line 617)

4. Graceful shutdown (controller.stop())     (line 637)
   [4a] Shutdown OrchestratorV2 background tasks (timeout 30s)  (line 652)
   [4b] Cancel monitoring task                (line 665)
   [4c] Cancel instance lock refresh          (line 673)
   [4d] Release Redis instance lock           (line 682)
   [4e] Close Redis client                    (line 686)
   [4f] Close Telegram bot session            (line 690)
   [4g] Close database connection pool        (line 694)
```

---

## Key Architectural Decisions (Planned vs Made)

### 1. Monolith instead of Microservices

**Planned**: 8 independent microservices communicating via Redis Streams events.
**Reality**: Single Python process with modular internal structure.
**Reason**: Single developer, single user initially. Microservices overhead not justified.
**Evidence**: `selfology_controller.py` imports directly from all packages; no HTTP/event boundaries between modules.

### 2. Direct calls instead of Event-Driven

**Planned**: All inter-service communication via domain events (`core/event_bus.py`).
**Reality**: Direct method calls between components (`self.chat_coach.process_message()`).
**Evidence**: `selfology_controller.py:257` calls `self.chat_coach.process_message()` directly, not via event publish.
The `core/event_bus.py` and `core/domain_events.py` files exist but are only imported by tests.

### 3. Polling instead of Webhooks

**Planned**: Telegram Gateway Service with webhook support (`selfology_bot/core/config.py:15` has `telegram_webhook_url`).
**Reality**: Long-polling via `dp.start_polling()` with watchmedo hot-reload.
**Evidence**: `run-local.sh:62-67` uses watchmedo; `selfology_controller.py:614` calls `dp.start_polling()`.

### 4. Two DAO layers coexist

**Planned**: Single data access layer.
**Reality**: Two parallel DAO systems:
- `selfology_bot/database/` (UserDAO, OnboardingDAO, DigitalPersonalityDAO) -- takes DatabaseService
- `data_access/` (UserDAO, VectorDAO, AssessmentDAO, CoachVectorDAO) -- takes asyncpg.Pool + core.config
**Evidence**: `selfology_controller.py:46` uses `selfology_bot.database`, while `services/chat_coach.py:18` uses `data_access.user_dao`.

### 5. Graceful degradation over hard dependencies

**Decided**: All Qdrant operations wrapped in try/except with fallback to no-vector mode.
**Evidence**: `services/chat_coach.py:121-128` -- VectorDAO init in try/except, sets to None on failure.
`selfology_bot/services/onboarding/analysis_pipeline.py:117-121` -- Qdrant setup failure disables vectors but pipeline continues.

### 6. Background analysis over synchronous

**Decided**: Answer analysis runs as `asyncio.create_task()`, user gets next question immediately.
**Evidence**: `orchestrator_v2.py` launches analysis in `_background_tasks` set; answer processing returns before AI analysis completes.

### 7. JSON files as question source instead of DB

**Decided**: Questions loaded from `selfology_unified_v3.json` (657 questions) into memory at startup.
**Evidence**: `cluster_router.py:58` loads from JSON file path; no DB query for questions.
Rebuild pipeline: `scripts/create_unified_v3.py` + `scripts/build_connections.py`.

---

## Dead Code / Stale References

| Item | Location | Issue |
|------|----------|-------|
| `systems/` directory | Referenced in 8 test files | Directory does not exist |
| `core/event_bus.py` | Imported only by tests | Not used in production flow |
| `core/outbox_pattern.py` | Imported only by tests | Not used in production flow |
| `core/circuit_breaker.py` | Imported only by tests | Not used in production flow |
| `core/domain_events.py` | Imported by event_bus.py and tests | Not used in production flow |
| `core/event_bus_monitor.py` | Standalone FastAPI app | Never started |
| `core/monitoring_api.py` | FastAPI monitoring API | Not started by controller |
| `core/monitoring_dashboard.py` | FastAPI dashboard | Not started by controller |
| `selfology_bot/services/chat_service.py` | Old chat service | Superseded by services/chat_coach.py |
| `selfology_bot/bot/handlers/profile.py` | Standalone router-based profile handler | Unused -- controller uses its own cmd_profile |
| `selfology_bot/bot/handlers/start.py` | Standalone router-based start handler | Unused -- controller uses its own cmd_start |
| `docs/architecture/ARCHITECTURE.md` | Event-driven microservices plan | Does not match reality |
| `docs/architecture/PROJECT_STRUCTURE.md` | References `/home/ksnk/n8n-enterprise/projects/selfology/` | Wrong project path |

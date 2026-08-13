# Dependency Map

> Generated: 2026-02-22 | Based on actual import analysis of all `.py` files

---

## Package-Level Dependency Graph

```
                        selfology_controller.py
                       /        |        |       \
                      v         v        v        v
        selfology_bot/    services/    coach/    selfology_bot/
        bot/handlers/     chat_coach   components  services/onboarding/
              |               |                        |
              v               v                        v
        selfology_bot/   data_access/           selfology_bot/
        messages/        + core/ (config,       analysis/
        + bot/states     logging)               + database/
              |               |
              v               v
        selfology_bot/   selfology_bot/
        database/        ai/ (clients, router)


     intelligent_question_core/   <-- used by: scripts/, services/assessment_engine
              |
              v
         (self-contained: core/follow_up_router)


     scripts/  -->  selfology_bot/ (analysis, database, services)
     tests/   -->  core/, systems/ (STALE: systems/ does not exist)
```

---

## Layered Architecture (Actual)

```
Layer 0 (No internal deps):
  coach/components/*.py          -- 6 pure components, only stdlib + logging
  selfology_bot/ai/router.py    -- AIModel enum, no project imports
  selfology_bot/bot/states.py   -- FSM state definitions only
  services/message_analyzer.py  -- stateless MessageAnalyzer class
  core/config.py                -- os + pathlib + dataclass only
  core/domain_events.py         -- pydantic models
  core/retry.py                 -- asyncio + functools
  core/circuit_breaker.py       -- asyncio + enum

Layer 1 (1 internal dep):
  core/logging.py               -- depends on core.config
  selfology_bot/ai/clients.py   -- depends on selfology_bot.core.config + ai.router
  selfology_bot/database/service.py      -- asyncpg only
  selfology_bot/database/user_dao.py     -- depends on database.service
  selfology_bot/database/onboarding_dao.py  -- depends on database.service
  data_access/user_dao.py       -- depends on core.config + core.logging
  data_access/vector_dao.py     -- depends on core.config + core.logging
  intelligent_question_core/core/follow_up_router.py  -- no project deps

Layer 2 (2-3 internal deps):
  selfology_bot/analysis/answer_analyzer.py   -- uses ai.clients
  selfology_bot/analysis/embedding_creator.py -- uses ai.clients + qdrant
  selfology_bot/messages/                     -- uses database.service (templates)
  selfology_bot/services/onboarding/cluster_router.py  -- reads JSON, no DB
  core/event_bus.py              -- depends on redis + core.domain_events
  services/message_embedding_service.py       -- openai only

Layer 3 (Composition):
  selfology_bot/services/onboarding/analysis_pipeline.py
    -- composes: answer_analyzer, personality_extractor, embedding_creator, digital_personality_dao
  services/chat_coach.py
    -- composes: data_access/*, coach/*, selfology_bot/ai/*, services/message_analyzer
  selfology_bot/services/onboarding/orchestrator_v2.py
    -- composes: cluster_router, analysis_pipeline, orchestrator_state, orchestrator_analysis

Layer 4 (Entry point):
  selfology_controller.py
    -- composes: selfology_bot/bot/handlers/*, services/chat_coach, orchestrator_v2, monitoring
  selfology_bot/bot/handlers/onboarding.py  -- uses controller's self.* via mixin
  selfology_bot/bot/handlers/program.py     -- uses controller's self.* via mixin
  selfology_bot/bot/handlers/menu_chat.py   -- uses controller's self.* via mixin
```

---

## High Fan-In Table (Most Imported Modules)

| Module | Imported By (N files) | Risk Level |
|--------|----------------------|------------|
| `core/config.py` (`get_config`) | 9 files (services/, data_access/) | HIGH -- change breaks all services |
| `core/logging.py` (`get_logger`, `LoggerMixin`) | 9 files (services/, data_access/) | HIGH -- logging interface change ripples |
| `selfology_bot/database/__init__.py` (DatabaseService, UserDAO, OnboardingDAO) | 25 files (controller, scripts, handlers) | HIGH -- DB layer is shared everywhere |
| `selfology_bot/bot/states.py` (OnboardingStates, ChatStates) | 4 files (controller + 3 handler mixins) | MEDIUM -- FSM state names |
| `selfology_bot/analysis/*.py` (AnswerAnalyzer, EmbeddingCreator) | 16 files (pipeline + scripts) | MEDIUM -- mostly scripts |
| `selfology_bot/ai/clients.py` (ai_client_manager) | 2 files (chat_coach, chat_service) | LOW -- narrow usage |
| `coach/components/*.py` (6 components) | 2 files (chat_coach, test_phase2_3) | LOW -- consumed only by chat_coach |
| `data_access/*.py` (UserDAO, VectorDAO) | 8 files (services/) | MEDIUM -- parallel DAO layer |
| `selfology_bot/messages/` | 2 files (controller, onboarding handler) | LOW -- presentation layer |
| `core/event_bus.py` | 6 files (tests only) | LOW -- not used in production bot flow |

---

## High Fan-Out Table (Most Importing Modules)

| Module | Imports (N packages) | Testability Concern |
|--------|---------------------|---------------------|
| `services/chat_coach.py` | 8 packages (data_access, core, coach, selfology_bot.ai, services.message_analyzer, services.message_embedding) | HIGH -- needs mocking of 8 deps |
| `selfology_controller.py` | 7 packages (selfology_bot.messages, database, services.onboarding, services.chat_coach, monitoring, bot.handlers, bot.states) | HIGH -- god-object controller |
| `selfology_bot/services/onboarding/analysis_pipeline.py` | 4 packages (analysis.answer_analyzer, analysis.personality_extractor, analysis.embedding_creator, database.digital_personality_dao) | MEDIUM -- lazy imports reduce coupling |
| `services/assessment_engine.py` | 4 packages (intelligent_question_core, data_access, core) | MEDIUM |
| `services/statistics_service.py` | 4 packages (data_access.user_dao, assessment_dao, vector_dao, core) | MEDIUM |

---

## Bidirectional Dependencies

### 1. `services/chat_coach.py` <-> `selfology_bot/ai/`

```
services/chat_coach.py:38  -->  from selfology_bot.ai.clients import ai_client_manager
services/chat_coach.py:39  -->  from selfology_bot.ai.router import AIModel
```

Direction: `services/` imports from `selfology_bot/`. No reverse import found.
**Status: One-way only (clean)**

### 2. Two Parallel DAO Layers

```
selfology_bot/database/user_dao.py   -- used by: controller, scripts, handlers
data_access/user_dao.py              -- used by: services/chat_coach, services/*
```

These are TWO SEPARATE UserDAO implementations that both access the same database.
- `selfology_bot/database/user_dao.py` takes `DatabaseService`
- `data_access/user_dao.py` takes `asyncpg.Pool` + uses `core.config`

**Status: Architectural debt -- should be unified into one DAO layer**

---

## Circular Dependency Warnings

### 1. Mixin Pattern Creates Implicit Cycles

The handler mixins (`OnboardingHandlersMixin`, `ProgramHandlersMixin`, `MenuChatHandlersMixin`)
access `self.onboarding_orchestrator`, `self.chat_coach`, `self.messages` etc. via `self`
at runtime. This works but creates tight implicit coupling:

```
selfology_controller.py  --imports-->  handlers/onboarding.py (mixin class)
handlers/onboarding.py   --runtime-->  selfology_controller.py (self.onboarding_orchestrator)
```

**Risk: Any new attribute on controller that a mixin expects can break silently.**

### 2. `analysis_pipeline.py` Uses Lazy Imports to Break Cycle

```python
# analysis_pipeline.py:99 -- lazy import inside initialize()
from selfology_bot.analysis.answer_analyzer import AnswerAnalyzer
from selfology_bot.analysis.personality_extractor import PersonalityExtractor
```

This avoids a circular import at module load time. The cycle would be:
`selfology_bot.services.onboarding` -> `selfology_bot.analysis` -> (potentially) -> `selfology_bot.database`

**Status: Managed via lazy imports (fragile but working)**

---

## Key Observations

1. **Two parallel service layers exist**: `services/` (top-level) and `selfology_bot/services/`.
   The controller uses both: `services/chat_coach.py` and `selfology_bot/services/onboarding/`.

2. **Two parallel DAO layers exist**: `data_access/` and `selfology_bot/database/`.
   Both connect to the same PostgreSQL schema but through different abstractions.

3. **`core/` package is split**: There is both `core/` (top-level, config + logging + event_bus)
   and `selfology_bot/core/` (pydantic settings). The top-level `core/` is used by `services/`,
   while `selfology_bot/core/` is used by `selfology_bot/ai/`.

4. **`coach/components/` is cleanly isolated**: All 6 AI components have zero internal
   dependencies (only stdlib + logging). They are consumed exclusively by `services/chat_coach.py`.

5. **`intelligent_question_core/` is semi-isolated**: Used by `scripts/`, `services/assessment_engine.py`,
   and `selfology_bot/services/onboarding/question_router.py`. Has its own internal structure.

6. **Tests reference non-existent `systems/` package**: Files like `tests/unit/test_ai_router.py`,
   `tests/e2e/test_onboarding_flow.py`, and `tests/chaos/chaos_engineering_tests.py` all import
   from `systems.*` which does not exist in the codebase. These tests are stale/broken.

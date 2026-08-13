# CLAUDE.md

## Cross-Project Context
- Архитектура и ADR: /home/ksnk/microservices/docs/ARCHITECTURE.md
- Контекст команда: `/context selfology` (из любой директории)

## Project Overview

**Selfology.me** — AI Psychology Coach Telegram Bot. Builds persistent digital personality model through 29 psychology programs (657 questions), provides personalized AI coaching conversations.

**Bot**: @SelfologyMeCoachBot | **Entry point**: `selfology_controller.py` | **Launch**: `./run-local.sh`

---

## Quick Start

```bash
cd /home/ksnk/microservices/critical/selfology-bot
./run-local.sh          # Activates venv, connects to Docker services, starts with hot reload
# Health: http://localhost:8001/health
# Stop: Ctrl+C or pkill -f selfology_controller.py
```

**Duplicate instance protection**: Redis lock prevents `terminated by other getUpdates` conflicts.

**Навигация по коду**: `/map` — быстрые карты для навигации; `docs/analysis/` — глубокий анализ для рефакторинга. Подробнее → [Codebase Maps & Analysis](#codebase-maps--analysis)

---

## Architecture

```
SelfologyController (selfology_controller.py)
  inherits: OnboardingHandlersMixin, ProgramHandlersMixin, MenuChatHandlersMixin
      |
      ├── Onboarding Flow
      │     OnboardingOrchestratorV2 → ClusterRouter → AnalysisPipeline → FatigueDetector
      │
      ├── AI Coach (services/chat_coach/)
      │     ChatCoachService → 6 components + grounded RU prompt:
      │       Enhanced AI Router, Adaptive Communication Style,
      │       Deep Question Generator, Micro Interventions,
      │       Confidence Calculator, Vector Storytelling
      │     Prompt: RU, ≤100 words, mood/stage/intensity-aware
      │     Chat msgs >50 chars → FULL AnalysisPipeline (background)
      │     Source tracking: each personality item has source + created_at
      │
      └── Infrastructure
            PostgreSQL (schema: selfology, port 5434)
            Redis (FSM DB=1, profile cache DB=1, port 6379)
            Qdrant (vectors, port 6333)
            OpenAI + Anthropic APIs (with prompt caching)
```

### Key Files

| File | Purpose |
|------|---------|
| `selfology_controller.py` | Main bot controller, handler registration |
| `selfology_bot/bot/handlers/onboarding.py` | Onboarding flow handlers |
| `selfology_bot/bot/handlers/program.py` | Program selection/answer handlers |
| `selfology_bot/bot/handlers/menu_chat.py` | Menu, profile, chat handlers |
| `selfology_bot/services/onboarding/orchestrator_v2.py` | Onboarding orchestrator |
| `selfology_bot/services/onboarding/cluster_router.py` | Question routing (unified_v3) |
| `services/chat_coach/service.py` | ChatCoachService orchestrator (6 AI components) |
| `services/chat_coach/prompts.py` | System prompt builder (static/dynamic split for caching) |
| `services/chat_coach/response_handler.py` | AI call, post-processing, deep questions |
| `services/chat_coach/memory.py` | UserContext loader (Redis cache → Qdrant → PG fallback) |
| `services/message_analyzer.py` | Message intent/emotion analysis |
| `selfology_bot/messages/templates/ru/` | All message templates (JSON) |

### Data Pipeline

- **Source of truth**: `selfology_programs_v2.json` (657 questions, 29 programs)
- **Enriched**: `selfology_unified_v3.json` (657Q + metadata + 1638 connections)
- **Rebuild**: `python scripts/create_unified_v3.py && python scripts/build_connections.py`
- **ClusterRouter** loads unified_v3 automatically (fallback to programs_v2)

---

## User Flow

```
/start → GDPR consent → Assessment intro → /onboarding (3 modes)
                                               ├── Auto (AI picks clusters)
                                               ├── Choose program (29 available)
                                               └── Resume unfinished clusters

Main menu (4 buttons):
  💬 Чат с AI-коучем  → ChatCoachService → personality-aware AI responses
  🧠 Знакомство       → Onboarding flow
  📊 Мой профиль      → User profile from DB
  🆘 Помощь           → Help text
```

---

## AI Routing

```
GPT-4o-mini (80%) — simple interactions        ~$0.15/1M tokens
GPT-4o      (15%) — emotional support, plans   ~$2.50/1M tokens
Claude Sonnet (5%) — crisis, deep psychology   ~$3.00/1M tokens
```

Enhanced Router selects model based on: psychological context, crisis detection, depth level.

**Prompt caching (CAG)**: System prompt split into `STATIC_SYSTEM_PROMPT` (~1078 tokens, cached) + dynamic user context. Anthropic: explicit `cache_control: {"type": "ephemeral"}` → 90% savings on cached tokens. OpenAI: automatic prefix caching → 50-75% savings. User profile cached in Redis (`profile_cache:{user_id}`, TTL 24h), invalidated by analysis pipeline.

**Prompt design**: Russian-language system prompt with grounded generation (must cite user profile data), ≤100 words limit, mood/stage/intensity context, forbidden filler phrases. See `services/chat_coach/prompts.py`.

**AI Core Reference**: Full documentation of all 7 AI call sites, 6 personality layers, model selection matrix, contracts, and roadmap → **[docs/ai-core.md](docs/ai-core.md)**

---

## Configuration

```bash
# Required .env variables:
BOT_TOKEN=            # Telegram bot token
DB_PASSWORD=          # PostgreSQL password
OPENAI_API_KEY=       # For GPT models + embeddings
ANTHROPIC_API_KEY=    # For Claude Sonnet

# Optional:
DEBUG_MESSAGES=false  # Set to "true" to show template IDs (dev only)
DB_HOST=localhost     # Default: localhost
DB_PORT=5434          # Default: 5434 (selfology-postgres container)
REDIS_FSM_HOST=localhost
REDIS_FSM_DB=1
```

**Admin ID**: `98005572` (hardcoded in controller and handlers)

---

## Database

- **Container**: selfology-postgres (port 5434)
- **Schema**: `selfology` (NOT public!)
- **Connect**: `docker exec -it selfology-postgres psql -U selfology_user -d selfology`
- **Init tables**: `python scripts/setup_database.py`

Key tables: `users`, `onboarding_sessions`, `user_answers_new`, `answer_analysis`, `questions_metadata`, `user_cluster_progress`

---

## Testing

```bash
source venv/bin/activate && python tests/test_full_pipeline.py  # 8 integration tests
```

---

## Critical Rules

- **NEVER** use `callback.message.from_user` for user ID — it's the BOT. Use `callback.from_user`
- **Schema**: All tables in `selfology` schema, NEVER `public`
- **Energy safety**: NEVER sequence HEAVY→HEAVY questions, always balance with HEALING
- **Qdrant**: All components MUST be wrapped in try/except (graceful degradation)
- **Big Five format**: Qdrant stores `{"openness": {"score": 0.5, "confidence": 0.2}}` (dict with nested score), code may expect float — use `_get_trait()` helper
- **Instance locking**: Redis SET NX prevents duplicate bot instances
- **Error messages**: Never show raw exceptions to users — use generic "Попробуйте позже"
- **Prompt return type**: `build_ai_system_prompt()` returns `dict {"static", "dynamic"}` — NOT a string
- **Chat analysis**: Chat messages >50 chars trigger FULL AnalysisPipeline in background (same as onboarding)
- **Source tracking**: All extracted personality items must have `source` ("chat"/"onboarding") and `created_at`
- **AI Core**: Before changing ANY AI component, read `docs/ai-core.md` — contracts, call sites, roadmap

---

## Infrastructure (DO NOT RECREATE)

Running in Docker on the same host:
- `selfology-postgres` (PostgreSQL) — port 5434
- Redis 7 — port 6379 (DB=1 for FSM)
- Qdrant — ports 6333-6334
- n8n, chromadb, ollama — available but not actively used by bot

---

## Codebase Maps & Analysis

Два уровня документации кода. Используй правильный инструмент:

### `/map` — Быстрая навигация (< 4K токенов)

Лёгкие карты в `.claude/maps/` для ежедневной работы:
- `/map` — статус свежести карт
- `/map structure` — что где лежит (слои, модули)
- `/map dependencies` — что сломается если изменить X
- `/map interfaces` — все точки входа (handlers, commands)
- `/map pipelines` — потоки данных (onboarding, chat, profile)
- `/map init` — создать карты с нуля
- `/map update` — обновить по git diff

### `docs/analysis/` — Глубокий анализ (10 файлов)

**Читать ПЕРЕД рефакторингом, удалением файлов или крупными изменениями.**

Навигация: [docs/analysis/INDEX.md](docs/analysis/INDEX.md)

| Задача | Файл |
|--------|------|
| Инвентаризация всех файлов с размерами | `docs/analysis/codebase_census.md` |
| Граф импортов, fan-in/fan-out, безопасно ли менять | `docs/analysis/dependency_map.md` |
| User flow прослежен через код (file:method) | `docs/analysis/data_flows.md` |
| Что безопасно удалить (~25K строк) | `docs/analysis/dead_code_registry.md` |
| Оценки здоровья модулей (A-F) | `docs/analysis/health_scorecard.md` |
| Покрытие тестами, приоритеты | `docs/analysis/test_coverage_map.md` |
| Очередь рефакторинга RQ-001..034 | `docs/analysis/refactoring_queue.md` |
| Аудит exception handling (~716 catches) | `docs/analysis/exception_handling_audit.md` |
| Planned vs Reality | `docs/analysis/architecture_reality.md` |

### Когда что использовать

| Ситуация | Инструмент |
|----------|-----------|
| "Где лежит X?", "Какие есть endpoints?" | `/map structure`, `/map interfaces` |
| "Что сломается если изменить файл Y?" | `/map dependencies` → `docs/analysis/dependency_map.md` |
| "Хочу отрефакторить модуль Z" | `docs/analysis/refactoring_queue.md` |
| "Можно ли удалить этот файл?" | `docs/analysis/dead_code_registry.md` |
| "Как проходит onboarding flow?" | `/map pipelines` → `docs/analysis/data_flows.md` |
| "Начало сессии, нужен контекст" | `/map` (статус) |

### Порядок рефакторинга
1. **P0**: Удалить мёртвый код (dead_code_registry) — 0 риска, ~25K строк
2. **P1**: Разделить файлы >600 строк (refactoring_queue RQ-010+)
3. **P2**: Исправить опасные catches (exception_handling_audit)
4. **P3**: Архитектурные улучшения (refactoring_queue RQ-030+)

### Ключевые метрики (Feb 2026)

| Метрика | Значение |
|---------|----------|
| Python файлов | 290 |
| Всего строк | 95,726 |
| Файлов > 300 строк | 129 (44.5%) |
| Мёртвый код | ~24,787 строк (25.9%) |
| Общая оценка | **D-** |

---

## Current Status (February 2026)

**Working features:**
- Onboarding: 3 modes, 29 programs, 657 questions, AI analysis pipeline
- AI Coach: 6 components, personality-aware, semantic search
- Profile: basic user data display
- GDPR: consent flow with DB storage
- Monitoring: admin alerts, auto-retry, pipeline checks

**Not implemented:**
- Payment/subscriptions (tier field exists, no enforcement)
- Notifications/reminders (no retention system)
- Multi-language (Russian only, PDF books in 3 languages)
- GDPR data export/deletion via bot commands
- Landing page (selfology.me)

---

## 🔗 Unified Knowledge Hub integration (ADR-003)

**Статус:** ✅ **MIGRATED Phase 5 (2026-04-22)** — 302 identity items, completeness 0.90.

Selfology остаётся SSOT для identity pipeline (onboarding + AI chat_coach +
DigitalPersonality analysis). Hub = **merged view** с данными coach/lang-v2/ghost.

### Что мигрировано
- `selfology.digital_personality(user_id=98005572)` 10 JSONB layers →
  `identity.user_profile` (merged с Hub bootstrap):
  - identity (2), interests (49), values (34), goals (78), barriers (71),
    skills (17), relationships (20), current_state (24), health (7)
- Raw objects сохранены в `{layer}.selfology_items`, короткие names в удобочитаемых
  полях: `values.core`, `goals.list`, `barriers.list`, `interests.list`, etc.
- completeness_score 0.90 → `identity.user_profile.completeness_score`

### external_user_ref (D15)
- provider=`selfology_telegram`, external_id="98005572"

### Команды
```bash
# Re-sync после онбординга/chat обновлений
HUB_PG_PASSWORD=... /home/ksnk/_shared/knowledge-hub/.venv/bin/python \
  /home/ksnk/_shared/migration-scripts/from_selfology.py

# --force — переписать даже уже synced слои (редко нужно)
... from_selfology.py --force

# Как выглядит в Hub
hub profile values      # merged values.core + selfology_items
hub profile goals       # 78 structured goal объектов
hub who-am-i            # completeness=0.90, все 10 слоёв filled
```

### Phase 7 (опционально): realtime sync onboarding answers

Сейчас `from_selfology.py` делает batch snapshot раз в N дней. Для realtime
пропушь event после `answer_analysis` pipeline:
```python
# selfology_bot/services/onboarding/analysis_pipeline.py после traits update
await publisher.publish(Event(
    event_type="identity.trait_changed",
    user_id=user_id,   # selfology telegram_id
    data={
        "trait_path": "values",  # layer name
        "old_value": {...}, "new_value": {...},
        "trigger": "selfology_answer",
    },
    service_name="selfology-bot",
))
```
Hub subscriber уже umеет обрабатывать `identity.trait_changed`
(`ingestion_service.handle_trait_change`).

### Важно для Selfology разработки

- **Shape:** Selfology `digital_personality.*` колонки хранят **array**
  объектов, не dict (F3 finding). Hub обёртывает: `layer = {"list": [names],
  "selfology_items": [full objects]}`. Migration 001 Hub declared dict —
  это decorated wrapper, ок.
- **user_id mapping:** Selfology использует telegram_id (98005572). Hub
  внутренний user_id=2 — resolve через `identity.external_user_ref`.
- **selfology-postgres:5434** доступна. Ранее был gap в audit — починено 2026-04-22.

### Документация
- `/home/ksnk/_shared/knowledge-hub/CLAUDE.md` — Hub main doc
- `/home/ksnk/docs/adr/ADR-003-unified-knowledge-hub.md`

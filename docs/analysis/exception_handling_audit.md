# Exception Handling Audit

Generated: 2026-02-22 | Project: selfology-bot

---

## Summary

| Metric | Count |
|--------|-------|
| **Total generic catches** (`except Exception` + bare `except:`) | ~716 |
| Files with generic catches | ~140 |
| **Bare `except:`** (most dangerous) | 30 |
| In production code (`selfology_bot/`, `services/`, `core/`) | ~180 |
| In scripts (`scripts/`) | ~470 |
| In tests (`tests/`) | ~10 |
| **JUSTIFIED** (graceful degradation, external APIs) | ~60 |
| **FIXABLE** (could use specific exception) | ~90 |
| **DANGEROUS** (bare except + pass, swallowed errors) | ~30 |

---

## Top-20 Files by Generic Catch Count

| # | File | Catches | Category |
|---|------|---------|----------|
| 1 | `scripts/agile_debug/surgical_debugger.py` | 31 | scripts/debug tool |
| 2 | `scripts/agile_debug/system_feedback_collector.py` | 27 | scripts/debug tool |
| 3 | `scripts/debug/integration_tester.py` | 24 | scripts/debug tool |
| 4 | `scripts/debug/production_guardian.py` | 23 | scripts/debug tool |
| 5 | `scripts/debug/workflow_optimizer.py` | 22 | scripts/debug tool |
| 6 | `scripts/agile_debug/debug_learning_engine.py` | 21 | scripts/debug tool |
| 7 | `scripts/agile_debug/monitoring_integration.py` | 20 | scripts/debug tool |
| 8 | `selfology_bot/database/onboarding_dao.py` | 18 | **PRODUCTION** |
| 9 | `scripts/debug/performance_profiler.py` | 17 | scripts/debug tool |
| 10 | `scripts/agile_debug/refactoring_agent.py` | 18 | scripts/debug tool |
| 11 | `scripts/agile_debug/question_approval_workflow.py` | 14 | scripts/debug tool |
| 12 | `core/health_monitoring.py` | 14 | infrastructure |
| 13 | `scripts/legacy/test_refactored_system.py` | 14 | legacy |
| 14 | `selfology_bot/bot/handlers/onboarding.py` | 12 | **PRODUCTION** |
| 15 | `scripts/debug/chat_manager_debugger.py` | 12 | scripts/debug tool |
| 16 | `core/monitoring_api.py` | 10 | infrastructure |
| 17 | `core/log_aggregation.py` | 10 | infrastructure |
| 18 | `scripts/legacy/test_monitoring_system.py` | 10 | legacy |
| 19 | `selfology_bot/bot/handlers/program.py` | 9 | **PRODUCTION** |
| 20 | `selfology_bot/analysis/embedding_creator.py` | 9 | **PRODUCTION** |

---

## DANGEROUS Catches (bare `except:` with `pass` or silent swallow)

These are the highest-risk patterns: errors are silently discarded.

| # | File:Line | Context | Risk |
|---|-----------|---------|------|
| 1 | `core/log_aggregation.py:811` | `except: pass` — queue full, skips log line | LOW (logging) |
| 2 | `core/monitoring_orchestrator.py:436` | `except:` — fallback to sync stats | MEDIUM |
| 3 | `scripts/health_check.py:59` | `except:` — in cleanup | LOW (script) |
| 4 | `scripts/monitor_dashboard.py:85` | `except:` — display fallback | LOW (script) |
| 5 | `scripts/log_viewer.py:177,237` | `except:` — log parsing | LOW (script) |
| 6 | `scripts/migrate.py:50` | `except:` — migration rollback | **HIGH** (data) |
| 7 | `scripts/setup.py:56` | `except:` — setup cleanup | MEDIUM |
| 8 | `scripts/check_qdrant_status.py:106` | `except:` — connection check | LOW (script) |
| 9 | `scripts/telegram_question_reviewer.py:424,746` | `except:` — UI fallback | LOW (script) |
| 10 | `scripts/extract_programs_questions.py:47` | `except:` — JSON parse | MEDIUM |
| 11 | `scripts/integrate_generated_questions.py:37` | `except:` — JSON parse | MEDIUM |
| 12-30 | Various `scripts/agile_debug/*` and `scripts/debug/*` | `except:` patterns | LOW (debug tools) |

**Key finding**: No bare `except:` in `selfology_bot/` or `services/` directories. All bare catches are in `scripts/` and `core/` infrastructure code.

---

## FIXABLE Catches in Production Code

These catch `Exception` but could use specific exception types.

### selfology_bot/database/ (DAO layer, 37 catches total)

| File | Line(s) | Current | Recommended | Notes |
|------|---------|---------|-------------|-------|
| `onboarding_dao.py` | 176,209,238,264,294,311,328,349,366,388,410,432,465,493,517,554,583,630 | `except Exception as e: logger + raise/return` | `except asyncpg.PostgresError` | All are SQL operations. Catch DB-specific errors. Half re-raise, half return None/False |
| `user_dao.py` | 58,113,159,187,203,235,310 | `except Exception as e` | `except asyncpg.PostgresError` | Same pattern as onboarding_dao |
| `analysis_dao.py` | 68,133,157,181,204,222 | `except Exception as e` | `except asyncpg.PostgresError` | Same pattern |
| `context_stories_dao.py` | 63,120,184,224,240,267 | `except Exception as e` | `except asyncpg.PostgresError` | Same pattern |
| `service.py` | 59,73,115 | `except Exception as e` | `except (asyncpg.PostgresError, OSError)` | Pool init + health check |

### selfology_bot/bot/handlers/ (handler layer, 28 catches total)

| File | Line(s) | Current | Recommended | Notes |
|------|---------|---------|-------------|-------|
| `onboarding.py` | 187,237,327,377,413,457,502,534,575,622,665,721 | `except Exception as e` + user-friendly msg | **JUSTIFIED** | Top-level handler catch — prevents bot crash. Correct pattern. |
| `program.py` | 89,130,179,208,277,401,488,556,627 | Same as above | **JUSTIFIED** | Same reasoning |
| `menu_chat.py` | 154,220,243,280,339 | Same as above | **JUSTIFIED** | Same reasoning |
| `profile.py` | 96,162 | Same as above | **JUSTIFIED** | Same reasoning |

### selfology_bot/analysis/ (analysis pipeline, 21 catches)

| File | Line(s) | Current | Recommended | Notes |
|------|---------|---------|-------------|-------|
| `embedding_creator.py` | 58,125,168,254,303,322,376,437,450 | `except Exception` | `except (openai.OpenAIError, qdrant_client.QdrantError)` | Mix of OpenAI API and Qdrant calls |
| `answer_analyzer.py` | 175,261,389 | `except Exception` | `except (openai.OpenAIError, json.JSONDecodeError)` | AI call + JSON parsing |
| `personality_evolution.py` | 78,127,180,219,286 | `except Exception` | `except asyncpg.PostgresError` | DB operations |
| `personality_extractor.py` | 104,246 | `except Exception` | `except (openai.OpenAIError, json.JSONDecodeError)` | AI extraction |
| `ai_model_router.py` | 89 | `except Exception` | `except (openai.OpenAIError, anthropic.APIError)` | Model routing |

### services/ (top-level services, 30 catches)

| File | Line(s) | Current | Recommended | Notes |
|------|---------|---------|-------------|-------|
| `chat_coach.py` | 125,134 | `except Exception` — init graceful | **JUSTIFIED** | Qdrant/embedding init with fallback |
| `chat_coach.py` | 239,317,435,469,501,510,715 | `except Exception` — response gen | Split: `except openai.OpenAIError` for AI, `except Exception` as outer | Partially fixable |
| `vector_service.py` | 84,124,158,200,248,291,317 | `except Exception` | `except qdrant_client.QdrantError` | All Qdrant operations |
| `user_profile_service.py` | 105,158,216,265,313,496 | `except Exception` | `except asyncpg.PostgresError` | DB operations |
| `statistics_service.py` | 144,208,304,392 | `except Exception` | `except asyncpg.PostgresError` | DB operations |

### core/ (infrastructure, 46 catches)

| File | Catches | Assessment |
|------|---------|------------|
| `health_monitoring.py` | 14 | **JUSTIFIED** — health checks must not crash |
| `monitoring_api.py` | 10 | **JUSTIFIED** — webhook/monitoring resilience |
| `monitoring_orchestrator.py` | 8 | MIXED — 7 justified, 1 bare `except:` fixable |
| `log_aggregation.py` | 10 | MIXED — logging should not crash app, but 1 bare `except: pass` |
| `event_bus.py` | 3 | **JUSTIFIED** — event handling resilience |
| `retry.py` | 3 | **JUSTIFIED** — retry mechanism by design catches all |
| `circuit_breaker.py` | 1 | **JUSTIFIED** — circuit breaker catches all by design |

---

## Before/After Fix Template

### For DAO layer (asyncpg):

```python
# BEFORE (current)
async def get_active_session(self, user_id: int):
    try:
        async with self.db.get_connection() as conn:
            row = await conn.fetchrow("SELECT ...")
            return dict(row) if row else None
    except Exception as e:
        logger.error(f"Error getting session: {e}")
        return None

# AFTER (recommended)
import asyncpg

async def get_active_session(self, user_id: int):
    try:
        async with self.db.get_connection() as conn:
            row = await conn.fetchrow("SELECT ...")
            return dict(row) if row else None
    except asyncpg.PostgresError as e:
        logger.error(f"DB error getting session: {e}")
        return None
    except asyncpg.InterfaceError as e:
        logger.error(f"DB connection error getting session: {e}")
        return None
```

### For Qdrant operations:

```python
# BEFORE
try:
    results = self.client.search(...)
except Exception as e:
    logger.warning(f"Qdrant error: {e}")
    return []

# AFTER
from qdrant_client.http.exceptions import UnexpectedResponse, ResponseHandlingException

try:
    results = self.client.search(...)
except (UnexpectedResponse, ResponseHandlingException, ConnectionError) as e:
    logger.warning(f"Qdrant error: {e}")
    return []
```

### For OpenAI API:

```python
# BEFORE
try:
    response = await client.chat.completions.create(...)
except Exception as e:
    logger.error(f"AI error: {e}")

# AFTER
import openai

try:
    response = await client.chat.completions.create(...)
except openai.APIConnectionError as e:
    logger.error(f"OpenAI connection error: {e}")
except openai.RateLimitError as e:
    logger.warning(f"OpenAI rate limit: {e}")
except openai.APIStatusError as e:
    logger.error(f"OpenAI API error {e.status_code}: {e}")
```

---

## Fix Priority Order

1. **Bare `except:` in `scripts/migrate.py:50`** — data migration must not swallow errors
2. **DAO layer** (37 catches) — replace with `asyncpg.PostgresError` across 5 files
3. **Qdrant operations** (`services/vector_service.py`, `embedding_creator.py`) — 16 catches
4. **OpenAI/Anthropic calls** (`answer_analyzer.py`, `ai_model_router.py`) — 8 catches
5. **Bare `except:` in `core/monitoring_orchestrator.py:436`** — should be `except Exception`
6. **Leave as-is**: Handler catches (justified), health monitoring (justified), retry/circuit breaker (by design)

"""
Beta Event Recorder — ядро системы бета-мониторинга.
Записывает ВСЕ события в PostgreSQL таблицу beta_events.
Уровень: Молекула (1 зависимость — asyncpg pool).

Включение: BETA_MONITORING=true в .env
"""

import asyncio
import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)

# ── Единая точка правды ──────────────────────────────────────
BETA_TABLE = "selfology.beta_events"
BETA_ENV_VAR = "BETA_MONITORING"
EVENT_TYPES = {"handler", "ai_call", "error", "state_change", "pipeline_step", "data_quality"}

# Имена шагов pipeline (единая точка правды для pipeline + report)
PIPELINE_STEPS = {
    0: "load_context",
    1: "ai_analysis",
    2: "save_analysis",
    3: "personality_update",
    4: "vector_creation",
    5: "cache_invalidation",
    99: "completed",
}


# ── Singleton ─────────────────────────────────────────────────
_recorder: Optional["BetaEventRecorder"] = None


class BetaEventRecorder:
    """Асинхронный writer событий в PostgreSQL. Fire-and-forget."""

    def __init__(self, db_pool):
        self.pool = db_pool
        self._active = False

    async def initialize(self) -> bool:
        """Проверяет что таблица beta_events существует. Возвращает True если ОК."""
        try:
            async with self.pool.acquire() as conn:
                await conn.fetchval(f"SELECT 1 FROM {BETA_TABLE} LIMIT 0")
            self._active = True
            logger.info(f"BetaEventRecorder: таблица {BETA_TABLE} найдена")
            return True
        except Exception as e:
            logger.warning(f"BetaEventRecorder: таблица {BETA_TABLE} не найдена: {e}")
            self._active = False
            return False

    def record(
        self,
        event_type: str,
        event_name: str,
        user_id: int = None,
        duration_ms: float = None,
        handler_type: str = None,
        fsm_state_before: str = None,
        fsm_state_after: str = None,
        ai_model: str = None,
        ai_tokens_input: int = None,
        ai_tokens_output: int = None,
        ai_tokens_cached: int = None,
        success: bool = True,
        error_category: str = None,
        error_message: str = None,
        metadata: dict = None,
    ):
        """Fire-and-forget запись события. Никогда не бросает исключений."""
        if not self._active:
            return
        asyncio.create_task(self._write_event(
            event_type, event_name, user_id, duration_ms,
            handler_type, fsm_state_before, fsm_state_after,
            ai_model, ai_tokens_input, ai_tokens_output, ai_tokens_cached,
            success, error_category, error_message, metadata,
        ))

    async def _write_event(
        self, event_type, event_name, user_id, duration_ms,
        handler_type, fsm_state_before, fsm_state_after,
        ai_model, ai_tokens_input, ai_tokens_output, ai_tokens_cached,
        success, error_category, error_message, metadata,
    ):
        """INSERT в beta_events. Graceful degradation — ошибка логируется, бот не ломается."""
        try:
            import json
            meta_json = json.dumps(metadata or {}, ensure_ascii=False, default=str)

            async with self.pool.acquire() as conn:
                await conn.execute(
                    f"""INSERT INTO {BETA_TABLE} (
                        user_id, event_type, event_name, duration_ms,
                        handler_type, fsm_state_before, fsm_state_after,
                        ai_model, ai_tokens_input, ai_tokens_output, ai_tokens_cached,
                        success, error_category, error_message, metadata
                    ) VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15::jsonb
                    )""",
                    user_id, event_type, event_name, duration_ms,
                    handler_type, fsm_state_before, fsm_state_after,
                    ai_model, ai_tokens_input, ai_tokens_output, ai_tokens_cached,
                    success, error_category,
                    (error_message or "")[:1000] if error_message else None,
                    meta_json,
                )
        except Exception as e:
            # Мониторинг НЕ должен ломать бота
            logger.debug(f"BetaEventRecorder write failed: {e}")


# ── Singleton management ──────────────────────────────────────

async def initialize_beta_recorder(db_pool) -> Optional[BetaEventRecorder]:
    """Инициализация singleton recorder. Возвращает None если таблица не существует."""
    global _recorder
    recorder = BetaEventRecorder(db_pool)
    if await recorder.initialize():
        _recorder = recorder
        return recorder
    return None


def get_beta_recorder() -> Optional[BetaEventRecorder]:
    """Получить глобальный recorder. None если мониторинг выключен."""
    return _recorder


# ── DRY-утилита для AI call sites ────────────────────────────

def record_ai_call(
    call_site: str,
    model: str,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cached: int = 0,
    duration_ms: float = 0,
    success: bool = True,
    error: str = None,
):
    """
    Fire-and-forget запись AI вызова. No-op если мониторинг выключен.
    Единая точка для ВСЕХ 7 AI call sites в проекте.
    """
    recorder = get_beta_recorder()
    if not recorder:
        return
    recorder.record(
        event_type="ai_call",
        event_name=call_site,
        ai_model=model,
        ai_tokens_input=tokens_in,
        ai_tokens_output=tokens_out,
        ai_tokens_cached=cached,
        duration_ms=duration_ms,
        success=success,
        error_message=error,
    )


# ── DRY-утилита для pipeline step tracking ───────────────────

def record_pipeline_step(
    run_id: str,
    step_number: int,
    step_name: str,
    user_id: int,
    duration_ms: float = 0,
    success: bool = True,
    error: str = None,
    metadata: dict = None,
):
    """
    Fire-and-forget запись шага pipeline. No-op если мониторинг выключен.
    run_id для корреляции всех шагов одного запуска.
    """
    recorder = get_beta_recorder()
    if not recorder:
        return
    step_meta = {"run_id": run_id, "step_number": step_number}
    if metadata:
        step_meta.update(metadata)
    recorder.record(
        event_type="pipeline_step",
        event_name=f"pipeline:{step_name}",
        user_id=user_id,
        duration_ms=duration_ms,
        success=success,
        error_message=error,
        metadata=step_meta,
    )


# ── DRY-утилита для data quality tracking ────────────────────

def record_data_quality(
    run_id: str,
    user_id: int,
    layers_filled: int = 0,
    layers_total: int = 10,
    big_five_clamped: int = 0,
    response_fixed: bool = False,
    extraction_empty: bool = False,
    metadata: dict = None,
):
    """
    Fire-and-forget запись метрик качества данных. No-op если мониторинг выключен.
    """
    recorder = get_beta_recorder()
    if not recorder:
        return
    quality_meta = {
        "run_id": run_id,
        "layers_filled": layers_filled,
        "layers_total": layers_total,
        "big_five_clamped": big_five_clamped,
        "response_fixed": response_fixed,
        "extraction_empty": extraction_empty,
    }
    if metadata:
        quality_meta.update(metadata)
    recorder.record(
        event_type="data_quality",
        event_name="pipeline_data_quality",
        user_id=user_id,
        metadata=quality_meta,
    )

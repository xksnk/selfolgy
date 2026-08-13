"""
AnalysisPipeline - Единый интерфейс для анализа ответов пользователей.

Инкапсулирует весь пайплайн:
1. AI анализ ответа (AnswerAnalyzer)
2. Извлечение данных личности (PersonalityExtractor)
3. Обновление цифрового профиля (DigitalPersonalityDAO)
4. Создание векторов (EmbeddingCreator)

Использование:
    pipeline = AnalysisPipeline(db_pool)
    await pipeline.initialize()
    result = await pipeline.process_answer(user_id, question_data, answer_text)
"""

import logging
import asyncio
import os
import time
import uuid
from typing import Dict, Any, Optional
from datetime import datetime

from selfology_bot.monitoring.beta_events import record_pipeline_step, record_data_quality
from dataclasses import dataclass
from contextlib import asynccontextmanager

import asyncpg

logger = logging.getLogger(__name__)


class PoolWrapper:
    """
    Wrapper для asyncpg.Pool с интерфейсом DatabaseService.

    DigitalPersonalityDAO ожидает объект с методом get_connection(),
    а у нас есть Pool. Этот wrapper делает их совместимыми.
    """

    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    @asynccontextmanager
    async def get_connection(self):
        """Получить соединение из пула (как в DatabaseService)"""
        async with self.pool.acquire() as connection:
            yield connection


@dataclass
class AnalysisResult:
    """Результат анализа ответа"""
    success: bool
    analysis_id: Optional[int] = None
    ai_analysis: Optional[Dict] = None
    personality_updated: bool = False
    vectors_created: bool = False
    processing_time_ms: int = 0
    error: Optional[str] = None


class AnalysisPipeline:
    """
    Единый пайплайн анализа ответов.

    Координирует:
    - AnswerAnalyzer: AI анализ (Big Five, эмоции, инсайты)
    - PersonalityExtractor: извлечение конкретных данных
    - DigitalPersonalityDAO: обновление профиля в PostgreSQL
    - EmbeddingCreator: векторы в Qdrant
    """

    def __init__(self, db_pool: asyncpg.Pool = None):
        """
        Инициализация пайплайна.

        Args:
            db_pool: Пул подключений к PostgreSQL
        """
        self.db_pool = db_pool
        self._initialized = False

        # Компоненты (инициализируются в initialize())
        self.answer_analyzer = None
        self.personality_extractor = None
        self.embedding_creator = None
        self.personality_dao = None
        self.analysis_dao = None

        logger.info("📊 AnalysisPipeline created (not initialized yet)")

    async def initialize(self) -> bool:
        """
        Инициализация всех компонентов.

        Returns:
            True если успешно, False при ошибке
        """
        if self._initialized:
            return True

        try:
            # Импортируем компоненты (lazy import для избежания циклических зависимостей)
            from selfology_bot.analysis.answer_analyzer import AnswerAnalyzer
            from selfology_bot.analysis.personality_extractor import PersonalityExtractor
            from selfology_bot.analysis.embedding_creator import EmbeddingCreator
            from selfology_bot.database.digital_personality_dao import DigitalPersonalityDAO

            # Инициализируем компоненты
            self.answer_analyzer = AnswerAnalyzer()
            self.personality_extractor = PersonalityExtractor()
            self.embedding_creator = EmbeddingCreator()

            # DAO требует объект с get_connection() - используем wrapper
            if self.db_pool:
                db_wrapper = PoolWrapper(self.db_pool)
                self.personality_dao = DigitalPersonalityDAO(db_wrapper)

                # Переиспользуем AnalysisDaoMixin для сохранения AI анализов (DRY)
                from selfology_bot.database.analysis_dao import AnalysisDaoMixin

                class _AnalysisDAO(AnalysisDaoMixin):
                    """Lightweight wrapper для Mixin без OnboardingDAO"""
                    def __init__(self, db_service):
                        self.db = db_service

                self.analysis_dao = _AnalysisDAO(db_wrapper)
            else:
                logger.warning("⚠️ No db_pool - personality updates will be skipped")

            # Инициализируем Qdrant коллекции (не блокирует pipeline)
            try:
                await self._setup_qdrant_collections()
            except Exception as e:
                logger.warning(f"⚠️ Qdrant setup failed, vectors disabled: {e}")
                self.embedding_creator = None

            self._initialized = True
            logger.info("✅ AnalysisPipeline initialized with all components")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to initialize AnalysisPipeline: {e}")
            return False

    async def _setup_qdrant_collections(self):
        """Создать Qdrant коллекции если не существуют"""
        if self.embedding_creator:
            try:
                await self.embedding_creator.setup_qdrant_collections()
                logger.info("✅ Qdrant collections ready")
            except Exception as e:
                logger.warning(f"⚠️ Qdrant setup warning: {e}")

    async def process_answer(
        self,
        user_id: int,
        question_data: Dict[str, Any],
        answer_text: str,
        answer_history: Optional[list] = None,
        answer_id: Optional[int] = None
    ) -> AnalysisResult:
        """
        Обработать ответ пользователя через полный пайплайн.

        Args:
            user_id: ID пользователя
            question_data: Данные вопроса (text, id, metadata)
            answer_text: Текст ответа
            answer_history: История предыдущих ответов (для контекста)

        Returns:
            AnalysisResult с результатами обработки
        """
        if not self._initialized:
            await self.initialize()

        start_time = datetime.now()
        result = AnalysisResult(success=False)
        run_id = str(uuid.uuid4())[:12]

        try:
            logger.info(f"🔬 Starting analysis pipeline for user {user_id} [run={run_id}]")

            # ═══════════════════════════════════════════════════════════════
            # ПОДГОТОВКА: Загрузка текущего профиля для контекстного анализа
            # ═══════════════════════════════════════════════════════════════

            _s = time.monotonic()
            user_context = self._build_user_context(user_id, answer_history)

            # Добавляем текущий Big Five в контекст (Фаза 2: grounding)
            if self.personality_dao:
                try:
                    existing = await self.personality_dao.get_personality(user_id)
                    if existing:
                        user_context["current_big_five"] = existing.get("personality_profile", {})
                        user_context["total_answers"] = existing.get("total_answers_analyzed", 0)
                        user_context["completeness_score"] = existing.get("completeness_score", 0)
                    record_pipeline_step(run_id, 0, "load_context", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         metadata={"has_existing": bool(existing)})
                except Exception as e:
                    record_pipeline_step(run_id, 0, "load_context", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         success=False, error=str(e)[:500])
                    logger.debug(f"Could not load existing personality for context: {e}")
            else:
                record_pipeline_step(run_id, 0, "load_context", user_id,
                                     metadata={"skipped": True, "reason": "personality_dao_none"})

            # ═══════════════════════════════════════════════════════════════
            # ЭТАП 1: AI Анализ ответа
            # ═══════════════════════════════════════════════════════════════

            _s = time.monotonic()
            ai_analysis = await self.answer_analyzer.analyze_answer(
                question_data=question_data,
                user_answer=answer_text,
                user_context=user_context
            )

            result.ai_analysis = ai_analysis
            _qm = ai_analysis.get("quality_metadata", {})
            record_pipeline_step(run_id, 1, "ai_analysis", user_id,
                                 duration_ms=(time.monotonic() - _s) * 1000,
                                 metadata={
                                     "model": ai_analysis.get("processing_metadata", {}).get("model_used"),
                                     "response_fixed": _qm.get("response_fixed", False),
                                 })
            logger.info(f"✅ AI analysis complete for user {user_id}")

            # ═══════════════════════════════════════════════════════════════
            # ЭТАП 1.5: Сохранение AI анализа в answer_analysis
            # (восстановленный шаг из старого orchestrator.py)
            # ═══════════════════════════════════════════════════════════════

            _s = time.monotonic()
            if answer_id and self.analysis_dao:
                try:
                    analysis_id = await self.analysis_dao.save_analysis_result(
                        answer_id, ai_analysis
                    )
                    result.analysis_id = analysis_id
                    record_pipeline_step(run_id, 2, "save_analysis", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         metadata={"analysis_id": analysis_id, "answer_id": answer_id})
                    logger.info(f"💾 Analysis saved: id={analysis_id} for answer {answer_id}")
                except Exception as e:
                    record_pipeline_step(run_id, 2, "save_analysis", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         success=False, error=str(e)[:500])
                    logger.warning(f"⚠️ Analysis save failed (non-blocking): {e}")
            else:
                record_pipeline_step(run_id, 2, "save_analysis", user_id,
                                     metadata={"skipped": True,
                                               "reason": "no_answer_id" if not answer_id else "no_analysis_dao"})

            # ═══════════════════════════════════════════════════════════════
            # ЭТАП 2: Извлечение и обновление цифровой личности
            # ═══════════════════════════════════════════════════════════════

            _s = time.monotonic()
            if self.personality_dao:
                try:
                    # Получаем существующий профиль
                    existing_personality = await self.personality_dao.get_personality(user_id)

                    # Извлекаем конкретные данные из ответа
                    extracted = await self.personality_extractor.extract_from_answer(
                        question_text=question_data.get("text", ""),
                        user_answer=answer_text,
                        question_metadata=question_data.get("block_metadata", {}),
                        existing_personality=existing_personality
                    )

                    # Считаем заполненные слои
                    _layers_filled = sum(1 for k, v in (extracted or {}).items()
                                         if isinstance(v, list) and len(v) > 0)
                    _extraction_empty = _layers_filled == 0

                    # Обновляем или создаём профиль
                    if existing_personality:
                        merged = self.personality_extractor.merge_extractions(
                            existing_personality,
                            extracted
                        )
                        await self.personality_dao.update_personality(user_id, merged, merge=True)
                        logger.info(f"🧬 Updated digital personality for user {user_id}")
                    else:
                        await self.personality_dao.create_personality(user_id, extracted)
                        logger.info(f"🧬 Created digital personality for user {user_id}")

                    result.personality_updated = True
                    record_pipeline_step(run_id, 3, "personality_update", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         metadata={"layers_filled": _layers_filled,
                                                   "is_new": not bool(existing_personality)})

                    # Data quality для этого run
                    _qm = ai_analysis.get("quality_metadata", {})
                    record_data_quality(
                        run_id, user_id,
                        layers_filled=_layers_filled,
                        big_five_clamped=_qm.get("big_five_clamped", 0),
                        response_fixed=_qm.get("response_fixed", False),
                        extraction_empty=_extraction_empty,
                    )

                except Exception as e:
                    record_pipeline_step(run_id, 3, "personality_update", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         success=False, error=str(e)[:500])
                    logger.error(f"❌ Personality update failed for user {user_id}: {e}")
            else:
                record_pipeline_step(run_id, 3, "personality_update", user_id,
                                     metadata={"skipped": True, "reason": "personality_dao_none"})

            # ═══════════════════════════════════════════════════════════════
            # ЭТАП 3: Создание векторов в Qdrant
            # ═══════════════════════════════════════════════════════════════

            _s = time.monotonic()
            if self.embedding_creator:
                try:
                    is_update = bool(answer_history and len(answer_history) > 0)

                    vector_success = await self.embedding_creator.create_personality_vector(
                        user_id=user_id,
                        analysis_result=ai_analysis,
                        is_update=is_update
                    )

                    result.vectors_created = vector_success
                    record_pipeline_step(run_id, 4, "vector_creation", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         success=vector_success,
                                         error="returned False" if not vector_success else None)
                    if vector_success:
                        logger.info(f"📊 Vectors created for user {user_id}")
                    else:
                        logger.warning(f"⚠️ Vector creation returned False for user {user_id}")

                except Exception as e:
                    record_pipeline_step(run_id, 4, "vector_creation", user_id,
                                         duration_ms=(time.monotonic() - _s) * 1000,
                                         success=False, error=str(e)[:500])
                    logger.error(f"❌ Vector creation failed for user {user_id}: {e}")
            else:
                record_pipeline_step(run_id, 4, "vector_creation", user_id,
                                     metadata={"skipped": True, "reason": "embedding_creator_none"})

            # ═══════════════════════════════════════════════════════════════
            # ЭТАП 4: Инвалидация кеша досье (Фаза 4: быстрое обновление)
            # ═══════════════════════════════════════════════════════════════

            _s = time.monotonic()
            try:
                import redis.asyncio as aioredis
                redis_host = os.environ.get("REDIS_FSM_HOST", "localhost")
                redis_port = int(os.environ.get("REDIS_FSM_PORT", "6379"))
                r = aioredis.Redis(host=redis_host, port=redis_port, db=1)
                await r.delete(f"dossier:{user_id}")
                await r.delete(f"profile_cache:{user_id}")
                await r.aclose()
                record_pipeline_step(run_id, 5, "cache_invalidation", user_id,
                                     duration_ms=(time.monotonic() - _s) * 1000)
                logger.info(f"🔄 Caches invalidated for user {user_id} (dossier + profile)")
            except Exception as e:
                record_pipeline_step(run_id, 5, "cache_invalidation", user_id,
                                     duration_ms=(time.monotonic() - _s) * 1000,
                                     success=False, error=str(e)[:500])
                logger.debug(f"Dossier invalidation skipped: {e}")

            # ═══════════════════════════════════════════════════════════════
            # ФИНАЛ: Подсчёт времени и результат
            # ═══════════════════════════════════════════════════════════════

            result.processing_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            result.success = True

            record_pipeline_step(run_id, 99, "completed", user_id,
                                 duration_ms=result.processing_time_ms,
                                 metadata={"answer_id": answer_id,
                                           "personality_updated": result.personality_updated,
                                           "vectors_created": result.vectors_created})

            logger.info(
                f"✅ Analysis pipeline completed for user {user_id} in {result.processing_time_ms}ms "
                f"(personality: {'✅' if result.personality_updated else '❌'}, "
                f"vectors: {'✅' if result.vectors_created else '❌'})"
            )

        except Exception as e:
            result.error = str(e)
            result.processing_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            record_pipeline_step(run_id, 99, "completed", user_id,
                                 duration_ms=result.processing_time_ms,
                                 success=False, error=str(e)[:500],
                                 metadata={"answer_id": answer_id})
            logger.error(f"❌ Analysis pipeline failed for user {user_id}: {e}", exc_info=True)

        return result

    def _build_user_context(
        self,
        user_id: int,
        answer_history: Optional[list] = None
    ) -> Dict[str, Any]:
        """Построить контекст пользователя для AI анализа"""
        return {
            "user_id": user_id,
            "answer_history": answer_history or [],
            "total_answers": len(answer_history) if answer_history else 0,
            "session_start": datetime.now().isoformat()
        }

    async def shutdown(self):
        """Graceful shutdown пайплайна"""
        logger.info("🛑 AnalysisPipeline shutting down")
        # Компоненты не требуют явного shutdown
        self._initialized = False

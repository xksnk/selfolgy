"""
OrchestratorAnalysisMixin - Обработка ответов и AI анализ.

Уровень: Организм (композиция pipeline + state)
Ответственность:
- Двухфазная обработка ответов (мгновенная + фоновая)
- Запуск AI анализа через AnalysisPipeline
- Управление фоновыми задачами
- Graceful shutdown
"""

import logging
import asyncio
from typing import Dict, List, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class OrchestratorAnalysisMixin:
    """
    Миксин для обработки ответов и AI анализа.

    Содержит:
    - process_answer: двухфазная обработка (мгновенная + фоновая)
    - Фоновый AI анализ через AnalysisPipeline
    - Управление историей ответов (контекст для AI)
    - Graceful shutdown с ожиданием фоновых задач
    """

    # =========================================================================
    # ОБРАБОТКА ОТВЕТОВ
    # =========================================================================

    async def process_answer(
        self,
        user_id: int,
        question_id: str,
        answer_text: str
    ) -> Dict[str, Any]:
        """
        Обработать ответ пользователя.

        Двухфазная обработка:
        1. МГНОВЕННО (<100ms): сохранение ответа, следующий вопрос
        2. ФОНОВО (2-10s): AI анализ, обновление профиля, векторы

        Args:
            user_id: ID пользователя
            question_id: ID вопроса
            answer_text: Текст ответа

        Returns:
            Dict со следующим вопросом или статусом завершения
        """
        logger.info(f"💬 Processing answer from user {user_id} for question {question_id}")

        # Получаем сессию
        session = self._sessions.get(user_id)
        if not session:
            return {"status": "error", "message": "Нет активной сессии"}

        cluster_id = session['cluster_id']
        current_question = session.get('current_question', {})

        # ═══════════════════════════════════════════════════════════════════════
        # ФАЗА 1: МГНОВЕННАЯ (<100ms)
        # ═══════════════════════════════════════════════════════════════════════

        # Сохраняем ответ в БД (answer_id нужен для связки с answer_analysis)
        answer_id = await self._save_answer(user_id, cluster_id, question_id, answer_text)

        # Обновляем прогресс кластера
        await self._increment_cluster_progress(user_id, cluster_id)

        # Добавляем в историю для контекста AI
        self._add_to_history(user_id, question_id, answer_text, current_question)

        # ═══════════════════════════════════════════════════════════════════════
        # ФАЗА 2: ФОНОВЫЙ AI АНАЛИЗ (запуск без ожидания)
        # ═══════════════════════════════════════════════════════════════════════

        if self._analysis_pipeline and self._pipeline_initialized:
            # Строим данные вопроса для анализа
            question_data = self._build_question_data(current_question)
            answer_history = self._answer_history.get(user_id, [])

            # Запускаем анализ в фоне (answer_id для сохранения в answer_analysis)
            task = asyncio.create_task(
                self._run_background_analysis(user_id, question_data, answer_text, answer_history, answer_id=answer_id)
            )
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)

        # ═══════════════════════════════════════════════════════════════════════
        # ВОЗВРАТ СЛЕДУЮЩЕГО ВОПРОСА
        # ═══════════════════════════════════════════════════════════════════════

        # Получаем отвеченные вопросы
        answered = await self._get_answered_questions_in_cluster(user_id, cluster_id)

        # Проверяем, завершён ли кластер
        if self.cluster_router.is_cluster_completed(cluster_id, answered):
            return await self._handle_cluster_completed(user_id, session)

        # Получаем следующий вопрос
        next_question = self.cluster_router.get_question_in_cluster(cluster_id, answered)

        if not next_question:
            return await self._handle_cluster_completed(user_id, session)

        # Обновляем сессию
        session['current_question'] = next_question

        cluster = self.cluster_router.get_cluster(cluster_id)

        return {
            "status": "next_question",
            "question": next_question,
            "progress": f"{len(answered)}/{len(cluster['questions'])}" if cluster else ""
        }

    # =========================================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ АНАЛИЗА
    # =========================================================================

    def _add_to_history(
        self,
        user_id: int,
        question_id: str,
        answer_text: str,
        question_data: Dict
    ):
        """Добавить ответ в историю для контекста AI"""
        if user_id not in self._answer_history:
            self._answer_history[user_id] = []

        self._answer_history[user_id].append({
            "question_id": question_id,
            "question_text": question_data.get("text", ""),
            "answer_text": answer_text,
            "timestamp": datetime.now().isoformat()
        })

        # Ограничиваем историю последними 20 ответами
        if len(self._answer_history[user_id]) > 20:
            self._answer_history[user_id] = self._answer_history[user_id][-20:]

    def _build_question_data(self, question: Dict) -> Dict[str, Any]:
        """Построить данные вопроса для AnalysisPipeline"""
        return {
            "id": question.get("id", ""),
            "text": question.get("text", ""),
            "cluster_name": question.get("cluster_name", ""),
            "program_name": question.get("program_name", ""),
            "block_metadata": question.get("block_metadata", {}),
            "position_in_cluster": question.get("position_in_block", 0),
            "total_in_cluster": question.get("total_in_cluster", 0),
            # Метаданные для AnswerAnalyzer (classification, psychology, processing_hints)
            "classification": question.get("classification", {}),
            "psychology": question.get("psychology", {}),
            "processing_hints": question.get("processing_hints", {})
        }

    async def _run_background_analysis(
        self,
        user_id: int,
        question_data: Dict,
        answer_text: str,
        answer_history: List[Dict],
        answer_id: int | None = None
    ):
        """Запустить фоновый AI анализ"""
        import time as _time
        _bg_start = _time.monotonic()
        try:
            result = await self._analysis_pipeline.process_answer(
                user_id=user_id,
                question_data=question_data,
                answer_text=answer_text,
                answer_history=answer_history,
                answer_id=answer_id
            )

            from selfology_bot.monitoring.beta_events import record_pipeline_step
            _dur = (_time.monotonic() - _bg_start) * 1000
            if result.success:
                record_pipeline_step("bg", 0, "background_task_completed", user_id,
                                     duration_ms=_dur,
                                     metadata={"answer_id": answer_id,
                                               "personality_updated": result.personality_updated,
                                               "vectors_created": result.vectors_created})
                logger.info(
                    f"✅ Background analysis completed for user {user_id}: "
                    f"personality={'✅' if result.personality_updated else '❌'}, "
                    f"vectors={'✅' if result.vectors_created else '❌'}, "
                    f"time={result.processing_time_ms}ms"
                )
            else:
                record_pipeline_step("bg", 0, "background_task_partial", user_id,
                                     duration_ms=_dur, success=False, error=result.error,
                                     metadata={"answer_id": answer_id})
                logger.warning(f"⚠️ Background analysis failed for user {user_id}: {result.error}")

        except asyncio.CancelledError:
            from selfology_bot.monitoring.beta_events import record_pipeline_step
            record_pipeline_step("bg", 0, "background_task_cancelled", user_id,
                                 duration_ms=(_time.monotonic() - _bg_start) * 1000)
            logger.info(f"🛑 Background analysis cancelled for user {user_id} (shutdown)")
            raise
        except Exception as e:
            from selfology_bot.monitoring.beta_events import record_pipeline_step
            record_pipeline_step("bg", 0, "background_task_error", user_id,
                                 duration_ms=(_time.monotonic() - _bg_start) * 1000,
                                 success=False, error=str(e)[:500])
            logger.error(f"❌ Background analysis error for user {user_id}: {e}")

    # =========================================================================
    # ФОНОВЫЕ ЗАДАЧИ И SHUTDOWN
    # =========================================================================

    def get_background_tasks_status(self) -> Dict[str, Any]:
        """Статус фоновых задач анализа (для admin debug)"""
        done = sum(1 for t in self._background_tasks if t.done() and not t.cancelled())
        cancelled = sum(1 for t in self._background_tasks if t.cancelled())
        failed = sum(1 for t in self._background_tasks if t.done() and not t.cancelled() and t.exception() is not None)
        active = sum(1 for t in self._background_tasks if not t.done())

        return {
            "total_tasks": len(self._background_tasks),
            "active_tasks": active,
            "completed_tasks": done - failed,
            "cancelled_tasks": cancelled,
            "failed_tasks": failed,
            "shutdown_initiated": False
        }

    async def shutdown(self, timeout: float = 30.0) -> Dict[str, Any]:
        """
        Graceful shutdown оркестратора.

        Args:
            timeout: Таймаут ожидания в секундах

        Returns:
            Статистика на момент остановки (формат совместим с контроллером)
        """
        import time
        start_time = time.time()

        tasks_completed = 0
        tasks_cancelled = 0

        # 1. Ждём завершения фоновых задач анализа
        if self._background_tasks:
            logger.info(f"🔬 Waiting for {len(self._background_tasks)} background analysis tasks...")

            # Даём задачам время завершиться
            done, pending = await asyncio.wait(
                self._background_tasks,
                timeout=timeout * 0.8  # 80% времени на ожидание
            )

            tasks_completed = len(done)

            # Отменяем незавершённые
            for task in pending:
                task.cancel()
                tasks_cancelled += 1

            # Ждём отмены
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

            logger.info(f"🔬 Background tasks: {tasks_completed} completed, {tasks_cancelled} cancelled")

        # 2. Останавливаем Analysis Pipeline
        if self._analysis_pipeline:
            await self._analysis_pipeline.shutdown()

        # 3. Очищаем сессии и историю
        sessions_count = len(self._sessions)
        self._sessions.clear()
        self._answer_history.clear()

        shutdown_time = time.time() - start_time

        logger.info(f"🛑 OnboardingOrchestratorV2 shutdown complete in {shutdown_time:.2f}s")

        # Формат совместимый с selfology_controller.py
        return {
            "status": "completed",
            "tasks_completed": tasks_completed + sessions_count,
            "tasks_cancelled": tasks_cancelled,
            "shutdown_time": shutdown_time
        }

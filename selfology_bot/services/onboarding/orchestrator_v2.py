"""
OnboardingOrchestrator v2 - Кластерная система онбординга с AI анализом.

Три режима:
1. SMART_AI - автоматический подбор кластеров
2. PROGRAM - пользователь выбирает программу
3. FINISH_CLUSTERS - завершить незаконченные кластеры

Архитектура:
- Источник вопросов: JSON (ClusterRouter)
- Хранение ответов: PostgreSQL (user_answers_v2)
- AI анализ: AnalysisPipeline (фоновая обработка)
- Векторы: Qdrant (personality_profiles, quick_match, personality_evolution)

Структура миксинов:
- OrchestratorStateMixin: работа с БД и сессиями
- OrchestratorAnalysisMixin: обработка ответов и AI анализ
"""

import logging
import asyncio
import asyncpg
from typing import Dict, List, Any, Optional, Set

from .cluster_router import ClusterRouter, OnboardingMode
from .analysis_pipeline import AnalysisPipeline
from .orchestrator_state import OrchestratorStateMixin
from .orchestrator_analysis import OrchestratorAnalysisMixin

logger = logging.getLogger(__name__)


class OnboardingOrchestratorV2(OrchestratorAnalysisMixin, OrchestratorStateMixin):
    """
    Оркестратор онбординга v2 с полным AI анализом.

    Ответственность:
    - Управление режимами онбординга (Smart AI / Program / Finish)
    - Координация между ClusterRouter и БД
    - Запуск AI анализа в фоне через AnalysisPipeline
    - Отслеживание прогресса пользователя
    """

    def __init__(self, db_pool: asyncpg.Pool = None):
        """
        Инициализация оркестратора.

        Args:
            db_pool: Пул подключений к PostgreSQL
        """
        self.db_pool = db_pool
        self.cluster_router = ClusterRouter()

        # Кеш активных сессий (для быстрого доступа)
        self._sessions: Dict[int, Dict] = {}

        # История ответов пользователей (для контекста AI)
        self._answer_history: Dict[int, List[Dict]] = {}

        # AI Analysis Pipeline
        self._analysis_pipeline: Optional[AnalysisPipeline] = None
        self._pipeline_initialized = False

        # Фоновые задачи анализа (для graceful shutdown)
        self._background_tasks: Set[asyncio.Task] = set()

        logger.info("🎯 OnboardingOrchestratorV2 initialized")

    async def set_db_pool(self, pool: asyncpg.Pool):
        """Установить пул БД и инициализировать Analysis Pipeline"""
        self.db_pool = pool

        # Инициализируем Analysis Pipeline
        if not self._pipeline_initialized:
            try:
                self._analysis_pipeline = AnalysisPipeline(pool)
                await self._analysis_pipeline.initialize()
                self._pipeline_initialized = True
                logger.info("🔬 AnalysisPipeline initialized")
            except Exception as e:
                logger.error(f"❌ Failed to initialize AnalysisPipeline: {e}")
                # Продолжаем работу без анализа

    # =========================================================================
    # ПОЛУЧЕНИЕ ДАННЫХ
    # =========================================================================

    def get_all_programs(self) -> List[Dict[str, Any]]:
        """Получить список всех программ"""
        return self.cluster_router.get_all_programs()

    def get_program(self, program_id: str) -> Optional[Dict[str, Any]]:
        """Получить информацию о программе"""
        return self.cluster_router.get_program(program_id)

    # =========================================================================
    # СТАРТ ОНБОРДИНГА
    # =========================================================================

    async def start_smart_mode(self, user_id: int) -> Dict[str, Any]:
        """
        Начать умный режим - AI выбирает кластеры.

        Returns:
            Dict с первым кластером и вопросом
        """
        logger.info(f"🎯 Starting SMART mode for user {user_id}")

        # Получаем пройденные кластеры
        completed = await self._get_completed_clusters(user_id)

        # Выбираем следующий кластер
        next_cluster = self.cluster_router.get_next_smart_cluster(completed)

        if not next_cluster:
            return {
                "status": "all_completed",
                "message": "Поздравляем! Вы прошли все кластеры."
            }

        # Начинаем кластер
        return await self._start_cluster(
            user_id=user_id,
            cluster_id=next_cluster['cluster_id'],
            mode=OnboardingMode.SMART_AI
        )

    async def start_program_mode(self, user_id: int, program_id: str) -> Dict[str, Any]:
        """
        Начать режим программы - пользователь выбрал конкретную программу.

        Args:
            user_id: ID пользователя
            program_id: ID выбранной программы

        Returns:
            Dict с первым кластером и вопросом
        """
        logger.info(f"📚 Starting PROGRAM mode for user {user_id}, program {program_id}")

        # Получаем первый кластер программы
        first_cluster = self.cluster_router.get_first_cluster_in_program(program_id)

        if not first_cluster:
            return {
                "status": "error",
                "message": "Программа не найдена или пуста"
            }

        # Начинаем кластер
        return await self._start_cluster(
            user_id=user_id,
            cluster_id=first_cluster['id'],
            mode=OnboardingMode.PROGRAM,
            program_id=program_id
        )

    async def get_unfinished_clusters(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Получить список незаконченных кластеров.

        Returns:
            Список незаконченных кластеров с информацией о прогрессе
        """
        if not self.db_pool:
            return []

        async with self.db_pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT cluster_id, program_id, questions_answered, total_questions, started_at
                FROM selfology.user_cluster_progress
                WHERE user_id = $1 AND status = 'in_progress' AND questions_answered > 0
                ORDER BY started_at DESC
            """, user_id)

        result = []
        for row in rows:
            cluster = self.cluster_router.get_cluster(row['cluster_id'])
            if cluster:
                result.append({
                    'cluster_id': row['cluster_id'],
                    'cluster_name': cluster['name'],
                    'program_name': cluster['program_name'],
                    'questions_answered': row['questions_answered'],
                    'total_questions': row['total_questions'],
                    'started_at': row['started_at']
                })

        return result

    async def continue_cluster(self, user_id: int, cluster_id: str) -> Dict[str, Any]:
        """
        Продолжить незаконченный кластер.

        Args:
            user_id: ID пользователя
            cluster_id: ID кластера для продолжения

        Returns:
            Dict со следующим вопросом
        """
        logger.info(f"▶️ Continuing cluster {cluster_id} for user {user_id}")

        # Получаем отвеченные вопросы в этом кластере
        answered = await self._get_answered_questions_in_cluster(user_id, cluster_id)

        # Получаем следующий вопрос
        next_question = self.cluster_router.get_question_in_cluster(cluster_id, answered)

        if not next_question:
            # Кластер уже завершён
            await self._complete_cluster(user_id, cluster_id)
            return {
                "status": "cluster_completed",
                "message": "Кластер уже завершён"
            }

        # Сохраняем в сессию
        self._sessions[user_id] = {
            'mode': OnboardingMode.FINISH_CLUSTERS,
            'cluster_id': cluster_id,
            'current_question': next_question
        }

        cluster = self.cluster_router.get_cluster(cluster_id)

        return {
            "status": "continue",
            "cluster_name": cluster['name'] if cluster else "",
            "program_name": cluster['program_name'] if cluster else "",
            "question": next_question,
            "progress": f"{len(answered)}/{len(cluster['questions'])}" if cluster else ""
        }

    # =========================================================================
    # ВНУТРЕННИЕ МЕТОДЫ
    # =========================================================================

    async def _start_cluster(
        self,
        user_id: int,
        cluster_id: str,
        mode: OnboardingMode,
        program_id: str = None
    ) -> Dict[str, Any]:
        """Начать новый кластер"""

        cluster = self.cluster_router.get_cluster(cluster_id)
        if not cluster:
            return {"status": "error", "message": "Кластер не найден"}

        # Создаём запись прогресса
        await self._create_cluster_progress(
            user_id=user_id,
            cluster_id=cluster_id,
            program_id=program_id or cluster['program_id'],
            total_questions=len(cluster['questions'])
        )

        # Получаем первый вопрос
        first_question = self.cluster_router.get_question_in_cluster(cluster_id, [])

        if not first_question:
            return {"status": "error", "message": "В кластере нет вопросов"}

        # Сохраняем сессию
        self._sessions[user_id] = {
            'mode': mode,
            'cluster_id': cluster_id,
            'program_id': program_id or cluster['program_id'],
            'current_question': first_question
        }

        return {
            "status": "started",
            "cluster_id": cluster_id,
            "cluster_name": cluster['name'],
            "program_name": cluster['program_name'],
            "total_questions": len(cluster['questions']),
            "question": first_question
        }

    async def _handle_cluster_completed(
        self,
        user_id: int,
        session: Dict
    ) -> Dict[str, Any]:
        """Обработать завершение кластера"""

        cluster_id = session['cluster_id']
        mode = session['mode']
        program_id = session.get('program_id')

        # Отмечаем кластер завершённым
        await self._complete_cluster(user_id, cluster_id)

        cluster = self.cluster_router.get_cluster(cluster_id)

        result = {
            "status": "cluster_completed",
            "cluster_name": cluster['name'] if cluster else "",
            "message": "🎉 Кластер завершён!"
        }

        # Определяем следующий шаг в зависимости от режима
        if mode == OnboardingMode.SMART_AI:
            # Умный режим - выбираем следующий кластер автоматически
            completed = await self._get_completed_clusters(user_id)
            next_cluster = self.cluster_router.get_next_smart_cluster(completed)

            if next_cluster:
                result["next_cluster"] = next_cluster
                result["has_next"] = True
            else:
                result["has_next"] = False
                result["message"] = "🎉 Поздравляем! Все кластеры пройдены!"

        elif mode == OnboardingMode.PROGRAM:
            # Режим программы - следующий кластер в программе
            next_cluster = self.cluster_router.get_next_cluster_in_program(program_id, cluster_id)

            if next_cluster:
                result["next_cluster"] = {
                    "cluster_id": next_cluster['id'],
                    "cluster_name": next_cluster['name'],
                    "questions_count": len(next_cluster['questions'])
                }
                result["has_next"] = True
            else:
                result["has_next"] = False
                result["program_completed"] = True
                result["message"] = "🎉 Поздравляем! Программа завершена!"

        else:
            # Режим завершения - проверяем остались ли ещё незаконченные
            unfinished = await self.get_unfinished_clusters(user_id)
            result["has_next"] = len(unfinished) > 0
            result["unfinished_count"] = len(unfinished)

        # Очищаем сессию
        self._sessions.pop(user_id, None)

        return result

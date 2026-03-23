"""
OrchestratorStateMixin - Управление состоянием и работа с БД.

Уровень: Молекула (зависимость от PostgreSQL)
Ответственность:
- CRUD операции с таблицами user_answers_v2 и user_cluster_progress
- Управление сессиями пользователей (in-memory кеш)
- Статистика системы
"""

import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class OrchestratorStateMixin:
    """
    Миксин для управления состоянием оркестратора.

    Содержит:
    - Методы работы с PostgreSQL (сохранение ответов, прогресс кластеров)
    - Управление сессиями пользователей
    - Статистика системы
    """

    # =========================================================================
    # РАБОТА С БД
    # =========================================================================

    async def _save_answer(
        self,
        user_id: int,
        cluster_id: str,
        question_id: str,
        answer_text: str
    ) -> int | None:
        """Сохранить ответ в БД, вернуть ID записи"""
        if not self.db_pool:
            logger.warning("⚠️ No DB pool - answer not saved")
            return None

        async with self.db_pool.acquire() as conn:
            answer_id = await conn.fetchval("""
                INSERT INTO selfology.user_answers_v2
                (user_id, cluster_id, question_id, answer_text)
                VALUES ($1, $2, $3, $4)
                RETURNING id
            """, user_id, cluster_id, question_id, answer_text)

        logger.info(f"💾 Answer saved: user={user_id}, question={question_id}, id={answer_id}")
        return answer_id

    async def _get_answered_questions_in_cluster(
        self,
        user_id: int,
        cluster_id: str
    ) -> List[str]:
        """Получить список отвеченных вопросов в кластере"""
        if not self.db_pool:
            return []

        async with self.db_pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT question_id FROM selfology.user_answers_v2
                WHERE user_id = $1 AND cluster_id = $2
            """, user_id, cluster_id)

        return [row['question_id'] for row in rows]

    async def _get_completed_clusters(self, user_id: int) -> List[str]:
        """Получить список пройденных кластеров"""
        if not self.db_pool:
            return []

        async with self.db_pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT cluster_id FROM selfology.user_cluster_progress
                WHERE user_id = $1 AND status = 'completed'
            """, user_id)

        return [row['cluster_id'] for row in rows]

    async def _create_cluster_progress(
        self,
        user_id: int,
        cluster_id: str,
        program_id: str,
        total_questions: int
    ):
        """Создать запись прогресса по кластеру"""
        if not self.db_pool:
            return

        async with self.db_pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO selfology.user_cluster_progress
                (user_id, cluster_id, program_id, total_questions, status)
                VALUES ($1, $2, $3, $4, 'in_progress')
                ON CONFLICT (user_id, cluster_id) DO UPDATE
                SET status = 'in_progress', started_at = NOW()
            """, user_id, cluster_id, program_id, total_questions)

    async def _increment_cluster_progress(self, user_id: int, cluster_id: str):
        """Увеличить счётчик отвеченных вопросов"""
        if not self.db_pool:
            return

        async with self.db_pool.acquire() as conn:
            await conn.execute("""
                UPDATE selfology.user_cluster_progress
                SET questions_answered = questions_answered + 1
                WHERE user_id = $1 AND cluster_id = $2
            """, user_id, cluster_id)

    async def _complete_cluster(self, user_id: int, cluster_id: str):
        """Отметить кластер как завершённый"""
        if not self.db_pool:
            return

        async with self.db_pool.acquire() as conn:
            await conn.execute("""
                UPDATE selfology.user_cluster_progress
                SET status = 'completed', completed_at = NOW()
                WHERE user_id = $1 AND cluster_id = $2
            """, user_id, cluster_id)

        logger.info(f"✅ Cluster {cluster_id} completed for user {user_id}")

    # =========================================================================
    # УТИЛИТЫ СЕССИЙ
    # =========================================================================

    def get_current_session(self, user_id: int) -> Optional[Dict]:
        """Получить текущую сессию пользователя"""
        return self._sessions.get(user_id)

    async def restore_session(self, user_id: int) -> Optional[Dict]:
        """Восстановить сессию из БД после рестарта бота.

        Ищет in-progress кластер, определяет следующий неотвеченный вопрос
        и восстанавливает in-memory сессию.
        """
        if not self.db_pool:
            return None

        try:
            async with self.db_pool.acquire() as conn:
                row = await conn.fetchrow("""
                    SELECT cluster_id, program_id
                    FROM selfology.user_cluster_progress
                    WHERE user_id = $1 AND status = 'in_progress'
                    ORDER BY started_at DESC
                    LIMIT 1
                """, user_id)

            if not row:
                return None

            cluster_id = row['cluster_id']
            program_id = row['program_id']

            # Отвеченные вопросы в этом кластере
            answered = await self._get_answered_questions_in_cluster(user_id, cluster_id)

            # Следующий неотвеченный вопрос
            next_question = self.cluster_router.get_question_in_cluster(cluster_id, answered)
            if not next_question:
                return None

            # Восстанавливаем сессию
            from .cluster_router import OnboardingMode
            self._sessions[user_id] = {
                'mode': OnboardingMode.FINISH_CLUSTERS,
                'cluster_id': cluster_id,
                'program_id': program_id,
                'current_question': next_question,
                'restored': True
            }

            logger.info(f"♻️ Session restored from DB for user {user_id}: cluster={cluster_id}")
            return self._sessions[user_id]

        except Exception as e:
            logger.error(f"❌ Failed to restore session for user {user_id}: {e}")
            return None

    def clear_session(self, user_id: int):
        """Очистить сессию пользователя"""
        self._sessions.pop(user_id, None)

    def get_stats(self) -> Dict[str, Any]:
        """Статистика системы"""
        return {
            "active_sessions": len(self._sessions),
            "router_stats": self.cluster_router.get_stats()
        }

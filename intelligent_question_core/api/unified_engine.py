"""
Модуль: UnifiedQuestionEngine
Уровень: Организм (основной API навигации по вопросам)
Зависимости: follow_up_router (атом)
Максимум строк: 300

Загружает selfology_unified_v3.json и предоставляет
быстрый доступ к вопросам через in-memory индексы.
"""

import json
import logging
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Any

from intelligent_question_core.core.follow_up_router import (
    get_follow_up as router_get_follow_up,
)

logger = logging.getLogger(__name__)

# Путь к данным по умолчанию
DEFAULT_DATA_PATH = (
    Path(__file__).parent.parent / "data" / "selfology_unified_v3.json"
)


class UnifiedQuestionEngine:
    """
    Главный движок навигации по вопросам Selfology.

    Загружает unified_v3.json, строит in-memory индексы
    для быстрого поиска по domain/depth/energy/program/cluster.
    """

    def __init__(self, data_path: Optional[Path] = None):
        self._data_path = Path(data_path) if data_path else DEFAULT_DATA_PATH
        self._raw: Dict = {}
        self._questions: Dict[str, Dict] = {}
        self._programs: List[Dict] = []

        # In-memory индексы: ключ -> set(question_id)
        self._by_domain: Dict[str, set] = defaultdict(set)
        self._by_depth: Dict[str, set] = defaultdict(set)
        self._by_energy: Dict[str, set] = defaultdict(set)
        self._by_program: Dict[str, set] = defaultdict(set)
        self._by_cluster: Dict[str, set] = defaultdict(set)

        # Порядок вопросов в кластерах: cluster_id -> [(position, question_id)]
        self._cluster_order: Dict[str, List[tuple]] = defaultdict(list)

        self._load()

    def _load(self) -> None:
        """Загружает JSON и строит все индексы."""
        logger.info(f"Загрузка данных из {self._data_path}")

        with open(self._data_path, "r", encoding="utf-8") as f:
            self._raw = json.load(f)

        self._questions = self._raw.get("question_index", {})
        self._programs = self._raw.get("programs", [])

        self._build_indexes()

        logger.info(
            f"UnifiedQuestionEngine загружен: "
            f"{len(self._questions)} вопросов, "
            f"{len(self._programs)} программ, "
            f"{len(self._by_cluster)} кластеров"
        )

    def _build_indexes(self) -> None:
        """Строит in-memory индексы для быстрого поиска."""
        for qid, q in self._questions.items():
            classification = q.get("classification", {})

            # Индекс по домену
            domain = classification.get("domain")
            if domain:
                self._by_domain[domain].add(qid)

            # Индекс по глубине
            depth = classification.get("depth_level")
            if depth:
                self._by_depth[depth].add(qid)

            # Индекс по энергетике
            energy = classification.get("energy_dynamic")
            if energy:
                self._by_energy[energy].add(qid)

            # Индекс по программе
            program_id = q.get("program_id")
            if program_id:
                self._by_program[program_id].add(qid)

            # Индекс по кластеру + порядок
            cluster_id = q.get("cluster_id")
            if cluster_id:
                self._by_cluster[cluster_id].add(qid)
                pos = q.get("position_in_block", q.get("position", 0))
                self._cluster_order[cluster_id].append((pos, qid))

        # Сортируем порядок внутри кластеров
        for cluster_id in self._cluster_order:
            self._cluster_order[cluster_id].sort(key=lambda x: x[0])

    # === ОСНОВНЫЕ МЕТОДЫ ===

    def get_question(self, question_id: str) -> Optional[Dict]:
        """Получить вопрос по ID с полными метаданными."""
        q = self._questions.get(question_id)
        if q is None:
            return None
        # Добавляем id в объект для удобства
        result = dict(q)
        result["id"] = question_id
        return result

    def search(
        self,
        domain: Optional[str] = None,
        depth: Optional[str] = None,
        energy: Optional[str] = None,
        program: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict]:
        """
        Универсальный поиск по фильтрам.
        Все фильтры пересекаются (AND логика).
        """
        # Начинаем со всех вопросов
        result_ids: Optional[set] = None

        # Применяем фильтры через пересечение
        filters = [
            (domain, self._by_domain),
            (depth, self._by_depth),
            (energy, self._by_energy),
            (program, self._by_program),
        ]

        for value, index in filters:
            if value is not None:
                ids = index.get(value, set())
                if result_ids is None:
                    result_ids = set(ids)
                else:
                    result_ids &= ids

        # Если ни одного фильтра - все вопросы
        if result_ids is None:
            result_ids = set(self._questions.keys())

        # Собираем результаты с лимитом
        results = []
        for qid in result_ids:
            if len(results) >= limit:
                break
            q = self.get_question(qid)
            if q:
                results.append(q)

        return results

    def get_recommended_model(self, question_id: str) -> str:
        """Возвращает рекомендованную AI модель для обработки вопроса."""
        q = self._questions.get(question_id)
        if q is None:
            return "gpt-4o-mini"  # Дефолт для неизвестных

        hints = q.get("processing_hints", {})
        return hints.get("recommended_model", "gpt-4o")

    def get_questions_for_cluster(self, cluster_id: str) -> List[Dict]:
        """Возвращает все вопросы кластера в правильном порядке."""
        order = self._cluster_order.get(cluster_id, [])
        results = []
        for _, qid in order:
            q = self.get_question(qid)
            if q:
                results.append(q)
        return results

    def get_connections(self, question_id: str) -> Dict:
        """
        Возвращает связи вопроса:
        - related: список связанных вопросов из connections
        - next_in_cluster: ID следующего вопроса в кластере
        - prev_in_cluster: ID предыдущего вопроса в кластере
        """
        result: Dict[str, Any] = {
            "related": [],
            "next_in_cluster": None,
            "prev_in_cluster": None,
        }

        q = self._questions.get(question_id)
        if q is None:
            return result

        # Связи из connections поля
        raw_connections = q.get("connections", [])
        result["related"] = [
            {
                "target": c.get("target"),
                "type": c.get("type", "unknown"),
                "strength": c.get("strength", 0.0),
            }
            for c in raw_connections
            if c.get("target")
        ]

        # Навигация внутри кластера (prev/next)
        cluster_id = q.get("cluster_id")
        if cluster_id and cluster_id in self._cluster_order:
            order = self._cluster_order[cluster_id]
            # Находим позицию текущего вопроса
            for i, (_, qid) in enumerate(order):
                if qid == question_id:
                    if i > 0:
                        result["prev_in_cluster"] = order[i - 1][1]
                    if i < len(order) - 1:
                        result["next_in_cluster"] = order[i + 1][1]
                    break

        return result

    def get_follow_up(
        self,
        question_id: str,
        answer_quality: str = "good",
    ) -> Optional[str]:
        """Делегирует выбор следующего вопроса в FollowUpRouter."""
        return router_get_follow_up(
            question_id=question_id,
            answer_quality=answer_quality,
            engine=self,
        )

    def get_stats(self) -> Dict:
        """Статистика по загруженным данным."""
        return {
            "version": self._raw.get("version", "unknown"),
            "total_questions": len(self._questions),
            "total_programs": len(self._programs),
            "total_clusters": len(self._by_cluster),
            "domains": {d: len(ids) for d, ids in sorted(self._by_domain.items())},
            "depths": {d: len(ids) for d, ids in sorted(self._by_depth.items())},
            "energies": {e: len(ids) for e, ids in sorted(self._by_energy.items())},
            "questions_with_connections": sum(
                1
                for q in self._questions.values()
                if q.get("connections")
            ),
            "data_path": str(self._data_path),
        }


# === Singleton для удобного импорта ===

_engine_instance: Optional[UnifiedQuestionEngine] = None


def get_engine(data_path: Optional[Path] = None) -> UnifiedQuestionEngine:
    """Возвращает singleton экземпляр движка."""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = UnifiedQuestionEngine(data_path)
    return _engine_instance

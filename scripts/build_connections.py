#!/usr/bin/env python3
"""
Скрипт построения связей между вопросами.

Добавляет в selfology_unified_v3.json три типа connections:
1. sequential_cluster - последовательные связи внутри кластера (q1->q2->q3)
2. cross_cluster_domain - вопросы из одного домена, но разных кластеров
3. Существующие thematic_cluster связи сохраняются как есть

Запуск: python scripts/build_connections.py
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

# Путь к данным
DATA_PATH = (
    Path(__file__).parent.parent
    / "intelligent_question_core"
    / "data"
    / "selfology_unified_v3.json"
)


def load_data() -> dict:
    """Загружает unified_v3.json."""
    print(f"Загрузка: {DATA_PATH}")
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data: dict) -> None:
    """Сохраняет обновленный unified_v3.json."""
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Сохранено: {DATA_PATH}")


def build_cluster_order(question_index: dict) -> dict:
    """Собирает порядок вопросов в каждом кластере."""
    clusters = defaultdict(list)
    for qid, q in question_index.items():
        cluster_id = q.get("cluster_id")
        if cluster_id:
            pos = q.get("position_in_block", q.get("position", 0))
            clusters[cluster_id].append((pos, qid))

    # Сортируем по позиции
    for cluster_id in clusters:
        clusters[cluster_id].sort(key=lambda x: x[0])

    return dict(clusters)


def build_domain_index(question_index: dict) -> dict:
    """Группирует вопросы по домену и кластеру."""
    domain_clusters = defaultdict(lambda: defaultdict(list))
    for qid, q in question_index.items():
        domain = q.get("classification", {}).get("domain")
        cluster_id = q.get("cluster_id")
        if domain and cluster_id:
            domain_clusters[domain][cluster_id].append(qid)
    return domain_clusters


def get_existing_targets(question: dict) -> set:
    """Возвращает set уже существующих target'ов в connections."""
    return {
        c.get("target")
        for c in question.get("connections", [])
        if c.get("target")
    }


def add_sequential_connections(question_index: dict, cluster_order: dict) -> int:
    """
    Добавляет последовательные связи: q1 -> q2 -> q3 внутри кластера.
    Тип: sequential_cluster, strength: 0.9
    """
    added = 0
    for cluster_id, order in cluster_order.items():
        for i in range(len(order) - 1):
            current_qid = order[i][1]
            next_qid = order[i + 1][1]

            q = question_index.get(current_qid)
            if q is None:
                continue

            # Инициализируем connections если нет
            if "connections" not in q:
                q["connections"] = []

            existing = get_existing_targets(q)
            if next_qid not in existing:
                q["connections"].append({
                    "target": next_qid,
                    "type": "sequential_cluster",
                    "strength": 0.9,
                })
                added += 1

    return added


def add_cross_cluster_connections(
    question_index: dict,
    domain_clusters: dict,
    max_cross_per_question: int = 3,
) -> int:
    """
    Добавляет связи между вопросами одного домена из разных кластеров.
    Тип: cross_cluster_domain, strength: 0.5
    Берем только первый вопрос каждого кластера для связи.
    """
    added = 0

    for domain, clusters in domain_clusters.items():
        cluster_ids = list(clusters.keys())
        if len(cluster_ids) < 2:
            continue

        # Для каждого кластера берем первый вопрос
        first_questions = {}
        for cid in cluster_ids:
            if clusters[cid]:
                first_questions[cid] = clusters[cid][0]

        # Связываем первые вопросы кластеров между собой
        fq_items = list(first_questions.items())
        for i, (cid_a, qid_a) in enumerate(fq_items):
            q = question_index.get(qid_a)
            if q is None:
                continue

            if "connections" not in q:
                q["connections"] = []

            existing = get_existing_targets(q)
            cross_added = 0

            for j, (cid_b, qid_b) in enumerate(fq_items):
                if i == j or cross_added >= max_cross_per_question:
                    break
                if qid_b not in existing:
                    q["connections"].append({
                        "target": qid_b,
                        "type": "cross_cluster_domain",
                        "strength": 0.5,
                    })
                    added += 1
                    cross_added += 1

    return added


def print_stats(question_index: dict) -> None:
    """Выводит статистику по connections."""
    total_connections = 0
    by_type = defaultdict(int)
    questions_with = 0
    questions_without = 0

    for q in question_index.values():
        conns = q.get("connections", [])
        if conns:
            questions_with += 1
            total_connections += len(conns)
            for c in conns:
                by_type[c.get("type", "unknown")] += 1
        else:
            questions_without += 1

    print(f"\nСтатистика connections:")
    print(f"  Всего вопросов: {len(question_index)}")
    print(f"  С connections: {questions_with}")
    print(f"  Без connections: {questions_without}")
    print(f"  Всего связей: {total_connections}")
    print(f"  По типам:")
    for t, count in sorted(by_type.items()):
        print(f"    {t}: {count}")


def main() -> None:
    """Главная функция: загружает данные, строит связи, сохраняет."""
    data = load_data()
    question_index = data.get("question_index", {})

    print(f"Загружено {len(question_index)} вопросов")

    # Строим вспомогательные индексы
    cluster_order = build_cluster_order(question_index)
    domain_clusters = build_domain_index(question_index)

    print(f"Кластеров: {len(cluster_order)}")
    print(f"Доменов: {len(domain_clusters)}")

    # Добавляем последовательные связи внутри кластеров
    seq_added = add_sequential_connections(question_index, cluster_order)
    print(f"\nДобавлено sequential_cluster: {seq_added}")

    # Добавляем кросс-кластерные связи по домену
    cross_added = add_cross_cluster_connections(question_index, domain_clusters)
    print(f"Добавлено cross_cluster_domain: {cross_added}")

    # Итоговая статистика
    print_stats(question_index)

    # Сохраняем
    save_data(data)
    print("\nГотово!")


if __name__ == "__main__":
    main()

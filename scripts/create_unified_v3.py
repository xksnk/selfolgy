#!/usr/bin/env python3
"""
Скрипт создания unified_v3.json — единая база 657 вопросов с per-question метаданными.

Алгоритм обогащения:
1. Загрузить selfology_programs_v2.json (657Q — канонический набор)
2. Загрузить selfology_master.json (368Q уже имеют metadata через core_id)
3. Загрузить selfology_intelligent_core.json (connections через core_id)
4. Для каждого вопроса:
   - Если master имеет metadata → копировать classification/psychology/processing_hints
   - Иначе → генерировать правилами из metadata_generator.py + block_metadata
   - Пометить metadata_source: "intelligent_core" | "rules_generated"
5. Добавить connections из intelligent_core через core_id mapping
6. Сохранить selfology_unified_v3.json
"""

import json
import sys
from pathlib import Path
from datetime import datetime

# Добавляем project root
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from intelligent_question_core.metadata_generator import (
    generate_question_metadata,
    determine_domain,
)

DATA_DIR = PROJECT_ROOT / "intelligent_question_core" / "data"


def load_programs_v2() -> dict:
    """Загрузить каноническую базу 657 вопросов"""
    path = DATA_DIR / "selfology_programs_v2.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_master() -> dict:
    """Загрузить master с metadata и core_id"""
    path = DATA_DIR / "selfology_master.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_intelligent_core() -> dict:
    """Загрузить intelligent_core с connections"""
    path = DATA_DIR / "selfology_intelligent_core.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_master_index(master_data: dict) -> dict:
    """
    Построить индекс question_id → {metadata, core_id} из master.json.
    Возвращает dict: question_id → {metadata, core_id, match_confidence}
    """
    index = {}
    for program in master_data.get("programs", []):
        for block in program.get("blocks", []):
            for q in block.get("questions", []):
                if q.get("core_id") and q.get("metadata"):
                    index[q["id"]] = {
                        "metadata": q["metadata"],
                        "core_id": q["core_id"],
                        "match_confidence": q.get("match_confidence", 0.0),
                    }
    return index


def build_connections_index(core_data: dict) -> dict:
    """
    Построить индекс core_id → connections из intelligent_core.json.
    Возвращает dict: core_id → [{target, type, strength, reasoning}]
    """
    return core_data.get("connections", {})


def enrich_from_master(question_id: str, master_index: dict) -> dict | None:
    """Получить metadata из master если есть"""
    entry = master_index.get(question_id)
    if not entry:
        return None

    meta = entry["metadata"]
    return {
        "classification": meta.get("classification", {}),
        "psychology": meta.get("psychology", {}),
        "processing_hints": meta.get("processing_hints", {}),
        "core_id": entry["core_id"],
        "match_confidence": entry["match_confidence"],
        "metadata_source": "intelligent_core",
    }


def enrich_from_rules(
    question_text: str,
    position_in_block: int,
    block_type: str,
    block_metadata: dict,
    program_id: str,
) -> dict:
    """Сгенерировать metadata правилами"""
    generated = generate_question_metadata(
        question_text=question_text,
        position_in_block=position_in_block,
        block_type=block_type,
        block_metadata=block_metadata,
    )

    return {
        "classification": {
            "domain": generated["domain"],
            "depth_level": generated["depth_level"],
            "energy_dynamic": generated["energy_dynamic"],
            "journey_stage": generated["journey_stage"],
        },
        "psychology": {
            "complexity": generated["complexity"],
            "emotional_weight": generated["emotional_weight"],
            "insight_potential": 3,  # Средний потенциал (правила не могут определить)
            "safety_level": generated["safety_level"],
            "trust_requirement": generated["trust_requirement"],
        },
        "processing_hints": {
            "recommended_model": generated["recommended_model"],
            "batch_compatible": True,
            "requires_context": generated["requires_context"],
        },
        "core_id": None,
        "match_confidence": 0.0,
        "metadata_source": "rules_generated",
        "needs_review": generated["needs_human_review"],
        "confidence_score": generated["confidence_score"],
    }


def main():
    print("=" * 60)
    print("🧠 СОЗДАНИЕ UNIFIED V3 — 657 вопросов с метаданными")
    print("=" * 60)

    # 1. Загружаем данные
    print("\n📂 Загрузка данных...")
    v2_data = load_programs_v2()
    master_data = load_master()
    core_data = load_intelligent_core()

    master_index = build_master_index(master_data)
    connections_index = build_connections_index(core_data)

    print(f"  programs_v2: {len(v2_data['programs'])} программ")
    print(f"  master index: {len(master_index)} вопросов с metadata")
    print(f"  connections: {len(connections_index)} записей")

    # 2. Обогащаем каждый вопрос
    print("\n🔬 Обогащение вопросов...")
    question_index = {}
    stats = {"from_core": 0, "from_rules": 0, "needs_review": 0, "by_domain": {}, "by_model": {}}

    # Маппинг question_id → core_id (для connections)
    id_to_core = {}

    for program in v2_data["programs"]:
        program_id = program["id"]

        for block in program.get("blocks", []):
            block_type = block.get("type", "Exploration")
            block_meta = block.get("block_metadata", {})

            for q in block.get("questions", []):
                qid = q["id"]

                # Пробуем обогатить из master
                enriched = enrich_from_master(qid, master_index)

                if enriched:
                    stats["from_core"] += 1
                    if enriched.get("core_id"):
                        id_to_core[qid] = enriched["core_id"]
                else:
                    # Генерируем правилами
                    enriched = enrich_from_rules(
                        question_text=q["text"],
                        position_in_block=q.get("position_in_block", 1),
                        block_type=block_type,
                        block_metadata=block_meta,
                        program_id=program_id,
                    )
                    stats["from_rules"] += 1
                    if enriched.get("needs_review"):
                        stats["needs_review"] += 1

                # Статистика
                domain = enriched["classification"].get("domain", "UNKNOWN")
                stats["by_domain"][domain] = stats["by_domain"].get(domain, 0) + 1
                model = enriched["processing_hints"].get("recommended_model", "gpt-4o-mini")
                stats["by_model"][model] = stats["by_model"].get(model, 0) + 1

                # Собираем question_index
                question_index[qid] = {
                    "text": q["text"],
                    "format": q.get("format", "both"),
                    "program_id": program_id,
                    "cluster_id": block["id"],
                    "position": q.get("position", 0),
                    "position_in_block": q.get("position_in_block", 0),
                    **enriched,
                }

    # 3. Добавляем connections
    print("\n🔗 Добавление connections...")
    connections_added = 0

    # Обратный маппинг core_id → question_id
    core_to_id = {v: k for k, v in id_to_core.items()}

    for qid, core_id in id_to_core.items():
        core_connections = connections_index.get(core_id, [])
        if core_connections:
            # Маппим target core_id → question_id
            mapped_connections = []
            for conn in core_connections:
                target_core = conn["target"]
                target_qid = core_to_id.get(target_core)
                if target_qid:
                    mapped_connections.append({
                        "target": target_qid,
                        "type": conn.get("type", "thematic_cluster"),
                        "strength": conn.get("strength", 0.5),
                    })
            if mapped_connections:
                question_index[qid]["connections"] = mapped_connections
                connections_added += 1

    # 4. Сохраняем unified_v3
    output = {
        "version": "3.0-unified",
        "source": "selfology_programs_v2.json",
        "generated_at": datetime.now().isoformat(),
        "total_questions": len(question_index),
        "metadata_stats": {
            "from_intelligent_core": stats["from_core"],
            "from_rules_generated": stats["from_rules"],
            "needs_review": stats["needs_review"],
            "connections_added": connections_added,
        },
        "programs": v2_data["programs"],  # Сохраняем оригинальную структуру программ
        "question_index": question_index,
    }

    output_path = DATA_DIR / "selfology_unified_v3.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    # 5. Статистика
    print(f"\n{'=' * 60}")
    print("📈 СТАТИСТИКА:")
    print(f"{'=' * 60}")
    print(f"Всего вопросов: {len(question_index)}")
    print(f"Из intelligent_core: {stats['from_core']}")
    print(f"Сгенерировано правилами: {stats['from_rules']}")
    print(f"Требуют ревью: {stats['needs_review']}")
    print(f"С connections: {connections_added}")

    print(f"\n🎯 По domain:")
    for domain, count in sorted(stats["by_domain"].items(), key=lambda x: -x[1]):
        pct = count / len(question_index) * 100
        print(f"  {domain}: {count} ({pct:.1f}%)")

    print(f"\n🤖 По recommended_model:")
    for model, count in sorted(stats["by_model"].items(), key=lambda x: -x[1]):
        pct = count / len(question_index) * 100
        print(f"  {model}: {count} ({pct:.1f}%)")

    print(f"\n✅ Сохранено: {output_path}")
    print(f"   Размер: {output_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()

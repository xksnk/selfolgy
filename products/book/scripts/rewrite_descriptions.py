#!/usr/bin/env python3
"""
Переформулировка описаний кластеров через Claude.

Делает описания понятными для обычного читателя.

Использование:
    python rewrite_descriptions.py --dry-run    # Показать что изменится
    python rewrite_descriptions.py --apply      # Применить изменения
"""

import json
from core.ai_models import DEFAULT_SONNET  # SSOT
import argparse
from pathlib import Path
from datetime import datetime
import os
import sys

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import anthropic

# ═══════════════════════════════════════════════════════════════════════════════
# КОНФИГУРАЦИЯ
# ═══════════════════════════════════════════════════════════════════════════════

DATA_DIR = PROJECT_ROOT / "intelligent_question_core/data"
V2_FILE = DATA_DIR / "selfology_programs_v2.json"
MODEL = DEFAULT_SONNET  # SSOT

# ═══════════════════════════════════════════════════════════════════════════════
# ПРОМПТ
# ═══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """Ты редактор книги самопознания. Твоя задача — сделать подзаголовки разделов понятными для обычного читателя.

КОНТЕКСТ:
Книга состоит из программ (темы: отношения, карьера, страхи...) и кластеров (разделы внутри программы).
У каждого кластера есть короткое описание — это подсказка читателю "о чём этот раздел".

ПРИНЦИПЫ ХОРОШЕГО ОПИСАНИЯ:
1. Максимум 4-5 слов
2. Без психологического жаргона и терминов
3. Понятно БЕЗ контекста программы
4. Как подзаголовок в глянцевом журнале
5. Можно начинать с "что/кто/где/как/куда/мои"
6. Тёплый, приглашающий тон

ПРИМЕРЫ ХОРОШИХ ОПИСАНИЙ:
- "где я сейчас" (вместо "ориентация")
- "люди вокруг меня" (вместо "экосистема влияний")
- "чего хочу и боюсь" (вместо "полюса моего я")
- "что тело помнит" (вместо "телесная интеграция")
- "первый шаг" (вместо "первый кит")
- "мои деньги сегодня" (вместо "текущее положение")

ПРИМЕРЫ ПЛОХИХ ОПИСАНИЙ:
- "экосистема влияний" — жаргон, непонятно
- "телесная интеграция" — термин из психотерапии
- "переориентирование энергии" — слишком абстрактно
- "паттерны и циклы" — жаргон
- "идентичность" — можно проще

Отвечай ТОЛЬКО новым описанием, без объяснений. Одна строка."""

USER_TEMPLATE = """Программа: "{program}"
Кластер: "{cluster}"
Текущее описание: "{description}"

Напиши новое описание (4-5 слов, понятно обычному человеку):"""


# ═══════════════════════════════════════════════════════════════════════════════
# ОСНОВНОЙ КОД
# ═══════════════════════════════════════════════════════════════════════════════

def load_data():
    with open(V2_FILE, encoding="utf-8") as f:
        return json.load(f)


def get_unique_descriptions(data):
    """Собрать уникальные описания с контекстом"""
    descriptions = {}

    for prog in data["programs"]:
        for block in prog["blocks"]:
            desc = block.get("description", "")
            if desc and desc not in descriptions:
                descriptions[desc] = {
                    "program": prog["name"],
                    "cluster": block["name"],
                    "original": desc
                }

    return descriptions


def rewrite_description(client, program: str, cluster: str, description: str) -> str:
    """Переформулировать одно описание через Claude"""
    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=100,
            system=SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": USER_TEMPLATE.format(
                    program=program,
                    cluster=cluster,
                    description=description
                )
            }]
        )
        return message.content[0].text.strip().strip('"').strip("'")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return description


def main():
    parser = argparse.ArgumentParser(description="Переформулировка описаний кластеров")
    parser.add_argument("--dry-run", action="store_true", help="Только показать изменения")
    parser.add_argument("--apply", action="store_true", help="Применить изменения в базу")
    parser.add_argument("--sample", type=int, help="Ограничить количество (для теста)")
    args = parser.parse_args()

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    print("📚 Загрузка базы...")
    data = load_data()

    print("🔍 Поиск уникальных описаний...")
    descriptions = get_unique_descriptions(data)
    print(f"   Найдено: {len(descriptions)}")

    # Ограничение для теста
    if args.sample:
        descriptions = dict(list(descriptions.items())[:args.sample])
        print(f"   Тестовый режим: {len(descriptions)} описаний")

    # Переформулировка
    print("\n" + "═" * 60)
    print("✏️  ПЕРЕФОРМУЛИРОВКА ОПИСАНИЙ")
    print("═" * 60 + "\n")

    rewrites = {}

    for i, (old_desc, context) in enumerate(descriptions.items(), 1):
        print(f"[{i}/{len(descriptions)}] {context['program']} → {context['cluster']}")
        print(f"   Было:  \"{old_desc}\"")

        new_desc = rewrite_description(
            client,
            context["program"],
            context["cluster"],
            old_desc
        )

        rewrites[old_desc] = new_desc

        if new_desc != old_desc:
            print(f"   Стало: \"{new_desc}\" ✓")
        else:
            print(f"   Без изменений")
        print()

    # Статистика
    changed = sum(1 for old, new in rewrites.items() if old != new)
    print("─" * 40)
    print(f"📊 Изменено: {changed}/{len(rewrites)}")

    # Сохранение результатов
    results_file = DATA_DIR / f"descriptions_rewrite_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(rewrites, f, ensure_ascii=False, indent=2)
    print(f"💾 Маппинг сохранён: {results_file.name}")

    # Применение к базе
    if args.apply:
        print("\n🔄 Применение изменений к базе...")

        # Backup
        backup_file = V2_FILE.with_suffix(f".backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(backup_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"   Backup: {backup_file.name}")

        # Применяем
        applied = 0
        for prog in data["programs"]:
            for block in prog["blocks"]:
                old_desc = block.get("description", "")
                if old_desc in rewrites and rewrites[old_desc] != old_desc:
                    block["description"] = rewrites[old_desc]
                    applied += 1

        # Сохраняем
        with open(V2_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"   ✅ Применено изменений: {applied}")
    else:
        print("\n⚠️  Используй --apply для применения изменений в базу")


if __name__ == "__main__":
    main()

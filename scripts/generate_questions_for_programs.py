#!/usr/bin/env python3
"""
Генерация вопросов для программ без вопросов
Использует Claude Opus для создания психологических вопросов
"""
import json
from pathlib import Path
import time
from datetime import datetime
import anthropic
import os
from dotenv import load_dotenv

load_dotenv()

# Программы для генерации
PROGRAMS_TO_GENERATE = [
    {
        'name': 'AI-тревожность и будущее работы',
        'themes': ['страх замены AI', 'уникальность человека', 'адаптация к изменениям', 'навыки будущего'],
        'domains': ['WORK', 'FEARS', 'FUTURE', 'IDENTITY'],
        'target_count': 20,
        'priority': 3
    },
    {
        'name': 'Война за внимание',
        'themes': ['дофаминовая зависимость', 'FOMO', 'глубокий фокус', 'управление вниманием', 'shorts/reels'],
        'domains': ['EMOTIONS', 'VALUES', 'WORK', 'CREATIVITY'],
        'target_count': 20,
        'priority': 3
    },
    {
        'name': 'Инфо-ожирение',
        'themes': ['информационная перегрузка', 'потребление vs применение', 'цифровой минимализм', 'парадокс выбора'],
        'domains': ['VALUES', 'WORK', 'GOALS'],
        'target_count': 18,
        'priority': 3
    },
    {
        'name': 'Скорость изменений',
        'themes': ['VUCA мир', 'антихрупкость', 'адаптивность', 'неопределенность', 'устойчивость'],
        'domains': ['EMOTIONS', 'GOALS', 'FUTURE', 'GROWTH'],
        'target_count': 18,
        'priority': 3
    },
    {
        'name': 'Выученная беспомощность 2.0',
        'themes': ['глобальная тревога', 'круг влияния', 'микро-активизм', 'агентность', 'надежда'],
        'domains': ['EMOTIONS', 'VALUES', 'GOALS'],
        'target_count': 15,
        'priority': 3
    },
    {
        'name': 'Паразоциальная зависимость',
        'themes': ['отношения с блогерами', 'AI друзья', 'цифровая близость', 'одиночество', 'реальные связи'],
        'domains': ['RELATIONSHIPS', 'EMOTIONS', 'VALUES'],
        'target_count': 15,
        'priority': 3
    },
    {
        'name': 'Гибридная жизнь',
        'themes': ['remote work', 'границы дом-работа', 'zoom усталость', 'новая социальность', 'баланс online/offline'],
        'domains': ['WORK', 'RELATIONSHIPS', 'VALUES'],
        'target_count': 15,
        'priority': 3
    },
    {
        'name': 'Аутентичность vs Алгоритмы',
        'themes': ['личный бренд', 'искренность', 'cancel culture', 'уязвимость онлайн', 'версии себя'],
        'domains': ['IDENTITY', 'VALUES', 'RELATIONSHIPS'],
        'target_count': 15,
        'priority': 3
    },
    {
        'name': 'Эко-вина и климат-тревога',
        'themes': ['личная ответственность', 'системные изменения', 'устойчивое потребление', 'экологичность'],
        'domains': ['VALUES', 'EMOTIONS'],
        'target_count': 12,
        'priority': 3
    },
    {
        'name': 'Поляризация и эмпатия',
        'themes': ['эхо-камеры', 'диалог с другой стороной', 'сложность мышления', 'удержание противоречий'],
        'domains': ['RELATIONSHIPS', 'VALUES', 'EMOTIONS'],
        'target_count': 12,
        'priority': 3
    },
    {
        'name': 'Dating apps выгорание',
        'themes': ['усталость от свайпов', 'коммодификация отношений', 'поиск близости', 'цифровая романтика'],
        'domains': ['RELATIONSHIPS', 'EMOTIONS'],
        'target_count': 8,
        'priority': 4
    },
    {
        'name': 'Родительская вина за экранное время',
        'themes': ['экранное время детей', 'родительская вина', 'цифровое воспитание', 'баланс технологий'],
        'domains': ['RELATIONSHIPS', 'VALUES', 'EMOTIONS'],
        'target_count': 8,
        'priority': 4
    },
    {
        'name': 'Криптовалютное FOMO',
        'themes': ['упущенная выгода', 'спекулятивное мышление', 'быстрые деньги', 'финансовая тревога'],
        'domains': ['VALUES', 'EMOTIONS', 'FEARS'],
        'target_count': 6,
        'priority': 4
    }
]

def generate_prompt(program):
    """Создать промпт для генерации вопросов"""

    example_questions = """
Примеры существующих вопросов из базы:

SURFACE (поверхностные):
- Как часто ты проверяешь телефон в течение дня?
- Какие приложения забирают больше всего твоего времени?

CONSCIOUS (осознанные):
- Что ты чувствуешь, когда не можешь проверить уведомления?
- Какую пустоту ты заполняешь бесконечным скроллингом?

EDGE (на грани):
- От какой боли ты прячешься в цифровом мире?
- Кем ты становишься без своих цифровых масок?

SHADOW (теневые):
- Какую часть себя ты никогда не покажешь в соцсетях?
- Что умрет в тебе, если ты останешься без лайков?

CORE (ядерные):
- Кто ты, когда никто не смотрит и не оценивает?
- Существуешь ли ты вне цифрового следа?
"""

    prompt = f"""Ты - профессиональный психолог, создающий вопросы для программы самопознания "{program['name']}".

Темы программы: {', '.join(program['themes'])}

{example_questions}

Создай {program['target_count']} психологических вопросов для этой программы.

ТРЕБОВАНИЯ:
1. Вопросы должны быть открытыми, провоцировать глубокую рефлексию
2. Без советов, оценок, суждений - только вопросы
3. Используй "ты" для обращения
4. Вопросы короткие и ёмкие (5-15 слов оптимально)
5. Распределение по глубине:
   - 3-4 SURFACE (легкие, фактические)
   - 6-8 CONSCIOUS (осознание паттернов)
   - 4-6 EDGE (неудобные, на грани комфорта)
   - 2-3 SHADOW (глубинные страхи, тени)
   - 1-2 CORE (экзистенциальные, трансформационные)

6. Энергетический баланс:
   - OPENING (2-3): открывающие, легкие
   - NEUTRAL (8-10): нейтральные исследования
   - PROCESSING (4-5): обрабатывающие эмоции
   - HEAVY (2-3): тяжелые, болезненные
   - HEALING (2-3): исцеляющие, поддерживающие

ФОРМАТ ОТВЕТА - строгий JSON:
[
  {{
    "text": "текст вопроса",
    "depth_level": "SURFACE|CONSCIOUS|EDGE|SHADOW|CORE",
    "energy_dynamic": "OPENING|NEUTRAL|PROCESSING|HEAVY|HEALING",
    "domain": "{program['domains'][0]}",
    "theme": "одна из тем программы"
  }}
]

ВАЖНО: Вопросы должны отражать современные реалии 2024-2025 годов и специфику темы "{program['name']}"."""

    return prompt

def generate_questions(program, client):
    """Генерировать вопросы через Claude API"""

    print(f"\n🤖 Генерация для программы: {program['name']}")
    print(f"   Целевое количество: {program['target_count']}")

    prompt = generate_prompt(program)

    print(f"   📤 Отправка запроса в Claude API...")

    try:
        response = client.messages.create(
            model="claude-haiku-4-5",  # Используем актуальную модель
            max_tokens=4000,
            temperature=0.8,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        print(f"   ✅ Ответ получен")

        # Извлечь JSON из ответа
        response_text = response.content[0].text

        # Найти JSON в тексте
        import re
        json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group()
            questions = json.loads(json_str)

            # Добавить метаданные программы
            for i, q in enumerate(questions, 1):
                q['id'] = f"gen_{program['name'][:3].lower()}_{i:03d}"
                q['program'] = program['name']
                q['generated_at'] = datetime.now().isoformat()
                q['classification'] = {
                    'journey_stage': 'EXPLORING',
                    'depth_level': q['depth_level'],
                    'domain': q['domain'],
                    'energy_dynamic': q['energy_dynamic']
                }
                q['source_system'] = 'generated_2025'

            print(f"   ✅ Сгенерировано: {len(questions)} вопросов")
            return questions
        else:
            print(f"   ❌ Не удалось извлечь JSON из ответа")
            return []

    except Exception as e:
        print(f"   ❌ Ошибка: {e}")
        print(f"   📝 Тип ошибки: {type(e).__name__}")
        import traceback
        print(f"   🔍 Трейс: {traceback.format_exc()}")
        return []

def main():
    print("🎨 ГЕНЕРАЦИЯ ВОПРОСОВ ДЛЯ НОВЫХ ПРОГРАММ\n")
    print("="*80)

    # Проверить API ключ
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key:
        print("❌ ANTHROPIC_API_KEY не найден в .env")
        print("\nДля генерации нужен API ключ Claude.")
        print("Добавьте в .env файл:")
        print("ANTHROPIC_API_KEY=your-key-here")
        return

    client = anthropic.Anthropic(api_key=api_key)

    all_generated = []

    # Генерируем для всех программ
    for i, program in enumerate(PROGRAMS_TO_GENERATE):
        print(f"\n[{i+1}/{len(PROGRAMS_TO_GENERATE)}] Обработка программы...")
        questions = generate_questions(program, client)

        if questions:
            all_generated.append({
                'program': program['name'],
                'questions': questions,
                'metadata': {
                    'themes': program['themes'],
                    'domains': program['domains'],
                    'priority': program['priority'],
                    'generated_count': len(questions),
                    'target_count': program['target_count']
                }
            })

        # Небольшая пауза между запросами
        time.sleep(2)

    # Сохранить результаты
    output_file = Path('prompts/generated_questions_for_programs.json')

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'total_programs': len(PROGRAMS_TO_GENERATE),
                'successful_programs': len(all_generated),
                'total_questions': sum(len(p['questions']) for p in all_generated)
            },
            'programs': all_generated
        }, f, ensure_ascii=False, indent=2)

    print(f"\n\n{'='*80}")
    print(f"✅ ГЕНЕРАЦИЯ ЗАВЕРШЕНА\n")
    print(f"Программ обработано: {len(all_generated)}/{len(PROGRAMS_TO_GENERATE)}")
    print(f"Всего вопросов создано: {sum(len(p['questions']) for p in all_generated)}")
    print(f"\n💾 Сохранено: {output_file}")

if __name__ == '__main__':
    main()
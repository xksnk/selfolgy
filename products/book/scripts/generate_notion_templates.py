#!/usr/bin/env python3
"""
Генератор Notion шаблонов для Selfology

Создаёт 6 шаблонов:
- Book 1 (по программам): RU, EN, ES
- Book 2 (по глубине): RU, EN, ES

Использование:
    python generate_notion_templates.py --token <NOTION_TOKEN> --parent-page <PAGE_ID>

Требуется:
    - Notion Integration Token с правами на запись
    - ID родительской страницы в Notion
"""

import json
import argparse
import os
import time
import httpx
from notion_client import Client
from notion_client.errors import APIResponseError


def retry_with_backoff(func, max_retries=5, base_delay=2.0):
    """Retry функция с exponential backoff для Notion API rate limits"""
    for attempt in range(max_retries):
        try:
            return func()
        except APIResponseError as e:
            if '429' in str(e) or 'rate limit' in str(e).lower():
                delay = base_delay * (2 ** attempt)  # 2, 4, 8, 16, 32 сек
                print(f"  ⚠️ Rate limit, ждём {delay:.0f}с (попытка {attempt + 1}/{max_retries})...")
                time.sleep(delay)
            else:
                raise
        except Exception as e:
            if 'rate' in str(e).lower() or '429' in str(e):
                delay = base_delay * (2 ** attempt)
                print(f"  ⚠️ Rate limit, ждём {delay:.0f}с...")
                time.sleep(delay)
            else:
                raise
    # Последняя попытка
    return func()

# ============================================
# ЯЗЫКОВЫЕ КОНФИГУРАЦИИ - ПОЛНАЯ ЛОКАЛИЗАЦИЯ
# ============================================

LANG_CONFIG = {
    'ru': {
        # Названия книг
        'book1_title': '29 программ самопознания',
        'book1_subtitle': 'Вопросы, которые меняют жизнь',
        'book2_title': 'Путь в глубину',
        'book2_subtitle': 'От поверхности к истине',

        # Свойства базы данных (локализованные названия)
        'props': {
            'question': 'Вопрос',
            'answer': 'Мой ответ',
            'done': 'Пройдено',
            'cluster': 'Тема',
            'program': 'Программа',
            'depth': 'Глубина',
            'time': 'Время',
            'number': 'Номер',
        },

        # Уровни глубины
        'depth_names': {
            'Foundation': 'Поверхность',
            'Exploration': 'Исследование',
            'Integration': 'Глубина',
        },

        # Описания глубины (человечные)
        'depth_descriptions': {
            'Foundation': 'Лёгкие вопросы для разминки',
            'Exploration': 'Глубже — здесь начинается работа',
            'Integration': 'Самые важные вопросы',
        },

        # Время
        'time_labels': {
            'Foundation': '5-10 мин',
            'Exploration': '10-20 мин',
            'Integration': '15-30 мин',
        },

        # Части книги 2
        'parts': {
            'Foundation': 'Часть I: Первые шаги',
            'Exploration': 'Часть II: Исследование',
            'Integration': 'Часть III: Глубинная работа',
        },

        # UI тексты
        'ui': {
            'progress': 'Твой прогресс',
            'intro_title': 'Добро пожаловать',
            'how_to_use': 'Как пользоваться',
            'all_questions': 'Все вопросы',
            'by_program': 'По программам',
            'by_depth': 'По глубине',
            'not_started': 'Не начато',
            'in_progress': 'В процессе',
            'completed': 'Завершено',
        },

        # Вступление
        'intro': '''Это пространство для встречи с собой.

Здесь нет правильных или неправильных ответов. Есть только твои — честные, настоящие, живые.

**Три уровня вопросов:**
- **Поверхность** — лёгкие вопросы для разминки
- **Исследование** — глубже, здесь начинается работа
- **Глубина** — самые важные вопросы

**Как проходить:**
1. Создай пространство — выбери время, когда тебя никто не потревожит
2. Не торопись — один вопрос может занять минуту, а может полчаса
3. Пиши честно — эти записи только для тебя

Если вопрос вызывает сильные эмоции — это знак, что ты коснулся чего-то важного.''',
    },

    'en': {
        'book1_title': '29 Programs of Self-Discovery',
        'book1_subtitle': 'Questions that change your life',
        'book2_title': 'The Path Within',
        'book2_subtitle': 'From surface to truth',

        'props': {
            'question': 'Question',
            'answer': 'My Answer',
            'done': 'Completed',
            'cluster': 'Topic',
            'program': 'Program',
            'depth': 'Depth',
            'time': 'Time',
            'number': '#',
        },

        'depth_names': {
            'Foundation': 'Surface',
            'Exploration': 'Exploration',
            'Integration': 'Depth',
        },

        'depth_descriptions': {
            'Foundation': 'Light questions to warm up',
            'Exploration': 'Deeper — the real work begins here',
            'Integration': 'The most important questions',
        },

        'time_labels': {
            'Foundation': '5-10 min',
            'Exploration': '10-20 min',
            'Integration': '15-30 min',
        },

        'parts': {
            'Foundation': 'Part I: First Steps',
            'Exploration': 'Part II: Exploration',
            'Integration': 'Part III: Deep Work',
        },

        'ui': {
            'progress': 'Your Progress',
            'intro_title': 'Welcome',
            'how_to_use': 'How to Use',
            'all_questions': 'All Questions',
            'by_program': 'By Program',
            'by_depth': 'By Depth',
            'not_started': 'Not Started',
            'in_progress': 'In Progress',
            'completed': 'Completed',
        },

        'intro': '''This is a space for meeting yourself.

There are no right or wrong answers here. Only yours — honest, real, alive.

**Three levels of questions:**
- **Surface** — light questions to warm up
- **Exploration** — deeper, where the real work begins
- **Depth** — the most important questions

**How to proceed:**
1. Create space — choose a time when no one will disturb you
2. Don't rush — one question might take a minute, or half an hour
3. Write honestly — these notes are only for you

If a question triggers strong emotions — that's a sign you've touched something important.''',
    },

    'es': {
        'book1_title': '29 Programas de Autoconocimiento',
        'book1_subtitle': 'Preguntas que cambian tu vida',
        'book2_title': 'El Camino Interior',
        'book2_subtitle': 'De la superficie a la verdad',

        'props': {
            'question': 'Pregunta',
            'answer': 'Mi Respuesta',
            'done': 'Completado',
            'cluster': 'Tema',
            'program': 'Programa',
            'depth': 'Profundidad',
            'time': 'Tiempo',
            'number': '#',
        },

        'depth_names': {
            'Foundation': 'Superficie',
            'Exploration': 'Exploración',
            'Integration': 'Profundidad',
        },

        'depth_descriptions': {
            'Foundation': 'Preguntas ligeras para calentar',
            'Exploration': 'Más profundo — aquí comienza el trabajo',
            'Integration': 'Las preguntas más importantes',
        },

        'time_labels': {
            'Foundation': '5-10 min',
            'Exploration': '10-20 min',
            'Integration': '15-30 min',
        },

        'parts': {
            'Foundation': 'Parte I: Primeros Pasos',
            'Exploration': 'Parte II: Exploración',
            'Integration': 'Parte III: Trabajo Profundo',
        },

        'ui': {
            'progress': 'Tu Progreso',
            'intro_title': 'Bienvenido',
            'how_to_use': 'Cómo Usar',
            'all_questions': 'Todas las Preguntas',
            'by_program': 'Por Programa',
            'by_depth': 'Por Profundidad',
            'not_started': 'No Iniciado',
            'in_progress': 'En Proceso',
            'completed': 'Completado',
        },

        'intro': '''Este es un espacio para encontrarte contigo mismo.

Aquí no hay respuestas correctas o incorrectas. Solo las tuyas — honestas, reales, vivas.

**Tres niveles de preguntas:**
- **Superficie** — preguntas ligeras para calentar
- **Exploración** — más profundo, donde comienza el trabajo real
- **Profundidad** — las preguntas más importantes

**Cómo proceder:**
1. Crea espacio — elige un momento en que nadie te moleste
2. No te apresures — una pregunta puede tomar un minuto o media hora
3. Escribe honestamente — estas notas son solo para ti

Si una pregunta despierta emociones fuertes — es señal de que has tocado algo importante.''',
    },
}


# ============================================
# ЗАГРУЗКА ДАННЫХ
# ============================================

BASE_PATH = '/home/ksnk/platforms/selfology-bot/intelligent_question_core/data'

def load_data(lang: str) -> dict:
    """Загружает данные для указанного языка"""
    files = {
        'ru': f'{BASE_PATH}/selfology_master.json',
        'en': f'{BASE_PATH}/selfology_master_en.json',
        'es': f'{BASE_PATH}/selfology_master_es.json',
    }
    with open(files[lang], 'r', encoding='utf-8') as f:
        return json.load(f)


# ============================================
# NOTION API HELPERS
# ============================================

def sanitize_option(name: str) -> str:
    """Убирает запятые из названий — Notion не разрешает их в select options"""
    return name.replace(',', ' —')


def create_database(notion: Client, parent_id: str, title: str, lang: str, book_type: str, token: str) -> str:
    """Создаёт базу данных вопросов в Notion

    ВАЖНО: Notion API игнорирует свойства при создании базы кроме title.
    Поэтому создаём базу, затем обновляем через PATCH для добавления свойств.
    """
    config = LANG_CONFIG[lang]
    depth_names = config['depth_names']
    time_labels = config['time_labels']

    # Загружаем данные для получения списка программ и кластеров
    data = load_data(lang)

    # Собираем уникальные программы и кластеры
    programs = []
    clusters = []
    for prog in data['programs']:
        programs.append(sanitize_option(prog['name']))
        for block in prog['blocks']:
            sanitized = sanitize_option(block['name'])
            if sanitized not in clusters:
                clusters.append(sanitized)

    # Иконки для книг
    book_icons = {
        'book1': '📚',  # Программы — много книг
        'book2': '🧭',  # Путь — компас
    }

    # 1. Создаём базу — Notion автоматически создаст Name как title property
    def do_create_db():
        return notion.databases.create(
            parent={"type": "page_id", "page_id": parent_id},
            title=[{"type": "text", "text": {"content": title}}],
            properties={},  # Notion создаст Name автоматически
            icon={"type": "emoji", "emoji": book_icons.get(book_type, '📖')},
        )

    response = retry_with_backoff(do_create_db)
    db_id = response['id']

    # 2. Добавляем остальные свойства через update
    additional_props = {
        "Done": {"checkbox": {}},
        "Number": {"number": {}},
        "Depth": {
            "select": {
                "options": [
                    {"name": depth_names['Foundation'], "color": "green"},
                    {"name": depth_names['Exploration'], "color": "yellow"},
                    {"name": depth_names['Integration'], "color": "red"},
                ]
            }
        },
        "Time": {
            "select": {
                "options": [
                    {"name": time_labels['Foundation'], "color": "green"},
                    {"name": time_labels['Exploration'], "color": "yellow"},
                    {"name": time_labels['Integration'], "color": "red"},
                ]
            }
        },
        "Cluster": {
            "select": {
                "options": [{"name": c, "color": "default"} for c in clusters[:100]]
            }
        },
    }

    # Добавляем программу только для book1
    if book_type == 'book1':
        additional_props["Program"] = {
            "select": {
                "options": [{"name": p, "color": "default"} for p in programs[:100]]
            }
        }

    # Обновляем базу через raw httpx (notion-client не работает корректно)
    headers = {
        'Authorization': f'Bearer {token}',
        'Notion-Version': '2022-06-28',
        'Content-Type': 'application/json',
    }
    update_response = httpx.patch(
        f'https://api.notion.com/v1/databases/{db_id}',
        headers=headers,
        json={'properties': additional_props},
        timeout=30.0
    )

    if update_response.status_code != 200:
        print(f"   ⚠️ Update failed: {update_response.text[:200]}")
    else:
        updated_data = update_response.json()
        final_props = list(updated_data.get('properties', {}).keys())
        print(f"   Свойства базы: {final_props}")

    return db_id


def add_questions_to_database(notion: Client, database_id: str, data: dict, lang: str, book_type: str):
    """Добавляет вопросы в базу данных

    Использует английские ключи свойств для API: Question, Done, Depth, Time, Number, Cluster, Program
    """
    config = LANG_CONFIG[lang]
    depth_names = config['depth_names']
    time_labels = config['time_labels']

    question_num = 0

    for prog in data['programs']:
        prog_name = prog['name']

        for block in prog['blocks']:
            block_name = block['name']
            block_type = block['type']
            depth_label = depth_names.get(block_type, depth_names['Exploration'])
            time_label = time_labels.get(block_type, time_labels['Exploration'])

            # Иконки по глубине
            depth_icons = {
                'Foundation': '🌱',      # Начало, росток
                'Exploration': '🔍',     # Исследование
                'Integration': '💎',     # Глубина, ценность
            }

            for q in block['questions']:
                question_num += 1
                q_text = q['text']
                icon = depth_icons.get(block_type, '❓')

                # Свойства страницы (Name — стандартный title property)
                page_properties = {
                    "Name": {
                        "title": [{"text": {"content": q_text}}]
                    },
                    "Done": {
                        "checkbox": False
                    },
                    "Depth": {
                        "select": {"name": depth_label}
                    },
                    "Time": {
                        "select": {"name": time_label}
                    },
                    "Number": {
                        "number": question_num
                    },
                    "Cluster": {
                        "select": {"name": sanitize_option(block_name)}
                    },
                }

                if book_type == 'book1':
                    page_properties["Program"] = {
                        "select": {"name": sanitize_option(prog_name)}
                    }

                # Создаём страницу с вопросом (с retry при rate limit)
                def create_page():
                    return notion.pages.create(
                        parent={"database_id": database_id},
                        properties=page_properties,
                        icon={"type": "emoji", "emoji": icon},
                        children=[
                            {
                                "object": "block",
                                "type": "heading_3",
                                "heading_3": {
                                    "rich_text": [{"type": "text", "text": {"content": config['props']['answer']}}]
                                }
                            },
                            {
                                "object": "block",
                                "type": "paragraph",
                                "paragraph": {
                                    "rich_text": []
                                }
                            },
                            {
                                "object": "block",
                                "type": "divider",
                                "divider": {}
                            },
                        ]
                    )

                retry_with_backoff(create_page)

                # Rate limiting — Notion API лимит 3 req/sec (увеличено для надёжности)
                time.sleep(0.5)

                if question_num % 50 == 0:
                    print(f"  ... {question_num} вопросов добавлено")

    return question_num


def create_intro_page(notion: Client, database_id: str, lang: str, book_type: str) -> str:
    """Создаёт страницу-введение как первую запись в базе"""
    config = LANG_CONFIG[lang]
    ui = config['ui']

    # Используем Name — это стандартное имя title property в Notion
    page_properties = {
        "Name": {
            "title": [{"text": {"content": f"📖 {ui['intro_title']}"}}]
        },
        "Done": {
            "checkbox": True  # Введение не нужно отмечать
        },
        "Number": {
            "number": 0
        },
    }

    # Разбиваем intro на параграфы
    intro_paragraphs = config['intro'].split('\n\n')
    children = []

    for para in intro_paragraphs:
        if para.startswith('**') and para.endswith('**'):
            # Заголовок
            children.append({
                "object": "block",
                "type": "heading_3",
                "heading_3": {
                    "rich_text": [{"type": "text", "text": {"content": para.strip('*')}}]
                }
            })
        elif para.startswith('- '):
            # Список
            for line in para.split('\n'):
                if line.startswith('- '):
                    text = line[2:]
                    # Парсим **bold** в тексте
                    parts = []
                    remaining = text
                    while '**' in remaining:
                        before, _, after = remaining.partition('**')
                        if before:
                            parts.append({"type": "text", "text": {"content": before}})
                        if '**' in after:
                            bold, _, remaining = after.partition('**')
                            parts.append({"type": "text", "text": {"content": bold}, "annotations": {"bold": True}})
                        else:
                            remaining = after
                    if remaining:
                        parts.append({"type": "text", "text": {"content": remaining}})

                    children.append({
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {
                            "rich_text": parts if parts else [{"type": "text", "text": {"content": text}}]
                        }
                    })
        elif para.startswith('1. '):
            # Нумерованный список
            for line in para.split('\n'):
                if line and line[0].isdigit():
                    text = line.split('. ', 1)[1] if '. ' in line else line
                    children.append({
                        "object": "block",
                        "type": "numbered_list_item",
                        "numbered_list_item": {
                            "rich_text": [{"type": "text", "text": {"content": text}}]
                        }
                    })
        else:
            # Обычный параграф
            children.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": para}}]
                }
            })

    response = notion.pages.create(
        parent={"database_id": database_id},
        properties=page_properties,
        children=children,
        icon={"type": "emoji", "emoji": "📖"},
    )

    return response['id']


def generate_template(notion: Client, parent_id: str, lang: str, book_type: str, token: str):
    """Генерирует один шаблон (Book 1 или Book 2 для указанного языка)"""
    config = LANG_CONFIG[lang]
    data = load_data(lang)

    if book_type == 'book1':
        title = config['book1_title']
        subtitle = config['book1_subtitle']
    else:
        title = config['book2_title']
        subtitle = config['book2_subtitle']

    print(f"\n{'='*50}")
    print(f"Создаю: {title} ({lang.upper()})")
    print(f"{'='*50}")

    # 1. Создаём базу данных с свойствами
    print("1. Создаю базу данных...")
    db_id = create_database(notion, parent_id, title, lang, book_type, token)
    print(f"   ID: {db_id}")

    # 2. Создаём введение как первую запись
    print("2. Добавляю введение...")
    intro_id = create_intro_page(notion, db_id, lang, book_type)
    print(f"   Введение создано: {intro_id[:8]}...")

    # 3. Добавляем вопросы
    print("3. Добавляю вопросы...")
    total = add_questions_to_database(notion, db_id, data, lang, book_type)
    print(f"   Добавлено: {total} вопросов")

    print(f"\n✅ Шаблон '{title}' готов!")
    return db_id


# ============================================
# MAIN
# ============================================

def main():
    parser = argparse.ArgumentParser(description='Генератор Notion шаблонов Selfology')
    parser.add_argument('--token', required=True, help='Notion Integration Token')
    parser.add_argument('--parent-page', required=True, help='ID родительской страницы')
    parser.add_argument('--lang', choices=['ru', 'en', 'es', 'all'], default='all', help='Язык')
    parser.add_argument('--book', choices=['book1', 'book2', 'all'], default='all', help='Тип книги')
    parser.add_argument('--dry-run', action='store_true', help='Показать план без создания')

    args = parser.parse_args()

    # Определяем что создавать
    languages = ['ru', 'en', 'es'] if args.lang == 'all' else [args.lang]
    books = ['book1', 'book2'] if args.book == 'all' else [args.book]

    print(f"\n📚 Selfology Notion Template Generator")
    print(f"   Языки: {', '.join(languages)}")
    print(f"   Книги: {', '.join(books)}")
    print(f"   Всего шаблонов: {len(languages) * len(books)}")

    if args.dry_run:
        print("\n🔍 Dry run — шаблоны НЕ будут созданы")
        for lang in languages:
            for book in books:
                config = LANG_CONFIG[lang]
                title = config['book1_title'] if book == 'book1' else config['book2_title']
                data = load_data(lang)
                total_q = sum(len(q['questions']) for p in data['programs'] for q in p['blocks'])
                print(f"   • {title} ({lang.upper()}) — {total_q} вопросов")
        return

    # Инициализируем клиент
    notion = Client(auth=args.token)

    # Генерируем шаблоны
    results = []
    for lang in languages:
        for book in books:
            db_id = generate_template(notion, args.parent_page, lang, book, args.token)
            results.append({
                'lang': lang,
                'book': book,
                'database_id': db_id,
            })

    # Итоги
    print(f"\n{'='*50}")
    print("📊 ИТОГИ")
    print(f"{'='*50}")
    for r in results:
        config = LANG_CONFIG[r['lang']]
        title = config['book1_title'] if r['book'] == 'book1' else config['book2_title']
        print(f"✅ {title}")
        print(f"   Database ID: {r['database_id']}")

    print(f"\n🎉 Все {len(results)} шаблонов созданы!")


if __name__ == '__main__':
    main()

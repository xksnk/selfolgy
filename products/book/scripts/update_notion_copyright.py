#!/usr/bin/env python3
"""Обновление copyright в description Notion баз данных

Использование:
    python update_notion_copyright.py

Требует:
    - NOTION_API_KEY в переменных окружения или .env файле
    - База данных должна быть расшарена с интеграцией
"""

import os
import requests
from dotenv import load_dotenv

# Загружаем .env из корня проекта
load_dotenv('/home/ksnk/platforms/selfology-bot/.env')

NOTION_API_KEY = os.getenv('NOTION_API_KEY') or os.getenv('NOTION_TOKEN')

if not NOTION_API_KEY:
    print("❌ Ошибка: NOTION_API_KEY не найден")
    print("   Добавьте в .env: NOTION_API_KEY=secret_xxx")
    exit(1)

# Database IDs
DATABASES = {
    'ru': {
        'book1': 'cc6f060d-1957-4f44-876e-9edd29c827fa',
        'book2': '7f068703-fcb0-43d9-83e3-15d4dcee4637',
    },
    'en': {
        'book1': '38084469-80d0-4f7f-ad6a-11c09c581904',
        'book2': '915dab6b-69bf-456e-8c46-b0ee3dd70444',
    },
    'es': {
        'book1': '137f859c-8977-4064-aa78-5d0c14bb5446',
        'book2': '0d83e3d3-f235-4dd8-936a-4ced54a0de98',
    },
}

# Copyright тексты по языкам
COPYRIGHT_TEXTS = {
    'ru': [
        {
            "type": "text",
            "text": {"content": "© 2020-2025 ksnk / Selfology.me\n"}
        },
        {
            "type": "text",
            "text": {"content": "Персональная лицензия. Распространение запрещено.\n"}
        },
        {
            "type": "text",
            "text": {"content": "Условия использования: "},
        },
        {
            "type": "text",
            "text": {
                "content": "selfology.me/terms",
                "link": {"url": "https://selfology.me/terms"}
            }
        }
    ],
    'en': [
        {
            "type": "text",
            "text": {"content": "© 2020-2025 ksnk / Selfology.me\n"}
        },
        {
            "type": "text",
            "text": {"content": "Personal license. Distribution prohibited.\n"}
        },
        {
            "type": "text",
            "text": {"content": "Terms of use: "},
        },
        {
            "type": "text",
            "text": {
                "content": "selfology.me/terms",
                "link": {"url": "https://selfology.me/terms"}
            }
        }
    ],
    'es': [
        {
            "type": "text",
            "text": {"content": "© 2020-2025 ksnk / Selfology.me\n"}
        },
        {
            "type": "text",
            "text": {"content": "Licencia personal. Distribución prohibida.\n"}
        },
        {
            "type": "text",
            "text": {"content": "Términos de uso: "},
        },
        {
            "type": "text",
            "text": {
                "content": "selfology.me/terms",
                "link": {"url": "https://selfology.me/terms"}
            }
        }
    ],
}

HEADERS = {
    'Authorization': f'Bearer {NOTION_API_KEY}',
    'Content-Type': 'application/json',
    'Notion-Version': '2022-06-28'
}


def update_database_description(database_id: str, description: list, lang: str, book: str) -> bool:
    """Обновляет description базы данных"""
    url = f'https://api.notion.com/v1/databases/{database_id}'

    payload = {
        "description": description
    }

    try:
        response = requests.patch(url, headers=HEADERS, json=payload)

        if response.status_code == 200:
            print(f"✅ {lang.upper()} {book}: description обновлён")
            return True
        else:
            error = response.json()
            print(f"❌ {lang.upper()} {book}: ошибка {response.status_code}")
            print(f"   {error.get('message', error)}")
            return False

    except Exception as e:
        print(f"❌ {lang.upper()} {book}: {e}")
        return False


def main():
    print("🔄 Обновление copyright в Notion базах данных...\n")

    success = 0
    total = 0

    for lang, books in DATABASES.items():
        copyright_text = COPYRIGHT_TEXTS[lang]

        for book_name, db_id in books.items():
            total += 1
            if update_database_description(db_id, copyright_text, lang, book_name):
                success += 1

    print(f"\n{'='*40}")
    print(f"Результат: {success}/{total} баз обновлено")

    if success == total:
        print("✅ Все базы данных обновлены!")
    else:
        print("⚠️  Некоторые базы не обновились. Проверьте:")
        print("   1. NOTION_API_KEY корректный")
        print("   2. Интеграция добавлена к каждой базе")


if __name__ == '__main__':
    main()

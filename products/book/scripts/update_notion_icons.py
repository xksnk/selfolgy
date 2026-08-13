#!/usr/bin/env python3
"""
Обновляет иконки Notion баз данных для лёгкой идентификации
"""

import httpx
import argparse

# Наши 6 баз данных с новыми иконками
DATABASES = {
    # RU
    'cc6f060d-1957-4f44-876e-9edd29c827fa': {'name': 'RU Book 1 - 29 программ', 'icon': '🇷🇺'},
    '7f068703-fcb0-43d9-83e3-15d4dcee4637': {'name': 'RU Book 2 - Путь в глубину', 'icon': '🔴'},
    # EN
    '38084469-80d0-4f7f-ad6a-11c09c581904': {'name': 'EN Book 1 - 29 Programs', 'icon': '🇬🇧'},
    '915dab6b-69bf-456e-8c46-b0ee3dd70444': {'name': 'EN Book 2 - Path Within', 'icon': '🔵'},
    # ES
    '137f859c-8977-4064-aa78-5d0c14bb5446': {'name': 'ES Book 1 - 29 Programas', 'icon': '🇪🇸'},
    '0d83e3d3-f235-4dd8-936a-4ced54a0de98': {'name': 'ES Book 2 - Camino Interior', 'icon': '🟠'},
}


def update_database_icon(token: str, db_id: str, icon: str, name: str):
    """Обновляет иконку базы данных"""
    headers = {
        'Authorization': f'Bearer {token}',
        'Notion-Version': '2022-06-28',
        'Content-Type': 'application/json',
    }

    response = httpx.patch(
        f'https://api.notion.com/v1/databases/{db_id}',
        headers=headers,
        json={'icon': {'type': 'emoji', 'emoji': icon}},
        timeout=30.0
    )

    if response.status_code == 200:
        print(f"✅ {icon} {name}")
        return True
    else:
        print(f"❌ {name}: {response.text[:100]}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Обновление иконок Notion баз')
    parser.add_argument('--token', required=True, help='Notion Integration Token')
    args = parser.parse_args()

    print("🎨 Обновляю иконки баз данных...\n")

    success = 0
    for db_id, info in DATABASES.items():
        if update_database_icon(args.token, db_id, info['icon'], info['name']):
            success += 1

    print(f"\n✅ Обновлено: {success}/{len(DATABASES)}")


if __name__ == '__main__':
    main()

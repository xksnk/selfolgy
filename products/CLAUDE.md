# CLAUDE.md — Products Subproject

## Обзор

Подпроект для создания цифровых продуктов на основе базы вопросов Selfology.

**Источник данных:** `intelligent_question_core/data/selfology_master.json`
- 29 программ
- 190 кластеров (blocks)
- 650 вопросов
- 3 языка: RU, EN, ES

---

## Текущее состояние (Декабрь 2025)

### Phase 1: MVP ✅ DONE
- [x] 6 PDF книг (2 книги × 3 языка)
- [x] 6 Notion шаблонов (650 вопросов каждый)
- [x] Copyright protection (© 2020-2025 ksnk / Selfology.me)
- [x] Watermark скрипт для персонализации
- [x] Terms of Use (RU + EN)
- [x] Pricing Strategy

### Phase 2: Distribution (IN PROGRESS)
- [x] Lemon Squeezy Store (Global) — настройка магазина
- [x] Обложки продуктов (AI генерация через ghost-media)
- [ ] Landing Page selfology.me
- [ ] Boosty (Russia)
- [ ] Launch Campaign

---

## Защита авторских прав

### Copyright
```
© 2020-2025 ksnk / Selfology.me
All Rights Reserved
```

### Структура защиты в PDF
1. **Copyright page** (стр. 2) — юр. инфо + поле для email покупателя
2. **Footer** — "Selfology" на каждой странице
3. **Watermark** — email покупателя (visible + metadata)

### Watermark скрипт

```bash
# Активировать venv
source /home/ksnk/microservices/critical/selfology-bot/venv/bin/activate

# Добавить watermark
cd products/book/scripts
python add_watermark.py ../exports/ru/selfology-book1.pdf output.pdf --email "buyer@mail.ru"
```

**Что добавляет:**
- Email на copyright page (заполняет поле "Персональная копия")
- Footer: `Licensed to: buyer@mail.ru` на каждой странице
- Metadata: скрытый `/LicensedTo: buyer@mail.ru`

**Зависимости:** PyPDF2, reportlab (установлены в venv)

---

## Ценообразование

**Документ:** `products/docs/PRICING_STRATEGY.md`

| Продукт | USD | RUB | Платформа |
|---------|-----|-----|-----------|
| Single Book | $37 | 2,490₽ | Gumroad / Boosty |
| Bundle (оба) | $67 | 3,990₽ | Gumroad / Boosty |

**Ключевое:**
- Россия: Gumroad НЕ работает → Boosty / Lava.top
- Позиционирование: "цифровая самотерапия", не "Notion шаблон"
- Не продавать "650 вопросов" → продавать "15-минутную привычку"

---

## Книги PDF

### Книга 1: "29 программ самопознания"
- Тематический подход (по программам)
- ~228 страниц (RU)
- Пользователь выбирает тему → проходит кластеры

### Книга 2: "Путь в глубину"
- Прогрессивный подход (по уровням)
- ~202 страницы (RU)
- Foundation → Exploration → Integration

### Языки
| Язык | Book 1 | Book 2 |
|------|--------|--------|
| RU | ✅ | ✅ |
| EN | ✅ | ✅ |
| ES | ✅ | ✅ |

---

## Команды генерации

```bash
cd /home/ksnk/microservices/critical/selfology-bot/products/book/latex

# Генерация + компиляция (RU)
python3 generate_book1.py --lang ru && xelatex selfology-book1.tex && xelatex selfology-book1.tex
python3 generate_book2.py --lang ru && xelatex selfology-book2.tex && xelatex selfology-book2.tex

# Другие языки
python3 generate_book1.py --lang en && xelatex selfology-book1-en.tex && xelatex selfology-book1-en.tex
python3 generate_book1.py --lang es && xelatex selfology-book1-es.tex && xelatex selfology-book1-es.tex

# Копирование в exports
cp selfology-book*.pdf ../exports/ru/    # для RU
cp selfology-book*-en.pdf ../exports/en/  # для EN
cp selfology-book*-es.pdf ../exports/es/  # для ES
```

**Важно:** xelatex запускать дважды для корректного TOC

---

## Структура папок

```
products/
├── CLAUDE.md                    ← этот файл
├── README.md                    ← roadmap продуктов
├── docs/
│   ├── PRICING_STRATEGY.md      ← стратегия ценообразования
│   └── TERMS.md                 ← условия использования (RU+EN)
└── book/
    ├── scripts/
    │   ├── add_watermark.py     ← персонализация PDF для покупателя
    │   ├── generate_book1.py    ← генератор Book 1 (в latex/)
    │   ├── generate_book2.py    ← генератор Book 2 (в latex/)
    │   ├── merge_databases.py   ← мёрдж баз данных
    │   └── validate_questions.py
    ├── latex/
    │   ├── selfology-book.sty   ← стили LaTeX + copyright page
    │   ├── generate_book1.py    ← генератор .tex для Book 1
    │   ├── generate_book2.py    ← генератор .tex для Book 2
    │   └── *.tex, *.pdf         ← сгенерированные файлы
    └── exports/
        ├── ru/                  ← готовые PDF (RU)
        ├── en/                  ← готовые PDF (EN)
        └── es/                  ← готовые PDF (ES)
```

---

## Интеграция с сайтом (TODO)

### Gumroad Webhook → Watermark
```
1. Покупатель оплачивает на Gumroad
2. Gumroad webhook → наш сервер
3. Сервер запускает add_watermark.py с email покупателя
4. Персонализированный PDF отправляется покупателю
```

### Boosty (Россия)
- Ручная обработка или интеграция через API
- Цены в RUB напрямую

---

## Notion Templates

**Database IDs:**
| Шаблон | Database ID |
|--------|-------------|
| RU Book 1 | `cc6f060d-1957-4f44-876e-9edd29c827fa` |
| RU Book 2 | `7f068703-fcb0-43d9-83e3-15d4dcee4637` |
| EN Book 1 | `38084469-80d0-4f7f-ad6a-11c09c581904` |
| EN Book 2 | `915dab6b-69bf-456e-8c46-b0ee3dd70444` |
| ES Book 1 | `137f859c-8977-4064-aa78-5d0c14bb5446` |
| ES Book 2 | `0d83e3d3-f235-4dd8-936a-4ced54a0de98` |

---

## Принципы дизайна

- **Минимализм** — но смелый, с контрастом
- **Швейцарская типографика** — современная интерпретация
- **Воздух** — пространство для рефлексии
- **Безопасность** — визуальные сигналы глубины
- **Прогресс** — ощущение движения вперёд

---

## 🎨 Генерация обложек продуктов (NEW)

**Проект:** `/home/ksnk/publishing/hub`

### Готовые обложки:

```
ghost-media/media/selfology/products/
├── lead-magnet/
│   ├── en/
│   │   ├── cover.png      ✅ Обложка
│   │   └── preview.png    ✅ Превью с содержимым
│   ├── ru/                (TODO)
│   └── es/                (TODO)
├── book1/                 (TODO)
├── book2/                 (TODO)
└── sampler/               (TODO)
```

### Как генерировать обложки:

```bash
cd /home/ksnk/publishing/hub
source venv/bin/activate

# Генерация обложки
python -m api.generate_selfology_covers --product free_program
python -m api.generate_selfology_covers --product book1
python -m api.generate_selfology_covers --product book2

# Тест (показать промпт)
python -m api.generate_selfology_covers --product free_program --test
```

### Фирменные цвета Selfology (для обложек):

| Цвет | HEX | Продукт |
|------|-----|---------|
| Soul Purple | `#7C3AED` | Lead Magnet |
| Insight Teal | `#06B6D4` | Book 1 |
| Depth Indigo | `#1E1B4B` | Book 2 |
| Warmth Amber | `#F59E0B` | Sampler |

### Художники-референсы:
- Hilma af Klint (25%) — духовная абстракция
- Wassily Kandinsky (25%) — эмоции через цвет
- Vincent van Gogh (20%) — экспрессивные мазки
- James Turrell (15%) — свет и пространство
- Agnes Martin (15%) — медитативный минимализм

**Документация:** `ghost-media/docs/img-prompts/selfology/README.md`

---

*Обновлено: 5 Декабря 2025*

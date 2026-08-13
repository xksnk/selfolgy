# Selfology Digital Products

Подпроект для создания digital-продуктов на основе ядра вопросов.

## Источник данных

**Ядро**: [`../intelligent_question_core/data/selfology_programs_v2.json`](../intelligent_question_core/data/selfology_programs_v2.json)

```
version: 2.0
generated_at: 2025-11-29
```

---

## Структура данных

### Иерархия

```
29 Программ
  └── 190 Кластеров (блоков)
        └── 674 Вопроса
```

### Программа (Program)

| Поле | Тип | Описание |
|------|-----|----------|
| `id` | string | Уникальный ID программы |
| `name` | string | Название программы |
| `blocks` | array | Массив кластеров |

### Кластер (Block)

| Поле | Тип | Описание |
|------|-----|----------|
| `id` | string | Уникальный ID кластера |
| `sequence` | int | Порядок в программе (1, 2, 3...) |
| `name` | string | Название кластера |
| `description` | string | Краткое описание |
| `type` | enum | `Foundation` / `Exploration` / `Integration` |
| `questions` | array | Массив вопросов |
| `block_metadata` | object | Метаданные для AI-системы |

### Вопрос (Question)

| Поле | Тип | Описание |
|------|-----|----------|
| `id` | string | Уникальный ID вопроса |
| `position` | int | Глобальная позиция в программе |
| `position_in_block` | int | Позиция внутри кластера |
| `text` | string | Текст вопроса |
| `format` | enum | `ai_only` / `book_only` / `both` |

### Метаданные кластера (block_metadata)

| Поле | Значения | Описание |
|------|----------|----------|
| `base_journey_stage` | `ENTRY` / `EXPLORATION` / `INTEGRATION` | Этап путешествия |
| `base_depth_range` | `SURFACE` → `CONSCIOUS` → `EDGE` → `SHADOW` → `CORE` | Диапазон глубины |
| `base_energy_dynamic` | `OPENING` / `NEUTRAL` / `PROCESSING` / `HEAVY` / `HEALING` | Энергетика |
| `base_safety_minimum` | 1-5 | Минимальный уровень безопасности |
| `base_complexity_range` | [min, max] | Диапазон сложности (1-5) |
| `base_emotional_weight_range` | [min, max] | Эмоциональный вес (1-5) |

---

## Форматы вопросов

| Формат | Где используется |
|--------|------------------|
| `ai_only` | Только в боте (интерактивный диалог) |
| `book_only` | Только в книге (для самостоятельной работы) |
| `both` | И в боте, и в книге |

---

## Статистика по волнам

| Волна | Кластеров | Вопросов | Назначение |
|-------|-----------|----------|------------|
| ENTRY | 32 | 118 | Знакомство, ориентация |
| EXPLORATION | 120 | 402 | Исследование, углубление |
| INTEGRATION | 38 | 154 | Синтез, завершение |

---

## Структура подпроекта

```
products/
├── book/              # Книга-воркбук
├── cards/             # Карточная колода
├── exports/           # Готовые экспорты
├── scripts/           # Скрипты генерации
├── docs/              # Стратегии и документация
│   └── PRICING_STRATEGY.md  # Ценообразование и запуск
├── archive/           # Старые версии
└── README.md          # Этот файл
```

---

## Продукты (Roadmap)

### Phase 1: MVP ✅ DONE
- [x] **PDF книги** — 2 книги × 3 языка = 6 PDF
  - Book 1: "29 программ самопознания" (по темам)
  - Book 2: "Путь в глубину" (по уровням)
  - Языки: RU, EN, ES
- [x] **Notion шаблоны** — 6 интерактивных баз данных
  - 650 вопросов в каждой
  - Трекинг прогресса (чекбоксы)
  - Свойства: Depth, Time, Cluster, Program

### Phase 2: Protection & Pricing ✅ DONE
- [x] **Pricing Strategy** — [📊 PRICING_STRATEGY.md](docs/PRICING_STRATEGY.md)
  - Single: $37 / 2,490₽
  - Bundle: $67 / 3,990₽
- [x] **PDF Protection** — copyright page + watermark скрипт
  - © 2020-2025 ksnk / Selfology.me
  - Персонализация с email покупателя
- [x] **Notion Copyright** — description во всех 6 базах
- [x] **Terms of Use** — [📜 TERMS.md](docs/TERMS.md)

### Phase 3: Distribution (IN PROGRESS) — December 2025

- [ ] **Gumroad Store** — основная площадка (Global)
- [ ] **Boosty** — для России (Gumroad не работает)
- [x] **Landing Page** — selfology.me (структура и тексты готовы)
- [x] **Free Program** — лид-магнит для email capture
- [ ] **ConvertKit** — email automation + delivery
- [ ] **Автоматизация watermark** — webhook → скрипт → email
- [ ] **Launch Campaign** — email + social

---

#### ⚠️ ВОПРОС О ЦЕНАХ (требует решения)

Текущие цены кажутся высокими. Варианты:

| Тир | Текущая | Альтернатива 1 | Альтернатива 2 |
|-----|---------|----------------|----------------|
| Essential (PDF) | $37 | $27 | $19 |
| Interactive (PDF+Notion) | $67 | $47 | $37 |
| Founder (всё + бот) | $127 | $97 | $67 |

**Факторы:**
- Конкуренты (Notion шаблоны): $9-29
- Self-help книги: $15-30
- Онлайн-курсы: $50-200
- Наш контент: 650 вопросов, 29 программ, 3 языка

**TODO:** Провести анализ конкурентов и принять решение.

---

#### Free Program (лид-магнит)

| Язык | Файл | Вопросов |
|------|------|----------|
| EN | `exports/en/selfology-free-program-en.pdf` | 22 |
| RU | `exports/ru/selfology-free-program-ru.pdf` | 22 |
| ES | `exports/es/selfology-free-program-es.pdf` | 22 |

**Программа:** "Think About Life" / "Подумать о жизни"
- 8 блоков: от настоящего момента до образа будущего
- 22 вопроса (3.4% от полного продукта)
- Полноценный опыт, не обрезки

**Доставка:** ConvertKit welcome email со ссылкой на PDF

---

#### Landing Page Structure (EN) — December 2025

**1. Hero**
```
Know Yourself Through the Right Questions.
29 Programs. 650 Questions. One Journey Inward.

Career changes. Empty success. Sunday dread.
You're not broken. You just need the right questions.

[Start Free Program]
```

**2. Aquarium (метафора)**
```
## Why Most Self-Help Doesn't Work

Imagine your mind as an aquarium.
Top 10-20% — clear water. What you think you know.
Bottom 80-90% — murky. What's actually driving you.

Most advice stays at the surface.
Selfology reaches deeper — through questions designed to bypass your usual thinking.
```

**3. How It Works**
```
1. Choose what resonates — Pick a program
2. Sit with the questions — Bypass surface thinking
3. Write your answers — Turn feelings into insights
4. Notice what emerges — See your patterns

Two paths: By Topic (jump to what matters) or By Depth (full journey).
```

**4. Programs (29 реальных из базы)**
```
Foundation (5-10 min): Life Check-In, Energy Audit, Health Reflection...
Exploration (15-20 min): Career & Business, Fear Work, AI Anxiety, Impostor Syndrome...
Integration (25-30 min): Burnout Recovery, Healing the Past, Parenting Guilt...
```

**5. Testimonials**
```
"It's like being your own psychologist." — Polina
"My therapist's exercises overlap with these questions." — Professional, 30
```

**6. Pricing**
```
Essential — $37 (или ниже после решения)
- PDF, 29 программ, lifetime access

Interactive — $67 (POPULAR)
- + Notion шаблон, трекинг прогресса

Founder — $127
- + Early bot access, all future updates
```

**7. FAQ (8 вопросов)**
- Is this therapy? No.
- How long? 5-30 min per session
- Formats? PDF / Notion / Bot
- Languages? EN, RU, ES
- Guarantee? No refunds, but free trial first

**8. Author**
```
10 years of searching. ADHD diagnosis at 30.
50+ coaching clients. 400+ Selfology users.
I built this because nothing else worked for me.
```

**9. Footer**
```
Email capture → Free program
hello@selfology.me
© 2020-2025 ksnk / Selfology.me
```

---

#### Страницы для удаления/упрощения

- ❌ /bot (waitlist) — интегрировать в Founder tier
- ❌ /aquarium — перенести на главную
- ❌ /products (formats) — дублирует pricing
- ❌ /contact — достаточно email в footer

#### Privacy Policy

Обновлена для всех продуктов: сайт + PDF + Notion + Telegram бот + AI.
Файл: нужно создать на сайте

### Phase 4: AI Enhancement (TODO)
- [ ] **Notion AI Integration** — автоанализ ответов (см. детали ниже)
- [ ] **Tiered Pricing** — Basic / Plus / Pro версии на платформах

### Phase 5: Expansion (Q2 2025)
- [ ] **Карточная колода** — 190 карт по кластерам
- [ ] **Мобильное приложение** — iOS/Android
- [ ] **Telegram Mini App** — интеграция с ботом

---

## Текущие ресурсы

### Notion Templates (Production)
| Шаблон | Database ID | Вопросов |
|--------|-------------|----------|
| 🇷🇺 RU Book 1 | `cc6f060d-1957-4f44-876e-9edd29c827fa` | 650 |
| 🔴 RU Book 2 | `7f068703-fcb0-43d9-83e3-15d4dcee4637` | 650 |
| 🇬🇧 EN Book 1 | `38084469-80d0-4f7f-ad6a-11c09c581904` | 650 |
| 🔵 EN Book 2 | `915dab6b-69bf-456e-8c46-b0ee3dd70444` | 650 |
| 🇪🇸 ES Book 1 | `137f859c-8977-4064-aa78-5d0c14bb5446` | 650 |
| 🟠 ES Book 2 | `0d83e3d3-f235-4dd8-936a-4ced54a0de98` | 650 |

### PDF Books
| Язык | Book 1 | Book 2 | Free Program |
|------|--------|--------|--------------|
| 🇷🇺 RU | ✅ `exports/ru/selfology-book1.pdf` | ✅ `exports/ru/selfology-book2.pdf` | ✅ `exports/ru/selfology-free-program-ru.pdf` |
| 🇬🇧 EN | ✅ `exports/en/selfology-book1-en.pdf` | ✅ `exports/en/selfology-book2-en.pdf` | ✅ `exports/en/selfology-free-program-en.pdf` |
| 🇪🇸 ES | ✅ `exports/es/selfology-book1-es.pdf` | ✅ `exports/es/selfology-book2-es.pdf` | ✅ `exports/es/selfology-free-program-es.pdf` |

---

## Notion AI Properties (Phase 2)

### Концепция
Для пользователей с подпиской Notion AI — автоматический анализ ответов.

### AI-свойства (Autofill Properties)

| Свойство | Эмодзи | Назначение |
|----------|--------|------------|
| Reflection | 🪞 | Глубинный анализ ответа |
| Pattern | 🎯 | Выявленный паттерн поведения/мышления |
| Insight | 💡 | Ключевой инсайт |
| Next Step | ⚡ | Рекомендация следующего действия |

### Промпты для AI-свойств

**🪞 Reflection:**
```
Проанализируй ответ пользователя на вопрос "{Question}".
Выяви глубинные убеждения, эмоции и мотивы.
Ответь 2-3 предложениями на языке пользователя.
Будь тёплым, но проницательным.
```

**🎯 Pattern:**
```
На основе ответа "{Answer}" на вопрос "{Question}",
определи повторяющийся паттерн мышления или поведения.
Формат: "[Название паттерна]: краткое описание"
Пример: "Избегание конфликта: склонность уступать для сохранения мира"
```

**💡 Insight:**
```
Сформулируй один ключевой инсайт из ответа пользователя.
Это должно быть что-то, что пользователь мог не осознавать.
Формат: одно предложение, начинающееся с "Возможно..."
```

**⚡ Next Step:**
```
Предложи одно конкретное действие на основе анализа.
Действие должно быть выполнимым в течение недели.
Формат: глагол + что сделать + зачем (кратко)
```

### Tiered Pricing Model

| Версия | Цена | Что включено |
|--------|------|--------------|
| **Basic** | $9 | PDF книги (6 шт) |
| **Plus** | $19 | PDF + Notion шаблоны (без AI) |
| **Pro** | $39 | PDF + Notion + AI Properties + Updates |

*Требование:* Для AI Properties нужна подписка Notion AI ($10/мес)

---

## Защита контента и стратегия продаж

### Copyright (автоматический)

```
© 2024-2025 Selfology.me
All Rights Reserved / Все права защищены
```

Авторское право возникает автоматически в момент создания. Регистрация не требуется.

### Стратегия защиты по продуктам

| Продукт | Защита | Эффективность | Роль в воронке |
|---------|--------|---------------|----------------|
| **PDF** | Watermark + email | Высокая | Основной продукт |
| **Notion Basic** | Нет (технически невозможно) | - | Лид-магнит |
| **Notion Pro + AI** | Промпты в твоём аккаунте | Высокая | Premium value |

### PDF Protection (TODO)

**Реально работает:**
- [x] Водяной знак с email покупателя — **ГЛАВНАЯ ЗАЩИТА** (страх деанона)
- [ ] Пароль на редактирование (легко обойти, но отпугивает)

**Не работает:**
- Запрет копирования — обходится скриншотом/OCR
- DRM — требует подписку, отпугивает покупателей

**Инструменты:**
```bash
# Watermark через PyPDF2/reportlab
python products/book/scripts/add_watermark.py --email "buyer@email.com" input.pdf output.pdf
```

### Notion Templates — реальность

**Факт:** Любой может скопировать/экспортировать Notion шаблон. Техническая защита невозможна.

**Решение:** Notion — это лид-магнит, не защищённый продукт.

**Ценность Pro версии:**
1. AI-промпты работают только в твоём workspace
2. Обновления и новые вопросы
3. Поддержка автора

### О проекте (для landing page)

> **Selfology** — инструмент глубокого самопознания, созданный
> психологом и разработчиком.
>
> Все средства от продажи продуктов направляются на лечение
> и реабилитацию автора.
>
> Покупая этот продукт, вы получаете качественный инструмент
> для работы над собой и помогаете человеку восстановить здоровье.

---

## Архив

Старые версии экспортов находятся в `archive/`:
- `selfology_book_book_only.md` — первая версия книги
- `selfology_book_book_only.html` — HTML версия

# AI Core — Архитектура цифровой личности Selfology Bot

> Единый справочник всех AI-систем проекта. Читать перед изменением любого AI-компонента.

## 1. Миссия и принципы

**Selfology** — AI-коуч уровня профессионала с 20-летним опытом. Цель: построить **максимально точное цифровое зеркало** реального человека и помогать ему разбираться в себе, подсказывая его же мысли и слова.

### Приоритеты выбора технологий (в порядке важности)

1. **Качество русского языка** — естественность, психологическая точность
2. **Точность цифровой личности** — отпечаток реального человека (факты + душевная структура)
3. **Безопасность** — кризис-детекция с нулём false negatives
4. **Grounded responses** — AI цитирует слова пользователя, ссылается на его ответы
5. **Экономия** — вторична, только при сохранении качества

### Anti-sycophancy guards

Sycophancy (поддакивание) — главный риск AI-терапии (NEJM 2025). Защиты:
- Запрещённые фразы в промпте: филлеры, обесценивание, списки советов
- Grounded generation: AI обязан ссылаться на конкретные данные профиля
- Лимит 100 слов: короткие ответы = меньше "воды"
- Claude Sonnet для кризисных ситуаций (наименее sycophantic модель)

---

## 2. Система цифровой личности (6 слоёв)

### Data Flow

```
СБОР              АНАЛИЗ             ХРАНИЛИЩЕ         ИЗВЛЕЧЕНИЕ        ЧАТ              ОТОБРАЖЕНИЕ
━━━━━━━━          ━━━━━━━            ━━━━━━━━━         ━━━━━━━━━━        ━━━              ━━━━━━━━━━━
657 вопросов      AnswerAnalyzer     PostgreSQL        MemoryManager     ChatCoachService  /profile
29 программ  ──→  (GPT-4o-mini)  ──→ digital_     ──→ Redis cache  ──→  6 компонентов ──→ Telegram
unified_v3.json   TraitExtractor     personality       Qdrant fallback   build_ai_prompt
                  PersonalityExtr.   Qdrant vectors    PG fallback       AI response
                  EmbeddingCreator   answer_analysis
                                     ↓
                              analysis_pipeline
                              завершает → ИНВАЛИДАЦИЯ
                              Redis кешей
```

### Слой 1: Сбор данных (Collection)

| Компонент | Файл | Роль |
|-----------|------|------|
| Question Source | `data/selfology_unified_v3.json` | 657 вопросов + 1638 связей + metadata |
| ClusterRouter | `selfology_bot/services/onboarding/cluster_router.py` | Выбор следующего кластера/вопроса |
| OrchestratorV2 | `selfology_bot/services/onboarding/orchestrator_v2.py` | Координация flow, сохранение ответов |
| FatigueDetector | `selfology_bot/services/onboarding/fatigue_detector.py` | HEAVY->HEALING safety |

**Хранение ответов**: `PG: user_answers_v2` (session_id, question_id, raw_answer, analysis_status)

**Чат-сообщения тоже анализируются**: `ChatCoachService._run_full_analysis_on_chat()` запускает ПОЛНЫЙ AnalysisPipeline в фоне для сообщений >50 символов. Тот же pipeline что и для онбординга.

### Слой 2: Анализ (Analysis) -- AI-intensive

| Компонент | Файл | Модель | Вход | Выход |
|-----------|------|--------|------|-------|
| AnswerAnalyzer | `selfology_bot/analysis/answer_analyzer.py` | mini/4o/claude | Вопрос + ответ + контекст | Big Five, mood, insights, keywords (JSON) |
| TraitExtractor | `selfology_bot/analysis/trait_extractor.py` | Нет AI | AI analysis JSON | Нормализованные Big Five scores (0.0-1.0) |
| PersonalityExtractor | `selfology_bot/analysis/personality_extractor.py` | gpt-4o | Ответ + question metadata | Identity, goals, barriers, values, skills (JSON) |
| EmbeddingCreator | `selfology_bot/analysis/embedding_creator.py` | embed-3-small | Personality summary text | 1536D vector |

**Оркестрация**: `analysis_pipeline.py` — async background, запускается после каждого ответа.

### Слой 3: Хранилище (Storage)

| Система | Данные | Таблица/Коллекция |
|---------|--------|-------------------|
| **PostgreSQL** | Source of truth: identity, interests, goals, barriers, values, skills, Big Five, current_state | `selfology.digital_personality` |
| **PostgreSQL** | AI-инсайты по каждому ответу | `selfology.answer_analysis` |
| **Qdrant** | Текущий вектор личности (1536D) | `personality_profiles` |
| **Qdrant** | История изменений (~132 снимков/user) | `personality_evolution` |
| **Redis** | Кеш профиля для чата (TTL 24ч) | `profile_cache:{user_id}` |
| **Redis** | Кеш досье (TTL 1ч) | `dossier:{user_id}` |

**Инвалидация**: `analysis_pipeline.py:265` — `r.delete("profile_cache:...", "dossier:...")` после обновления профиля.

**Source tracking**: Каждый элемент (goal, barrier, interest) имеет `source: "onboarding"/"chat"` и `created_at: "2026-03-22"`. При merge — свежие данные обновляют старые, не дублируют.

### Слой 4: Извлечение для чата (Retrieval)

| Компонент | Файл | Стратегия |
|-----------|------|-----------|
| MemoryManager | `services/chat_coach/memory.py` | Redis cache → Qdrant → PG fallback |
| DossierService | `selfology_bot/services/chat/user_dossier_service.py` | Сжатие 72+ целей в 500 токенов |
| DossierCache | `selfology_bot/services/chat/dossier_cache.py` | Redis GET→miss→build→SET (TTL 1ч) |

**UserContext** (загружается на каждое сообщение):
- `personality_profile` — Big Five + traits (из кеша или Qdrant/PG)
- `digital_profile` — interests, goals, barriers, values, skills (из кеша или PG)
- `onboarding_answers` — ответы на вопросы (из кеша или PG)
- `context_stories` — дилеммы и цели (из кеша или PG)
- `recent_messages` — всегда свежие из PG
- `current_mood` — вычисляется по последним сообщениям
- `conversation_stage` — initial → getting_acquainted → building_rapport → deep_coaching

### Слой 5: AI-чат (Chat)

| Компонент | Файл | Роль |
|-----------|------|------|
| ChatCoachService | `services/chat_coach/service.py` | Оркестрация 6 компонентов |
| PromptBuilder | `services/chat_coach/prompts.py` | STATIC_SYSTEM_PROMPT + dynamic context |
| ResponseHandler | `services/chat_coach/response_handler.py` | AI вызов + post-processing |
| EnhancedAIRouter | `coach/components/enhanced_ai_router.py` | Выбор модели по контексту |
| AdaptiveCommunicationStyle | `coach/components/adaptive_communication_style.py` | Адаптация тона по Big Five |
| DeepQuestionGenerator | `coach/components/deep_question_generator.py` | Follow-up вопросы |
| MicroInterventions | `coach/components/micro_interventions.py` | Поведенческие nudges |
| ConfidenceCalculator | `coach/components/confidence_calculator.py` | Scoring уверенности |
| VectorStorytelling | `coach/components/vector_storytelling.py` | Нарративы из Qdrant |

### Слой 6: Отображение (Display)

| Компонент | Файл | Выход |
|-----------|------|-------|
| ProfileHandler | `selfology_bot/bot/handlers/profile.py` | Telegram: Big Five + цели + интересы |
| SessionReporter | `selfology_bot/services/onboarding/session_reporter.py` | Telegram: итоги сессии |

---

## 3. AI Call Sites (7 штук)

### Инвентаризация

| # | Call Site | Файл | Модель | Свой клиент? | Prompt Caching | Качество |
|---|-----------|------|--------|-------------|----------------|----------|
| 1 | **Chat Coach** | `response_handler.py:97` | mini/4o/claude | AIClientManager | **Да** (static/dynamic split) | Критично |
| 2 | **Answer Analyzer** | `answer_analyzer.py:71,79` | mini/4o/claude | Legacy (свой) | **Да** (STATIC_ANALYSIS_SYSTEM_PROMPT) | Критично |
| 3 | **Personality Extractor** | `personality_extractor.py:45` | gpt-4o | Legacy (свой) | **Да** (STATIC_EXTRACTION_PROMPT) | Критично |
| 4 | **Dossier Builder** | `dossier_builder.py:47` | conditional | Через service | Частично | Средне |
| 5 | **Query Rewriter** | `vector_service.py:168` | mini | Свой | **Нет** | Рутина |
| 6 | **Embeddings** (3 дубля) | `embedding_api.py` + `vector_service.py` + `message_embedding_service.py` | embed-3-small | 3 клиента | Локальный хеш | OK |
| 7 | **Trait Extractor** | `trait_extractor.py` | Нет AI | — | — | Post-processing |

### Архитектурные проблемы

1. **Dual Client Pattern**: `answer_analyzer.py` и `personality_extractor.py` создают свои `AsyncOpenAI()`/`AsyncAnthropic()` в обход `AIClientManager`. Prompt caching добавлен (Mar 2026), но мониторинг usage отдельный от центрального.
2. **3 embedding сервиса**: VectorService, EmbeddingApiClient, MessageEmbeddingService — все используют `text-embedding-3-small` (1536D), все создают свой `AsyncOpenAI()`. Дублирование кода.
3. **Circular import**: `response_handler.py:86` — `from selfology_bot.ai.router import AIModel` внутри метода.

### Quality-first матрица выбора моделей

| Use Case | Критерий | Лучшая модель | Обоснование |
|----------|----------|---------------|-------------|
| **Коучинг (чат)** | Русский, эмпатия, нюансы | **Claude Sonnet 4.6** | Наименее sycophantic, лучший русский |
| **Анализ личности** | Точность Big Five, инсайты | **GPT-4o / Claude Sonnet** | Мини-модели теряют нюансы |
| **JSON extraction** | Надёжность структуры | **GPT-4.1-mini + structured outputs** | `strict: true` = 0% ошибок парсинга |
| **Кризис-детекция** | 0 false negatives | **Claude Sonnet 4.6** | NEJM 2025: лучше детектит реальную опасность |
| **Embeddings** | Семантическая точность | **text-embedding-3-small** | 1536D достаточно, проверено |
| **Query rewrite** | Скорость | **GPT-4o-mini / 4.1-nano** | Рутина, качество не критично |

**Важно**: Текущий routing (80% mini) может быть слишком слабым для "коуча с 20-летним опытом". См. Plan 3.

---

## 4. Prompt Architecture

### System Prompt (Chat Coach)

**Файл**: `services/chat_coach/prompts.py`

```
STATIC_SYSTEM_PROMPT (~1078 токенов, кешируется)
├── КТО ТЫ — КПТ-терапевт + коуч
├── МЕТОД ОТВЕТА — иерархия 5 шагов (reflect→validate→clarify→reframe→activate)
├── КПТ-ИНСТРУМЕНТЫ — 5 техник
├── ПРИМЕРЫ СОКРАТИЧЕСКОГО ДИАЛОГА — 3 примера
├── GROW-МОДЕЛЬ — 4 шага для бизнес-запросов
├── ВЫБОР ТЕХНИКИ — таблица состояние→техника
├── ФОРМАТ ОТВЕТА — max 100 слов, цитируй профиль, одна тема
├── КРИЗИС — безопасность, телефон помощи
└── ЗАПРЕЩЕНО — филлеры, sycophancy, вы-форма

DYNAMIC PROMPT (меняется каждый запрос)
├── ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ — Big Five + interests + goals + barriers
└── КОНТЕКСТ РАЗГОВОРА — mood + stage + intent + intensity + technique hint
```

**Возвращает**: `dict {"static": str, "dynamic": str}` — НЕ строку.

### Anti-sycophancy guards (prompts.py)

Запрещённые фразы:
- "Я понимаю что это сложно" / "Спасибо что поделился" — филлеры
- "Это нормально" / "Многие через это проходят" — обесценивание
- "Важно", "интересно", "замечательно" — паразиты
- "Вы должны" / "Вам стоит" — директивность
- Списки советов (1. 2. 3.)
- Диагнозы и ярлыки

### Grounded generation (ACTIVE)

AI получает raw ответы пользователя в секции "СЛОВА ПОЛЬЗОВАТЕЛЯ" (5 последних, ~500 токенов).
AI обязан:
- Цитировать профиль: "ты говорил...", "среди твоих целей..."
- При отражении использовать ТОЧНЫЕ слова человека
- Если не знает — "я не уверен, уточни" (не выдумывать)

---

## 5. Caching & Performance

### Prompt Caching

| Провайдер | Механизм | Экономия | Файл | Статус |
|-----------|----------|----------|------|--------|
| **Anthropic** | `cache_control: {"type": "ephemeral"}` на static блоке | 90% на cached tokens | `clients.py:52-64` | **Активно** (Chat Coach) |
| **OpenAI** | Автоматический prefix caching (>1024 tokens) | 50-75% | `clients.py:107-113` | **Активно** (Chat Coach) |

**Мониторинг**: В логах `Anthropic cache: read=N` и `OpenAI cache: N/M tokens cached`.

### Redis Caching

| Ключ | TTL | Что кешируется | Инвалидация |
|------|-----|---------------|-------------|
| `profile_cache:{user_id}` | 24ч | personality, answers, stories, digital_profile | `analysis_pipeline.py:265` |
| `dossier:{user_id}` | 1ч | Сжатое досье (500 токенов) | `analysis_pipeline.py:265` |

### Принцип: скорость БЕЗ потери качества

Кешируются только **стабильные** данные (профиль меняется после онбординга, не между сообщениями). Динамические данные (mood, stage, history) — всегда свежие из БД.

---

## 6. Roadmap (Plans 2-4)

### Plan 2: Quality-first caching для Analysis layer -- DONE (Mar 2026)

**Результат**: Prompt caching добавлен в Answer Analyzer и Personality Extractor.

| Задача | Файл | Что делать |
|--------|------|-----------|
| ~~Выделить static промпт в AnswerAnalyzer~~ | `answer_analyzer.py` | **DONE**: `STATIC_ANALYSIS_SYSTEM_PROMPT` (~1108 tokens) |
| ~~Добавить cache_control Anthropic~~ | `answer_analyzer.py` | **DONE**: cache_control на system блоке |
| ~~Выделить static промпт в PersonalityExtractor~~ | `personality_extractor.py` | **DONE**: `STATIC_EXTRACTION_PROMPT` (~1040 tokens) |
| Перевести на AIClientManager | оба файла | **TODO**: убрать legacy клиенты (Plan 3) |
| Structured Outputs | `answer_analyzer.py` | **TODO**: `response_format` → structured outputs (Plan 3) |

### Plan 3: Углубление personality

**Цель**: Точнее строить цифровую личность, пересмотреть routing моделей.

| Задача | Описание |
|--------|----------|
| Пересмотреть chat routing | 80% mini → Claude Sonnet / GPT-4o для глубины |
| Personality validation | Проверка: извлечённые трейты ↔ реальные ответы |
| Structured Outputs для анализа | JSON schema гарантирует полноту данных |
| Embedding-based Big Five | Дополнительный классификатор на embeddings |
| Chat history compression | Суммаризация старых сообщений для большего контекста |

### Plan 4: Grounding & memory -- PARTIAL (Mar 2026)

**Результат**: Raw ответы пользователя теперь передаются в AI промпт (секция "СЛОВА ПОЛЬЗОВАТЕЛЯ").

| Задача | Статус |
|--------|--------|
| ~~Цитирование ответов~~ | **DONE**: 5 последних ответов в dynamic prompt, AI может цитировать |
| Semantic memory search | **TODO**: искать похожие прошлые ответы по embeddings |
| Подтверждение/опровержение | **TODO**: пользователь может согласиться или скорректировать |
| Personality evolution display | **TODO**: показывать как менялись трейты со временем |

---

## 7. Best Practices

### Russian-language models (2026)

| Модель | Русский язык | Психология | Sycophancy | Цена input/MTok |
|--------|-------------|------------|------------|-----------------|
| Claude Sonnet 4.6 | Отлично | Отлично | Низкий | $3.00 |
| GPT-4o | Хорошо | Хорошо | Средний | $2.50 |
| GPT-4.1-mini | Хорошо | Средне | Средний | $0.40 |
| GPT-4o-mini | Средне | Средне | Высокий | $0.15 |
| GPT-4.1-nano | Средне | Ниже среднего | Высокий | $0.10 |

### CAG vs RAG: когда что использовать

| Данные | Подход | Почему |
|--------|--------|--------|
| Профиль пользователя (<10 стр.) | **CAG** (в контекст) | Маленький, стабильный |
| 657 вопросов metadata | **RAG** (Qdrant поиск) | Слишком большой для контекста |
| История ответов (30+) | **CAG с compression** | Суммаризация + последние 5 полностью |
| Chat history | **Long context** | Нативная поддержка API |
| Personality vectors | **RAG** (Qdrant) | Семантический поиск по эмоциям |

### AI Psychology Research

- **Sycophancy** — #1 риск (NEJM 2025). Наши forbidden phrases + grounded generation адресуют
- **100 слов лимит** — правильно (JMIR 2025: короткие ответы = выше engagement)
- **Structured Outputs > JSON mode** — 0% ошибок парсинга vs ~5%
- **Claude для кризисов** — наименее sycophantic = надёжнее детектит опасность
- **Batch API** — 50% off, применимо для analysis_pipeline (не realtime)

---

## 8. Quick Reference

### Файлы и строки для каждого AI call

```
Chat Coach:           services/chat_coach/response_handler.py:97
                      → AIClientManager.generate_response()
                      → clients.py:52 (Anthropic) / clients.py:85 (OpenAI)

Answer Analyzer:      selfology_bot/analysis/answer_analyzer.py:71 (OpenAI)
                      selfology_bot/analysis/answer_analyzer.py:79 (Anthropic)
                      ⚠️ Legacy: свой клиент, не AIClientManager

Personality Extractor: selfology_bot/analysis/personality_extractor.py:45
                      ⚠️ Legacy: свой AsyncOpenAI()

Dossier Builder:      selfology_bot/services/chat/dossier_builder.py:47
                      Conditional AI generation

Query Rewriter:       selfology_bot/services/vector_service.py:168
                      GPT-4o-mini, ~150 tokens

Embeddings:           selfology_bot/analysis/embedding_api.py:82 (основной, с кешем)
                      selfology_bot/services/vector_service.py:73 (дубль)
                      services/message_embedding_service.py:87 (дубль)
                      Все: text-embedding-3-small, 1536D

System Prompt:        services/chat_coach/prompts.py
                      STATIC_SYSTEM_PROMPT (строка 15, ~1078 токенов)
                      build_ai_system_prompt() → dict {"static", "dynamic"}
```

### Контракты (что сломается)

```
build_ai_system_prompt() изменить → response_handler.py:61
AIModel enum изменить             → response_handler.py:93, memory_search.py, memory_system.py
ai_client_manager изменить        → response_handler.py:97, service.py:88
Embedding model изменить          → vector_service.py:38, embedding_api.py:97, message_embedding_service.py:39
Redis ключи изменить              → memory.py + analysis_pipeline.py:265
digital_personality schema        → 6+ DAOs, dossier_builder, memory.py
```

### Чеклист: новый AI call site

- [ ] Использовать `AIClientManager` (НЕ свой клиент)
- [ ] Промпт: выделить static часть (>1024 токенов) для кеширования
- [ ] Возвращать `dict {"static", "dynamic"}` для prompt caching
- [ ] Structured Outputs (`strict: true`) вместо JSON mode
- [ ] Мониторинг: логировать `cache_read_input_tokens` и модель
- [ ] Выбор модели по качеству (см. матрицу в секции 3)
- [ ] Безопасность: кризис → Claude Sonnet
- [ ] Anti-sycophancy: проверить что промпт запрещает филлеры
- [ ] Добавить в этот документ (ai-core.md)

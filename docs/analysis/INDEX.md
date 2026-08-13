# docs/analysis/ — Карта кодовой базы Selfology Bot

> Last Updated: 2026-02-22

## Сводка

| Метрика | Значение |
|---------|----------|
| Python файлов | 290 |
| Всего строк | 95,726 |
| Файлов > 300 строк | 129 (44.5%) |
| Мёртвый код | ~24,787 строк (25.9%) |
| Generic exception catches | ~716 |
| Стабильных тестов | 6 из 17 |
| Общая оценка | **D-** |

## Навигация: Что хочешь сделать?

| Задача | Файл |
|--------|------|
| Найти файл, узнать его размер и статус | [codebase_census.md](codebase_census.md) |
| Понять кто от кого зависит, безопасно ли менять файл | [dependency_map.md](dependency_map.md) |
| Проследить user flow через код (onboarding/chat/profile) | [data_flows.md](data_flows.md) |
| Найти что безопасно удалить | [dead_code_registry.md](dead_code_registry.md) |
| Оценить здоровье модуля (A-F) | [health_scorecard.md](health_scorecard.md) |
| Понять что покрыто тестами, а что нет | [test_coverage_map.md](test_coverage_map.md) |
| Взять следующую задачу на рефакторинг | [refactoring_queue.md](refactoring_queue.md) |
| Найти опасные exception catches | [exception_handling_audit.md](exception_handling_audit.md) |
| Понять что реально работает vs что планировалось | [architecture_reality.md](architecture_reality.md) |

## Здоровье модулей (сводка)

| Модуль | Grade | Ключевая проблема |
|--------|-------|-------------------|
| selfology_bot/models/ | **A** | — |
| selfology_bot/ai/ | **B** | — |
| coach/components/ | **B** | — |
| selfology_bot/messages/ | **B** | — |
| selfology_bot/bot/handlers/ | **C** | 28 generic catches |
| selfology_bot/services/ | **D** | Oversized файлы |
| selfology_bot/database/ | **D** | 40 generic catches, 0 тестов |
| selfology_bot/analysis/ | **D** | 25 generic catches |
| scripts/ | **F** | Legacy код, 0 тестов |
| core/ | **F** | avg 445 строк |
| services/ (top-level) | **F** | avg 515 строк |

## Порядок работы с рефакторингом

1. **P0**: Удалить мёртвый код ([dead_code_registry.md](dead_code_registry.md)) — 0 риска, -24K строк
2. **P1**: Разделить файлы >600 строк ([refactoring_queue.md](refactoring_queue.md) RQ-010..019)
3. **P2**: Исправить опасные exception catches ([exception_handling_audit.md](exception_handling_audit.md))
4. **P3**: Архитектурные улучшения ([refactoring_queue.md](refactoring_queue.md) RQ-030+)

## Как обновлять

Файлы генерировались автоматическим анализом (grep, wc -l, import parsing). При значительных изменениях кодовой базы — перегенерировать через Claude Code с тем же планом.

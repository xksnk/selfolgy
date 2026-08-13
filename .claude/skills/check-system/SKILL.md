---
name: check-system
description: Проверка состояния Selfology системы
allowed-tools: Bash(docker *), Bash(tail *), Bash(source *), Bash(pytest *), Read
context: fork
---

# Проверка состояния Selfology

## Живые данные

### Контейнеры
!`docker ps --filter "name=selfology" --filter "name=n8n-postgres" --filter "name=qdrant" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || echo "Docker недоступен"`

### Последние ошибки
!`tail -20 /home/ksnk/microservices/critical/selfology-bot/logs/errors/errors.log 2>/dev/null || echo "Нет файла логов"`

### Последние логи бота
!`tail -15 /home/ksnk/microservices/critical/selfology-bot/logs/selfology.log 2>/dev/null || echo "Нет файла логов"`

## Что проверить дополнительно

### Статус базы данных
```bash
docker exec -it n8n-postgres psql -U postgres -d n8n -c "\dt selfology.*"
```

### Тесты (быстрая проверка)
```bash
cd /home/ksnk/microservices/critical/selfology-bot && source venv/bin/activate && pytest tests/unit/core/ -v --tb=short
```

Покажи результаты и выяви проблемы, если есть.

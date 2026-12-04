# Планировщик самостоятельного обучения (Серверная часть)

Серверное REST API приложение на **Python + FastAPI + SQLite** для планирования самостоятельного обучения: создание учебных целей, разбиение их на задачи/занятия и отслеживание прогресса.

## Локальный запуск через Docker
```bash
docker build -t study-planner-server .
docker run -p 8000:8000 study-planner-server
```

После запуска сервер будет доступен по адресу `http://localhost:8000`.

## Запуск готового образа из ghcr.io
```bash
docker run -p 8000:8000 ghcr.io/tim-mate150/study-planner-server:latest
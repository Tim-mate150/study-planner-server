# Планировщик самостоятельного обучения (Серверная часть)

Серверное REST API приложение на **Python + FastAPI + SQLite** для планирования самостоятельного обучения: создание учебных целей, разбиение их на задачи/занятия и отслеживание прогресса.

## Локальный запуск

### Через Docker (рекомендуется)
```bash
docker build -t study-planner-server .
docker run -p 8000:8000 study-planner-server
```

После запуска сервер будет доступен по адресу `http://localhost:8000`.

### Без Docker (Python 3.11+)
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Запуск автотестов
```bash
pytest -v
```

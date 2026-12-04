from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path: Path):
    """Создаёт тестовый клиент с отдельной чистой базой SQLite для каждого теста."""
    db_file = tmp_path / "test_planner.db"
    app = create_app(db_path=str(db_file))
    return TestClient(app)


def test_health_and_empty_summary(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}

    summary = client.get("/summary").json()
    assert summary == {
        "total_goals": 0,
        "total_tasks": 0,
        "completed_tasks": 0,
        "in_progress_tasks": 0,
        "todo_tasks": 0,
        "total_minutes": 0,
        "completed_minutes": 0,
        "progress_percent": 0,
    }


def test_cors_headers_present(client: TestClient):
    response = client.get("/health", headers={"Origin": "https://example.github.io"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "*"
    assert response.headers.get("access-control-allow-private-network") == "true"


def test_goal_crud_and_clear_date(client: TestClient):
    # Создание
    created = client.post(
        "/goals",
        json={
            "title": "  Изучить Docker  ",
            "description": "Образы и контейнеры",
            "target_date": "2026-12-20",
        },
    )
    assert created.status_code == 201
    goal = created.json()
    assert goal["title"] == "Изучить Docker"
    assert goal["target_date"] == "2026-12-20"
    assert goal["progress_percent"] == 0
    goal_id = goal["id"]

    # Обновление названия и сброс даты в null
    updated = client.patch(
        f"/goals/{goal_id}",
        json={"title": "Изучить Docker и CI/CD", "target_date": None},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Изучить Docker и CI/CD"
    assert updated.json()["target_date"] is None

    # Удаление
    assert client.delete(f"/goals/{goal_id}").status_code == 204
    assert client.get(f"/goals/{goal_id}").status_code == 404


def test_tasks_progress_and_summary_recalculation(client: TestClient):
    goal_id = client.post("/goals", json={"title": "Подготовка к экзамену"}).json()["id"]

    t1_id = client.post(
        f"/goals/{goal_id}/tasks",
        json={"title": "Теория", "planned_date": "2026-12-10", "duration_minutes": 45},
    ).json()["id"]
    t2_id = client.post(
        f"/goals/{goal_id}/tasks",
        json={"title": "Практика", "planned_date": "2026-12-11", "duration_minutes": 60, "status": "in_progress"},
    ).json()["id"]
    client.post(
        f"/goals/{goal_id}/tasks",
        json={"title": "Тестовый вариант", "duration_minutes": 30},
    )

    # Выполняем первую задачу: 1 из 3 -> 33%
    patch_resp = client.patch(f"/tasks/{t1_id}", json={"status": "done", "notes": "Повторил конспект"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "done"

    goal = client.get(f"/goals/{goal_id}").json()
    assert goal["total_tasks"] == 3
    assert goal["completed_tasks"] == 1
    assert goal["total_minutes"] == 135
    assert goal["completed_minutes"] == 45
    assert goal["progress_percent"] == 33

    # Возвращаем задачу обратно в todo и выполняем вторую: прогресс пересчитывается
    client.patch(f"/tasks/{t1_id}", json={"status": "todo"})
    client.patch(f"/tasks/{t2_id}", json={"status": "done"})

    summary = client.get("/summary").json()
    assert summary["total_goals"] == 1
    assert summary["total_tasks"] == 3
    assert summary["completed_tasks"] == 1
    assert summary["in_progress_tasks"] == 0
    assert summary["todo_tasks"] == 2
    assert summary["completed_minutes"] == 60
    assert summary["progress_percent"] == 33


def test_task_filters_and_sorting(client: TestClient):
    goal_id = client.post("/goals", json={"title": "Английский язык"}).json()["id"]
    client.post(f"/goals/{goal_id}/tasks", json={"title": "Без даты"})
    client.post(f"/goals/{goal_id}/tasks", json={"title": "Позже", "planned_date": "2026-12-15", "status": "todo"})
    client.post(f"/goals/{goal_id}/tasks", json={"title": "Раньше", "planned_date": "2026-12-12", "status": "done"})

    # Сортировка: сначала с датами по возрастанию, потом без даты
    all_tasks = client.get(f"/goals/{goal_id}/tasks").json()
    assert [t["title"] for t in all_tasks] == ["Раньше", "Позже", "Без даты"]

    # Фильтр по статусу и дате
    done_tasks = client.get(f"/goals/{goal_id}/tasks", params={"status": "done"}).json()
    assert [t["title"] for t in done_tasks] == ["Раньше"]

    date_tasks = client.get("/tasks", params={"planned_date": "2026-12-15"}).json()
    assert [t["title"] for t in date_tasks] == ["Позже"]


def test_cascade_delete_goal_removes_tasks(client: TestClient):
    goal_id = client.post("/goals", json={"title": "Временная цель"}).json()["id"]
    client.post(f"/goals/{goal_id}/tasks", json={"title": "Задача внутри цели"})

    assert len(client.get("/tasks").json()) == 1
    assert client.delete(f"/goals/{goal_id}").status_code == 204
    assert client.get("/tasks").json() == []


def test_validation_and_not_found_errors(client: TestClient):
    # Пустое название и название из пробелов
    assert client.post("/goals", json={"title": ""}).status_code == 422
    assert client.post("/goals", json={"title": "   "}).status_code == 422

    # Некорректная дата
    assert client.post("/goals", json={"title": "Тест", "target_date": "2026-99-99"}).status_code == 422

    # Несуществующая цель
    assert client.post("/goals/999/tasks", json={"title": "Задача"}).status_code == 404

    goal_id = client.post("/goals", json={"title": "Алгоритмы"}).json()["id"]
    # Ошибки валидации задачи
    assert client.post(f"/goals/{goal_id}/tasks", json={"title": "   "}).status_code == 422
    assert client.post(f"/goals/{goal_id}/tasks", json={"title": "Графы", "duration_minutes": 0}).status_code == 422
    assert client.post(f"/goals/{goal_id}/tasks", json={"title": "Графы", "status": "unknown"}).status_code == 422
    assert client.post(f"/goals/{goal_id}/tasks", json={"title": "Графы", "planned_date": "вчера"}).status_code == 422

    # Несуществующая задача
    assert client.patch("/tasks/999", json={"status": "done"}).status_code == 404
    assert client.delete("/tasks/999").status_code == 404


def test_explicit_null_rejected_on_non_nullable_fields(client: TestClient):
    goal_id = client.post("/goals", json={"title": "Цель"}).json()["id"]
    assert client.patch(f"/goals/{goal_id}", json={"title": None}).status_code == 422
    assert client.patch(f"/goals/{goal_id}", json={"description": None}).status_code == 422

    task_id = client.post(f"/goals/{goal_id}/tasks", json={"title": "Задача"}).json()["id"]
    assert client.patch(f"/tasks/{task_id}", json={"status": None}).status_code == 422

def test_task_without_duration(client: TestClient):
    goal_id = client.post("/goals", json={"title": "Без времени"}).json()["id"]
    resp = client.post(f"/goals/{goal_id}/tasks", json={"title": "Прочитать статью"})
    assert resp.status_code == 201
    assert resp.json()["duration_minutes"] is None
    goal = client.get(f"/goals/{goal_id}").json()
    assert goal["total_minutes"] == 0
    assert client.get("/summary").json()["total_minutes"] == 0

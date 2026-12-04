import sqlite3
from datetime import date
from typing import Dict, List, Optional, Set
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.database import Database
from app.logic import build_goal_with_progress, build_summary
from app.schemas import (
    GoalCreate,
    GoalResponse,
    GoalUpdate,
    SummaryResponse,
    TaskCreate,
    TaskResponse,
    TaskStatus,
    TaskUpdate,
)


def _clean_title(title: str) -> str:
    """Убирает лишние пробелы и запрещает названия, состоящие только из пробелов."""
    cleaned = title.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="Название не может быть пустым")
    return cleaned


def _format_date(value: Optional[date]) -> Optional[str]:
    """Преобразует дату в строку YYYY-MM-DD для хранения в SQLite."""
    return value.isoformat() if value is not None else None


def _get_sent_fields(model) -> Set[str]:
    """Возвращает имена полей, которые клиент реально передал в запросе."""
    if hasattr(model, "model_fields_set"):
        return model.model_fields_set
    return model.__fields_set__


def _reject_null_fields(model, sent: Set[str], non_nullable_fields: List[str]) -> None:
    """Отклоняет явный null для полей, которые не могут быть пустыми."""
    for field in non_nullable_fields:
        if field in sent and getattr(model, field) is None:
            raise HTTPException(status_code=422, detail=f"Поле '{field}' не может быть null")


def create_app(db_path: Optional[str] = None) -> FastAPI:
    """Создаёт и настраивает серверное приложение FastAPI."""
    app = FastAPI(
        title="Планировщик самостоятельного обучения",
        description="REST API для управления учебными целями, задачами и отслеживания прогресса.",
        version="1.0.0",
    )

    # Разрешаем запросы от веб-интерфейса (в том числе с GitHub Pages)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def allow_private_network(request: Request, call_next):
        """Разрешает браузеру обращаться с HTTPS-сайта (GitHub Pages) к локальному localhost."""
        response = await call_next(request)
        response.headers["Access-Control-Allow-Private-Network"] = "true"
        return response

    db = Database(db_path=db_path)

    # --- Система и сводка ---

    @app.get("/health", tags=["Система"])
    def health_check():
        return {"status": "ok"}

    @app.get("/summary", response_model=SummaryResponse, tags=["Сводка"])
    def get_summary():
        goals = db.get_all_goals()
        tasks = db.get_tasks()
        return build_summary(goals, tasks)

    # --- Учебные цели ---

    @app.get("/goals", response_model=List[GoalResponse], tags=["Учебные цели"])
    def list_goals():
        # Делаем 2 запроса к БД вместо N+1
        goals = db.get_all_goals()
        all_tasks = db.get_tasks()

        tasks_by_goal: Dict[int, List[dict]] = {}
        for task in all_tasks:
            tasks_by_goal.setdefault(task["goal_id"], []).append(task)

        return [
            build_goal_with_progress(goal, tasks_by_goal.get(goal["id"], []))
            for goal in goals
        ]

    @app.post("/goals", response_model=GoalResponse, status_code=201, tags=["Учебные цели"])
    def create_goal(payload: GoalCreate):
        goal = db.create_goal(
            title=_clean_title(payload.title),
            description=payload.description.strip(),
            target_date=_format_date(payload.target_date),
        )
        return build_goal_with_progress(goal, [])

    @app.get("/goals/{goal_id}", response_model=GoalResponse, tags=["Учебные цели"])
    def get_goal(goal_id: int):
        goal = db.get_goal_by_id(goal_id)
        if goal is None:
            raise HTTPException(status_code=404, detail="Учебная цель не найдена")
        tasks = db.get_tasks(goal_id=goal_id)
        return build_goal_with_progress(goal, tasks)

    @app.patch("/goals/{goal_id}", response_model=GoalResponse, tags=["Учебные цели"])
    def update_goal(goal_id: int, payload: GoalUpdate):
        existing = db.get_goal_by_id(goal_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Учебная цель не найдена")

        sent = _get_sent_fields(payload)
        _reject_null_fields(payload, sent, ["title", "description"])

        title = _clean_title(payload.title) if "title" in sent else existing["title"]
        description = payload.description.strip() if "description" in sent else existing["description"]
        target_date = _format_date(payload.target_date) if "target_date" in sent else existing["target_date"]

        updated = db.update_goal(goal_id, title, description, target_date)
        tasks = db.get_tasks(goal_id=goal_id)
        return build_goal_with_progress(updated, tasks)

    @app.delete("/goals/{goal_id}", status_code=204, tags=["Учебные цели"])
    def delete_goal(goal_id: int):
        if not db.delete_goal(goal_id):
            raise HTTPException(status_code=404, detail="Учебная цель не найдена")
        return Response(status_code=204)

    # --- Задачи ---

    @app.get("/goals/{goal_id}/tasks", response_model=List[TaskResponse], tags=["Задачи"])
    def list_goal_tasks(
        goal_id: int,
        status: Optional[TaskStatus] = Query(None, description="Фильтр по статусу задачи"),
    ):
        if db.get_goal_by_id(goal_id) is None:
            raise HTTPException(status_code=404, detail="Учебная цель не найдена")
        return db.get_tasks(goal_id=goal_id, status=status)

    @app.post("/goals/{goal_id}/tasks", response_model=TaskResponse, status_code=201, tags=["Задачи"])
    def create_goal_task(goal_id: int, payload: TaskCreate):
        try:
            return db.create_task(
                goal_id=goal_id,
                title=_clean_title(payload.title),
                planned_date=_format_date(payload.planned_date),
                duration_minutes=payload.duration_minutes,
                status=payload.status,
                notes=payload.notes.strip(),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=404, detail="Учебная цель не найдена")

    @app.get("/tasks", response_model=List[TaskResponse], tags=["Задачи"])
    def list_all_tasks(
        status: Optional[TaskStatus] = Query(None, description="Фильтр по статусу"),
        planned_date: Optional[date] = Query(None, description="Фильтр по дате (YYYY-MM-DD)"),
    ):
        return db.get_tasks(status=status, planned_date=_format_date(planned_date))

    @app.patch("/tasks/{task_id}", response_model=TaskResponse, tags=["Задачи"])
    def update_task(task_id: int, payload: TaskUpdate):
        existing = db.get_task_by_id(task_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Задача не найдена")

        sent = _get_sent_fields(payload)
        _reject_null_fields(payload, sent, ["title", "duration_minutes", "status", "notes"])

        title = _clean_title(payload.title) if "title" in sent else existing["title"]
        planned_date = _format_date(payload.planned_date) if "planned_date" in sent else existing["planned_date"]
        duration_minutes = payload.duration_minutes if "duration_minutes" in sent else existing["duration_minutes"]
        status = payload.status if "status" in sent else existing["status"]
        notes = payload.notes.strip() if "notes" in sent else existing["notes"]

        return db.update_task(task_id, title, planned_date, duration_minutes, status, notes)

    @app.delete("/tasks/{task_id}", status_code=204, tags=["Задачи"])
    def delete_task(task_id: int):
        if not db.delete_task(task_id):
            raise HTTPException(status_code=404, detail="Задача не найдена")
        return Response(status_code=204)

    return app


app = create_app()
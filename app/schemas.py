from datetime import date
from typing import Literal, Optional
from pydantic import BaseModel, Field

# Допустимые статусы задачи
TaskStatus = Literal["todo", "in_progress", "done"]


class GoalCreate(BaseModel):
    """Данные для создания новой учебной цели."""
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=1000)
    target_date: Optional[date] = None


class GoalUpdate(BaseModel):
    """Данные для обновления существующей цели (все поля необязательны)."""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    target_date: Optional[date] = None


class GoalResponse(BaseModel):
    """Ответ сервера с данными цели и её рассчитанным прогрессом."""
    id: int
    title: str
    description: str
    target_date: Optional[str]
    created_at: str
    total_tasks: int
    completed_tasks: int
    total_minutes: int
    completed_minutes: int
    progress_percent: int


class TaskCreate(BaseModel):
    """Данные для создания новой задачи внутри цели."""
    title: str = Field(..., min_length=1, max_length=200)
    planned_date: Optional[date] = None
    duration_minutes: Optional[int] = Field(None, gt=0, le=1440)
    status: TaskStatus = "todo"
    notes: str = Field("", max_length=1000)


class TaskUpdate(BaseModel):
    """Данные для частичного обновления задачи."""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    planned_date: Optional[date] = None
    duration_minutes: Optional[int] = Field(None, gt=0, le=1440)
    status: Optional[TaskStatus] = None
    notes: Optional[str] = Field(None, max_length=1000)


class TaskResponse(BaseModel):
    """Ответ сервера с данными задачи."""
    id: int
    goal_id: int
    title: str
    planned_date: Optional[str]
    duration_minutes: Optional[int]
    status: TaskStatus
    notes: str


class SummaryResponse(BaseModel):
    """Общая статистика по всему обучению."""
    total_goals: int
    total_tasks: int
    completed_tasks: int
    in_progress_tasks: int
    todo_tasks: int
    total_minutes: int
    completed_minutes: int
    progress_percent: int

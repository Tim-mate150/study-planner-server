from typing import Any, Dict, List


def calculate_percent(completed: int, total: int) -> int:
    """Считает процент выполнения (0..100) с защитой от деления на ноль."""
    if total == 0:
        return 0
    return round((completed / total) * 100)


def build_goal_with_progress(goal: Dict[str, Any], tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Добавляет к словарю цели подсчитанный прогресс по списку её задач."""
    total_tasks = len(tasks)
    completed_tasks = 0
    total_minutes = 0
    completed_minutes = 0

    for task in tasks:
        minutes = task["duration_minutes"] or 0
        total_minutes += minutes
        if task["status"] == "done":
            completed_tasks += 1
            completed_minutes += minutes

    return {
        "id": goal["id"],
        "title": goal["title"],
        "description": goal["description"],
        "target_date": goal["target_date"],
        "created_at": goal["created_at"],
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "total_minutes": total_minutes,
        "completed_minutes": completed_minutes,
        "progress_percent": calculate_percent(completed_tasks, total_tasks),
    }


def build_summary(goals: List[Dict[str, Any]], tasks: List[Dict[str, Any]]) -> Dict[str, int]:
    """Собирает общую статистику по всем целям и задачам."""
    completed_tasks = 0
    in_progress_tasks = 0
    todo_tasks = 0
    total_minutes = 0
    completed_minutes = 0

    for task in tasks:
        minutes = task["duration_minutes"] or 0
        total_minutes += minutes
        if task["status"] == "done":
            completed_tasks += 1
            completed_minutes += minutes
        elif task["status"] == "in_progress":
            in_progress_tasks += 1
        else:
            todo_tasks += 1

    total_tasks = len(tasks)
    return {
        "total_goals": len(goals),
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "todo_tasks": todo_tasks,
        "total_minutes": total_minutes,
        "completed_minutes": completed_minutes,
        "progress_percent": calculate_percent(completed_tasks, total_tasks),
    }

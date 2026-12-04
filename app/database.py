import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

class Database:

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.getenv("DATABASE_PATH", "study_planner.db")
        self._create_tables()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Открывает соединение с БД, фиксирует транзакцию и гарантированно закрывает его."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _create_tables(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS goals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    target_date TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    planned_date TEXT,
                    duration_minutes INTEGER,
                    status TEXT NOT NULL DEFAULT 'todo',
                    notes TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (goal_id) REFERENCES goals(id) ON DELETE CASCADE
                )
                """
            )

    # --- Учебные цели ---

    def get_all_goals(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM goals ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def get_goal_by_id(self, goal_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
            return dict(row) if row else None

    def create_goal(self, title: str, description: str, target_date: Optional[str]) -> Dict[str, Any]:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO goals (title, description, target_date, created_at) VALUES (?, ?, ?, ?)",
                (title, description, target_date, created_at),
            )
            row = conn.execute("SELECT * FROM goals WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def update_goal(self, goal_id: int, title: str, description: str, target_date: Optional[str]) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            conn.execute(
                "UPDATE goals SET title = ?, description = ?, target_date = ? WHERE id = ?",
                (title, description, target_date, goal_id),
            )
            row = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
            return dict(row) if row else None

    def delete_goal(self, goal_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM goals WHERE id = ?", (goal_id,))
            return cursor.rowcount > 0

    # --- Задачи ---

    def get_tasks(
        self,
        goal_id: Optional[int] = None,
        status: Optional[str] = None,
        planned_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conditions = []
        params: List[Any] = []

        if goal_id is not None:
            conditions.append("goal_id = ?")
            params.append(goal_id)
        if status is not None:
            conditions.append("status = ?")
            params.append(status)
        if planned_date is not None:
            conditions.append("planned_date = ?")
            params.append(planned_date)

        query = "SELECT * FROM tasks"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY planned_date IS NULL, planned_date ASC, id ASC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]

    def get_task_by_id(self, task_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return dict(row) if row else None

    def create_task(
        self,
        goal_id: int,
        title: str,
        planned_date: Optional[str],
        duration_minutes: Optional[int],
        status: str,
        notes: str,
    ) -> Dict[str, Any]:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (goal_id, title, planned_date, duration_minutes, status, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (goal_id, title, planned_date, duration_minutes, status, notes),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def update_task(
        self,
        task_id: int,
        title: str,
        planned_date: Optional[str],
        duration_minutes: Optional[int],
        status: str,
        notes: str,
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET title = ?, planned_date = ?, duration_minutes = ?, status = ?, notes = ?
                WHERE id = ?
                """,
                (title, planned_date, duration_minutes, status, notes, task_id),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return dict(row) if row else None

    def delete_task(self, task_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cursor.rowcount > 0

"""
crud.py
Executes validated JSON intents (CREATE / READ / UPDATE / DELETE) as
SQLAlchemy ORM operations against the todos table.

This is the ONLY layer allowed to touch the database. It never executes
raw SQL - everything goes through the ORM, so SQL injection is not possible
even if the LLM output were somehow malicious.
"""

from datetime import datetime
from sqlalchemy.exc import SQLAlchemyError

from db import get_session
from models import Todo

OPERATORS = {
    ">": lambda col, val: col > val,
    "<": lambda col, val: col < val,
    ">=": lambda col, val: col >= val,
    "<=": lambda col, val: col <= val,
    "!=": lambda col, val: col != val,
    "=": lambda col, val: col == val,
}


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, str):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return None
    return value


def _apply_filters(query, filters: dict):
    """Apply READ/match filters, supporting fuzzy text matching and comparison ops."""
    for column_name, condition in filters.items():
        if not hasattr(Todo, column_name):
            continue
        column = getattr(Todo, column_name)

        if isinstance(condition, dict) and "op" in condition:
            op = condition.get("op", "=")
            value = condition.get("value")
            if column_name == "due_date":
                value = _parse_date(value)
            func = OPERATORS.get(op, OPERATORS["="])
            query = query.filter(func(column, value))
        else:
            value = condition
            if column_name == "due_date":
                query = query.filter(column == _parse_date(value))
            elif column_name == "id":
                query = query.filter(column == value)
            elif isinstance(value, str):
                # Fuzzy / partial, case-insensitive match on text fields.
                query = query.filter(column.ilike(f"%{value}%"))
            else:
                query = query.filter(column == value)
    return query


def create_task(params: dict) -> dict:
    session = get_session()
    try:
        if not params.get("task_name"):
            return {"success": False, "message": "A task name is required to create a todo."}

        todo = Todo(
            task_name=params.get("task_name"),
            description=params.get("description"),
            category=params.get("category"),
            priority=params.get("priority"),
            status=params.get("status") or "Pending",
            due_date=_parse_date(params.get("due_date")),
        )
        session.add(todo)
        session.commit()
        return {
            "success": True,
            "message": f"Added '{todo.task_name}' to your todo list.",
            "data": [todo.to_dict()],
        }
    except SQLAlchemyError as exc:
        session.rollback()
        return {"success": False, "message": f"Database error while creating record: {exc}"}
    finally:
        session.close()


def read_tasks(params: dict) -> dict:
    session = get_session()
    try:
        query = session.query(Todo)
        query = _apply_filters(query, params.get("filters", {}))
        results = query.order_by(Todo.id.desc()).all()
        return {
            "success": True,
            "message": f"Found {len(results)} record(s).",
            "data": [r.to_dict() for r in results],
        }
    except SQLAlchemyError as exc:
        return {"success": False, "message": f"Database error while reading records: {exc}"}
    finally:
        session.close()


def update_task(params: dict) -> dict:
    session = get_session()
    try:
        match = params.get("match", {})
        updates = params.get("updates", {})

        if not match:
            return {"success": False, "message": "Please specify which task to update."}
        if not updates:
            return {"success": False, "message": "Please specify what to change."}

        query = session.query(Todo)
        query = _apply_filters(query, match)
        records = query.all()

        if not records:
            return {"success": False, "message": "No matching task found to update."}

        for column_name, value in updates.items():
            if column_name == "due_date":
                value = _parse_date(value)
            for record in records:
                setattr(record, column_name, value)

        session.commit()
        return {
            "success": True,
            "message": f"Updated {len(records)} record(s).",
            "data": [r.to_dict() for r in records],
        }
    except SQLAlchemyError as exc:
        session.rollback()
        return {"success": False, "message": f"Database error while updating record: {exc}"}
    finally:
        session.close()


def delete_task(params: dict) -> dict:
    session = get_session()
    try:
        match = params.get("match", {})
        if not match:
            return {"success": False, "message": "Please specify which task(s) to delete."}

        query = session.query(Todo)
        query = _apply_filters(query, match)
        records = query.all()

        if not records:
            return {"success": False, "message": "No matching task found to delete."}

        deleted = [r.to_dict() for r in records]
        for record in records:
            session.delete(record)
        session.commit()

        return {
            "success": True,
            "message": f"Deleted {len(deleted)} record(s).",
            "data": deleted,
        }
    except SQLAlchemyError as exc:
        session.rollback()
        return {"success": False, "message": f"Database error while deleting record: {exc}"}
    finally:
        session.close()


def execute_intent(intent: dict) -> dict:
    """Route a validated intent dict to the right CRUD function."""
    action = intent.get("action", "UNKNOWN")
    params = intent.get("params", {})

    handlers = {
        "CREATE": create_task,
        "READ": read_tasks,
        "UPDATE": update_task,
        "DELETE": delete_task,
    }

    handler = handlers.get(action)
    if not handler:
        reason = params.get("reason", "I couldn't understand that request.")
        return {"success": False, "message": reason, "action": "UNKNOWN"}

    result = handler(params)
    result["action"] = action
    return result

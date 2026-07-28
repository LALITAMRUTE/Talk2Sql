"""
models.py
SQLAlchemy ORM model for the todo list managed by Talk2SQL.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Date, DateTime, Text
from db import Base


class Todo(Base):
    __tablename__ = "todos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    priority = Column(String(20), nullable=True)       # e.g. Low / Medium / High
    status = Column(String(20), nullable=False, default="Pending")  # Pending / Completed
    due_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Columns that are safe for the LLM / user to reference in match or update clauses.
    ALLOWED_COLUMNS = {
        "id", "task_name", "description", "category",
        "priority", "status", "due_date", 
        
    }

    def to_dict(self):
        return {
            "id": self.id,
            "task_name": self.task_name,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

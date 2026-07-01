import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, Enum, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class TaskPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TaskStatus(str, enum.Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    priority = Column(Enum(TaskPriority), nullable=False, default=TaskPriority.MEDIUM)
    status = Column(Enum(TaskStatus), nullable=False, default=TaskStatus.TODO)

    # Real foreign key to the categories table, replacing the earlier
    # plain-string placeholder. Nullable because a task can exist
    # without a category assigned.
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True, index=True)

    due_date = Column(DateTime, nullable=True)

    # Nullable because a task can exist unassigned (e.g. a Manager
    # creates it before deciding who picks it up).
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    # Not nullable -- every task must have been created by someone.
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # back_populates must exactly match the attribute name used on the
    # User side (tasks_assigned / tasks_created) -- this is what lets
    # SQLAlchemy keep both directions of the relationship in sync.
    assignee = relationship(
        "User", back_populates="tasks_assigned", foreign_keys=[assigned_to_id]
    )
    creator = relationship(
        "User", back_populates="tasks_created", foreign_keys=[created_by_id]
    )
    comments = relationship(
        "Comment", back_populates="task", cascade="all, delete-orphan"
    )
    category_obj = relationship("Category", back_populates="tasks")
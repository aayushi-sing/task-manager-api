import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, Enum, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class UserRole(str, enum.Enum):
    """
    The three roles in the system, matching the project spec:
    - ADMIN manages users
    - MANAGER creates and assigns tasks
    - EMPLOYEE updates only tasks assigned to them

    Inheriting from str as well as enum.Enum means this plays nicely
    with both SQLAlchemy (stores as a string in MySQL) and Pydantic/JSON
    (serializes cleanly as "admin" instead of an ugly enum repr).
    """
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)

    # We NEVER store the plain password -- only its bcrypt hash.
    # See app/auth/security.py for how this gets generated and verified.
    hashed_password = Column(String(255), nullable=False)

    role = Column(Enum(UserRole), nullable=False, default=UserRole.EMPLOYEE)
    is_active = Column(Integer, default=1)  # simple soft-disable flag for accounts

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships to tasks and comments -- safe to resolve now that
    # Task and Comment models exist (Step 3).
    tasks_assigned = relationship(
        "Task", back_populates="assignee", foreign_keys="Task.assigned_to_id"
    )
    tasks_created = relationship(
        "Task", back_populates="creator", foreign_keys="Task.created_by_id"
    )
    comments = relationship("Comment", back_populates="author")
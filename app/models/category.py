from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=True)

    created_at = Column(DateTime, server_default=func.now())

    # One Category has many Tasks. cascade is intentionally NOT set to
    # delete-orphan -- deleting a Category should never silently delete
    # or detach Tasks. Instead, app/routers/categories.py blocks deletion
    # outright if any tasks still reference it.
    tasks = relationship("Task", back_populates="category_obj")
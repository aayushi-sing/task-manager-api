from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.category import Category
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User, UserRole
from app.schemas.dashboard import CategoryBreakdown, DashboardStats

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardStats)
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Aggregated task statistics, scoped to what the current user can see
    (same visibility rule as GET /tasks -- Employees see only their own
    assigned tasks, Admin/Manager see everything).

    Uses SQL-side aggregation (COUNT, CASE WHEN, GROUP BY) rather than
    pulling every row into Python and counting there -- the difference
    matters once the tasks table has thousands of rows instead of a
    handful, since the DB only ever sends back a few numbers instead of
    the full dataset.
    """
    base_query = db.query(Task)
    if current_user.role == UserRole.EMPLOYEE:
        base_query = base_query.filter(Task.assigned_to_id == current_user.id)

    # Pull the IDs this user can see once, then reuse as a filter
    # subquery for every aggregate below -- keeps the visibility rule
    # in exactly one place instead of repeating the role check five times.
    visible_task_ids = base_query.with_entities(Task.id).subquery()

    total_tasks = (
        db.query(func.count(Task.id))
        .filter(Task.id.in_(db.query(visible_task_ids)))
        .scalar()
    )

    completed = (
        db.query(func.count(Task.id))
        .filter(Task.id.in_(db.query(visible_task_ids)))
        .filter(Task.status == TaskStatus.DONE)
        .scalar()
    )

    pending = (
        db.query(func.count(Task.id))
        .filter(Task.id.in_(db.query(visible_task_ids)))
        .filter(Task.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS]))
        .scalar()
    )

    overdue = (
        db.query(func.count(Task.id))
        .filter(Task.id.in_(db.query(visible_task_ids)))
        .filter(Task.due_date < datetime.utcnow())
        .filter(Task.status != TaskStatus.DONE)
        .scalar()
    )

    high_priority = (
        db.query(func.count(Task.id))
        .filter(Task.id.in_(db.query(visible_task_ids)))
        .filter(Task.priority == TaskPriority.HIGH)
        .scalar()
    )

    # Category breakdown: GROUP BY with a LEFT JOIN so categories with
    # zero visible tasks still don't appear (we only want categories
    # actually represented in this user's visible task set), and
    # uncategorized tasks (category_id IS NULL) get their own row.
    category_rows = (
        db.query(
            Task.category_id,
            Category.name,
            func.count(Task.id).label("task_count"),
        )
        .filter(Task.id.in_(db.query(visible_task_ids)))
        .outerjoin(Category, Task.category_id == Category.id)
        .group_by(Task.category_id, Category.name)
        .all()
    )

    by_category = [
        CategoryBreakdown(category_id=row[0], category_name=row[1], task_count=row[2])
        for row in category_rows
    ]

    return DashboardStats(
        total_tasks=total_tasks,
        completed=completed,
        pending=pending,
        overdue=overdue,
        high_priority=high_priority,
        by_category=by_category,
    )
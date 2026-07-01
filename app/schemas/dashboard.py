from pydantic import BaseModel


class CategoryBreakdown(BaseModel):
    category_id: int | None
    category_name: str | None
    task_count: int


class DashboardStats(BaseModel):
    total_tasks: int
    completed: int
    pending: int  # todo + in_progress combined
    overdue: int  # due_date in the past AND not done
    high_priority: int
    by_category: list[CategoryBreakdown]
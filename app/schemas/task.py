'''from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.task import TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    """Shape of data required to create a new task."""
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.TODO
    category_id: int | None = None
    due_date: datetime | None = None
    assigned_to_id: int | None = None

    @field_validator("due_date")
    @classmethod
    def due_date_not_in_past(cls, value: datetime | None) -> datetime | None:
        """
        Enforces the spec's validation rule: due date cannot be in the past.
        Runs automatically on every TaskCreate -- no manual checks needed
        in the route itself.
        """
        if value is not None and value < datetime.now(value.tzinfo):
            raise ValueError("due_date cannot be in the past")
        return value


class TaskUpdate(BaseModel):
    """
    All fields optional -- this supports partial updates (PATCH-style),
    so a client can send just {"status": "done"} without resending the
    entire task.
    """
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    category_id: int | None = None
    due_date: datetime | None = None
    assigned_to_id: int | None = None


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    category_id: int | None
    due_date: datetime | None
    assigned_to_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True'''


'''from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.task import TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    """Shape of data required to create a new task."""
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.TODO
    category_id: int | None = None
    due_date: datetime | None = None
    assigned_to_id: int | None = None

    @field_validator("due_date")
    @classmethod
    def due_date_not_in_past(cls, value: datetime | None) -> datetime | None:
        """
        Enforces the spec's validation rule: due date cannot be in the past.
        Runs automatically on every TaskCreate -- no manual checks needed
        in the route itself.
        """
        if value is not None and value < datetime.now(value.tzinfo):
            raise ValueError("due_date cannot be in the past")
        return value


class TaskUpdate(BaseModel):
    """
    All fields optional -- this supports partial updates (PATCH-style),
    so a client can send just {"status": "done"} without resending the
    entire task.
    """
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    category_id: int | None = None
    due_date: datetime | None = None
    assigned_to_id: int | None = None


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    category_id: int | None
    due_date: datetime | None
    assigned_to_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    """
    Wraps a page of tasks with pagination metadata, so clients know
    how many total results exist and whether more pages are available
    without making a separate count request.
    """
    items: list[TaskResponse]
    total: int
    page: int
    limit: int
    total_pages: int'''

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator

from app.models.task import TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    """Shape of data required to create a new task."""
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.TODO
    category_id: int | None = None
    due_date: datetime | None = None
    assigned_to_id: int | None = None

    @field_validator("due_date")
    @classmethod
    def due_date_not_in_past(cls, value: datetime | None) -> datetime | None:
        """
        Enforces the spec's validation rule: due date cannot be in the past.
        Runs automatically on every TaskCreate -- no manual checks needed
        in the route itself.
        """
        if value is not None and value < datetime.now(value.tzinfo):
            raise ValueError("due_date cannot be in the past")
        return value


class TaskUpdate(BaseModel):
    """
    All fields optional -- this supports partial updates (PATCH-style),
    so a client can send just {"status": "done"} without resending the
    entire task.
    """
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    category_id: int | None = None
    due_date: datetime | None = None
    assigned_to_id: int | None = None


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    category_id: int | None
    due_date: datetime | None
    assigned_to_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    """
    Wraps a page of tasks with pagination metadata, so clients know
    how many total results exist and whether more pages are available
    without making a separate count request.
    """
    items: list[TaskResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class TaskSortField(str, Enum):
    """
    Which column to sort by. An enum (rather than a raw string) means
    FastAPI rejects ?sort_by=banana with a clear 422 instead of either
    silently ignoring it or crashing deep inside the query builder.
    """
    CREATED_AT = "created_at"
    DUE_DATE = "due_date"
    PRIORITY = "priority"
    TITLE = "title"


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class TaskFilter(BaseModel):
    """
    Query parameters used for filtering, searching, sorting, and
    pagination when listing tasks. Separated from TaskCreate/TaskUpdate
    because these values come from the query string (GET /tasks?...),
    not a request body, and represent a fundamentally different concern
    -- "what subset of tasks to return" vs. "what a task's data looks
    like."

    Using Depends() with this in the route (rather than 8 separate
    function parameters) keeps the route signature readable and makes
    it trivial to add more filters later without the signature growing
    indefinitely.
    """
    search: str | None = Field(default=None, max_length=255)

    status: TaskStatus | None = None
    priority: TaskPriority | None = None

    category_id: int | None = None
    assigned_to_id: int | None = None
    created_by_id: int | None = None
    due_before: datetime | None = None

    page: int = Field(default=1, ge=1)
    limit: int = Field(default=10, ge=1, le=100)

    sort_by: TaskSortField = TaskSortField.CREATED_AT
    order: SortOrder = SortOrder.DESC
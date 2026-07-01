'''from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.models.task import Task
from app.models.user import User, UserRole
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["Tasks"])

# Fields an Employee is allowed to touch when updating a task assigned
# to them. They can mark progress and add context, but can't reassign
# the task, change its priority, or rewrite its title -- those remain
# Manager/Admin-level decisions.
EMPLOYEE_EDITABLE_FIELDS = {"status", "description"}


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
):
    """
    Create a new task. Restricted to Admin and Manager per the spec --
    Employees execute tasks, they don't originate them.
    """
    new_task = Task(
        **task_in.model_dump(),
        created_by_id=current_user.id,
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Admin and Manager see every task. Employees only see tasks assigned
    to them -- this keeps the visibility rule consistent with the
    update rule below, rather than letting Employees browse work that
    isn't theirs.
    """
    query = db.query(Task)
    if current_user.role == UserRole.EMPLOYEE:
        query = query.filter(Task.assigned_to_id == current_user.id)
    return query.all()


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if current_user.role == UserRole.EMPLOYEE and task.assigned_to_id != current_user.id:
        # 404 instead of 403 here is a deliberate choice: it avoids
        # confirming to an Employee that a task they can't see even
        # exists, which is a common, low-effort security practice.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    return task


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_in: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Partial update with role-aware restrictions:
    - Admin: can update any task, any field.
    - Manager: can update any field, but only on tasks they created.
    - Employee: can update only status/description, and only on tasks
      assigned to them.
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    update_data = task_in.model_dump(exclude_unset=True)

    if current_user.role == UserRole.ADMIN:
        pass  # no restrictions

    elif current_user.role == UserRole.MANAGER:
        if task.created_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only update tasks they created",
            )
        # Assignment is allowed for Managers on their own tasks --
        # no extra restriction needed here, but this branch exists so
        # the rule is explicit and easy to find/tighten later rather
        # than being an implicit side effect of "Managers can edit
        # any field."

    elif current_user.role == UserRole.EMPLOYEE:
        if task.assigned_to_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update tasks assigned to you",
            )
        disallowed = set(update_data.keys()) - EMPLOYEE_EDITABLE_FIELDS
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Employees cannot update fields: {', '.join(sorted(disallowed))}",
            )
        # Belt-and-suspenders: assigned_to_id is already excluded by
        # EMPLOYEE_EDITABLE_FIELDS above, so this branch can never be
        # reached in practice -- but it documents the "Assign Task: ❌
        # for Employee" rule as its own named check rather than relying
        # solely on the field-allowlist to enforce it.
        if "assigned_to_id" in update_data:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees cannot assign tasks",
            )

    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """Delete a task. Admin-only per the spec."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    db.delete(task)
    db.commit()
    return None'''
'''from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.models.task import Task
from app.models.user import User, UserRole
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["Tasks"])

# Fields an Employee is allowed to touch when updating a task assigned
# to them. They can mark progress and add context, but can't reassign
# the task, change its priority, or rewrite its title -- those remain
# Manager/Admin-level decisions.
EMPLOYEE_EDITABLE_FIELDS = {"status", "description"}

# Who each role is allowed to assign tasks to, reflecting a typical
# org hierarchy rather than a flat "any valid user_id works" rule.
# Admin delegates down to Manager or Employee; Manager delegates down
# to Employee only; Employee never assigns (enforced separately, since
# Employees can't even reach this code path -- see EMPLOYEE_EDITABLE_FIELDS).
ALLOWED_ASSIGNMENT_TARGETS: dict[UserRole, set[UserRole]] = {
    UserRole.ADMIN: {UserRole.MANAGER, UserRole.EMPLOYEE},
    UserRole.MANAGER: {UserRole.EMPLOYEE},
}


def validate_assignment(assigned_to_id: int | None, assigner: User, db: Session) -> None:
    """
    Enforces that a task can only be assigned to a role beneath the
    assigner in the org hierarchy (Admin -> Manager/Employee, Manager ->
    Employee). Raises 404 if the target user doesn't exist at all, or
    403 if they exist but aren't a valid assignment target for this role.

    Shared between create_task and update_task so the rule lives in
    exactly one place.
    """
    if assigned_to_id is None:
        return  # unassigning, or simply not touching assignment -- always fine

    target_user = db.query(User).filter(User.id == assigned_to_id).first()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No user found with id {assigned_to_id}",
        )

    allowed_roles = ALLOWED_ASSIGNMENT_TARGETS.get(assigner.role, set())
    if target_user.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"{assigner.role.value.capitalize()}s cannot assign tasks to "
                f"{target_user.role.value}s"
            ),
        )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
):
    """
    Create a new task. Restricted to Admin and Manager per the spec --
    Employees execute tasks, they don't originate them.
    """
    validate_assignment(task_in.assigned_to_id, assigner=current_user, db=db)

    new_task = Task(
        **task_in.model_dump(),
        created_by_id=current_user.id,
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Admin and Manager see every task. Employees only see tasks assigned
    to them -- this keeps the visibility rule consistent with the
    update rule below, rather than letting Employees browse work that
    isn't theirs.
    """
    query = db.query(Task)
    if current_user.role == UserRole.EMPLOYEE:
        query = query.filter(Task.assigned_to_id == current_user.id)
    return query.all()


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if current_user.role == UserRole.EMPLOYEE and task.assigned_to_id != current_user.id:
        # 404 instead of 403 here is a deliberate choice: it avoids
        # confirming to an Employee that a task they can't see even
        # exists, which is a common, low-effort security practice.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    return task


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_in: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Partial update with role-aware restrictions:
    - Admin: can update any task, any field.
    - Manager: can update any field, but only on tasks they created.
    - Employee: can update only status/description, and only on tasks
      assigned to them.
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    update_data = task_in.model_dump(exclude_unset=True)

    if current_user.role == UserRole.ADMIN:
        if "assigned_to_id" in update_data:
            validate_assignment(update_data["assigned_to_id"], assigner=current_user, db=db)

    elif current_user.role == UserRole.MANAGER:
        if task.created_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only update tasks they created",
            )
        if "assigned_to_id" in update_data:
            validate_assignment(update_data["assigned_to_id"], assigner=current_user, db=db)

    elif current_user.role == UserRole.EMPLOYEE:
        if task.assigned_to_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update tasks assigned to you",
            )
        disallowed = set(update_data.keys()) - EMPLOYEE_EDITABLE_FIELDS
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Employees cannot update fields: {', '.join(sorted(disallowed))}",
            )
        # Belt-and-suspenders: assigned_to_id is already excluded by
        # EMPLOYEE_EDITABLE_FIELDS above, so this branch can never be
        # reached in practice -- but it documents the "Assign Task: ❌
        # for Employee" rule as its own named check rather than relying
        # solely on the field-allowlist to enforce it.
        if "assigned_to_id" in update_data:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees cannot assign tasks",
            )

    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """Delete a task. Admin-only per the spec."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    db.delete(task)
    db.commit()
    return None'''
'''from datetime import datetime

from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User, UserRole
from app.schemas.task import TaskCreate, TaskListResponse, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["Tasks"])


class SortBy(str, Enum):
    """Allowed values for the sort_by query param -- an enum here means
    FastAPI auto-validates it and shows a dropdown in /docs, instead of
    accepting arbitrary strings that could silently produce no sorting."""
    NEWEST = "newest"
    OLDEST = "oldest"
    DUE_DATE = "due_date"
    PRIORITY = "priority"

# Fields an Employee is allowed to touch when updating a task assigned
# to them. They can mark progress and add context, but can't reassign
# the task, change its priority, or rewrite its title -- those remain
# Manager/Admin-level decisions.
EMPLOYEE_EDITABLE_FIELDS = {"status", "description"}

# Who each role is allowed to assign tasks to, reflecting a typical
# org hierarchy rather than a flat "any valid user_id works" rule.
# Admin delegates down to Manager or Employee; Manager delegates down
# to Employee only; Employee never assigns (enforced separately, since
# Employees can't even reach this code path -- see EMPLOYEE_EDITABLE_FIELDS).
ALLOWED_ASSIGNMENT_TARGETS: dict[UserRole, set[UserRole]] = {
    UserRole.ADMIN: {UserRole.MANAGER, UserRole.EMPLOYEE},
    UserRole.MANAGER: {UserRole.EMPLOYEE},
}


def validate_assignment(assigned_to_id: int | None, assigner: User, db: Session) -> None:
    """
    Enforces that a task can only be assigned to a role beneath the
    assigner in the org hierarchy (Admin -> Manager/Employee, Manager ->
    Employee). Raises 404 if the target user doesn't exist at all, or
    403 if they exist but aren't a valid assignment target for this role.

    Shared between create_task and update_task so the rule lives in
    exactly one place.
    """
    if assigned_to_id is None:
        return  # unassigning, or simply not touching assignment -- always fine

    target_user = db.query(User).filter(User.id == assigned_to_id).first()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No user found with id {assigned_to_id}",
        )

    allowed_roles = ALLOWED_ASSIGNMENT_TARGETS.get(assigner.role, set())
    if target_user.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"{assigner.role.value.capitalize()}s cannot assign tasks to "
                f"{target_user.role.value}s"
            ),
        )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
):
    """
    Create a new task. Restricted to Admin and Manager per the spec --
    Employees execute tasks, they don't originate them.
    """
    validate_assignment(task_in.assigned_to_id, assigner=current_user, db=db)

    new_task = Task(
        **task_in.model_dump(),
        created_by_id=current_user.id,
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task


@router.get("", response_model=TaskListResponse)
def list_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = Query(default=None),
    category_id: int | None = Query(default=None),
    assigned_to_id: int | None = Query(default=None),
    due_before: datetime | None = Query(default=None),
    sort_by: SortBy = Query(default=SortBy.NEWEST),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
):
    """
    List tasks with filtering, sorting, and pagination.

    Visibility rule comes first and is non-negotiable: Employees only
    ever see tasks assigned to them, and every filter below operates
    within that boundary -- an Employee filtering by status still only
    sees their own filtered tasks, never anyone else's. Admin/Manager
    see across all tasks, filtered the same way.

    status_filter uses alias="status" so the actual query param in the
    URL is ?status=done (matching your spec), even though we can't
    name the Python parameter "status" since that shadows the imported
    `status` module used for HTTP status codes elsewhere in this file.
    """
    query = db.query(Task)

    # Role-based visibility -- applied first, before any other filter,
    # so it can never be bypassed by combining filters.
    if current_user.role == UserRole.EMPLOYEE:
        query = query.filter(Task.assigned_to_id == current_user.id)

    # Filters -- each only applied if actually provided.
    if status_filter is not None:
        query = query.filter(Task.status == status_filter)
    if priority is not None:
        query = query.filter(Task.priority == priority)
    if category_id is not None:
        query = query.filter(Task.category_id == category_id)
    if assigned_to_id is not None:
        query = query.filter(Task.assigned_to_id == assigned_to_id)
    if due_before is not None:
        query = query.filter(Task.due_date < due_before)

    # Total count BEFORE pagination is applied -- this is what lets the
    # client calculate total_pages and know if more results exist.
    total = query.count()

    # Sorting
    if sort_by == SortBy.NEWEST:
        query = query.order_by(Task.created_at.desc())
    elif sort_by == SortBy.OLDEST:
        query = query.order_by(Task.created_at.asc())
    elif sort_by == SortBy.DUE_DATE:
        query = query.order_by(Task.due_date.asc())
    elif sort_by == SortBy.PRIORITY:
        # Priority is an enum (low/medium/high) stored as text, so a
        # plain ORDER BY would sort alphabetically (high, low, medium --
        # wrong). CASE WHEN maps each value to a sort rank instead, so
        # high actually sorts before medium before low.
        from sqlalchemy import case

        priority_order = case(
            (Task.priority == TaskPriority.HIGH, 1),
            (Task.priority == TaskPriority.MEDIUM, 2),
            (Task.priority == TaskPriority.LOW, 3),
        )
        query = query.order_by(priority_order)

    # Pagination -- offset/limit applied last, after filtering, counting,
    # and sorting are all finalized.
    offset = (page - 1) * limit
    items = query.offset(offset).limit(limit).all()

    total_pages = (total + limit - 1) // limit if total > 0 else 0

    return TaskListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if current_user.role == UserRole.EMPLOYEE and task.assigned_to_id != current_user.id:
        # 404 instead of 403 here is a deliberate choice: it avoids
        # confirming to an Employee that a task they can't see even
        # exists, which is a common, low-effort security practice.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    return task


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_in: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Partial update with role-aware restrictions:
    - Admin: can update any task, any field.
    - Manager: can update any field, but only on tasks they created.
    - Employee: can update only status/description, and only on tasks
      assigned to them.
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    update_data = task_in.model_dump(exclude_unset=True)

    if current_user.role == UserRole.ADMIN:
        if "assigned_to_id" in update_data:
            validate_assignment(update_data["assigned_to_id"], assigner=current_user, db=db)

    elif current_user.role == UserRole.MANAGER:
        if task.created_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only update tasks they created",
            )
        if "assigned_to_id" in update_data:
            validate_assignment(update_data["assigned_to_id"], assigner=current_user, db=db)

    elif current_user.role == UserRole.EMPLOYEE:
        if task.assigned_to_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update tasks assigned to you",
            )
        disallowed = set(update_data.keys()) - EMPLOYEE_EDITABLE_FIELDS
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Employees cannot update fields: {', '.join(sorted(disallowed))}",
            )
        # Belt-and-suspenders: assigned_to_id is already excluded by
        # EMPLOYEE_EDITABLE_FIELDS above, so this branch can never be
        # reached in practice -- but it documents the "Assign Task: ❌
        # for Employee" rule as its own named check rather than relying
        # solely on the field-allowlist to enforce it.
        if "assigned_to_id" in update_data:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees cannot assign tasks",
            )

    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """Delete a task. Admin-only per the spec."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    db.delete(task)
    db.commit()
    return None'''

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.models.category import Category
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User, UserRole
from app.schemas.task import TaskCreate, TaskFilter, TaskListResponse, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["Tasks"])

# Fields an Employee is allowed to touch when updating a task assigned
# to them. They can mark progress and add context, but can't reassign
# the task, change its priority, or rewrite its title -- those remain
# Manager/Admin-level decisions.
EMPLOYEE_EDITABLE_FIELDS = {"status", "description"}

# Who each role is allowed to assign tasks to, reflecting a typical
# org hierarchy rather than a flat "any valid user_id works" rule.
# Admin delegates down to Manager or Employee; Manager delegates down
# to Employee only; Employee never assigns (enforced separately, since
# Employees can't even reach this code path -- see EMPLOYEE_EDITABLE_FIELDS).
ALLOWED_ASSIGNMENT_TARGETS: dict[UserRole, set[UserRole]] = {
    UserRole.ADMIN: {UserRole.MANAGER, UserRole.EMPLOYEE},
    UserRole.MANAGER: {UserRole.EMPLOYEE},
}


def validate_assignment(assigned_to_id: int | None, assigner: User, db: Session) -> None:
    """
    Enforces that a task can only be assigned to a role beneath the
    assigner in the org hierarchy (Admin -> Manager/Employee, Manager ->
    Employee). Raises 404 if the target user doesn't exist at all, or
    403 if they exist but aren't a valid assignment target for this role.

    Shared between create_task and update_task so the rule lives in
    exactly one place.
    """
    if assigned_to_id is None:
        return  # unassigning, or simply not touching assignment -- always fine

    target_user = db.query(User).filter(User.id == assigned_to_id).first()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No user found with id {assigned_to_id}",
        )

    allowed_roles = ALLOWED_ASSIGNMENT_TARGETS.get(assigner.role, set())
    if target_user.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"{assigner.role.value.capitalize()}s cannot assign tasks to "
                f"{target_user.role.value}s"
            ),
        )


def validate_category(category_id: int | None, db: Session) -> None:
    """
    Confirms a category_id actually exists before it's saved onto a
    task. Without this, an invalid id would hit MySQL's foreign key
    constraint and surface as an unhandled 500 -- same class of bug we
    already fixed for assigned_to_id (see validate_assignment above).
    """
    if category_id is None:
        return

    category = db.query(Category).filter(Category.id == category_id).first()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No category found with id {category_id}",
        )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER)),
):
    """
    Create a new task. Restricted to Admin and Manager per the spec --
    Employees execute tasks, they don't originate them.
    """
    validate_assignment(task_in.assigned_to_id, assigner=current_user, db=db)
    validate_category(task_in.category_id, db=db)

    new_task = Task(
        **task_in.model_dump(),
        created_by_id=current_user.id,
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task


@router.get("", response_model=TaskListResponse)
def list_tasks(
    filters: TaskFilter = Depends(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    List tasks with filtering, search, sorting, and pagination.

    Visibility rule comes first and is non-negotiable: Employees only
    ever see tasks assigned to them, and every filter below operates
    within that boundary -- an Employee filtering by status still only
    sees their own filtered tasks, never anyone else's. Admin/Manager
    see across all tasks, filtered the same way.

    filters: TaskFilter = Depends() tells FastAPI to build a TaskFilter
    instance from individual query string parameters (?status=&priority=
    etc.) rather than expecting a JSON body -- this is what lets a GET
    request with no body still populate a Pydantic model.
    """
    query = db.query(Task)

    # Role-based visibility -- applied first, before any other filter,
    # so it can never be bypassed by combining filters.
    if current_user.role == UserRole.EMPLOYEE:
        query = query.filter(Task.assigned_to_id == current_user.id)

    # Text search across title and description -- case-insensitive
    # partial match using ILIKE-equivalent (MySQL's LIKE is
    # case-insensitive by default with the standard collation).
    if filters.search:
        search_pattern = f"%{filters.search}%"
        query = query.filter(
            or_(
                Task.title.like(search_pattern),
                Task.description.like(search_pattern),
            )
        )

    # Filters -- each only applied if actually provided.
    if filters.status is not None:
        query = query.filter(Task.status == filters.status)
    if filters.priority is not None:
        query = query.filter(Task.priority == filters.priority)
    if filters.category_id is not None:
        query = query.filter(Task.category_id == filters.category_id)
    if filters.assigned_to_id is not None:
        query = query.filter(Task.assigned_to_id == filters.assigned_to_id)
    if filters.created_by_id is not None:
        query = query.filter(Task.created_by_id == filters.created_by_id)
    if filters.due_before is not None:
        query = query.filter(Task.due_date < filters.due_before)

    # Total count BEFORE pagination is applied -- this is what lets the
    # client calculate total_pages and know if more results exist.
    total = query.count()

    # Sorting
    sort_column = {
        "created_at": Task.created_at,
        "due_date": Task.due_date,
        "title": Task.title,
    }.get(filters.sort_by.value)

    if filters.sort_by.value == "priority":
        # Priority is an enum (low/medium/high) stored as text, so a
        # plain ORDER BY would sort alphabetically (high, low, medium --
        # wrong). CASE WHEN maps each value to a sort rank instead, so
        # high actually sorts before medium before low regardless of
        # asc/desc direction chosen.
        from sqlalchemy import case

        sort_column = case(
            (Task.priority == TaskPriority.HIGH, 1),
            (Task.priority == TaskPriority.MEDIUM, 2),
            (Task.priority == TaskPriority.LOW, 3),
        )

    if filters.order.value == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    # Pagination -- offset/limit applied last, after filtering, counting,
    # and sorting are all finalized.
    offset = (filters.page - 1) * filters.limit
    items = query.offset(offset).limit(filters.limit).all()

    total_pages = (total + filters.limit - 1) // filters.limit if total > 0 else 0

    return TaskListResponse(
        items=items,
        total=total,
        page=filters.page,
        limit=filters.limit,
        total_pages=total_pages,
    )


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if current_user.role == UserRole.EMPLOYEE and task.assigned_to_id != current_user.id:
        # 404 instead of 403 here is a deliberate choice: it avoids
        # confirming to an Employee that a task they can't see even
        # exists, which is a common, low-effort security practice.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    return task


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_in: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Partial update with role-aware restrictions:
    - Admin: can update any task, any field.
    - Manager: can update any field, but only on tasks they created.
    - Employee: can update only status/description, and only on tasks
      assigned to them.
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    update_data = task_in.model_dump(exclude_unset=True)

    if "category_id" in update_data:
        validate_category(update_data["category_id"], db=db)

    if current_user.role == UserRole.ADMIN:
        if "assigned_to_id" in update_data:
            validate_assignment(update_data["assigned_to_id"], assigner=current_user, db=db)

    elif current_user.role == UserRole.MANAGER:
        if task.created_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only update tasks they created",
            )
        if "assigned_to_id" in update_data:
            validate_assignment(update_data["assigned_to_id"], assigner=current_user, db=db)

    elif current_user.role == UserRole.EMPLOYEE:
        if task.assigned_to_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update tasks assigned to you",
            )
        disallowed = set(update_data.keys()) - EMPLOYEE_EDITABLE_FIELDS
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Employees cannot update fields: {', '.join(sorted(disallowed))}",
            )
        # Belt-and-suspenders: assigned_to_id is already excluded by
        # EMPLOYEE_EDITABLE_FIELDS above, so this branch can never be
        # reached in practice -- but it documents the "Assign Task: ❌
        # for Employee" rule as its own named check rather than relying
        # solely on the field-allowlist to enforce it.
        if "assigned_to_id" in update_data:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees cannot assign tasks",
            )

    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    """Delete a task. Admin-only per the spec."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    db.delete(task)
    db.commit()
    return None
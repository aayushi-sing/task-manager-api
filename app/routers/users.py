from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserResponse, UserRoleUpdate

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch("/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: int,
    role_in: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
):
    # Serialize role changes so concurrent demotions can't remove every admin.
    admin_ids = db.scalars(
        select(User.id).where(User.role == UserRole.ADMIN).order_by(User.id).with_for_update()
    ).all()
    if current_user.id not in admin_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can change user roles",
        )

    user = db.get(User, user_id, populate_existing=True, with_for_update=True)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if admin_ids == [user_id] and role_in.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The last admin cannot be demoted. Promote another user first.",
        )

    user.role = role_in.role
    db.commit()
    db.refresh(user)
    return user

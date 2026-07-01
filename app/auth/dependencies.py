from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.database import get_db
from app.models.user import User, UserRole

# tokenUrl tells FastAPI's auto-generated docs (/docs) where to send
# login requests from the "Authorize" button -- it doesn't affect
# actual token verification logic below.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Dependency used on every protected route. FastAPI automatically:
    1. Extracts the "Authorization: Bearer <token>" header
    2. Passes the token string here
    3. Runs this function before the route's own code executes

    Any route that lists `current_user: User = Depends(get_current_user)`
    in its signature is automatically protected -- unauthenticated or
    invalid requests never reach the route's logic at all.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    email: str | None = payload.get("sub")
    if email is None:
        raise credentials_exception

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception

    return user


def require_role(*allowed_roles: UserRole):
    """
    Factory for role-based access control.

    Usage in a route:
        @router.post("/tasks")
        def create_task(current_user: User = Depends(require_role(UserRole.MANAGER, UserRole.ADMIN))):
            ...

    This returns a NEW dependency function each time it's called, scoped
    to whichever roles you pass in -- that's why it's a function that
    returns a function, rather than one fixed dependency.
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted for role '{current_user.role.value}'",
            )
        return current_user

    return role_checker
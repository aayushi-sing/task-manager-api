from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings

# CryptContext handles bcrypt hashing for us -- we never touch raw bcrypt
# directly. "auto" deprecated scheme means if you ever upgrade hashing
# algorithms later, passlib can still verify old hashes during transition.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plain-text password before storing it in the database."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Check a login attempt's password against the stored hash.

    Note: this only ever compares hashes -- the plain password from
    storage is never recoverable, by design. That's the whole point
    of hashing vs. encryption.
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """
    Create a signed JWT containing the given claims (typically the
    user's email and role).

    The token is signed with SECRET_KEY -- anyone without that key
    cannot forge a valid token, even if they know the payload format.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict | None:
    """
    Verify and decode a JWT. Returns the payload if valid, or None if
    the token is expired, malformed, or signed with a different key.
    """
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError:
        return None
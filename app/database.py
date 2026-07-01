from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.config import settings

# The engine manages the actual connection pool to MySQL.
# echo=False keeps SQL queries out of your logs -- flip to True temporarily
# if you ever need to debug what SQL SQLAlchemy is generating.
engine = create_engine(settings.database_url, echo=False, pool_pre_ping=True)

# pool_pre_ping=True makes SQLAlchemy test each connection before using it.
# MySQL silently closes idle connections after a timeout, so without this
# you'd intermittently get "MySQL server has gone away" errors.

# SessionLocal is a factory for database sessions. Each request gets its
# own session (see get_db() below) -- sessions are NOT thread-safe to share.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base is the parent class every SQLAlchemy model inherits from.
# It's what lets SQLAlchemy track your models and generate CREATE TABLE
# statements from them.
Base = declarative_base()


def get_db():
    """
    FastAPI dependency that provides a database session per-request.

    The 'yield' pattern here is important: it gives the route the session
    to use, then -- no matter what happens (success or exception) -- the
    'finally' block guarantees the connection is closed and returned to
    the pool. Without this, you'd leak connections under load.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
from fastapi import FastAPI
from sqlalchemy import text

from app.database import Base, engine
from app.models import user, task, comment, category  # noqa: F401 -- imports ensure models are registered with Base
from app.routers import auth, tasks, categories, dashboard  # noqa: F401 -- imports ensure routers are registered with FastAPI

app = FastAPI(
    title="Enterprise Task Management API",
    description="A collaborative task management system with role-based access control.",
    version="0.1.0",
)

# Creates any tables that don't exist yet, based on every model that
# inherits from Base. Safe to run every startup -- it does NOT touch
# tables that already exist, and never drops or alters data.
# (Later, once your schema evolves, you'd switch to Alembic migrations
# instead of relying on this for anything beyond early development.)
Base.metadata.create_all(bind=engine)

app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(categories.router)
app.include_router(dashboard.router)

@app.get("/")
def root():
    return {"message": "Task Management API is running"}


@app.get("/health/db")
def check_db_connection():
    """
    Quick sanity check endpoint -- hit this after setup to confirm
    the app can actually talk to MySQL before building anything else.
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"database": "connected"}
    except Exception as e:
        return {"database": "error", "detail": str(e)}
"""Create an admin account with python -m scripts.create_admin."""

import argparse
import os

from dotenv import dotenv_values
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError


def main():
    env_file = dotenv_values()
    parser = argparse.ArgumentParser(description="Create an admin account.")
    parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL", env_file.get("ADMIN_EMAIL")))
    parser.add_argument("--password", default=os.getenv("ADMIN_PASSWORD", env_file.get("ADMIN_PASSWORD")))
    parser.add_argument("--name", default=os.getenv("ADMIN_NAME", env_file.get("ADMIN_NAME")))
    args = parser.parse_args()
    if not all((args.email, args.password, args.name)):
        parser.error("Provide --email, --password and --name or set ADMIN_EMAIL, ADMIN_PASSWORD and ADMIN_NAME.")

    from app.auth.security import hash_password
    from app.database import Base, SessionLocal, engine
    from app.models import category, task  # noqa: F401 -- register related models
    from app.models.user import User, UserRole
    from app.schemas.user import UserCreate

    try:
        user_in = UserCreate(email=args.email, password=args.password, full_name=args.name)
    except ValidationError as exc:
        messages = [f"{error['loc'][0]}: {error['msg']}" for error in exc.errors()]
        parser.error("; ".join(messages))

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.query(User.id).filter(User.email == user_in.email).first():
            parser.exit(1, "A user with this email already exists.\n")
        db.add(User(
            email=user_in.email,
            full_name=user_in.full_name,
            hashed_password=hash_password(user_in.password),
            role=UserRole.ADMIN,
        ))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.query(User.id).filter(User.email == user_in.email).first():
                parser.exit(1, "A user with this email already exists.\n")
            raise

    print("Admin account created.")


if __name__ == "__main__":
    main()

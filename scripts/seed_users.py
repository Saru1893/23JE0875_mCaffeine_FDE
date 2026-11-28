"""Create the four predefined test accounts. Idempotent — safe to re-run.

Usage (from backend/):
    python ../scripts/seed_users.py
Password comes from SEED_USER_PASSWORD env var (default: ChangeMe123!).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import User  # noqa: E402
from app.utils.security import hash_password  # noqa: E402

USERS = [
    ("creator1", "creator1@pep.test", "CREATOR"),
    ("creator2", "creator2@pep.test", "CREATOR"),
    ("approver1", "approver1@pep.test", "APPROVER"),
    ("lead1", "lead1@pep.test", "CREATOR,APPROVER"),
]


def main():
    Base.metadata.create_all(bind=engine)
    password = os.environ.get("SEED_USER_PASSWORD", "ChangeMe123!")
    pw_hash = hash_password(password)
    db = SessionLocal()
    try:
        for username, email, roles in USERS:
            user = db.query(User).filter(User.username == username).first()
            if user is None:
                db.add(User(username=username, email=email,
                            password_hash=pw_hash, roles=roles))
                print(f"created {username} ({roles})")
            else:
                user.roles = roles
                user.password_hash = pw_hash
                print(f"updated {username} ({roles})")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()

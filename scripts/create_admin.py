"""Bootstrap the first admin account from env vars.

Run inside the app container (or any environment with DATABASE_URL set):

    docker compose exec app python scripts/create_admin.py

Idempotent: does nothing if FIRST_ADMIN_EMAIL already exists.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


def main() -> None:
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == settings.FIRST_ADMIN_EMAIL).first()
        if existing:
            print(f"Admin '{settings.FIRST_ADMIN_EMAIL}' already exists, skipping.")
            return

        admin = User(
            email=settings.FIRST_ADMIN_EMAIL,
            hashed_password=hash_password(settings.FIRST_ADMIN_PASSWORD),
            full_name=settings.FIRST_ADMIN_NAME,
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Created admin user '{settings.FIRST_ADMIN_EMAIL}'.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

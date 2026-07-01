from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User, UserRole
from app.schemas.user import UserAdminUpdate, UserCreateByAdmin, UserRegister, UserSelfUpdate


def get(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def list_users(
    db: Session, *, role: UserRole | None = None, skip: int = 0, limit: int = 100
) -> list[User]:
    stmt = select(User).offset(skip).limit(limit).order_by(User.id)
    if role is not None:
        stmt = stmt.where(User.role == role)
    return list(db.scalars(stmt))


def create(db: Session, obj_in: UserRegister | UserCreateByAdmin, *, role: UserRole) -> User:
    user = User(
        email=obj_in.email,
        hashed_password=hash_password(obj_in.password),
        full_name=obj_in.full_name,
        role=role,
        is_active=getattr(obj_in, "is_active", True),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_self(db: Session, *, user: User, obj_in: UserSelfUpdate) -> User:
    if obj_in.full_name is not None:
        user.full_name = obj_in.full_name
    if obj_in.password is not None:
        user.hashed_password = hash_password(obj_in.password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_by_admin(db: Session, *, user: User, obj_in: UserAdminUpdate) -> User:
    if obj_in.full_name is not None:
        user.full_name = obj_in.full_name
    if obj_in.role is not None:
        user.role = obj_in.role
    if obj_in.is_active is not None:
        user.is_active = obj_in.is_active
    if obj_in.password is not None:
        user.hashed_password = hash_password(obj_in.password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def remove(db: Session, *, user: User) -> None:
    db.delete(user)
    db.commit()

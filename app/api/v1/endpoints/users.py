from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import crud
from app.api.deps import get_current_active_user, require_admin
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserAdminUpdate, UserCreateByAdmin, UserOut, UserSelfUpdate

router = APIRouter()


@router.get("/me", response_model=UserOut)
def read_own_profile(current_user: User = Depends(get_current_active_user)) -> UserOut:
    return current_user


@router.patch("/me", response_model=UserOut)
def update_own_profile(
    user_in: UserSelfUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserOut:
    return crud.user.update_self(db, user=current_user, obj_in=user_in)


@router.get("", response_model=list[UserOut], dependencies=[Depends(require_admin)])
def list_users(
    role: UserRole | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    return crud.user.list_users(db, role=role, skip=skip, limit=limit)


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_user(user_in: UserCreateByAdmin, db: Session = Depends(get_db)) -> UserOut:
    if crud.user.get_by_email(db, email=user_in.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    return crud.user.create(db, obj_in=user_in, role=user_in.role)


@router.get("/{user_id}", response_model=UserOut, dependencies=[Depends(require_admin)])
def read_user(user_id: int, db: Session = Depends(get_db)) -> UserOut:
    user = crud.user.get(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.patch("/{user_id}", response_model=UserOut, dependencies=[Depends(require_admin)])
def update_user(user_id: int, user_in: UserAdminUpdate, db: Session = Depends(get_db)) -> UserOut:
    user = crud.user.get(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return crud.user.update_by_admin(db, user=user, obj_in=user_in)


@router.delete(
    "/{user_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)]
)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own account"
        )
    user = crud.user.get(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    crud.user.remove(db, user=user)

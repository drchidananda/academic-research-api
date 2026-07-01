from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import crud
from app.api.deps import get_current_active_user, require_supervisor_or_admin
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User, UserRole
from app.schemas.project import (
    EnrollmentCreate,
    EnrollmentOut,
    ProjectCreate,
    ProjectDetailOut,
    ProjectOut,
    ProjectUpdate,
)

router = APIRouter()


def _get_project_or_404(db: Session, project_id: int) -> Project:
    project = crud.project.get(db, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _assert_can_manage(project: Project, user: User) -> None:
    """Admins and the project's own supervisor can manage it; nobody else."""
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.SUPERVISOR and project.supervisor_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Only the project's supervisor or an admin can perform this action",
    )


def _assert_can_view(db: Session, project: Project, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.SUPERVISOR and project.supervisor_id == user.id:
        return
    if user.role == UserRole.STUDENT and crud.project.is_student_enrolled(
        db, project_id=project.id, student_id=user.id
    ):
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")


@router.post(
    "",
    response_model=ProjectOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_supervisor_or_admin)],
)
def create_project(
    project_in: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ProjectOut:
    if current_user.role == UserRole.SUPERVISOR:
        # Supervisors can only ever create projects for themselves.
        supervisor_id = current_user.id
    else:
        supervisor_id = project_in.supervisor_id or current_user.id
        supervisor = crud.user.get(db, supervisor_id)
        if supervisor is None or supervisor.role != UserRole.SUPERVISOR:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="supervisor_id must reference an existing supervisor",
            )
    return crud.project.create(db, obj_in=project_in, supervisor_id=supervisor_id)


@router.get("", response_model=list[ProjectOut])
def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[ProjectOut]:
    return crud.project.list_for_user(db, user=current_user, skip=skip, limit=limit)


@router.get("/{project_id}", response_model=ProjectDetailOut)
def read_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ProjectDetailOut:
    project = _get_project_or_404(db, project_id)
    _assert_can_view(db, project, current_user)
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    project_in: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ProjectOut:
    project = _get_project_or_404(db, project_id)
    _assert_can_manage(project, current_user)

    if project_in.supervisor_id is not None and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an admin can reassign a project's supervisor",
        )
    return crud.project.update(db, project=project, obj_in=project_in)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    project = _get_project_or_404(db, project_id)
    _assert_can_manage(project, current_user)
    crud.project.remove(db, project=project)


@router.post(
    "/{project_id}/enrollments", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED
)
def enroll_student(
    project_id: int,
    enrollment_in: EnrollmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> EnrollmentOut:
    project = _get_project_or_404(db, project_id)
    _assert_can_manage(project, current_user)

    student = crud.user.get(db, enrollment_in.student_id)
    if student is None or student.role != UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="student_id must reference an existing student",
        )
    if crud.project.is_student_enrolled(db, project_id=project_id, student_id=student.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student already enrolled")
    return crud.project.enroll_student(db, project_id=project_id, student_id=student.id)


@router.get("/{project_id}/enrollments", response_model=list[EnrollmentOut])
def list_enrollments(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[EnrollmentOut]:
    project = _get_project_or_404(db, project_id)
    _assert_can_manage(project, current_user)
    return crud.project.list_enrollments(db, project_id=project_id)


@router.delete("/{project_id}/enrollments/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def unenroll_student(
    project_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    project = _get_project_or_404(db, project_id)
    _assert_can_manage(project, current_user)

    enrollment = crud.project.get_enrollment(db, project_id=project_id, student_id=student_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found")
    crud.project.remove_enrollment(db, enrollment=enrollment)

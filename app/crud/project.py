from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project, ProjectEnrollment
from app.models.user import User, UserRole
from app.schemas.project import ProjectCreate, ProjectUpdate


def get(db: Session, project_id: int) -> Project | None:
    return db.get(Project, project_id)


def list_for_user(db: Session, *, user: User, skip: int = 0, limit: int = 100) -> list[Project]:
    stmt = select(Project).offset(skip).limit(limit).order_by(Project.id)
    if user.role == UserRole.ADMIN:
        pass
    elif user.role == UserRole.SUPERVISOR:
        stmt = stmt.where(Project.supervisor_id == user.id)
    else:  # student: only projects they're enrolled in
        stmt = stmt.join(ProjectEnrollment).where(ProjectEnrollment.student_id == user.id)
    return list(db.scalars(stmt))


def create(db: Session, *, obj_in: ProjectCreate, supervisor_id: int) -> Project:
    project = Project(
        title=obj_in.title,
        description=obj_in.description,
        status=obj_in.status,
        supervisor_id=supervisor_id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update(db: Session, *, project: Project, obj_in: ProjectUpdate) -> Project:
    data = obj_in.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(project, field, value)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def remove(db: Session, *, project: Project) -> None:
    db.delete(project)
    db.commit()


def is_student_enrolled(db: Session, *, project_id: int, student_id: int) -> bool:
    stmt = select(ProjectEnrollment).where(
        ProjectEnrollment.project_id == project_id,
        ProjectEnrollment.student_id == student_id,
    )
    return db.scalar(stmt) is not None


def enroll_student(db: Session, *, project_id: int, student_id: int) -> ProjectEnrollment:
    enrollment = ProjectEnrollment(project_id=project_id, student_id=student_id)
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment


def list_enrollments(db: Session, *, project_id: int) -> list[ProjectEnrollment]:
    stmt = select(ProjectEnrollment).where(ProjectEnrollment.project_id == project_id)
    return list(db.scalars(stmt))


def get_enrollment(db: Session, *, project_id: int, student_id: int) -> ProjectEnrollment | None:
    stmt = select(ProjectEnrollment).where(
        ProjectEnrollment.project_id == project_id,
        ProjectEnrollment.student_id == student_id,
    )
    return db.scalar(stmt)


def remove_enrollment(db: Session, *, enrollment: ProjectEnrollment) -> None:
    db.delete(enrollment)
    db.commit()

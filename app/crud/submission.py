from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.submission import Submission
from app.models.user import User, UserRole
from app.schemas.submission import SubmissionCreate, SubmissionReview, SubmissionUpdate


def get(db: Session, submission_id: int) -> Submission | None:
    return db.get(Submission, submission_id)


def list_for_user(
    db: Session, *, user: User, project_id: int | None = None, skip: int = 0, limit: int = 100
) -> list[Submission]:
    stmt = select(Submission).offset(skip).limit(limit).order_by(Submission.id)

    if user.role == UserRole.ADMIN:
        pass
    elif user.role == UserRole.SUPERVISOR:
        stmt = stmt.join(Project, Project.id == Submission.project_id).where(
            Project.supervisor_id == user.id
        )
    else:  # student: only their own submissions
        stmt = stmt.where(Submission.student_id == user.id)

    if project_id is not None:
        stmt = stmt.where(Submission.project_id == project_id)

    return list(db.scalars(stmt))


def create(db: Session, *, obj_in: SubmissionCreate, student_id: int) -> Submission:
    submission = Submission(
        project_id=obj_in.project_id,
        student_id=student_id,
        title=obj_in.title,
        content=obj_in.content,
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission


def update(db: Session, *, submission: Submission, obj_in: SubmissionUpdate) -> Submission:
    data = obj_in.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(submission, field, value)
    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission


def review(
    db: Session, *, submission: Submission, obj_in: SubmissionReview, reviewer_id: int
) -> Submission:
    submission.status = obj_in.status
    submission.grade = obj_in.grade
    submission.feedback = obj_in.feedback
    submission.reviewed_at = datetime.now(timezone.utc)
    submission.reviewed_by_id = reviewer_id
    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission


def remove(db: Session, *, submission: Submission) -> None:
    db.delete(submission)
    db.commit()

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import crud
from app.api.deps import get_current_active_user, require_student
from app.db.session import get_db
from app.models.submission import Submission, SubmissionStatus
from app.models.user import User, UserRole
from app.schemas.submission import (
    SubmissionCreate,
    SubmissionOut,
    SubmissionReview,
    SubmissionUpdate,
)

router = APIRouter()


def _get_submission_or_404(db: Session, submission_id: int) -> Submission:
    submission = crud.submission.get(db, submission_id)
    if submission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    return submission


def _assert_can_view(db: Session, submission: Submission, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.STUDENT and submission.student_id == user.id:
        return
    if user.role == UserRole.SUPERVISOR:
        project = crud.project.get(db, submission.project_id)
        if project is not None and project.supervisor_id == user.id:
            return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")


def _assert_can_review(db: Session, submission: Submission, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.SUPERVISOR:
        project = crud.project.get(db, submission.project_id)
        if project is not None and project.supervisor_id == user.id:
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Only the project's supervisor or an admin can review submissions",
    )


@router.post(
    "",
    response_model=SubmissionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_student)],
)
def create_submission(
    submission_in: SubmissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> SubmissionOut:
    project = crud.project.get(db, submission_in.project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if not crud.project.is_student_enrolled(db, project_id=project.id, student_id=current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be enrolled in this project to submit work",
        )
    return crud.submission.create(db, obj_in=submission_in, student_id=current_user.id)


@router.get("", response_model=list[SubmissionOut])
def list_submissions(
    project_id: int | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[SubmissionOut]:
    return crud.submission.list_for_user(
        db, user=current_user, project_id=project_id, skip=skip, limit=limit
    )


@router.get("/{submission_id}", response_model=SubmissionOut)
def read_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> SubmissionOut:
    submission = _get_submission_or_404(db, submission_id)
    _assert_can_view(db, submission, current_user)
    return submission


@router.patch("/{submission_id}", response_model=SubmissionOut)
def update_submission(
    submission_id: int,
    submission_in: SubmissionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> SubmissionOut:
    submission = _get_submission_or_404(db, submission_id)
    if current_user.role != UserRole.STUDENT or submission.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the submitting student can edit this submission",
        )
    if submission.status != SubmissionStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Submission can no longer be edited once it has been reviewed",
        )
    return crud.submission.update(db, submission=submission, obj_in=submission_in)


@router.post("/{submission_id}/review", response_model=SubmissionOut)
def review_submission(
    submission_id: int,
    review_in: SubmissionReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> SubmissionOut:
    submission = _get_submission_or_404(db, submission_id)
    _assert_can_review(db, submission, current_user)
    return crud.submission.review(
        db, submission=submission, obj_in=review_in, reviewer_id=current_user.id
    )


@router.delete("/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    submission = _get_submission_or_404(db, submission_id)
    is_owning_student = (
        current_user.role == UserRole.STUDENT and submission.student_id == current_user.id
    )
    if current_user.role != UserRole.ADMIN and not is_owning_student:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if is_owning_student and submission.status != SubmissionStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete a submission that has already been reviewed",
        )
    crud.submission.remove(db, submission=submission)

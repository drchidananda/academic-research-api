from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.submission import SubmissionStatus


class SubmissionCreate(BaseModel):
    project_id: int
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)


class SubmissionUpdate(BaseModel):
    """Student-side edit, only allowed while status is SUBMITTED."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None, min_length=1)


class SubmissionReview(BaseModel):
    """Supervisor/admin-side review action."""

    status: SubmissionStatus
    grade: float | None = Field(default=None, ge=0, le=100)
    feedback: str | None = None


class SubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    student_id: int
    title: str
    content: str
    status: SubmissionStatus
    grade: float | None
    feedback: str | None
    submitted_at: datetime
    reviewed_at: datetime | None
    reviewed_by_id: int | None

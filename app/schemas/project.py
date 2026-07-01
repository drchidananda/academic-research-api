from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.project import ProjectStatus
from app.schemas.user import UserOut


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    status: ProjectStatus = ProjectStatus.PROPOSED
    # Only honored when the caller is an admin; supervisors always create
    # projects for themselves regardless of what they pass here.
    supervisor_id: int | None = None


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    status: ProjectStatus | None = None
    supervisor_id: int | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: ProjectStatus
    supervisor_id: int
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(ProjectOut):
    supervisor: UserOut


class EnrollmentCreate(BaseModel):
    student_id: int


class EnrollmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    student_id: int
    enrolled_at: datetime
    student: UserOut

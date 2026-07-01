import enum
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class ProjectStatus(str, enum.Enum):
    PROPOSED = "proposed"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus, name="project_status", native_enum=False, length=20),
        default=ProjectStatus.PROPOSED,
        nullable=False,
    )
    supervisor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    supervisor = relationship(
        "User", back_populates="supervised_projects", foreign_keys=[supervisor_id]
    )
    enrollments: Mapped[list["ProjectEnrollment"]] = relationship(
        "ProjectEnrollment", back_populates="project", cascade="all, delete-orphan"
    )
    submissions: Mapped[list["Submission"]] = relationship(  # noqa: F821
        "Submission", back_populates="project", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Project id={self.id} title={self.title!r} status={self.status}>"


class ProjectEnrollment(Base):
    """Association between a student and a project they are enrolled in."""

    __tablename__ = "project_enrollments"
    __table_args__ = (UniqueConstraint("project_id", "student_id", name="uq_project_student"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    project = relationship("Project", back_populates="enrollments")
    student = relationship("User", back_populates="enrollments", foreign_keys=[student_id])

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ProjectEnrollment project_id={self.project_id} student_id={self.student_id}>"

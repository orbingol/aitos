"""SQLite tables for resumes, job descriptions, and reports.

An upload stores a ``Resume`` or a ``JobDescription``. Analysis inserts a
``Report`` that points at both. Deleting a resume or a job description deletes
its reports.
"""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aitos.db.base import Base


def _new_id() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Resume(Base):
    """A stored resume and the text extracted from its file.

    Attributes:
        id: Primary key assigned when the row is inserted.
        filename: Original file name from the upload.
        content: Plain text extracted from the file.
        created_at: When the row was inserted, in UTC.
        reports: Analyses that used this resume. Deleting the resume deletes them.
    """

    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    reports: Mapped[list["Report"]] = relationship(back_populates="resume", cascade="all, delete-orphan")


class JobDescription(Base):
    """A job description used as the other side of an analysis.

    Attributes:
        id: Primary key assigned when the row is inserted.
        title: Short label. Empty when the caller did not set one.
        description: Optional blurb shown in the list. Empty when unset.
        content: Plain text of the job description.
        created_at: When the row was inserted, in UTC.
        reports: Analyses that used this job description. Deleting the job deletes them.
    """

    __tablename__ = "job_descriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    title: Mapped[str] = mapped_column(String, nullable=False, default="")
    description: Mapped[str] = mapped_column(String, nullable=False, default="", server_default=text("''"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    reports: Mapped[list["Report"]] = relationship(
        back_populates="job_description",
        cascade="all, delete-orphan",
    )


class Report(Base):
    """One model run of a resume against a job description.

    Attributes:
        id: Primary key assigned when the row is inserted.
        name: Editable label shown in the UI. New rows get ``Report N``.
        model: Model tag used for the run.
        provider: Provider id that ran the model. Existing rows are ``ollama``.
        json_report: JSON object from the model, stored as text.
        human_report: Narrative that followed the JSON object.
        created_at: When the row was inserted, in UTC.
        updated_at: When the row was last written, in UTC.
        resume_id: Resume this report scores.
        job_description_id: Job description this report scores against.
        resume: The resume row.
        job_description: The job description row.
    """

    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    name: Mapped[str] = mapped_column(String, nullable=False, default="", server_default=text("''"))
    model: Mapped[str] = mapped_column(String, nullable=False)
    provider: Mapped[str] = mapped_column(String, nullable=False, default="ollama", server_default=text("'ollama'"))
    json_report: Mapped[str] = mapped_column(Text, nullable=False)
    human_report: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )
    resume_id: Mapped[str] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    job_description_id: Mapped[str] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume: Mapped[Resume] = relationship(back_populates="reports")
    job_description: Mapped[JobDescription] = relationship(back_populates="reports")

"""Resume and job text for tests.

``*.txt`` is gitignored, so tests write these strings into a temporary
directory instead of reading tracked files.
"""

from pathlib import Path

_DEFAULT_SKILLS = ("Python", "Java", "Docker", "Kubernetes", "AWS")
_DEFAULT_REQUIREMENTS = (
    "Strong experience in Python or Java",
    "Knowledge of Docker and cloud platforms (AWS/GCP)",
    "3+ years of experience",
    "Degree in CS or related field",
)


def resume_text(
    *,
    name: str = "John Doe",
    title: str = "Software Engineer",
    years: int = 5,
    experience: str = "Python and Java",
    skills: tuple[str, ...] = _DEFAULT_SKILLS,
    education: str = "BS in Computer Science",
    language: str = "en",
    extra: str = "",
) -> str:
    """Return a plain-text resume.

    Defaults match the historical CLI fixture. ``language`` other than ``en``
    adds a language line. ``extra`` is appended for long-text cases.
    """
    body = f"{name}\n{title}\nExperience: {years} years of {experience} development.\nSkills: {', '.join(skills)}.\nEducation: {education}.\n"
    if language != "en":
        body += f"Language: {language}\n"
    if extra:
        body += extra if extra.endswith("\n") else f"{extra}\n"
    return body


def job_text(
    *,
    title: str = "Software Engineer",
    requirements: tuple[str, ...] = _DEFAULT_REQUIREMENTS,
    extra: str = "",
) -> str:
    """Return a plain-text job description.

    Defaults match the historical CLI fixture.
    """
    lines = "\n".join(f"- {item}" for item in requirements)
    body = f"We are looking for a {title} with:\n{lines}\n"
    if extra:
        body += extra if extra.endswith("\n") else f"{extra}\n"
    return body


RESUME_TEXT = resume_text()
JOB_TEXT = job_text()


def write_text_pair(
    directory: Path,
    *,
    resume: str | None = None,
    job: str | None = None,
) -> tuple[Path, Path]:
    """Write ``resume.txt`` and ``job.txt`` under ``directory`` and return both paths."""
    directory.mkdir(parents=True, exist_ok=True)
    resume_path = directory / "resume.txt"
    job_path = directory / "job.txt"
    resume_path.write_text(RESUME_TEXT if resume is None else resume, encoding="utf-8")
    job_path.write_text(JOB_TEXT if job is None else job, encoding="utf-8")
    return resume_path, job_path

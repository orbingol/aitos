"""Resume and job text for the CLI unit tests.

``*.txt`` is gitignored, so the tests write these strings into a temporary
directory instead of reading tracked files.
"""

from pathlib import Path

RESUME_TEXT = (
    "John Doe\n"
    "Software Engineer\n"
    "Experience: 5 years of Python and Java development.\n"
    "Skills: Python, Java, Docker, Kubernetes, AWS.\n"
    "Education: BS in Computer Science.\n"
)

JOB_TEXT = (
    "We are looking for a Software Engineer with:\n"
    "- Strong experience in Python or Java\n"
    "- Knowledge of Docker and cloud platforms (AWS/GCP)\n"
    "- 3+ years of experience\n"
    "- Degree in CS or related field\n"
)


def write_text_pair(directory: Path) -> tuple[Path, Path]:
    """Write ``resume.txt`` and ``job.txt`` under ``directory`` and return both paths."""
    directory.mkdir(parents=True, exist_ok=True)
    resume = directory / "resume.txt"
    job = directory / "job.txt"
    resume.write_text(RESUME_TEXT, encoding="utf-8")
    job.write_text(JOB_TEXT, encoding="utf-8")
    return resume, job

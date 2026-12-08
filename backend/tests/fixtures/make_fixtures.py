"""Generates the TEST FIXTURE resumes used by the automated tests.

These files describe a FICTIONAL person ("Riya Testcase") and exist only for testing.
Run:  python tests/fixtures/make_fixtures.py
"""

from pathlib import Path

import fitz
from docx import Document

HERE = Path(__file__).parent

FIXTURE_LINES = [
    "Riya Testcase",
    "riya.testcase@example.com | +91 98765 43210",
    "github.com/riyatestcase",
    "TEST FIXTURE - fictional person, not a real resume.",
    "EDUCATION",
    "B.Tech Computer Science (AI & Data Science)",
    "Example Institute of Technology, Pune",
    "2023 - 2027 | CGPA: 8.4/10",
    "SKILLS",
    "Languages: Python, Java, SQL",
    "Tools: Git, Docker, React",
    "PROJECTS",
    "Campus Helper | Python, React",
    "- Built a web app for campus event listings.",
    "Expense Tracker",
    "- Command-line expense tracker with SQL storage.",
    "EXPERIENCE",
    "Junior Developer at Sample Labs",
    "Jan 2025 - Mar 2025",
    "- Fixed bugs in an internal dashboard.",
    "INTERNSHIPS",
    "Software Engineer Intern at Demo Corp",
    "Jun 2025 - Aug 2025",
    "- Wrote unit tests for a billing module.",
    "CERTIFICATIONS",
    "Sample Cloud Practitioner Certificate 2024",
    "Introduction to Databases 2023",
    "ACHIEVEMENTS",
    "- Winner, Example College Hackathon 2024",
    "- Dean's list 2024",
]


def build_pdf(path: Path, lines: list[str] = FIXTURE_LINES) -> None:
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for line in lines:
        if y > 780:
            page = doc.new_page()
            y = 50
        page.insert_text((50, y), line, fontsize=10)
        y += 16
    doc.save(str(path))
    doc.close()


def build_docx(path: Path, lines: list[str] = FIXTURE_LINES) -> None:
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    document.save(str(path))


if __name__ == "__main__":
    build_pdf(HERE / "test_fixture_resume.pdf")
    build_docx(HERE / "test_fixture_resume.docx")
    print("fixtures written")

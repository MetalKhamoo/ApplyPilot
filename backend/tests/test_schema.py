import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models.job import Job


def test_jobs_unique_constraint_on_source_and_source_job_id(db_session: Session) -> None:
    inspector = inspect(engine)
    unique_constraints = inspector.get_unique_constraints("jobs")
    assert any(
        uc.get("name") == "uq_jobs_source_source_job_id"
        and uc.get("column_names") == ["source", "source_job_id"]
        for uc in unique_constraints
    )

    job_one = Job(
        title="Software Engineer Intern",
        company_name="Acme Corp",
        description="Backend internship",
        application_url="https://boards.greenhouse.io/acme/jobs/123",
        source="greenhouse",
        source_job_id="123",
    )
    db_session.add(job_one)
    db_session.flush()

    duplicate_job = Job(
        title="Software Engineer Intern Duplicate",
        company_name="Acme Corp",
        description="Duplicate external ID",
        application_url="https://boards.greenhouse.io/acme/jobs/123",
        source="greenhouse",
        source_job_id="123",
    )
    db_session.add(duplicate_job)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

"""Opt-in, idempotent fictional records; never run automatically at application startup."""

from datetime import date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models import DocumentVersion, Job
from app.schemas import JobInput
from app.services.jobs import create_job, update_application

DEMO_JOBS = [
    (
        "Vintage Cellar Hand",
        "Demo · Copper Wattle Wines",
        "Tanunda",
        "Barossa Valley",
        "5352",
        "Winery / Vintage",
        "Interested",
        "High",
        "Excellent",
    ),
    (
        "Packaging Operator",
        "Demo · Riverbend Bottling",
        "Berri",
        "Riverland",
        "5343",
        "Packaging",
        "Applied",
        "High",
        "Good",
    ),
    (
        "Poultry Process Worker",
        "Demo · Southern Plains Foods",
        "Edinburgh",
        "Adelaide",
        "5111",
        "Poultry processing",
        "Interview",
        "Medium",
        "Possible",
    ),
    (
        "Outback Roadhouse All-Rounder",
        "Demo · Red Dune Roadhouse",
        "Coober Pedy",
        "Outback SA",
        "5723",
        "Roadhouse / hospitality",
        "Preparing",
        "High",
        "Good",
    ),
    (
        "Agricultural Packing Worker",
        "Demo · Citrus Ridge Growers",
        "Renmark",
        "Riverland",
        "5341",
        "Agricultural packing",
        "Not reviewed",
        "Medium",
        "Possible",
    ),
    (
        "Cellar Operator",
        "Demo · Stringybark Estate",
        "McLaren Vale",
        "McLaren Vale",
        "5171",
        "Cellar Operator",
        "Applied",
        "High",
        "Excellent",
    ),
    (
        "Hotel Housekeeper",
        "Demo · Parkside Rooms",
        "Adelaide",
        "Adelaide",
        "5000",
        "Hotel / housekeeping",
        "Rejected",
        "Low",
        "Poor",
    ),
    (
        "Community Store Assistant",
        "Demo · Desert Crossing Store",
        "Marla",
        "Outback SA",
        "5724",
        "Community stores",
        "Not reviewed",
        "Medium",
        "Unknown",
    ),
    (
        "Food Production Assistant",
        "Demo · Adelaide Harvest Kitchen",
        "Salisbury",
        "Adelaide",
        "5108",
        "Food production",
        "Offer",
        "Medium",
        "Good",
    ),
    (
        "Junior Cloud Engineer",
        "Demo · Southern Systems",
        "Adelaide",
        "Adelaide",
        "5000",
        "Software / Cloud",
        "Interested",
        "Low",
        "Unknown",
    ),
]


def seed() -> None:
    with SessionLocal() as db:
        for i, (
            title,
            company,
            location,
            region,
            postcode,
            category,
            status,
            priority,
            fit,
        ) in enumerate(DEMO_JOBS):
            if db.scalar(select(Job).where(Job.external_job_id == f"demo-{i}")):
                continue
            reason = {
                "Excellent": "Fictional advertisement: March 2027 commencement is explicitly available.",
                "Good": "Fictional advertisement: flexible commencement in the February–April 2027 period; confirm exact dates.",
                "Possible": "Fictional advertisement: rolling recruitment; March vacancies are unconfirmed.",
                "Poor": "Fictional advertisement: immediate commencement in September 2026.",
                "Unknown": "Fictional advertisement provides no recruitment or start dates.",
            }[fit]
            job = create_job(
                db,
                JobInput.model_validate(
                    {
                        "title": title,
                        "company": company,
                        "location": location,
                        "region": region,
                        "postcode": postcode,
                        "category": category,
                        "source": ["company career page", "SEEK", "manual"][i % 3],
                        "external_job_id": f"demo-{i}",
                        "source_url": f"https://example.com/demo/jobs/{i}",
                        "description": f"Fictional portfolio demonstration only. {title} in {location}. Discuss duties, dates and visa conditions directly with the employer. This is not an available job.",
                        "raw_advertisement": f"DEMO ADVERTISEMENT — {title}. No real employer claims.",
                        "salary_text": "Demo: AUD $30–34 / hour",
                        "salary_min": 30,
                        "salary_max": 34,
                        "salary_period": "hour",
                        "employment_type": "Casual",
                        "date_posted": date.today() - timedelta(days=i + 1),
                        "date_discovered": date.today() - timedelta(days=i),
                        "start_date": date(2027, 3, 1) if fit == "Excellent" else None,
                        "accommodation_available": True if region == "Outback SA" else None,
                        "whv_accepted": True if i < 6 else None,
                        "whv_evidence": "Fictional demo advertisement explicitly welcomes WHV applicants."
                        if i < 6
                        else "",
                        "specified_work_status": "Unclear / requires verification",
                        "specified_work_reason": "Demo only. Exact duties, worksite postcode, visa subclass and current rules have not been verified.",
                        "march_2027_suitability": fit,
                        "march_2027_reason": reason,
                        "priority": priority,
                        "is_demo": True,
                    }
                ),
            )
            payload: dict = {"status": status}
            if status in {"Applied", "Interview", "Rejected", "Offer"}:
                payload["applied_at"] = date.today() - timedelta(days=3)
            if status == "Applied":
                payload["follow_up_date"] = date.today() + timedelta(days=2)
                payload["resume_version"] = "General WHV · jim-whv-v1.pdf"
            update_application(db, job.application, payload)
        for name in ["General WHV", "Winery", "Production", "Hospitality", "IT"]:
            if not db.scalar(select(DocumentVersion).where(DocumentVersion.name == name)):
                db.add(
                    DocumentVersion(
                        kind="Resume",
                        name=name,
                        filename=f"demo-{name.lower().replace(' ', '-')}-v1.pdf",
                        notes="Demo metadata only; no file uploaded.",
                    )
                )
        db.commit()


if __name__ == "__main__":
    seed()

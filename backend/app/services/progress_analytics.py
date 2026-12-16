import base64
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from ..models import AssessmentAttempt
from ..schemas import RevisionSubmitResponse

MIN_CLASSIFICATION_SAMPLE = 3
PRACTICE_THRESHOLD = 70.0
STRONG_THRESHOLD = 80.0
STABLE_DELTA = 2.0


@dataclass(frozen=True)
class ProgressFilters:
    released_from: datetime | None = None
    released_to: datetime | None = None
    subject: str | None = None
    strand: str | None = None
    grade: int | None = None
    term: int | None = None


@dataclass(frozen=True)
class EligibleAssessment:
    attempt: AssessmentAttempt
    percentage: float


def utc_datetime(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def validate_filters(filters: ProgressFilters) -> None:
    if filters.released_from and filters.released_from.utcoffset() is None:
        raise HTTPException(status_code=422, detail="released_from must include a timezone offset")
    if filters.released_to and filters.released_to.utcoffset() is None:
        raise HTTPException(status_code=422, detail="released_to must include a timezone offset")
    if filters.released_from and filters.released_to and filters.released_from >= filters.released_to:
        raise HTTPException(status_code=422, detail="released_from must be before released_to")


def scope_query(student_id: int, filters: ProgressFilters) -> Select:
    query = select(AssessmentAttempt).where(AssessmentAttempt.student_id == student_id)
    if filters.subject:
        query = query.where(AssessmentAttempt.subject == filters.subject)
    if filters.strand:
        query = query.where(AssessmentAttempt.topic == filters.strand)
    if filters.grade is not None:
        query = query.where(AssessmentAttempt.grade == filters.grade)
    if filters.term is not None:
        query = query.where(AssessmentAttempt.term == filters.term)
    return query


def _valid_result(attempt: AssessmentAttempt) -> bool:
    if (
        not attempt.result_json or attempt.score is None or attempt.total_marks is None or attempt.total_marks <= 0
        or attempt.submitted_at is None or attempt.marking_completed_at is None
    ):
        return False
    try:
        raw = json.loads(attempt.result_json)
        result = RevisionSubmitResponse.model_validate({"assessment_id": attempt.id, **raw})
    except (json.JSONDecodeError, TypeError, ValidationError):
        return False
    awarded = sum(float(item.marks_awarded) for item in result.marked_questions)
    available = sum(float(item.total_marks) for item in result.marked_questions)
    expected_percentage = round((float(attempt.score) / float(attempt.total_marks)) * 100, 2)
    return (
        result.total_marks > 0
        and result.score >= 0
        and result.score <= result.total_marks
        and abs(float(result.score) - float(attempt.score)) <= 0.001
        and abs(float(result.total_marks) - float(attempt.total_marks)) <= 0.001
        and abs(awarded - float(attempt.score)) <= 0.001
        and abs(available - float(attempt.total_marks)) <= 0.001
        and abs(float(result.percentage) - expected_percentage) <= 0.01
    )


def load_analytics(
    db: Session,
    student_id: int,
    filters: ProgressFilters,
) -> tuple[list[EligibleAssessment], dict[str, int]]:
    validate_filters(filters)
    attempts = db.scalars(scope_query(student_id, filters)).all()
    included: list[EligibleAssessment] = []
    quality = {
        "included_released_assessments": 0,
        "excluded_unreleased": 0,
        "excluded_invalid_marks": 0,
        "excluded_legacy_unreconciled": 0,
    }
    for attempt in attempts:
        has_result_evidence = attempt.score is not None or bool(attempt.result_json)
        if attempt.status != "released" or attempt.released_at is None:
            key = "excluded_legacy_unreconciled" if has_result_evidence else "excluded_unreleased"
            quality[key] += 1
            continue
        released_at = utc_datetime(attempt.released_at)
        if filters.released_from and released_at < filters.released_from.astimezone(timezone.utc):
            continue
        if filters.released_to and released_at >= filters.released_to.astimezone(timezone.utc):
            continue
        if not _valid_result(attempt):
            quality["excluded_invalid_marks"] += 1
            continue
        included.append(EligibleAssessment(attempt, (float(attempt.score) / float(attempt.total_marks)) * 100))
    included.sort(key=lambda item: (utc_datetime(item.attempt.released_at), item.attempt.id), reverse=True)
    quality["included_released_assessments"] = len(included)
    return included, quality


def history_item(item: EligibleAssessment) -> dict:
    attempt = item.attempt
    return {
        "assessment_id": attempt.id,
        "grade": attempt.grade,
        "term": attempt.term,
        "subject": attempt.subject,
        "strand": attempt.topic,
        "score": float(attempt.score),
        "total_marks": float(attempt.total_marks),
        "percentage": round(item.percentage, 2),
        "submitted_at": utc_datetime(attempt.submitted_at),
        "marking_completed_at": utc_datetime(attempt.marking_completed_at),
        "released_at": utc_datetime(attempt.released_at),
        "marking_version": attempt.marking_version,
    }


def classification(sample_size: int, average: float) -> str:
    if sample_size < MIN_CLASSIFICATION_SAMPLE:
        return "insufficient_data"
    if average >= STRONG_THRESHOLD:
        return "strong"
    if average >= PRACTICE_THRESHOLD:
        return "developing"
    return "needs_practice"


def grouped(items: list[EligibleAssessment], dimension: Literal["subject", "strand"]) -> list[dict]:
    buckets: dict[tuple[str, str | None], list[EligibleAssessment]] = {}
    for item in items:
        key = (item.attempt.subject, item.attempt.topic if dimension == "strand" else None)
        buckets.setdefault(key, []).append(item)
    output = []
    for (subject, strand), values in sorted(buckets.items(), key=lambda pair: (pair[0][0].casefold(), (pair[0][1] or "").casefold())):
        average = sum(value.percentage for value in values) / len(values)
        latest = max(values, key=lambda value: (utc_datetime(value.attempt.released_at), value.attempt.id))
        output.append({
            "subject": subject,
            "strand": strand,
            "average_percentage": round(average, 2),
            "assessment_count": len(values),
            "latest_percentage": round(latest.percentage, 2),
            "last_released_at": utc_datetime(latest.attempt.released_at),
            "classification": classification(len(values), average),
        })
    return output


def build_summary(db: Session, student_id: int, filters: ProgressFilters) -> dict:
    """Build the canonical released-assessment summary used by every surface."""
    items, quality = load_analytics(db, student_id, filters)
    subject_groups = grouped(items, "subject")
    strand_groups = grouped(items, "strand")
    practice_areas = []
    for dimension, groups in (("subject", subject_groups), ("strand", strand_groups)):
        for group in groups:
            if group["assessment_count"] >= MIN_CLASSIFICATION_SAMPLE and group["average_percentage"] < PRACTICE_THRESHOLD:
                practice_areas.append({
                    "dimension": dimension, "subject": group["subject"], "strand": group["strand"],
                    "average_percentage": group["average_percentage"], "assessment_count": group["assessment_count"],
                    "latest_percentage": group["latest_percentage"], "last_released_at": group["last_released_at"],
                    "reason": "average_below_threshold",
                })
    practice_areas.sort(key=lambda item: (item["average_percentage"], -item["last_released_at"].timestamp()))
    all_groups = strand_groups or subject_groups
    has_evidence = any(group["assessment_count"] >= MIN_CLASSIFICATION_SAMPLE for group in all_groups)
    practice_status = "available" if practice_areas else ("no_qualifying_areas" if has_evidence else "insufficient_data")
    return {
        "scope": scope_payload(student_id, filters), "completed_assessments": len(items),
        "average_percentage": round(sum(item.percentage for item in items) / len(items), 2) if items else None,
        "latest_percentage": round(items[0].percentage, 2) if items else None,
        "last_released_at": utc_datetime(items[0].attempt.released_at) if items else None,
        "practice_areas": practice_areas, "practice_areas_status": practice_status, "data_quality": quality,
    }


def encode_cursor(item: EligibleAssessment) -> str:
    payload = json.dumps([utc_datetime(item.attempt.released_at).isoformat(), item.attempt.id], separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).rstrip(b"=").decode()


def decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        released_at, assessment_id = json.loads(base64.urlsafe_b64decode(padded).decode())
        parsed = datetime.fromisoformat(released_at)
        if parsed.utcoffset() is None or not isinstance(assessment_id, int):
            raise ValueError
        return parsed.astimezone(timezone.utc), assessment_id
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid pagination cursor") from None


def page(items: list[EligibleAssessment], cursor: str | None, limit: int) -> tuple[list[EligibleAssessment], str | None]:
    if cursor:
        cursor_time, cursor_id = decode_cursor(cursor)
        items = [
            item for item in items
            if (utc_datetime(item.attempt.released_at), item.attempt.id) < (cursor_time, cursor_id)
        ]
    visible = items[:limit]
    next_cursor = encode_cursor(visible[-1]) if len(items) > limit and visible else None
    return visible, next_cursor


def scope_payload(student_id: int, filters: ProgressFilters) -> dict:
    return {
        "learner_id": student_id,
        "released_from": filters.released_from,
        "released_to": filters.released_to,
        "subject": filters.subject,
        "strand": filters.strand,
        "grade": filters.grade,
        "term": filters.term,
    }

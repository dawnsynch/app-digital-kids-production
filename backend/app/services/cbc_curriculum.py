from __future__ import annotations

from copy import deepcopy
from typing import Any

from fastapi import HTTPException

CATALOG_VERSION = "kicd-2024-phase4a2-v1"
VERIFICATION_DATE = "2026-11-20"

UPPER_PRIMARY_SOURCE = {
    "title": "KICD Upper Primary Curriculum Designs",
    "url": "https://kicd.ac.ke/cbc-materials/curriculum-designs/upper-primary-designs/",
    "version": "directory accessed 2026-11-20",
    "verification_date": VERIFICATION_DATE,
}
JUNIOR_SCHOOL_SOURCE = {
    "title": "KICD Junior School Curriculum Designs",
    "url": "https://kicd.ac.ke/cbc-materials/curriculum-designs/junior-school-designs/",
    "version": "directory accessed 2026-11-20",
    "verification_date": VERIFICATION_DATE,
}

MATH_SOURCES = {
    5: {
        "title": "Primary School Education Curriculum Design: Mathematics Grade 5",
        "url": "https://kicd.ac.ke/wp-content/uploads/2024/10/Grade-5-Mathematics.pdf",
        "version": "Revised 2024; ISBN 978-9914-724-48-6",
        "verification_date": VERIFICATION_DATE,
    },
    6: {
        "title": "Primary School Education Curriculum Design: Mathematics Grade 6",
        "url": "https://kicd.ac.ke/wp-content/uploads/2024/10/Grade-6-Mathematics-Revised.pdf",
        "version": "Revised 2024; ISBN 978-9914-724-87-5",
        "verification_date": VERIFICATION_DATE,
    },
    7: {
        "title": "Grade 7 Mathematics Curriculum Design for Learners with Physical Impairment",
        "url": "https://kicd.ac.ke/wp-content/uploads/2024/09/GRADE-7-MATHEMTICS.pdf",
        "version": "KICD official adapted design; first published 2022",
        "verification_date": VERIFICATION_DATE,
    },
}

# These API labels are retained for historical records and request compatibility.
# Official names are recorded separately in the catalog.
CBC_SUBJECTS = {
    5: ["Mathematics", "English", "Kiswahili", "Science and Technology", "Social Studies", "CRE", "Agriculture and Nutrition", "Creative Arts"],
    6: ["Mathematics", "English", "Kiswahili", "Science and Technology", "Social Studies", "CRE", "Agriculture and Nutrition", "Creative Arts"],
    7: ["Mathematics", "English", "Kiswahili", "Integrated Science", "Social Studies", "CRE", "Agriculture and Nutrition", "Pre-Technical Studies", "Creative Arts and Sports"],
}

# Phase 4A-0 legacy strands remain accepted so historical assignments and clients
# continue to work. They are not represented as officially verified curriculum.
CBC_STRANDS = {
    "Mathematics": ["Numbers", "Fractions", "Decimals", "Measurement", "Geometry", "Algebra"],
    "English": ["Listening and Speaking", "Reading", "Grammar", "Writing"],
    "Kiswahili": ["Kusikiliza na Kuzungumza", "Kusoma", "Sarufi", "Kuandika"],
    "Science and Technology": ["Living Things", "Environment", "Matter", "Force and Energy", "Technology"],
    "Integrated Science": ["Living Things", "Matter", "Force and Energy", "Environment"],
    "Social Studies": ["People and Population", "Resources", "Governance", "Citizenship"],
    "CRE": ["Creation", "Bible Stories", "Christian Values", "Prayer"],
    "Agriculture and Nutrition": ["Crop Production", "Animal Production", "Nutrition", "Environment"],
    "Creative Arts": ["Visual Arts", "Music", "Movement"],
    "Pre-Technical Studies": ["Tools and Safety", "Materials", "Design", "Digital Technology"],
    "Creative Arts and Sports": ["Visual Arts", "Music", "Physical Education", "Sports"],
}

SUBJECT_IDS = {
    "Mathematics": "mathematics", "English": "english", "Kiswahili": "kiswahili",
    "Science and Technology": "science-and-technology", "Integrated Science": "integrated-science",
    "Social Studies": "social-studies", "CRE": "christian-religious-education",
    "Agriculture and Nutrition": "agriculture", "Creative Arts": "creative-arts",
    "Pre-Technical Studies": "pre-technical-studies", "Creative Arts and Sports": "creative-arts-and-sports",
}
OFFICIAL_NAMES = {"CRE": "Christian Religious Education", "Agriculture and Nutrition": "Agriculture"}

MATH_HIERARCHY = {
    5: {
        "Numbers": ["Whole Numbers", "Addition", "Subtraction", "Multiplication", "Division", "Fractions", "Decimals", "Simple Equations"],
        "Measurement": ["Length", "Area", "Volume", "Capacity", "Mass", "Time", "Money"],
        "Geometry": ["Lines", "Angles", "Three Dimension (3-D) Objects"],
        "Data Handling": ["Data Representation"],
    },
    6: {
        "Numbers": ["Whole Numbers", "Multiplication", "Division", "Fractions", "Decimals", "Inequalities"],
        "Measurement": ["Length", "Area", "Capacity", "Mass", "Time", "Money"],
        "Geometry": ["Lines", "Angles", "3-D Objects"],
        "Data Handling": ["Bar Graphs"],
    },
    7: {
        "Numbers": ["Whole Numbers", "Factors", "Fractions", "Decimals", "Squares and Square Roots"],
        "Algebra": ["Algebraic Expressions", "Linear Equations", "Linear Inequalities"],
        "Measurements": ["Pythagorean Relationship", "Length", "Area", "Volume and Capacity", "Time Distance and Speed", "Temperature", "Money"],
        "Geometry": ["Angles", "Geometrical Constructions"],
        "Data Handling and Probability": ["Data Handling"],
    },
}

WHOLE_NUMBER_OUTCOMES = {
    5: "use place value and total value of digits up to hundreds of thousands in different situations",
    6: "use place value and total value of digits up to millions in real life",
    7: "use place value and total value of digits up to hundreds of millions in real life",
}

DIFFICULTIES = ["Easy", "Medium", "Hard"]
QUESTION_COUNTS = [5, 10]
TERMS = [1, 2, 3]


def _slug(value: str) -> str:
    return "-".join("".join(character.lower() if character.isalnum() else " " for character in value).split())


def _math_subject(grade: int) -> dict[str, Any]:
    source = MATH_SOURCES[grade]
    strands = []
    for strand_name, sub_strands in MATH_HIERARCHY[grade].items():
        strand_id = f"math-g{grade}-{_slug(strand_name)}"
        strand = {"id": strand_id, "name": strand_name, "verification_status": "source_verified", "source": deepcopy(source), "sub_strands": []}
        for sub_strand_name in sub_strands:
            sub_strand_id = f"{strand_id}-{_slug(sub_strand_name)}"
            objectives = []
            if strand_name == "Numbers" and sub_strand_name == "Whole Numbers":
                objectives.append({
                    "id": f"{sub_strand_id}-outcome-1",
                    "learning_outcome": WHOLE_NUMBER_OUTCOMES[grade],
                    "source_page": "13" if grade in {5, 6} else "1",
                    "question_formats": ["text"],
                    "verification_status": "source_verified_pending_specialist_review",
                    "generation_enabled": False,
                })
            strand["sub_strands"].append({"id": sub_strand_id, "name": sub_strand_name, "verification_status": "source_verified", "objectives": objectives})
        strands.append(strand)
    return {
        "id": "mathematics", "name": "Mathematics", "official_name": "Mathematics", "grade": grade,
        "verification_status": "source_verified" if grade in {5, 6} else "partially_verified",
        "generation_mode": "verified_strand_legacy_generator",
        "source": deepcopy(source), "strands": strands,
    }


def _legacy_subject(grade: int, name: str) -> dict[str, Any]:
    source = UPPER_PRIMARY_SOURCE if grade in {5, 6} else JUNIOR_SCHOOL_SOURCE
    status = "partially_verified" if name == "Agriculture and Nutrition" else "subject_name_verified"
    return {
        "id": SUBJECT_IDS[name], "name": name, "official_name": OFFICIAL_NAMES.get(name, name), "grade": grade,
        "verification_status": status, "generation_mode": "legacy_unverified", "source": deepcopy(source),
        "strands": [{
            "id": f"legacy-g{grade}-{SUBJECT_IDS[name]}-{_slug(strand)}", "name": strand,
            "verification_status": "unverified", "source": None, "sub_strands": [],
        } for strand in CBC_STRANDS[name]],
    }


CURRICULUM_CATALOG: dict[int, list[dict[str, Any]]] = {
    grade: [_math_subject(grade) if name == "Mathematics" else _legacy_subject(grade, name) for name in subjects]
    for grade, subjects in CBC_SUBJECTS.items()
}


def validate_catalog_integrity(catalog: dict[int, list[dict[str, Any]]] | None = None) -> None:
    inspected = catalog if catalog is not None else CURRICULUM_CATALOG
    seen_record_ids: set[tuple[int, str]] = set()
    seen_objective_ids: set[str] = set()
    for grade, subjects in inspected.items():
        for subject in subjects:
            record_id = (grade, subject.get("id", ""))
            if not record_id[1] or record_id in seen_record_ids:
                raise ValueError("Curriculum subject identifiers must be stable and unique per grade")
            seen_record_ids.add(record_id)
            source = subject.get("source")
            if not isinstance(source, dict) or not source.get("url") or not source.get("verification_date"):
                raise ValueError("Every curriculum subject requires source provenance")
            for strand in subject.get("strands", []):
                if strand.get("verification_status") == "source_verified" and not strand.get("source"):
                    raise ValueError("Verified strands require source provenance")
                for sub_strand in strand.get("sub_strands", []):
                    for objective in sub_strand.get("objectives", []):
                        objective_id = objective.get("id")
                        if not objective_id or objective_id in seen_objective_ids:
                            raise ValueError("Curriculum objective identifiers must be unique")
                        seen_objective_ids.add(objective_id)
                        if objective.get("generation_enabled") and objective.get("verification_status") != "specialist_approved":
                            raise ValueError("Only specialist-approved objectives may enable generation")


validate_catalog_integrity()


def _subject_record(grade: int, subject: str) -> dict[str, Any] | None:
    return next((item for item in CURRICULUM_CATALOG.get(grade, []) if item["name"] == subject), None)


def subject_record_by_id(grade: int, subject_id: str) -> dict[str, Any]:
    subject = next((item for item in CURRICULUM_CATALOG.get(grade, []) if item["id"] == subject_id), None)
    if subject is None:
        raise HTTPException(status_code=400, detail="Subject is not supported for the learner's grade")
    return deepcopy(subject)


def verified_curriculum_context(
    *, grade: int, subject_id: str, strand_id: str, sub_strand_id: str, objective_id: str | None = None,
) -> dict[str, Any]:
    subject = subject_record_by_id(grade, subject_id)
    strand = next((item for item in subject["strands"] if item["id"] == strand_id), None)
    if strand is None or strand.get("verification_status") != "source_verified":
        raise HTTPException(
            status_code=409,
            detail="This CBC mapping is not verified. Choose General AI Learning or another verified topic.",
        )
    sub_strand = next((item for item in strand["sub_strands"] if item["id"] == sub_strand_id), None)
    if sub_strand is None or sub_strand.get("verification_status") != "source_verified":
        raise HTTPException(
            status_code=409,
            detail="This CBC sub-strand is not verified. Choose General AI Learning or another verified topic.",
        )
    objective = None
    if objective_id:
        objective = next((item for item in sub_strand["objectives"] if item["id"] == objective_id), None)
        if objective is None or not str(objective.get("verification_status", "")).startswith("source_verified"):
            raise HTTPException(status_code=409, detail="This CBC learning outcome is not source-verified")
    return {
        "catalog_version": CATALOG_VERSION,
        "grade": grade,
        "subject_id": subject["id"],
        "subject": subject["name"],
        "strand_id": strand["id"],
        "strand": strand["name"],
        "sub_strand_id": sub_strand["id"],
        "sub_strand": sub_strand["name"],
        "objective_id": objective["id"] if objective else None,
        "learning_outcome": objective["learning_outcome"] if objective else None,
        "approval_status": "pending_specialist_review" if objective else "hierarchy_source_verified",
        "officially_approved": False,
        "source": deepcopy(strand["source"]),
    }


def _accepted_strands(grade: int, subject: str) -> set[str]:
    record = _subject_record(grade, subject)
    verified = {item["name"] for item in (record or {}).get("strands", [])}
    return verified | set(CBC_STRANDS.get(subject, []))


def validate_cbc_configuration(
    *, grade: int, term: int, subject: str, strand: str, difficulty: str, question_count: int, max_questions: int,
    allowed_question_counts: list[int] | None = None,
) -> None:
    if grade not in CBC_SUBJECTS:
        raise HTTPException(status_code=400, detail="Learner grade is not supported")
    if term not in TERMS:
        raise HTTPException(status_code=400, detail="Term is not supported")
    if subject not in CBC_SUBJECTS[grade]:
        raise HTTPException(status_code=400, detail="Subject is not supported for the learner's grade")
    if strand not in _accepted_strands(grade, subject):
        raise HTTPException(status_code=400, detail="Strand is not supported for this subject and grade")
    if difficulty not in DIFFICULTIES:
        raise HTTPException(status_code=400, detail="Difficulty is not supported")
    supported_counts = allowed_question_counts or QUESTION_COUNTS
    if question_count not in supported_counts or question_count > max_questions:
        raise HTTPException(status_code=400, detail=f"Question count must be one of {supported_counts} and not exceed {max_questions}")


def validate_objective_for_generation(*, grade: int, subject_id: str, objective_id: str) -> dict[str, Any]:
    subject = next((item for item in CURRICULUM_CATALOG.get(grade, []) if item["id"] == subject_id), None)
    if subject is None:
        raise HTTPException(status_code=400, detail="Curriculum subject is not supported for this grade")
    for strand in subject["strands"]:
        for sub_strand in strand["sub_strands"]:
            for objective in sub_strand["objectives"]:
                if objective["id"] == objective_id:
                    if not objective["generation_enabled"]:
                        raise HTTPException(status_code=409, detail="Curriculum objective is pending specialist approval")
                    return objective
    raise HTTPException(status_code=400, detail="Curriculum objective is not supported for this subject and grade")


def options_for_grade(grade: int) -> list[dict[str, Any]]:
    return [{
        "id": subject["id"], "name": subject["name"], "official_name": subject["official_name"],
        "verification_status": subject["verification_status"], "generation_mode": subject["generation_mode"],
        "source": deepcopy(subject["source"]), "strands": [item["name"] for item in subject["strands"]],
        "strand_options": deepcopy(subject["strands"]),
    } for subject in CURRICULUM_CATALOG.get(grade, [])]

from copy import deepcopy

import pytest
from fastapi import HTTPException

from backend.app.services.cbc_curriculum import (
    CATALOG_VERSION,
    CURRICULUM_CATALOG,
    MATH_HIERARCHY,
    options_for_grade,
    validate_catalog_integrity,
    validate_cbc_configuration,
    validate_objective_for_generation,
)


def _valid(**overrides):
    values = {
        "grade": 5,
        "term": 1,
        "subject": "Mathematics",
        "strand": "Numbers",
        "difficulty": "Medium",
        "question_count": 5,
        "max_questions": 10,
    }
    values.update(overrides)
    validate_cbc_configuration(**values)


def test_catalog_has_stable_provenance_and_verified_math_hierarchy():
    assert CATALOG_VERSION == "kicd-2024-phase4a2-v1"
    validate_catalog_integrity()
    for grade in (5, 6, 7):
        mathematics = next(item for item in CURRICULUM_CATALOG[grade] if item["id"] == "mathematics")
        assert mathematics["verification_status"] == ("source_verified" if grade in {5, 6} else "partially_verified")
        assert mathematics["source"]["url"]
        actual = {strand["name"]: [sub["name"] for sub in strand["sub_strands"]] for strand in mathematics["strands"]}
        assert actual == MATH_HIERARCHY[grade]


def test_options_are_grade_aware_and_do_not_present_legacy_math_topics_as_strands():
    grade_five = options_for_grade(5)
    mathematics = next(item for item in grade_five if item["id"] == "mathematics")
    assert mathematics["strands"] == ["Numbers", "Measurement", "Geometry", "Data Handling"]
    assert "Fractions" not in mathematics["strands"]
    numbers = next(item for item in mathematics["strand_options"] if item["name"] == "Numbers")
    assert "Fractions" in [item["name"] for item in numbers["sub_strands"]]
    assert all(not objective["generation_enabled"] for item in numbers["sub_strands"] for objective in item["objectives"])


def test_invalid_grade_subject_and_strand_combinations_are_rejected():
    for overrides in (
        {"grade": 4},
        {"subject": "Integrated Science"},
        {"subject": "Unknown subject"},
        {"strand": "Data Handling and Probability"},
    ):
        with pytest.raises(HTTPException) as error:
            _valid(**overrides)
        assert error.value.status_code == 400


def test_explicit_legacy_math_compatibility_remains_without_fallback():
    _valid(strand="Fractions")
    _valid(grade=7, strand="Fractions")
    with pytest.raises(HTTPException):
        _valid(subject="Mathematics and Science")


def test_unapproved_objective_cannot_be_used_for_generation():
    objective_id = "math-g5-numbers-whole-numbers-outcome-1"
    with pytest.raises(HTTPException) as error:
        validate_objective_for_generation(grade=5, subject_id="mathematics", objective_id=objective_id)
    assert error.value.status_code == 409
    assert "specialist approval" in error.value.detail


def test_catalog_integrity_rejects_missing_sources_and_unapproved_enabled_objectives():
    missing_source = deepcopy(CURRICULUM_CATALOG)
    missing_source[5][0]["source"] = None
    with pytest.raises(ValueError, match="source provenance"):
        validate_catalog_integrity(missing_source)

    unsafe = deepcopy(CURRICULUM_CATALOG)
    objective = unsafe[5][0]["strands"][0]["sub_strands"][0]["objectives"][0]
    objective["generation_enabled"] = True
    with pytest.raises(ValueError, match="specialist-approved"):
        validate_catalog_integrity(unsafe)

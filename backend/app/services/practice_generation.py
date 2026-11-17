from .openai_service import generate_revision_questions


REQUIRED_QUESTION_FIELDS = {"id", "question", "expected_answer", "marking_guide", "marks", "skill_tested"}


def generate_validated_questions(
    *, grade: int, term: int, subject: str, strand: str, difficulty: str, count: int, generator=None
) -> list[dict]:
    provider = generator or generate_revision_questions
    payload = provider(
        grade=grade,
        term=term,
        subject=subject,
        topic=strand,
        difficulty=difficulty,
        count=count,
    )
    questions = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(questions, list) or len(questions) != count:
        raise ValueError("invalid question count")
    for item in questions:
        if not isinstance(item, dict) or not REQUIRED_QUESTION_FIELDS.issubset(item):
            raise ValueError("invalid question structure")
        if not isinstance(item["id"], int) or not isinstance(item["question"], str):
            raise ValueError("invalid question values")
    if len({item["id"] for item in questions}) != count:
        raise ValueError("duplicate question ids")
    return questions

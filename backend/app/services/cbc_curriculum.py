from fastapi import HTTPException


CBC_SUBJECTS = {
    5: ["Mathematics", "English", "Kiswahili", "Science and Technology", "Social Studies", "CRE", "Agriculture and Nutrition", "Creative Arts"],
    6: ["Mathematics", "English", "Kiswahili", "Science and Technology", "Social Studies", "CRE", "Agriculture and Nutrition", "Creative Arts"],
    7: ["Mathematics", "English", "Kiswahili", "Integrated Science", "Social Studies", "CRE", "Agriculture and Nutrition", "Pre-Technical Studies", "Creative Arts and Sports"],
}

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

DIFFICULTIES = ["Easy", "Medium", "Hard"]
QUESTION_COUNTS = [5, 10]
TERMS = [1, 2, 3]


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
    if strand not in CBC_STRANDS.get(subject, []):
        raise HTTPException(status_code=400, detail="Strand is not supported for this subject")
    if difficulty not in DIFFICULTIES:
        raise HTTPException(status_code=400, detail="Difficulty is not supported")
    supported_counts = allowed_question_counts or QUESTION_COUNTS
    if question_count not in supported_counts or question_count > max_questions:
        raise HTTPException(status_code=400, detail=f"Question count must be one of {supported_counts} and not exceed {max_questions}")


def options_for_grade(grade: int) -> list[dict]:
    return [{"name": subject, "strands": CBC_STRANDS[subject]} for subject in CBC_SUBJECTS.get(grade, [])]

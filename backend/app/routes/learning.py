from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from uuid import uuid4

from ..config import get_settings
from ..database import get_db
from ..models import Student, User
from ..schemas import CodingLessonRequest, CodingLessonResponse, SpiritualLessonRequest, SpiritualLessonResponse
from ..security import LEARNER_ROLE, get_current_user
from ..services.openai_service import generate_coding_lesson, generate_spiritual_lesson
from ..services.ai_governance import fail_ai_operation, finalize_ai_operation, reserve_ai_operation
from ..services.security_controls import ACADEMIC_PURPOSES, AI_PURPOSE, require_student_consent

router = APIRouter(prefix="/learning", tags=["learning"])


@router.post("/coding", response_model=CodingLessonResponse)
def coding_lesson(
    payload: CodingLessonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_learning_grade(payload.grade, db, current_user)
    parent_id = current_user.parent_id if current_user.role == LEARNER_ROLE else current_user.id
    reservation = reserve_ai_operation(
        operation_type="coding_lesson_generation", request_reference=f"coding:{uuid4().hex}",
        parent_id=parent_id or current_user.id, student_id=current_user.student_id,
    )
    try:
        result = generate_coding_lesson(payload.grade, payload.topic, payload.lesson_minutes)
    except ValueError as exc:
        fail_ai_operation(reservation.id, provider_called=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="coding_lesson_generation",
        request_reference=reservation.request_reference, parent_id=reservation.parent_id,
        student_id=reservation.student_id, metadata={"model": get_settings().openai_model},
    )
    db.commit()
    return result


@router.post("/spiritual", response_model=SpiritualLessonResponse, deprecated=True)
def spiritual_lesson(
    payload: SpiritualLessonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_learning_grade(payload.grade, db, current_user)
    parent_id = current_user.parent_id if current_user.role == LEARNER_ROLE else current_user.id
    reservation = reserve_ai_operation(
        operation_type="spiritual_lesson_generation", request_reference=f"spiritual:{uuid4().hex}",
        parent_id=parent_id or current_user.id, student_id=current_user.student_id,
    )
    try:
        result = generate_spiritual_lesson(payload.grade, payload.theme, payload.lesson_minutes)
    except ValueError as exc:
        fail_ai_operation(reservation.id, provider_called=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="spiritual_lesson_generation",
        request_reference=reservation.request_reference, parent_id=reservation.parent_id,
        student_id=reservation.student_id, metadata={"model": get_settings().openai_model},
    )
    db.commit()
    return result


def _ensure_learning_grade(grade: int, db: Session, current_user: User) -> None:
    if current_user.role != LEARNER_ROLE:
        return
    if not current_user.student_id:
        raise HTTPException(status_code=403, detail="Learner profile is not linked")
    student = db.get(Student, current_user.student_id)
    if not student or student.grade != grade:
        raise HTTPException(status_code=403, detail="Learners can only request lessons for their own grade")
    required_purposes = set(ACADEMIC_PURPOSES)
    if get_settings().live_ai_processing_enabled:
        required_purposes.add(AI_PURPOSE)
    require_student_consent(db, student.id, required_purposes)

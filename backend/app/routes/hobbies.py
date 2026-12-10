from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from uuid import uuid4

from ..access import ensure_student_access
from ..config import get_settings
from ..database import get_db
from ..models import User
from ..schemas import HobbyActivityRequest, HobbyActivityResponse
from ..security import get_current_user
from ..services.openai_service import generate_hobby_activity
from ..services.ai_governance import fail_ai_operation, finalize_ai_operation, reserve_ai_operation
from ..services.security_controls import ACADEMIC_PURPOSES, AI_PURPOSE, require_student_consent

router = APIRouter(prefix="/hobbies", tags=["hobbies"])


@router.post("/activity", response_model=HobbyActivityResponse)
def hobby_activity(
    payload: HobbyActivityRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = ensure_student_access(db, current_user, payload.student_id)
    required_purposes = set(ACADEMIC_PURPOSES)
    if get_settings().live_ai_processing_enabled:
        required_purposes.add(AI_PURPOSE)
    require_student_consent(db, student.id, required_purposes)
    reservation = reserve_ai_operation(
        operation_type="hobby_activity_generation", request_reference=f"hobby:{uuid4().hex}",
        parent_id=student.parent_id or current_user.id, student_id=student.id,
    )
    try:
        result = generate_hobby_activity(
            grade=student.grade,
            category=payload.category,
            difficulty=payload.difficulty,
            available_time_minutes=payload.available_time_minutes,
            available_materials=payload.available_materials,
            activity_type=payload.activity_type,
        )
    except ValueError as exc:
        fail_ai_operation(reservation.id, provider_called=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="hobby_activity_generation",
        request_reference=reservation.request_reference, parent_id=reservation.parent_id,
        student_id=student.id, metadata={"model": get_settings().openai_model},
    )
    db.commit()
    return result

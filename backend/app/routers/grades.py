from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..deps import current_user
from ..models import Answer, Grade, Submission, User
from ..schemas import OcrTextIn, OverrideIn
from ..serializers import answer_out, grade_out
from ..services.pipeline import refresh_status, regrade_answer

router = APIRouter(prefix="/api", tags=["grades"])


def get_grade(db: Session, gid: int) -> Grade:
    g = db.get(Grade, gid)
    if not g:
        raise HTTPException(404, "Grade not found")
    return g


@router.get("/review-queue")
def review_queue(exam_id: int | None = None, db: Session = Depends(get_db),
                 _: User = Depends(current_user)):
    q = (select(Grade, Answer, Submission).join(Answer, Grade.answer_id == Answer.id)
         .join(Submission, Answer.submission_id == Submission.id)
         .where(Grade.status == "pending_review").order_by(Grade.ai_conf.asc()).limit(500))
    if exam_id:
        q = q.where(Submission.exam_id == exam_id)
    return [{"grade_id": g.id, "submission_id": s.id, "roll_no": s.roll_no,
             "exam_id": s.exam_id, "exam_title": s.exam.title, "question": a.question.number,
             "ai_marks": g.ai_marks, "max_marks": a.question.max_marks, "ai_conf": g.ai_conf,
             "flags": g.flags} for g, a, s in db.execute(q).all()]


@router.post("/grades/{gid}/accept")
def accept(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    g = get_grade(db, gid)
    old = grade_out(g)
    g.teacher_marks, g.status, g.reviewed_by = g.ai_marks, "reviewed", user.id
    audit(db, user, "grade", g.id, "accept", old={"marks": old["final_marks"]}, new={"marks": g.ai_marks})
    refresh_status(db, g.answer.submission)
    db.commit()
    return grade_out(g)


@router.post("/grades/{gid}/override")
def override(gid: int, body: OverrideIn, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    g = get_grade(db, gid)
    mx = g.answer.question.max_marks
    if body.marks > mx:
        raise HTTPException(400, f"Marks cannot exceed {mx}")
    if abs(body.marks - g.ai_marks) > 1e-9 and not body.reason.strip():
        raise HTTPException(400, "Add a short reason when you change the AI's marks")
    old = g.final_marks
    g.teacher_marks, g.override_reason = body.marks, body.reason.strip()
    g.status, g.reviewed_by = "reviewed", user.id
    audit(db, user, "grade", g.id, "override", old={"marks": old},
          new={"marks": body.marks, "reason": body.reason})
    refresh_status(db, g.answer.submission)
    db.commit()
    return grade_out(g)


@router.put("/answers/{aid}/ocr-text")
def fix_text(aid: int, body: OcrTextIn, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    a = db.get(Answer, aid)
    if not a:
        raise HTTPException(404, "Answer not found")
    audit(db, user, "answer", a.id, "edit_text", old={"chars": len(a.ocr_text)},
          new={"chars": len(body.text)})
    a.ocr_text, a.edited = body.text, 1
    regrade_answer(db, a)  # fresh AI grade on corrected text; goes back through review
    db.commit()
    return answer_out(a)

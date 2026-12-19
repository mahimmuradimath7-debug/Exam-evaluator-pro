from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..deps import current_user
from ..models import Exam, Question, User
from ..schemas import ExamIn
from ..serializers import exam_out

router = APIRouter(prefix="/api/exams", tags=["exams"])


def get_exam(db: Session, exam_id: int) -> Exam:
    e = db.get(Exam, exam_id)
    if not e:
        raise HTTPException(404, "Exam not found")
    return e


@router.get("")
def list_exams(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [exam_out(e, with_questions=False) for e in db.scalars(select(Exam).order_by(Exam.id.desc()))]


def _apply_questions(exam: Exam, questions) -> None:
    exam.questions.clear()
    for i, q in enumerate(questions):
        exam.questions.append(Question(
            position=i, number=q.number, qtype=q.qtype, max_marks=q.max_marks,
            choice_group=q.choice_group.strip(), choice_option=q.choice_option.strip(),
            prompt=q.prompt, model_answer=q.model_answer, rubric=[r.model_dump() for r in q.rubric],
            final_answer=q.final_answer.model_dump() if q.final_answer else None,
            mcq_key=q.mcq_key.upper() if q.mcq_key else None))


@router.post("")
def create_exam(body: ExamIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    exam = Exam(title=body.title, course_code=body.course_code, exam_date=body.exam_date,
                created_by=user.id)
    _apply_questions(exam, body.questions)
    db.add(exam)
    db.flush()
    audit(db, user, "exam", exam.id, "create", new={"title": exam.title})
    db.commit()
    return exam_out(exam)


@router.put("/{exam_id}")
def update_exam(exam_id: int, body: ExamIn, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    exam = get_exam(db, exam_id)
    if exam.submissions:
        raise HTTPException(400, "Cannot edit questions after scripts have been uploaded")
    old_max = exam.max_marks
    exam.title, exam.course_code, exam.exam_date = body.title, body.course_code, body.exam_date
    _apply_questions(exam, body.questions)
    db.flush()
    audit(db, user, "exam", exam.id, "update", old={"max_marks": old_max},
          new={"title": exam.title, "max_marks": exam.max_marks})
    db.commit()
    return exam_out(exam)


@router.get("/{exam_id}")
def read_exam(exam_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    return exam_out(get_exam(db, exam_id))


@router.delete("/{exam_id}")
def delete_exam(exam_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    exam = get_exam(db, exam_id)
    if user.role != "admin":
        raise HTTPException(403, "Only an admin can delete an exam")
    audit(db, user, "exam", exam.id, "delete", old={"title": exam.title})
    db.delete(exam)
    db.commit()
    return {"ok": True}

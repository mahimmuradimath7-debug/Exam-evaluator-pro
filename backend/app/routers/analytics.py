import csv
import io
import statistics

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Submission, User
from ..serializers import counted_question_ids, totals
from ..services.similarity import find_pairs
from .exams import get_exam

router = APIRouter(prefix="/api/exams", tags=["analytics"])


def _subs(db: Session, exam_id: int):
    return list(db.scalars(select(Submission).where(Submission.exam_id == exam_id).order_by(Submission.roll_no)))


@router.get("/{exam_id}/analytics")
def analytics(exam_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    exam = get_exam(db, exam_id)
    subs = [s for s in _subs(db, exam_id) if s.answers]
    mx = exam.max_marks or 1
    scores = [totals(s)["total"] for s in subs]
    bins = [0] * 10
    for sc in scores:
        bins[min(9, int(sc / mx * 10))] += 1
    grades = [(a, a.grade) for s in subs for a in s.answers if a.grade]
    counted_by_sub = {s.id: counted_question_ids(s) for s in subs}
    reviewed = [(a, g) for a, g in grades if g.teacher_marks is not None]
    per_q = []
    for q in exam.questions:
        if (q.choice_group or "").strip():
            relevant = [
                (a, g) for a, g in grades
                if a.question_id == q.id and (
                    a.question_id in counted_by_sub.get(a.submission_id, set())
                    or a.ocr_text.strip() != ""
                    or g.final_marks > 0
                    or g.teacher_marks is not None
                )
            ]
        else:
            relevant = [(a, g) for a, g in grades if a.question_id == q.id]
        gq = [g for _, g in relevant]
        rq = [g for g in gq if g.teacher_marks is not None]
        per_q.append({
            "number": q.number, "type": q.qtype, "max": q.max_marks, "choice_group": q.choice_group, "n": len(gq),
            "avg_pct": round(100 * statistics.mean(g.final_marks for g in gq) / q.max_marks, 1) if gq else None,
            "review_rate": round(100 * sum(g.status != "auto_accepted" for g in gq) / len(gq), 1) if gq else None,
            "mae_pct": round(100 * statistics.mean(abs(g.ai_marks - g.teacher_marks) for g in rq) / q.max_marks, 1) if rq else None})
    agreement = None
    if reviewed:
        diffs = [abs(g.ai_marks - g.teacher_marks) / a.question.max_marks for a, g in reviewed]
        agreement = {"n": len(reviewed), "mae_pct": round(100 * statistics.mean(diffs), 2),
                     "exact_match_pct": round(100 * sum(d < 1e-9 for d in diffs) / len(diffs), 1),
                     "false_high_pct": round(100 * sum(g.ai_marks > g.teacher_marks + 1e-9 for a, g in reviewed) / len(reviewed), 1),
                     "note": "Computed only on answers a teacher reviewed (biased towards harder answers)."}
    return {
        "submissions": len(subs), "mean": round(statistics.mean(scores), 2) if scores else None,
        "median": statistics.median(scores) if scores else None, "max_marks": exam.max_marks,
        "distribution": [{"label": f"{i*10}-{i*10+10}%", "count": c} for i, c in enumerate(bins)],
        "pending_reviews": sum(1 for _, g in grades if g.status == "pending_review"),
        "review_rate_pct": round(100 * sum(g.status != "auto_accepted" for _, g in grades) / len(grades), 1) if grades else None,
        "per_question": per_q, "agreement": agreement}


@router.get("/{exam_id}/export.csv")
def export_csv(exam_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    exam = get_exam(db, exam_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["roll_no", "name", *[f"Q{q.number}" for q in exam.questions], "total", "max", "final"])
    for s in _subs(db, exam_id):
        by_q = {a.question_id: a.grade for a in s.answers if a.grade}
        t = totals(s)
        w.writerow([s.roll_no, s.student_name,
                    *[by_q[q.id].final_marks if q.id in by_q else "" for q in exam.questions],
                    t["total"], t["max"], "yes" if t["final"] else "pending review"])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="exam_{exam_id}_marks.csv"'})


@router.get("/{exam_id}/similarity")
def similarity(exam_id: int, threshold: float = 0.7, db: Session = Depends(get_db),
               _: User = Depends(current_user)):
    exam = get_exam(db, exam_id)
    subs = {s.id: s for s in _subs(db, exam_id)}
    out = []
    for q in exam.questions:
        items = [(a.submission_id, s.roll_no, a.ocr_text) for s in subs.values() for a in s.answers
                 if a.question_id == q.id]
        for a, b, sc in find_pairs(items, threshold):
            out.append({"question": q.number, "score": sc,
                        "a": {"submission_id": a, "roll_no": subs[a].roll_no},
                        "b": {"submission_id": b, "roll_no": subs[b].roll_no}})
    return sorted(out, key=lambda r: -r["score"])

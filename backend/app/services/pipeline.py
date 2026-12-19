"""End-to-end processing of one uploaded answer script."""
import logging

from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import SessionLocal
from ..models import Answer, Grade, Submission, question_option_key
from . import grader, ocr, segmentation
from .llm import get_llm

log = logging.getLogger("pipeline")


def decide_status(res: grader.GradeResult) -> str:
    s = get_settings()
    if not s.auto_accept or res.confidence < s.review_threshold:
        return "pending_review"
    return "auto_accepted"


def write_grade(db: Session, answer: Answer, res: grader.GradeResult):
    s = get_settings()
    g = answer.grade or Grade(answer_id=answer.id)
    g.ai_marks, g.ai_conf = res.marks, res.confidence
    g.breakdown, g.flags, g.reason = res.breakdown, res.flags, res.reason
    g.model_version = get_llm().model if get_llm().available else "heuristic"
    g.prompt_version = grader.PROMPT_VERSION
    g.teacher_marks, g.override_reason, g.reviewed_by = None, "", None
    g.status = decide_status(res)
    if not answer.grade:
        db.add(g)
    answer.grade = g
    return g


def refresh_status(db: Session, sub: Submission):
    grades = [a.grade for a in sub.answers if a.grade]
    if grades and all(g.status != "pending_review" for g in grades):
        sub.status = "graded"
    elif grades:
        sub.status = "needs_review"


def process_submission(submission_id: int):
    db = SessionLocal()
    try:
        sub = db.get(Submission, submission_id)
        if not sub:
            return
        sub.status, sub.error = "processing", ""
        db.commit()
        llm = get_llm()
        pages = ocr.extract_pages(sub.file_path, llm)
        full = "\n\n".join(p.text for p in pages if p.text.strip())
        non_empty_pages = [p for p in pages if p.method not in ("blank_page", "cover_page")]
        conf_pages = non_empty_pages or pages
        conf = (sum(p.confidence * max(1, len(p.text)) for p in conf_pages)
                / max(1, sum(max(1, len(p.text)) for p in conf_pages))) if conf_pages else 0.0
        questions = sub.exam.questions
        by_q = segmentation.segment(full, [q.number for q in questions], llm)

        for a in list(sub.answers):
            db.delete(a)
        db.flush()
        created: list[Answer] = []
        for q in questions:
            text = by_q.get(q.number, "")
            ans = Answer(submission_id=sub.id, question_id=q.id, ocr_text=text, ocr_conf=round(conf, 3))
            db.add(ans)
            db.flush()
            res = grader.grade_answer(q, text, conf, llm)
            write_grade(db, ans, res)
            created.append(ans)
        # Skip review on unattempted optional OR-choice questions when another option was attempted.
        if get_settings().auto_accept:
            attempted_groups: dict[str, set[str]] = {}
            for a in created:
                grp = (a.question.choice_group or "").strip()
                if grp and a.ocr_text.strip():
                    attempted_groups.setdefault(grp, set()).add(question_option_key(a.question))
            for a in created:
                grp = (a.question.choice_group or "").strip()
                if (
                    grp
                    and not a.ocr_text.strip()
                    and a.grade
                    and "no_answer_found" in (a.grade.flags or [])
                    and any(opt != question_option_key(a.question) for opt in attempted_groups.get(grp, set()))
                ):
                    a.grade.status = "auto_accepted"
        db.flush()
        db.refresh(sub)
        refresh_status(db, sub)
        db.commit()
    except Exception as e:  # keep the queue moving; surface the error in the UI
        log.exception("Processing failed")
        db.rollback()
        sub = db.get(Submission, submission_id)
        if sub:
            sub.status, sub.error = "failed", str(e)[:500]
            db.commit()
    finally:
        db.close()


def regrade_answer(db: Session, answer: Answer):
    res = grader.grade_answer(answer.question, answer.ocr_text, 1.0 if answer.edited else answer.ocr_conf,
                              get_llm())
    g = write_grade(db, answer, res)
    refresh_status(db, answer.submission)
    return g

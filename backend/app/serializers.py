from .models import Answer, Exam, Grade, Question, Submission, question_option_key


def question_out(q: Question) -> dict:
    return {"id": q.id, "number": q.number, "qtype": q.qtype, "max_marks": q.max_marks,
            "choice_group": q.choice_group, "choice_option": q.choice_option or question_option_key(q),
            "prompt": q.prompt, "model_answer": q.model_answer, "rubric": q.rubric,
            "final_answer": q.final_answer, "mcq_key": q.mcq_key}


def exam_out(e: Exam, with_questions: bool = True) -> dict:
    d = {"id": e.id, "title": e.title, "course_code": e.course_code, "exam_date": e.exam_date,
         "max_marks": e.max_marks, "question_count": len(e.questions),
         "submission_count": len(e.submissions),
         "pending_reviews": sum(1 for s in e.submissions for a in s.answers
                                if a.grade and a.grade.status == "pending_review")}
    if with_questions:
        d["questions"] = [question_out(q) for q in e.questions]
    return d


def grade_out(g: Grade | None) -> dict | None:
    if not g:
        return None
    return {"id": g.id, "ai_marks": g.ai_marks, "ai_conf": g.ai_conf, "breakdown": g.breakdown,
            "flags": g.flags, "reason": g.reason, "teacher_marks": g.teacher_marks,
            "final_marks": g.final_marks, "override_reason": g.override_reason,
            "status": g.status, "model_version": g.model_version,
            "prompt_version": g.prompt_version}


def answer_out(a: Answer, counted: bool = True) -> dict:
    return {"id": a.id, "question": question_out(a.question), "ocr_text": a.ocr_text,
            "ocr_conf": a.ocr_conf, "edited": bool(a.edited), "counted": counted,
            "grade": grade_out(a.grade)}


def counted_question_ids(s: Submission) -> set[int]:
    """Return question IDs counted toward the submission total (best option per choice_group)."""
    by_qid = {a.question_id: a for a in s.answers}
    counted: set[int] = set()
    groups: dict[str, dict[str, list[Question]]] = {}
    for q in s.exam.questions:
        grp = (q.choice_group or "").strip()
        if not grp:
            counted.add(q.id)
        else:
            groups.setdefault(grp, {}).setdefault(question_option_key(q), []).append(q)
    for opts in groups.values():
        best_qs: list[Question] = []
        best_key = (-1.0, -1, -1)
        for idx, opt_qs in enumerate(opts.values()):
            score = sum(
                by_qid[q.id].grade.final_marks
                for q in opt_qs
                if q.id in by_qid and by_qid[q.id].grade
            )
            attempted = any(
                q.id in by_qid and (
                    by_qid[q.id].ocr_text.strip() != ""
                    or (by_qid[q.id].grade and by_qid[q.id].grade.final_marks > 0)
                )
                for q in opt_qs
            )
            key = (score, 1 if attempted else 0, -idx)
            if key > best_key:
                best_key = key
                best_qs = opt_qs
        counted.update(q.id for q in best_qs)
    return counted


def totals(s: Submission) -> dict:
    counted = counted_question_ids(s)
    grades = [a.grade for a in s.answers if a.grade]
    total = sum(a.grade.final_marks for a in s.answers if a.grade and a.question_id in counted)
    return {"total": total,
            "max": s.exam.max_marks,
            "pending": sum(1 for g in grades if g.status == "pending_review"),
            "final": bool(grades) and all(g.status != "pending_review" for g in grades)}


def submission_out(s: Submission, detail: bool = False) -> dict:
    d = {"id": s.id, "exam_id": s.exam_id, "exam_title": s.exam.title, "roll_no": s.roll_no,
         "student_name": s.student_name, "status": s.status, "error": s.error,
         "original_name": s.original_name, "created_at": s.created_at.isoformat(),
         **totals(s)}
    if detail:
        counted = counted_question_ids(s)
        order = {q.id: i for i, q in enumerate(s.exam.questions)}
        d["answers"] = [
            answer_out(a, counted=(a.question_id in counted))
            for a in sorted(s.answers, key=lambda a: order.get(a.question_id, 0))
        ]
    return d

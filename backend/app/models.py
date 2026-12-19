from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20), default="examiner")  # admin | examiner
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


def question_option_key(q: "Question") -> str:
    """Return the option identifier inside a module choice group."""
    if getattr(q, "choice_option", ""):
        return q.choice_option.strip()
    num = (q.number or "").strip()
    digits = ""
    for ch in num:
        if ch.isdigit():
            digits += ch
        else:
            break
    return digits or num


def compute_exam_max_marks(questions: list["Question"]) -> float:
    """Sum compulsory questions plus max option marks per choice_group."""
    total = 0.0
    groups: dict[str, dict[str, float]] = {}
    for q in questions:
        grp = (getattr(q, "choice_group", "") or "").strip()
        if not grp:
            total += q.max_marks
        else:
            opt = question_option_key(q)
            groups.setdefault(grp, {})
            groups[grp][opt] = groups[grp].get(opt, 0.0) + q.max_marks
    for opts in groups.values():
        total += max(opts.values(), default=0.0)
    return total


class Exam(Base):
    __tablename__ = "exams"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    course_code: Mapped[str] = mapped_column(String(50), default="")
    exam_date: Mapped[str] = mapped_column(String(30), default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    questions: Mapped[list["Question"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan", order_by="Question.position"
    )
    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan"
    )

    @property
    def max_marks(self) -> float:
        return compute_exam_max_marks(self.questions)


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    number: Mapped[str] = mapped_column(String(10))  # "1", "2a", ...
    qtype: Mapped[str] = mapped_column(String(20))  # mcq|numerical|theory|coding|diagram
    max_marks: Mapped[float] = mapped_column(Float)
    choice_group: Mapped[str] = mapped_column(String(40), default="")  # e.g. "M1" for OR pairs
    choice_option: Mapped[str] = mapped_column(String(20), default="")  # e.g. "1" vs "2"
    prompt: Mapped[str] = mapped_column(Text, default="")
    model_answer: Mapped[str] = mapped_column(Text, default="")
    rubric: Mapped[list] = mapped_column(JSON, default=list)
    final_answer: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    mcq_key: Mapped[str | None] = mapped_column(String(5), nullable=True)

    exam: Mapped[Exam] = relationship(back_populates="questions")


class Submission(Base):
    __tablename__ = "submissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    roll_no: Mapped[str] = mapped_column(String(50), index=True)
    student_name: Mapped[str] = mapped_column(String(200), default="")
    file_path: Mapped[str] = mapped_column(String(500))
    original_name: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(20), default="queued")
    # queued | processing | graded | needs_review | failed
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    exam: Mapped[Exam] = relationship(back_populates="submissions")
    answers: Mapped[list["Answer"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )


class Answer(Base):
    __tablename__ = "answers"
    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), index=True)
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    ocr_conf: Mapped[float] = mapped_column(Float, default=0.0)
    edited: Mapped[int] = mapped_column(Integer, default=0)  # 1 if teacher corrected the text

    submission: Mapped[Submission] = relationship(back_populates="answers")
    question: Mapped[Question] = relationship()
    grade: Mapped["Grade | None"] = relationship(
        back_populates="answer", uselist=False, cascade="all, delete-orphan"
    )


class Grade(Base):
    __tablename__ = "grades"
    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id"), unique=True)
    ai_marks: Mapped[float] = mapped_column(Float, default=0.0)
    ai_conf: Mapped[float] = mapped_column(Float, default=0.0)
    breakdown: Mapped[list] = mapped_column(JSON, default=list)
    flags: Mapped[list] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(Text, default="")
    teacher_marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    override_reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending_review")
    # auto_accepted | pending_review | reviewed
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    model_version: Mapped[str] = mapped_column(String(80), default="")
    prompt_version: Mapped[str] = mapped_column(String(40), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)

    answer: Mapped[Answer] = relationship(back_populates="grade")

    @property
    def final_marks(self) -> float:
        return self.teacher_marks if self.teacher_marks is not None else self.ai_marks


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    old: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class LoginIn(BaseModel):
    email: str
    password: str = Field(min_length=1)


class UserIn(BaseModel):
    email: str
    name: str
    password: str = Field(min_length=8)
    role: Literal["admin", "examiner"] = "examiner"


class RubricItem(BaseModel):
    id: str
    description: str
    marks: float = Field(gt=0)
    kind: Literal["concept", "step", "final_answer", "unit"] = "concept"
    keywords: list[str] = []


class FinalAnswer(BaseModel):
    value: float
    tolerance_pct: float = 1.0
    unit: str = ""


class QuestionIn(BaseModel):
    number: str = Field(min_length=1, max_length=10)
    qtype: Literal["mcq", "numerical", "theory", "coding", "diagram"]
    max_marks: float = Field(gt=0)
    choice_group: str = Field(default="", max_length=40)
    choice_option: str = Field(default="", max_length=20)
    prompt: str = ""
    model_answer: str = ""
    rubric: list[RubricItem] = []
    final_answer: FinalAnswer | None = None
    mcq_key: str | None = None

    @model_validator(mode="after")
    def check(self):
        if self.qtype == "mcq":
            if not self.mcq_key or self.mcq_key.upper() not in list("ABCD"):
                raise ValueError(f"Q{self.number}: MCQ needs a correct option (A-D)")
            return self
        if not self.rubric:
            raise ValueError(f"Q{self.number}: add at least one rubric point")
        if abs(sum(r.marks for r in self.rubric) - self.max_marks) > 0.01:
            raise ValueError(f"Q{self.number}: rubric marks must add up to {self.max_marks}")
        if len({r.id for r in self.rubric}) != len(self.rubric):
            raise ValueError(f"Q{self.number}: rubric ids must be unique")
        if self.qtype == "numerical":
            if not self.final_answer:
                raise ValueError(f"Q{self.number}: numerical questions need a final answer")
            if not any(r.kind == "final_answer" for r in self.rubric):
                raise ValueError(f"Q{self.number}: add a rubric point of kind 'final_answer'")
        return self


class ExamIn(BaseModel):
    title: str = Field(min_length=1)
    course_code: str = ""
    exam_date: str = ""
    questions: list[QuestionIn] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_numbers(self):
        nums = [q.number.lower() for q in self.questions]
        if len(set(nums)) != len(nums):
            raise ValueError("Question numbers must be unique")
        return self


class OverrideIn(BaseModel):
    marks: float = Field(ge=0)
    reason: str = ""


class OcrTextIn(BaseModel):
    text: str

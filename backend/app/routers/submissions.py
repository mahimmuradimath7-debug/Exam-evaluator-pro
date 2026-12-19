import os
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..deps import current_user
from ..models import Submission, User
from ..serializers import submission_out
from ..services.pipeline import process_submission
from .exams import get_exam

router = APIRouter(prefix="/api", tags=["submissions"])
ALLOWED = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def enqueue(bg: BackgroundTasks, submission_id: int):
    s = get_settings()
    if s.celery_broker_url:
        from ..tasks import process_submission_task

        process_submission_task.delay(submission_id)
    else:
        bg.add_task(process_submission, submission_id)


def get_submission(db: Session, sid: int) -> Submission:
    s = db.get(Submission, sid)
    if not s:
        raise HTTPException(404, "Submission not found")
    return s


@router.post("/exams/{exam_id}/submissions")
async def upload(exam_id: int, bg: BackgroundTasks, roll_no: str = Form(...),
                 student_name: str = Form(""), file: UploadFile = File(...),
                 db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = get_settings()
    exam = get_exam(db, exam_id)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED:
        raise HTTPException(400, "Upload a PDF, PNG or JPG file")
    data = await file.read()
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {s.max_upload_mb} MB")
    folder = os.path.join(s.upload_dir, str(exam.id))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}{ext}")
    with open(path, "wb") as f:
        f.write(data)
    sub = Submission(exam_id=exam.id, roll_no=roll_no.strip(), student_name=student_name.strip(),
                     file_path=path, original_name=file.filename or "", status="queued")
    db.add(sub)
    db.flush()
    audit(db, user, "submission", sub.id, "upload", new={"roll_no": sub.roll_no})
    db.commit()
    enqueue(bg, sub.id)
    return submission_out(sub)


@router.get("/exams/{exam_id}/submissions")
def list_submissions(exam_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    get_exam(db, exam_id)
    rows = db.scalars(select(Submission).where(Submission.exam_id == exam_id).order_by(Submission.roll_no))
    return [submission_out(s) for s in rows]


@router.get("/submissions/{sid}")
def read_submission(sid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    return submission_out(get_submission(db, sid), detail=True)


@router.get("/submissions/{sid}/file")
def read_file(sid: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    s = get_submission(db, sid)
    if not os.path.exists(s.file_path):
        raise HTTPException(404, "Scan file is missing from storage")
    ext = os.path.splitext(s.file_path)[1].lower()
    return FileResponse(s.file_path, media_type=ALLOWED.get(ext, "application/octet-stream"))


@router.post("/submissions/{sid}/regrade")
def regrade(sid: int, bg: BackgroundTasks, db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    s = get_submission(db, sid)
    s.status = "queued"
    audit(db, user, "submission", s.id, "regrade_all")
    db.commit()
    enqueue(bg, s.id)
    return submission_out(s)


@router.delete("/submissions/{sid}")
def delete_submission(sid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    s = get_submission(db, sid)
    path = s.file_path
    audit(db, user, "submission", s.id, "delete", old={"roll_no": s.roll_no})
    db.delete(s)
    db.commit()
    if os.path.exists(path):
        os.remove(path)
    return {"ok": True}

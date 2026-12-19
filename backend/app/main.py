from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import Base, engine, ensure_schema
from .routers import analytics, auth, exams, grades, submissions
from .services.llm import get_llm


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    ensure_schema()
    yield


app = FastAPI(title="Exam Evaluator API", lifespan=lifespan)
s = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",")],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

for r in (auth, exams, submissions, grades, analytics):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    llm = get_llm()
    return {"ok": True, "ai_mode": "llm" if llm.available else "heuristic-demo",
            "model": llm.model if llm.available else None,
            "review_threshold": s.review_threshold, "auto_accept": s.auto_accept,
            "grading_runs": s.grading_runs}

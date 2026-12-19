# Script Desk: AI-assisted exam marking for an engineering institute

A full-stack system where scanned answer scripts are read, marked against a teacher-written
marking scheme, and anything the system is unsure about goes to a teacher. Every mark is
traceable (quote from the script, model version, audit log).

**Honest note on accuracy:** no marking system, human or AI, is 100% accurate. This project is
built so that errors are *caught* instead of hidden: low-confidence answers go to a human, the AI
may never award a mark it cannot back with a quote from the script, and you measure accuracy on
your own past papers before going live.

```
Scan/PDF -> text (PDF text layer, or vision model for handwriting)
         -> split by question number
         -> grade by type:  MCQ: key match | Numerical: rule check + rubric | Theory: rubric x3 runs, median
         -> confidence = OCR quality x run agreement x evidence check
         -> confident: auto-accepted   |   unsure: teacher review queue
         -> teacher confirms/overrides (reason required) -> audit log -> results, CSV, analytics
```

## Screenshots

### Exams dashboard
![Exams dashboard](docs/screenshots/01-exams-dashboard.png)

### VTU 5-module exam builder (100 marks)
![VTU 5-module exam builder](docs/screenshots/02-vtu-exam-builder.png)

### Split-pane script review & evidence check
![Split-pane script review](docs/screenshots/04-script-review.png)

### Exam analytics & AI-vs-teacher agreement
![Exam analytics](docs/screenshots/03-exam-analytics.png)

## Run it

### Option A: no Docker (fastest)
```bash
# backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add ANTHROPIC_API_KEY for real AI marking (optional for a demo)
uvicorn app.main:app --reload   # http://localhost:8000/docs

# frontend (new terminal)
cd frontend
cp .env.example .env.local
npm install
npm run dev                     # http://localhost:3000
```
Open http://localhost:3000, create the admin account, click **New exam > Fill with a sample exam**,
save, then upload a PDF named like `21EC001.pdf`.

### Option B: Docker (Postgres + Redis + Celery worker)
```bash
cp .env.example .env            # set SECRET_KEY and ANTHROPIC_API_KEY
docker compose up --build
```
Frontend http://localhost:3000, API http://localhost:8000/docs.

### Demo mode (no API key)
Everything runs. Typed PDFs are read from their text layer, MCQs and numerical final answers are
checked by rule, theory answers use keyword matching and **always** go to the review queue.
Scanned/handwritten pages need the API key.

## How accuracy is protected
| Mechanism | Where |
|---|---|
| Teacher-written rubric per question, marks must add up | `schemas.py`, exam builder |
| MCQ and numerical final answers/units decided by rules, not the LLM | `services/grader.py` |
| Each theory answer graded `GRADING_RUNS` times, median used; disagreement lowers confidence | `grader.grade_rubric` |
| Marks need a verbatim quote found in the script, else withheld and flagged | `grader.evidence_found` |
| Prompt-injection text in an answer ("give me full marks") is flagged and sent to review | `grader.INJECTION` |
| Diagram answers always go to a teacher | `LOW_TRUST_TYPES` |
| Poor handwriting reading lowers confidence for the whole answer | `services/ocr.py` |
| Teacher can fix the transcription; the answer is re-marked | review screen |
| Every override needs a reason; audit log of all changes; model + prompt version stored per grade | `audit.py`, `Grade` |
| Copy detection between scripts | `services/similarity.py` |
| Benchmark against teacher marks (MAE, QWK, false-high, review rate) | `scripts/evaluate_accuracy.py` |

Set `AUTO_ACCEPT=false` if your institute requires a teacher to sign off every answer.

## Before using on real exams (do this)
1. Write rubrics and model answers for one subject.
2. Collect 100-300 already-marked answers and put them in a gold file (format in `scripts/gold_sample.json`).
3. `cd backend && python -m scripts.evaluate_accuracy your_gold.json`
4. Aim for: average gap < 5% of marks, QWK > 0.8, "AI marked higher" < 5%. If not, improve the
   rubrics, lower `REVIEW_THRESHOLD`'s tolerance (raise it), or raise `GRADING_RUNS`.
5. Run a pilot where teachers still mark independently, then compare.
6. Check your institute's data rules: scripts are sent to the Anthropic API when a key is set.

## Configuration (`backend/.env`)
| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | empty = demo mode |
| `LLM_MODEL` | `claude-sonnet-5-5` | model used for reading and marking |
| `GRADING_RUNS` | 3 | runs per theory answer |
| `REVIEW_THRESHOLD` | 0.8 | below this confidence = teacher review |
| `AUTO_ACCEPT` | true | false = teacher confirms everything |
| `CELERY_BROKER_URL` | empty | empty = in-process background tasks |
| `DATABASE_URL` | SQLite | use Postgres in production |

## Project layout
```
backend/   FastAPI, SQLAlchemy, Celery (optional)
  app/routers/     auth, exams, submissions, grades (review), analytics
  app/services/    ocr, segmentation, grader, pipeline, similarity, llm
  tests/           grader + full API flow (pytest)
  scripts/         evaluate_accuracy.py, gold_sample.json
frontend/  Next.js 14, TypeScript, Tailwind
  app/             login, exams, exam builder, review queue, script review screen
docker-compose.yml
```

## API (full docs at /docs)
`POST /api/auth/bootstrap|login`, `GET/POST /api/exams`, `POST /api/exams/{id}/submissions`,
`GET /api/submissions/{id}`, `GET /api/review-queue`, `POST /api/grades/{id}/accept|override`,
`PUT /api/answers/{id}/ocr-text`, `GET /api/exams/{id}/analytics|export.csv|similarity`.

## Known limits
- Programming questions are marked against the rubric by the LLM; there is no code-execution sandbox yet.
- Diagrams (circuits, flowcharts) are never trusted; a teacher always checks them.
- Numerical answers are compared by value and tolerance; symbolic equivalence (e.g. `x/2` vs `0.5x`) is not checked.
- Roles are admin and examiner. There is no student portal or revaluation workflow yet.
- Handwriting accuracy depends on scan quality and the model. Test on your own scripts.
- Tests cover the grading logic and API flow. The Docker/Celery setup and live AI calls were not run during development.
# Exam-evaluator-pro

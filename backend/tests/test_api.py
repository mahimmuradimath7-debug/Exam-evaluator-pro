import pymupdf as fitz
from fastapi.testclient import TestClient

from app.main import app

EXAM = {"title": "Basic Electronics - Mid Sem", "course_code": "EC101", "questions": [
    {"number": "1", "qtype": "mcq", "max_marks": 1, "mcq_key": "B", "prompt": "Pick"},
    {"number": "2", "qtype": "theory", "max_marks": 4, "prompt": "BJT switch", "rubric": [
        {"id": "a", "description": "Cut-off", "marks": 2, "keywords": ["cut-off", "reverse biased"]},
        {"id": "b", "description": "Saturation", "marks": 2, "keywords": ["saturation", "forward biased"]}]}]}


def make_pdf(path, text):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), text, fontsize=11)
    doc.save(path)


def test_full_flow(tmp_path):
    with TestClient(app) as c:
        assert c.get("/api/auth/status").json()["needs_bootstrap"] is True
        r = c.post("/api/auth/bootstrap", json={"email": "a@x.edu", "name": "Admin", "password": "password123"})
        h = {"Authorization": "Bearer " + r.json()["token"]}
        assert c.post("/api/auth/bootstrap", json={"email": "b@x.edu", "name": "B", "password": "password123"}).status_code == 403
        assert c.get("/api/exams").status_code == 401

        bad = dict(EXAM, questions=[dict(EXAM["questions"][1], max_marks=5)])
        assert c.post("/api/exams", json=bad, headers=h).status_code == 422
        exam = c.post("/api/exams", json=EXAM, headers=h).json()

        pdf = tmp_path / "s.pdf"
        make_pdf(str(pdf), "Q1. B\nQ2. In cut-off region the junction is reverse biased so switch is off.\n"
                           "In saturation the junction is forward biased so switch is on and the device conducts.")
        with open(pdf, "rb") as f:
            up = c.post(f"/api/exams/{exam['id']}/submissions", headers=h,
                        data={"roll_no": "21EC001", "student_name": "Asha"}, files={"file": ("s.pdf", f, "application/pdf")})
        assert up.status_code == 200
        sub = c.get(f"/api/submissions/{up.json()['id']}", headers=h).json()
        assert sub["status"] in ("needs_review", "graded"), sub
        a1, a2 = sub["answers"]
        assert a1["grade"]["ai_marks"] == 1 and a1["grade"]["status"] == "auto_accepted"
        assert a2["grade"]["status"] == "pending_review"  # heuristic mode never auto-accepts theory

        q = c.get("/api/review-queue", headers=h).json()
        assert len(q) == 1
        gid = q[0]["grade_id"]
        assert c.post(f"/api/grades/{gid}/override", headers=h, json={"marks": 3, "reason": ""}).status_code == 400
        done = c.post(f"/api/grades/{gid}/override", headers=h, json={"marks": 3.5, "reason": "Partial diagram"})
        assert done.json()["final_marks"] == 3.5 and done.json()["status"] == "reviewed"
        sub = c.get(f"/api/submissions/{sub['id']}", headers=h).json()
        assert sub["status"] == "graded" and sub["total"] == 4.5 and sub["final"] is True

        an = c.get(f"/api/exams/{exam['id']}/analytics", headers=h).json()
        assert an["submissions"] == 1 and an["agreement"]["n"] == 1
        csv = c.get(f"/api/exams/{exam['id']}/export.csv", headers=h).text
        assert "21EC001" in csv and "4.5" in csv


def test_vtu_choice_group_best_option_counts(tmp_path):
    vtu_exam = {
        "title": "VTU Analog Electronics",
        "course_code": "21EC32",
        "questions": [
            {"number": "1a", "qtype": "theory", "max_marks": 10, "choice_group": "M1", "choice_option": "1",
             "prompt": "Q1a", "rubric": [{"id": "r1", "description": "Concept", "marks": 10, "keywords": ["alpha"]}]},
            {"number": "1b", "qtype": "theory", "max_marks": 10, "choice_group": "M1", "choice_option": "1",
             "prompt": "Q1b", "rubric": [{"id": "r1", "description": "Concept", "marks": 10, "keywords": ["beta"]}]},
            {"number": "2a", "qtype": "theory", "max_marks": 10, "choice_group": "M1", "choice_option": "2",
             "prompt": "Q2a", "rubric": [{"id": "r1", "description": "Concept", "marks": 10, "keywords": ["gamma"]}]},
            {"number": "2b", "qtype": "theory", "max_marks": 10, "choice_group": "M1", "choice_option": "2",
             "prompt": "Q2b", "rubric": [{"id": "r1", "description": "Concept", "marks": 10, "keywords": ["delta"]}]},
        ],
    }
    with TestClient(app) as c:
        c.post("/api/auth/bootstrap", json={"email": "a@x.edu", "name": "Admin", "password": "password123"})
        r = c.post("/api/auth/login", json={"email": "a@x.edu", "password": "password123"})
        h = {"Authorization": "Bearer " + r.json()["token"]}
        exam = c.post("/api/exams", json=vtu_exam, headers=h).json()
        assert exam["max_marks"] == 20

        # Editing exam before any submission works
        updated_exam = dict(vtu_exam, title="VTU Analog Electronics Updated")
        res_upd = c.put(f"/api/exams/{exam['id']}", json=updated_exam, headers=h)
        assert res_upd.status_code == 200 and res_upd.json()["title"] == "VTU Analog Electronics Updated"

        pdf = tmp_path / "21EC002.pdf"
        # Student answers Q2a/2b out of order before Q1a, and scores higher on Option 2
        make_pdf(str(pdf), "Q2a. gamma\nQ2b. delta\nQ1a. alpha")
        with open(pdf, "rb") as f:
            up = c.post(f"/api/exams/{exam['id']}/submissions", headers=h,
                        data={"roll_no": "21EC002"}, files={"file": ("21EC002.pdf", f, "application/pdf")})
        assert up.status_code == 200
        assert c.put(f"/api/exams/{exam['id']}", json=updated_exam, headers=h).status_code == 400
        sub = c.get(f"/api/submissions/{up.json()['id']}", headers=h).json()
        assert sub["max"] == 20
        assert sub["total"] == 20
        by_num = {a["question"]["number"]: a for a in sub["answers"]}
        assert by_num["2a"]["counted"] is True and by_num["2b"]["counted"] is True
        assert by_num["1a"]["counted"] is False and by_num["1b"]["counted"] is False

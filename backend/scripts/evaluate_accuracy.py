"""Benchmark the grader against teacher marks BEFORE using it on real exams.

Usage:  python -m scripts.evaluate_accuracy scripts/gold_sample.json
Gold file = list of {"question": {...question fields...}, "answers": [{"text": "...", "human_marks": 3.5}]}
Reports: MAE (% of max), exact-match %, false-high %, quadratic weighted kappa, review-queue rate.
Targets to aim for: MAE < 5%, QWK > 0.8, false-high < 5%, MCQ exact match ~100%.
"""
import json
import sys
from collections import Counter
from types import SimpleNamespace as NS

from app.config import get_settings
from app.services.grader import grade_answer
from app.services.llm import get_llm


def qwk(a: list[int], b: list[int], k: int) -> float:
    if not a:
        return float("nan")
    obs = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[x][y] += 1
    ha, hb, n = Counter(a), Counter(b), len(a)
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2 / (k - 1) ** 2
            num += w * obs[i][j]
            den += w * ha[i] * hb[j] / n
    return 1.0 if den == 0 else 1 - num / den


def main(path: str):
    gold = json.load(open(path))
    llm, thr = get_llm(), get_settings().review_threshold
    errs, exact, high, review, total = [], 0, 0, 0, 0
    ai_bins, hu_bins = [], []
    for item in gold:
        q = NS(**{"number": "1", "prompt": "", "model_answer": "", "final_answer": None, "mcq_key": None,
                  "rubric": [], **item["question"]})
        for ans in item["answers"]:
            r = grade_answer(q, ans["text"], ans.get("ocr_conf", 0.98), llm)
            h = float(ans["human_marks"])
            errs.append(abs(r.marks - h) / q.max_marks)
            exact += abs(r.marks - h) < 1e-9
            high += r.marks > h + 1e-9
            review += r.confidence < thr
            total += 1
            ai_bins.append(round(r.marks / q.max_marks * 10))
            hu_bins.append(round(h / q.max_marks * 10))
    print(f"mode            : {'LLM ' + llm.model if llm.available else 'heuristic (no API key)'}")
    print(f"answers         : {total}")
    print(f"MAE             : {100 * sum(errs) / total:.2f}% of max marks")
    print(f"exact match     : {100 * exact / total:.1f}%")
    print(f"false-high      : {100 * high / total:.1f}%  (AI gave MORE than the teacher)")
    print(f"QWK             : {qwk(ai_bins, hu_bins, 11):.3f}")
    print(f"sent to review  : {100 * review / total:.1f}%")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "scripts/gold_sample.json")

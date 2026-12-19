"""Plagiarism / copying check: word-3-gram Jaccard similarity between answers."""
import re

OCR_TAGS = re.compile(r"\[illegible\]|\[diagram:[^\]]*\]", re.I)
LATEX_CMD = re.compile(r"\\[a-zA-Z]+")


def clean_for_similarity(text: str) -> list[str]:
    """Strip OCR placeholders and LaTeX command names before shingling."""
    cleaned = OCR_TAGS.sub(" ", text)
    cleaned = LATEX_CMD.sub(" ", cleaned)
    return re.findall(r"\w+", cleaned.lower())


def _shingles_from_words(words: list[str], k: int = 3) -> set[str]:
    return {" ".join(words[i:i + k]) for i in range(max(0, len(words) - k + 1))}


def shingles(text: str, k: int = 3) -> set[str]:
    return _shingles_from_words(clean_for_similarity(text), k)


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_pairs(items: list[tuple[int, str, str]], threshold: float = 0.7, min_words: int = 40):
    """items: (submission_id, label, text). Returns [(id_a, id_b, score)]."""
    prepared = [
        (i, _shingles_from_words(words))
        for i, _, t in items
        if len(words := clean_for_similarity(t)) >= min_words
    ]
    out = []
    for x in range(len(prepared)):
        for y in range(x + 1, len(prepared)):
            sc = jaccard(prepared[x][1], prepared[y][1])
            if sc >= threshold:
                out.append((prepared[x][0], prepared[y][0], round(sc, 3)))
    return sorted(out, key=lambda t: -t[2])

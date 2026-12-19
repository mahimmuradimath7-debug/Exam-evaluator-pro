"""Map page text to question numbers (1, 2a, 2b ...), including out-of-order VTU booklets."""
import re

from .llm import LLM

HEAD = re.compile(
    r"^\s*(?P<q>(?:q(?:uestion)?|ans(?:wer)?)\.?\s*)?(?P<main>\d{1,2})"
    r"(?:"
    r"(?P<sub_tight>[a-z])(?:(?P<sub_tight_delim>[\.\):\-])\s*|\s+(?P<tight_rest>.*)|$)"
    r"|"
    r"\s*(?P<delim>[\.\):\-])?\s*(?:\((?P<sub_p>[a-z])\)\s*[\.\):\-]?\s*|(?P<sub_d>[a-z])[\.\):\-]\s*)?"
    r")(?P<rest>.*)$",
    re.I,
)
SUB = re.compile(r"^\s*\((?P<sub>[a-z])\)\s*[\.\):\-]?\s*(?P<rest>.*)$|^\s*(?P<sub_d>[a-z])[\.\):\-]\s*(?P<rest_d>.*)$", re.I)


def segment(text: str, numbers: list[str], llm: LLM | None = None) -> dict[str, str]:
    known = [n.lower() for n in numbers]
    index = {n: i for i, n in enumerate(known)}
    out: dict[str, list[str]] = {n: [] for n in known}
    cur_idx, cur_main = -1, None
    seen: set[str] = set()
    prev_blank = True
    last_bare_list_num: int | None = None

    def resolve(main: str, sub: str | None) -> tuple[str | None, bool]:
        if sub and (main + sub) in index:
            return main + sub, True
        if main in index:
            return main, False
        return None, False

    for line in text.splitlines():
        if not line.strip():
            prev_blank = True
            if cur_idx >= 0:
                out[known[cur_idx]].append("")
            continue

        key, rest = None, line
        explicit_prefix = False
        has_sub = False
        bare_num: int | None = None

        m = HEAD.match(line)
        if m:
            sub = (m.group("sub_tight") or m.group("sub_p") or m.group("sub_d") or "").lower() or None
            has_q = bool(m.group("q"))
            has_delim = bool(m.group("delim") or m.group("sub_tight_delim") or sub)
            if has_q or has_delim:
                cand, used_sub = resolve(m.group("main"), sub)
                if cand:
                    explicit_prefix = has_q
                    has_sub = used_sub
                    if not has_q and not used_sub:
                        bare_num = int(m.group("main"))
                    key = cand
                    if used_sub:
                        rest = (m.group("tight_rest") if m.group("tight_rest") is not None else m.group("rest")) or ""
                    elif sub:
                        # Matched a sub letter that isn't part of the question key; preserve full rest after main+delim
                        rest = line[m.end("delim") if m.group("delim") else m.end("main"):].lstrip()
                    else:
                        rest = m.group("rest") or ""

        if key is None and cur_main:
            s = SUB.match(line)
            if s:
                sub_ch = (s.group("sub") or s.group("sub_d") or "").lower()
                k, used_sub = resolve(cur_main, sub_ch)
                if k and used_sub and k != cur_main:
                    key = k
                    has_sub = True
                    rest = (s.group("rest") if s.group("sub") else s.group("rest_d")) or ""

        accept = False
        if key is not None:
            forward = index[key] > cur_idx
            is_list_seq = bare_num is not None and last_bare_list_num is not None and bare_num == last_bare_list_num + 1
            if explicit_prefix or has_sub or forward:
                accept = True
            elif bare_num is not None and prev_blank and key not in seen and not is_list_seq:
                accept = True

        if accept and key is not None:
            cur_idx = index[key]
            cur_main = re.match(r"\d+", key).group(0) if re.match(r"\d+", key) else cur_main
            seen.add(key)
            last_bare_list_num = None
            if rest.strip():
                out[known[cur_idx]].append(rest)
        else:
            if m and not m.group("q") and (m.group("delim") or m.group("sub_tight_delim")):
                last_bare_list_num = int(m.group("main"))
            else:
                last_bare_list_num = None
            if cur_idx >= 0:
                out[known[cur_idx]].append(line)

        prev_blank = False

    result = {n: "\n".join(v).strip() for n, v in out.items()}
    found = sum(1 for v in result.values() if v)
    if llm and llm.available and found < max(1, len(known) // 2):
        try:
            res = llm.complete_json(
                "Split exam answer text by question number. Answers may appear out of order or be continued across pages. Never alter the text. JSON only.",
                f'Question numbers: {numbers}\nReturn {{"answers": {{"<number>": "<verbatim text>"}}}}\n'
                f"<student_text>\n{text}\n</student_text>")
            ans = res.get("answers", {})
            return {n: str(ans.get(n, ans.get(n.lower(), ""))).strip() for n in numbers}
        except Exception:
            pass
    return {orig: result[orig.lower()] for orig in numbers}

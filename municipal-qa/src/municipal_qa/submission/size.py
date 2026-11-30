"""Keep Submission.md under a byte budget: shorten evidence claims, then cap evidence lines,
and cut answer text only as a last resort (T-306, D-062)."""

from __future__ import annotations

import re

from municipal_qa.schema import AnswerRecord
from municipal_qa.submission.writer import render_submission

CLAIM_CHARS = (None, 160, 120, 90, 60)
EVIDENCE_LINES = (None, 6, 5, 4, 3, 2, 1)
ANSWER_CHARS = (None, 1000, 700, 500, 350)


class OverBudget(ValueError): ...


def _cut(text: str, n: int) -> str:
    if len(text) <= n:
        return text
    head = text[: n - 1]
    return (head[: head.rfind(" ")] if " " in head else head).rstrip(" ,;:") + "…"


def short_claim(line: str, n: int | None) -> str:
    sid, loc, claim = line.split(" | ", 2)
    return " | ".join([sid, loc, _cut(claim, n) if n else claim])


def short_answer(text: str, n: int | None) -> str:
    """Whole sentences up to `n` characters; a single overlong sentence is cut at a word."""
    if not n or len(text) <= n:
        return text
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", text) if m.end() <= n]
    return text[: ends[-1]].strip() if ends else _cut(text, n)


def trimmed(rec: AnswerRecord, claim: int | None, lines: int | None, answer: int | None):
    evidence = [short_claim(e, claim) for e in rec.evidence[:lines]]
    return rec.model_copy(update={"answer": short_answer(rec.answer, answer), "evidence": evidence})


def fit_to_budget(
    records: dict[str, AnswerRecord], ids: list[str], max_bytes: int
) -> tuple[dict[str, AnswerRecord], str]:
    """The least trimming (in the order above) whose rendered file fits; raises OverBudget."""
    for answer in ANSWER_CHARS:
        for lines in EVIDENCE_LINES:
            for claim in CLAIM_CHARS:
                out = {i: trimmed(records[i], claim, lines, answer) for i in ids}
                size = len(render_submission(out, ids).encode("utf-8"))
                if size <= max_bytes:
                    how = f"claims ≤ {claim or 'all'} chars, ≤ {lines or 'all'} evidence lines, "
                    return out, how + f"answers ≤ {answer or 'all'} chars: {size:,} bytes"
    raise OverBudget(f"cannot fit {len(ids)} answers in {max_bytes:,} bytes")

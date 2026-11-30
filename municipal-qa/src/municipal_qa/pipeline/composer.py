"""Composer (plan §6.8): the model writes the answer prose from computed facts and passages."""

from __future__ import annotations

import json
import re

from municipal_qa.llm.budget import QuestionBudget
from municipal_qa.llm.client import LLMClient
from municipal_qa.llm.prompts import render_prompt
from municipal_qa.pipeline.context import parse_conventions
from municipal_qa.schema import Conventions, Fact, Passage, Question, Route, SourceInfo

MAX_ANSWER_CHARS = 1500
SOURCE_LINE_CHARS = 160
FACT_LINES = 40
FACT_CHARS = 5000
EXCERPTS_SHOWN = 6

_BULLET = re.compile(r"^\s*[-*•+]\s+")
_NUMBERED = re.compile(r"^\s*\d{1,2}[.)]\s+")
_BARE_MARKER = re.compile(r"^\s*(?:[-*•+]|\d{1,2}[.)])\s*$")
_ASKS_YES_NO = re.compile(
    r"(?:^|[,;:]\s*|\b(?:and|or|if|whether)\s+)(?:is|are|does|do|did|has|have|had|can|could|was"
    r"|were|should|will|would|must|may)\b",
    re.I,
)
_VERDICT = re.compile(r"^(?:Yes|No)[.,]\s+(?=\S)")
_AUX = r"(?:is|are|does|do|did|has|have|had|can|could|was|were|should|will|would|must|may)"
_YES_NO_SENTENCE = re.compile(rf"^(?:[^,?]{{0,120}},\s*)?{_AUX}\b", re.I)
VERDICT_SCHEMA = {
    "type": "object",
    "properties": {"verdict": {"type": "string", "enum": ["yes", "no", "unclear"]}},
    "required": ["verdict"],
}


def _is_item(lines: list[str], i: int) -> bool:
    """Bullets always; `N.` only beside another `N.` line, so a leading value survives."""
    if _BULLET.match(lines[i]):
        return True
    near = [lines[j] for j in (i - 1, i + 1) if 0 <= j < len(lines)]
    return bool(_NUMBERED.match(lines[i])) and any(_NUMBERED.match(n) for n in near)


def _fold_bullets(lines: list[str]) -> list[str]:
    """List items become sentences of one paragraph, so no answer line starts with `- `."""
    lines = [ln for ln in lines if not _BARE_MARKER.match(ln)]
    out: list[str] = []
    for i, ln in enumerate(lines):
        if not _is_item(lines, i):
            out.append(ln)
            continue
        marker = _BULLET if _BULLET.match(ln) else _NUMBERED
        item = marker.sub("", ln, count=1).strip()
        if item and item[-1] not in ".!?:;":
            item += "."
        if out and out[-1].strip():
            out[-1] = f"{out[-1].rstrip()} {item}"
        else:
            out.append(item)
    return out


def clean_answer(text: str) -> str:
    """Model text → one safe answer block: no think tags, headings, lists or evidence section."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    text = re.split(r"(?im)^\s*#+\s*evidence\b", text)[0]
    lines = [re.sub(r"^\s*#+\s*", "", ln).rstrip() for ln in text.strip().splitlines()]
    text = "\n".join(_fold_bullets(lines)).strip()
    return text[:MAX_ANSWER_CHARS].strip()


def excerpts_text(passages: list[Passage]) -> str:
    return "\n\n".join(f"[{i}] ({p.locator.text}) {p.text}" for i, p in enumerate(passages, 1))


def facts_text(pairs: list[tuple[str, Fact]]) -> str:
    rows = []
    for _, f in pairs[:FACT_LINES]:
        note = f" [{f.note}]" if f.note else ""
        rows.append(f"- {f.display}{note} — {' '.join(f.claim.split())[:200]}")
    return "\n".join(rows)[:FACT_CHARS] or "(no computed facts)"


def sources_text(q: Question, manifest: dict[str, SourceInfo]) -> str:
    rows = []
    for sid in q.source_ids:
        src = manifest.get(sid)
        if src:
            rows.append(
                f"- {src.original_file} ({src.suffix}, {src.publisher})"[:SOURCE_LINE_CHARS]
            )
    return "\n".join(rows)


def drop_unasked_verdict(answer: str, question: str) -> str:
    """A leading "Yes."/"No." is removed when the question asks for a value, not a yes or no."""
    if _ASKS_YES_NO.search(question):
        return answer
    return _VERDICT.sub("", answer, count=1)


def asks_yes_no(question: str) -> bool:
    """A question sentence opens with an auxiliary verb, possibly after one leading clause."""
    sentences = re.split(r"(?<=[.?!])\s+", question.strip())
    return any(s.endswith("?") and _YES_NO_SENTENCE.match(s) for s in sentences)


def with_verdict(answer: str, question: str, client: LLMClient, budget: QuestionBudget) -> str:
    """One short call decides yes or no from the explanation alone, so the verdict cannot
    contradict the sentences after it; "unclear" leaves the answer as written."""
    body = _VERDICT.sub("", answer, count=1)
    prompt = render_prompt("verdict", question=question, explanation=body)
    text, _ = client.chat([{"role": "user", "content": prompt}], "verdict", budget, VERDICT_SCHEMA)
    verdict = json.loads(text).get("verdict")
    return {"yes": f"Yes. {body}", "no": f"No. {body}"}.get(verdict, answer)


def _chat(client: LLMClient, prompt: str, purpose: str, budget: QuestionBudget) -> str:
    text, _ = client.chat([{"role": "user", "content": prompt}], purpose, budget)
    return clean_answer(text)


def compose_passages(q: Question, passages: list[Passage], manifest: dict[str, SourceInfo],
                     client: LLMClient, budget: QuestionBudget) -> str:  # fmt: skip
    """Plan §6.10 step 1 (and the M1 baseline): answer from passages only."""
    conv = parse_conventions(q.context, q.question)
    context = q.context + f"\nParsed conventions: {conv.model_dump(exclude={'raw_context'})}"
    prompt = render_prompt(
        "compose_baseline",
        context=context,
        sources=sources_text(q, manifest),
        excerpts=excerpts_text(passages),
        question=q.question,
    )
    return _chat(client, prompt, "compose", budget)


def brief(q: Question, route: Route, conv: Conventions, pairs: list[tuple[str, Fact]],
          passages: list[Passage]) -> dict[str, str]:  # fmt: skip
    """The material the model sees; the verifier checks the answer against the same text."""
    from municipal_qa.pipeline.planner import _subs, conventions_text

    return {
        "conventions": conventions_text(conv),
        "sub_questions": _subs(route),
        "premise": route.premise_to_check or "none",
        "facts": facts_text(pairs),
        "excerpts": excerpts_text(passages[:EXCERPTS_SHOWN]),
        "question": q.question,
    }


def compose(fields: dict[str, str], client: LLMClient, budget: QuestionBudget) -> str:
    text = _chat(client, render_prompt("compose", **fields), "compose", budget)
    return drop_unasked_verdict(text, fields["question"])


def rewrite(fields: dict[str, str], draft: str, problems: list[str], client: LLMClient,
            budget: QuestionBudget) -> str:  # fmt: skip
    listed = "\n".join(f"- {p}" for p in problems)
    prompt = render_prompt("rewrite", **fields, draft=draft, problems=listed)
    return drop_unasked_verdict(_chat(client, prompt, "rewrite", budget), fields["question"])

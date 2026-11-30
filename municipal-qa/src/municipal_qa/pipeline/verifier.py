"""Verifier (plan §6.8): deterministic checks on a composed answer; problems feed one rewrite."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from municipal_qa.schema import Fact, Route

MAX_LISTED = 5
_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_META = re.compile(
    r"\b(?:given|provided|computed|supplied|available) (?:facts?|excerpts?|data|information)\b"
    r"|\bthe (?:facts\b|fact\b(?! that)|excerpts?\b|draft\b)|\bexcerpts? \[?\d"
    r"|\b(?:in|from|by) (?:FACTS|EXCERPTS)\b",
    re.I,
)
_GUESS = re.compile(
    r"\b(?:it is reasonable to (?:assume|infer)|it can be (?:assumed|inferred)|suggests?|implies"
    r"|imply|typically|likely|probably|presumably)\b",
    re.I,
)
_UNIVERSAL = re.compile(r"\b(?:all|every|always)\b", re.I)
_EXAMPLES = re.compile(r"\b(?:such as|including|for example|e\.g\.)", re.I)

# Unit spellings checked next to numeric answers; count-like units ("records") are not checked.
_UNIT_KEYS = {
    "%": "%", "percent": "%", "per cent": "%", "percentage": "%", "pp": "pp",
    "percentage points": "pp", "ha": "ha", "hectare": "ha", "hectares": "ha", "m": "m",
    "metre": "m", "metres": "m", "meter": "m", "meters": "m", "m²": "m2", "m2": "m2",
    "square metres": "m2", "km": "km", "km²": "km2", "km2": "km2", "kwh": "kwh", "mwh": "mwh",
    "gwh": "gwh", "twh": "twh", "kw": "kw", "mw": "mw", "kg": "kg", "tonnes": "t", "t": "t",
    "day": "day", "days": "day", "year": "year", "years": "year", "hour": "hour",
    "hours": "hour", "minute": "minute", "minutes": "minute", "eur": "eur", "€": "eur",
    "gbp": "gbp", "£": "gbp", "usd": "usd", "$": "usd", "°c": "c",
}  # fmt: skip
_ALIASES = {
    "%": ["%", "percent", "per cent"], "pp": ["pp", "percentage point"],
    "ha": ["ha", "hectare"], "m": ["m", "metre", "meter"],
    "m2": ["m²", "m2", "square met", "sq m"], "km": ["km", "kilometre", "kilometer"],
    "km2": ["km²", "km2", "square kilomet"], "kwh": ["kwh"], "mwh": ["mwh"], "gwh": ["gwh"],
    "twh": ["twh"], "kw": ["kw"], "mw": ["mw"], "kg": ["kg", "kilogram"], "t": ["tonne", "t"],
    "day": ["day"], "year": ["year"], "hour": ["hour"], "minute": ["minute"],
    "eur": ["eur", "€"], "gbp": ["gbp", "£"], "usd": ["usd", "$"], "c": ["°c", "degree"],
}  # fmt: skip


def _value(token: str) -> Decimal | None:
    try:
        return Decimal(token.rstrip(",").replace(",", "")).normalize()
    except InvalidOperation:
        return None


def numbers(text: str) -> list[tuple[str, Decimal]]:
    """Digit runs with their values; the sign is ignored ("fell by 5" for a fact of -5)."""
    out = []
    for m in _NUM.finditer(text):
        tok = m.group(0).rstrip(",")
        v = _value(tok)
        if v is not None:
            out.append((tok, v))
    return out


def _has_unit(answer: str, key: str) -> bool:
    a = answer.lower()
    for alias in _ALIASES[key]:
        tail = r"(?![a-z])" if len(alias) <= 3 and alias.isalpha() else ""
        if re.search(rf"(?<![a-z]){re.escape(alias)}{tail}", a):
            return True
    return False


def _numeric(f: Fact) -> bool:
    return isinstance(f.value, int | float | Decimal) and not isinstance(f.value, bool)


def check(answer: str, shown: dict[str, str], route: Route | None, facts: list[Fact]) -> list[str]:
    """Problems with `answer`, each phrased as an instruction for the rewrite call.

    `shown` is the text the composer saw (facts, excerpts, question, conventions), so a number
    passes when it appears there in any formatting ("7,168" for "7168", "3.480" for "3.48").
    """
    problems: list[str] = []
    if any(ln.startswith("## ") for ln in answer.splitlines()):
        problems.append("A line starts with '## '; write plain sentences only.")
    allowed = {v for text in shown.values() for _, v in numbers(text)}
    unknown = list(dict.fromkeys(tok for tok, v in numbers(answer) if v not in allowed))
    if unknown:
        listed = ", ".join(unknown[:MAX_LISTED])
        problems.append(f"These numbers are not in FACTS, EXCERPTS or the QUESTION: {listed}. "
                        "Use only values given there, copied exactly.")  # fmt: skip
    sentences = [s for s in _SENTENCE_END.split(answer.strip()) if s.strip()]
    if m := _META.search(answer):
        problems.append(
            f"Do not mention facts, excerpts or a draft ('{m.group(0)}'); state the answer "
            "in the sources' own terms (file, sheet, cell, column, page)."
        )
    guess = _GUESS.search(answer) or next(
        (_UNIVERSAL.search(s) for s in sentences if _UNIVERSAL.search(s) and _EXAMPLES.search(s)),
        None,
    )
    if guess:
        problems.append(f"Remove the guess or generalisation ('{guess.group(0)}'); state only what "
                        "the sources show and say plainly what they do not show.")  # fmt: skip
    subs = route.sub_questions if route else []
    if len(subs) > 1 and len(sentences) < len(subs):
        parts = "; ".join(f"{i}. {s.text}" for i, s in enumerate(subs, 1))
        problems.append(
            f"The question has {len(subs)} parts but the answer has {len(sentences)} "
            f"sentence(s). Answer each part in order: {parts}"
        )
    has_number = bool(numbers(answer))
    for i, s in enumerate(subs, 1):
        if s.expects != "number":
            continue
        if not has_number and any(_numeric(f) for f in facts):
            problems.append(f"Part {i} ({s.text}) asks for a number but the answer gives none; "
                            "state the value from FACTS.")  # fmt: skip
        key = _UNIT_KEYS.get((s.unit or "").strip().lower())
        if has_number and key and not _has_unit(answer, key):
            problems.append(f"Part {i} ({s.text}) needs its unit ({s.unit}) next to the number.")
    return problems

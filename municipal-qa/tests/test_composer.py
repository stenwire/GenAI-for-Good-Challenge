import pytest
from test_planner import LINE, ROUTE_LOOKUP, TABLE, Script, _deps, _q, make_env

from municipal_qa.pipeline import evidence, verifier
from municipal_qa.pipeline.answer import answer_question
from municipal_qa.profiling.profile import ProfileStore
from municipal_qa.schema import Fact, Locator, Route, SubQuestion
from municipal_qa.tools import registry

PLAN = {"steps": [{"op": "aggregate", "save_as": "tot",
                   "args": {"source_id": TABLE, "column": "london", "func": "sum"}}]}  # fmt: skip
SHOWN = {
    "facts": "- tot.sum: 7168 — london sums to 7168",
    "excerpts": "[1] (page 3) 3.48 ha",
    "question": "Total London revenue for 2023 to 2025?",
    "conventions": "decimals=2",
}


@pytest.fixture
def env(tmp_path, monkeypatch):
    return make_env(tmp_path, monkeypatch)


def _route(*subs):
    parts = [SubQuestion(text=t, expects=e, unit=u) for t, e, u in subs]
    return Route(qtype="aggregate", primary_source_ids=[TABLE], sub_questions=parts)


def _fact(value=7168, display="7168"):
    loc = Locator(source_id=TABLE, kind="column", text="column london")
    return Fact(name="sum", value=value, display=display, claim="london sums to 7168",
                locators=[loc])  # fmt: skip


def test_verifier_accepts_shown_numbers_in_any_formatting():
    r = _route(("total", "number", None))
    for ok in ["Total 7,168 for 2023 to 2025.", "The site covers 3.480 ha.", "No, 7168."]:
        assert verifier.check(ok, SHOWN, r, [_fact()]) == [], ok


def test_verifier_flags_each_kind_of_problem():
    one = _route(("total", "number", None))
    probs = verifier.check("Total 7,200, up 4%.", SHOWN, one, [_fact()])
    assert len(probs) == 1 and "7,200, 4" in probs[0]  # invented numbers listed
    two = _route(("total", "number", None), ("trend", "text", None))
    assert "2 parts but the answer has 1" in verifier.check("Total 7168.", SHOWN, two, [_fact()])[0]
    assert verifier.check("Total 7168. It rose.", SHOWN, two, [_fact()]) == []
    probs = verifier.check("Not stated.", SHOWN, one, [_fact()])
    assert probs and "asks for a number" in probs[0]
    assert verifier.check("Not stated.", SHOWN, one, []) == []  # no numeric fact to give
    area = _route(("area", "number", "hectares"))
    assert "unit (hectares)" in verifier.check("It is 3.48.", SHOWN, area, [])[0]
    assert verifier.check("It is 3.48 ha.", SHOWN, area, []) == []
    pct = _route(("share", "number", "%"))
    shown = {**SHOWN, "facts": "- s.share: 82.85%"}
    assert verifier.check("The share is 82.85 percent.", shown, pct, []) == []
    assert verifier.check("Text\n## 1", SHOWN, None, [])[0].startswith("A line starts")
    assert verifier.check("Count is 12 records.", SHOWN, None, []) != []  # 12 not shown


def test_rewrite_replaces_an_answer_with_an_invented_number(env):
    cfg, manifest = env
    s = Script(route=ROUTE_LOOKUP, plan=PLAN, compose="Total 9,999.", rewrite="Total 7,168.")
    rec = answer_question(_q("What is the total London revenue?"), _deps(cfg, manifest, s))
    assert [k for k, _ in s.seen] == ["route", "plan", "compose", "rewrite"]
    assert rec.answer == "Total 7,168." and rec.error is None and rec.total_calls == 4
    assert [c.purpose for c in rec.calls] == ["route", "plan", "compose", "rewrite"]
    assert rec.evidence[0].startswith(f"{TABLE} | ") and all(LINE.match(x) for x in rec.evidence)


def test_rewrite_that_is_no_better_is_discarded(env):
    cfg, manifest = env
    s = Script(route=ROUTE_LOOKUP, plan=PLAN, compose="Total 9,999.", rewrite="Total 8,888.")
    rec = answer_question(_q("What is the total London revenue?"), _deps(cfg, manifest, s))
    assert rec.answer == "Total 9,999." and "verify: These numbers" in rec.error


def test_rewrite_is_skipped_when_disabled_or_over_budget(env):
    cfg, manifest = env
    no_rewrite = cfg.pipeline.model_copy(update={"enable_rewrite": False})
    off = cfg.model_copy(update={"pipeline": no_rewrite})
    s = Script(route=ROUTE_LOOKUP, plan=PLAN, compose="Total 9,999.", rewrite="Total 7,168.")
    rec = answer_question(_q("What is the total London revenue?"), _deps(off, manifest, s))
    assert "rewrite" not in [k for k, _ in s.seen] and rec.answer == "Total 9,999."
    tight = cfg.model_copy(update={"budget": cfg.budget.model_copy(update={"max_calls": 3})})
    s = Script(route=ROUTE_LOOKUP, plan=PLAN, compose="Total 9,999.", rewrite="Total 7,168.")
    rec = answer_question(_q("What is the total London revenue?"), _deps(tight, manifest, s))
    assert rec.answer == "Total 9,999." and "rewrite: BudgetExceeded" in rec.error
    assert rec.total_calls == 3


@pytest.mark.parametrize("inject", ["reader", "tool", "llm", "budget", "verifier"])
def test_planner_path_failures_never_raise_and_never_blank(env, monkeypatch, inject):
    cfg, manifest = env
    s = Script(route=ROUTE_LOOKUP, plan=PLAN, compose="Total 9,999.", rewrite="Total 7,168.")
    if inject == "reader":

        def boom(*a, **k):
            raise RuntimeError("reader exploded")

        monkeypatch.setattr(ProfileStore, "get_many", boom)
        monkeypatch.setattr("municipal_qa.retrieval.bm25.get_reader", boom)
    elif inject == "tool":
        registry.load_all()

        def broken(ctx, **args):
            raise ZeroDivisionError("tool exploded")

        monkeypatch.setattr(registry.get_op("aggregate"), "fn", broken)
    elif inject == "llm":
        s = Script(route=None, plan=None, compose=None)  # every model call fails with HTTP 500
    elif inject == "budget":
        cfg = cfg.model_copy(
            update={"budget": cfg.budget.model_copy(update={"max_generated_tokens": 500})}
        )
    elif inject == "verifier":

        def boom(*a, **k):
            raise ValueError("checker exploded")

        monkeypatch.setattr(verifier, "check", boom)
    rec = answer_question(_q("What is the total London revenue?"), _deps(cfg, manifest, s))
    assert rec.answer.strip() and not any(ln.startswith("## ") for ln in rec.answer.splitlines())
    assert all(LINE.match(x) for x in rec.evidence) and len(rec.evidence) <= evidence.MAX_LINES
    assert rec.total_calls <= 15 and rec.total_generated_tokens <= 12000
    assert rec.error
    expected = {"reader": "reader exploded", "tool": "tool exploded", "llm": "LLMError",
                "budget": "BudgetExceeded", "verifier": "checker exploded"}  # fmt: skip
    assert expected[inject] in rec.error


def test_evidence_lines_are_clean_deduplicated_and_capped():
    loc = Locator(source_id=TABLE, kind="row", text="row 4 |\ncolumn  x")
    facts = [Fact(name=f"f{i}", value=i, display=str(i), claim=f"claim | {i}\nnext", locators=[loc])
             for i in range(12)] + [Fact(name="dup", value=0, display="0", claim="claim | 0\nnext",
                                         locators=[loc])]  # fmt: skip
    lines = evidence.from_facts(facts)
    assert len(lines) == evidence.MAX_LINES and len(set(lines)) == len(lines)
    assert lines[0] == f"{TABLE} | row 4 / column x | claim / 0 next"
    assert all(LINE.match(ln) and ln.count(" | ") == 2 and "\n" not in ln for ln in lines)


def test_verifier_flags_meta_talk_guesses_and_generalisations():
    r = _route(("total", "number", None))
    meta = ["Total 7168, as stated in the fact.", "Total 7168 per the provided data.",
            "Excerpt [1] gives 3.48 ha.", "The draft is correct: 7168.",
            "Total 7168 is not in the FACTS or EXCERPTS."]  # fmt: skip
    for text in meta:
        probs = verifier.check(text, SHOWN, r, [_fact()])
        assert len(probs) == 1 and probs[0].startswith("Do not mention facts"), text
    for text in ["Total 7168; the dates suggest the records are current.",
                 "Total 7168, likely an underestimate.",
                 "All orders are recent, such as 7168."]:  # fmt: skip
        probs = verifier.check(text, SHOWN, r, [_fact()])
        assert len(probs) == 1 and probs[0].startswith("Remove the guess"), text
    for ok in ["Total 7168 in revenue.csv, column london.", "Despite the fact that 7168 is large.",
               "All 7168 records were counted."]:  # fmt: skip
        assert verifier.check(ok, SHOWN, r, [_fact()]) == [], ok


def test_unasked_yes_or_no_is_dropped():
    from municipal_qa.pipeline.composer import drop_unasked_verdict as d

    assert d("Yes. The area is 3.48 ha.", "What is the area of zone A?") == "The area is 3.48 ha."
    assert d("No. 6 lack a date.", "How many records lack a date?") == "6 lack a date."
    for q in ["Is the area above 3 ha?", "Given the CSV, does zone A exist?",
              "Check whether the premise holds and is the value zero?"]:  # fmt: skip
        assert d("Yes. It is.", q) == "Yes. It is.", q
    assert d("Yesterday's count is 4.", "What is the count?") == "Yesterday's count is 4."


def test_yes_no_questions_are_recognised():
    from municipal_qa.pipeline.composer import asks_yes_no

    for q in ["Is that right?", "Someone reported zero. Is that right?", "Can I add them?",
              "Given the CSV, does zone A exist?", "Do the rows add up to the total?"]:  # fmt: skip
        assert asks_yes_no(q), q
    for q in ["What does [z] mean?", "How many records, and is that a lot?",
              "Which file is larger? List both."]:  # fmt: skip
        assert not asks_yes_no(q), q


@pytest.mark.parametrize(
    ("verdict", "expected"),
    [("no", "No. The Isles of Scilly are not included."),
     ("yes", "Yes. The Isles of Scilly are not included."),
     ("unclear", "Yes. The Isles of Scilly are not included.")],
)  # fmt: skip
def test_verdict_comes_from_the_explanation(env, verdict, expected):
    cfg, manifest = env
    route = {"qtype": "semantics", "sub_questions": [{"text": "included?", "expects": "yes_no"}],
             "primary_source_ids": [TABLE]}  # fmt: skip
    s = Script(route=route, compose="Yes. The Isles of Scilly are not included.",
               verdict={"verdict": verdict})  # fmt: skip
    rec = answer_question(_q("Are the Isles of Scilly included?"), _deps(cfg, manifest, s))
    assert [k for k, _ in s.seen][-1] == "verdict" and rec.answer == expected
    assert rec.calls[-1].purpose == "verdict" and rec.calls[-1].generated_tokens == 50


def test_verdict_failure_keeps_the_answer_and_value_questions_get_no_verdict(env):
    cfg, manifest = env
    route = {"qtype": "semantics", "sub_questions": [{"text": "included?", "expects": "yes_no"}],
             "primary_source_ids": [TABLE]}  # fmt: skip
    s = Script(route=route, compose="The Isles of Scilly are not included.")  # verdict → HTTP 500
    rec = answer_question(_q("Are the Isles of Scilly included?"), _deps(cfg, manifest, s))
    assert rec.answer == "The Isles of Scilly are not included."
    assert "verdict: LLMError" in rec.error
    s = Script(route=ROUTE_LOOKUP, plan=PLAN, compose="Yes. Total 7,168.",
               verdict={"verdict": "no"})  # fmt: skip
    rec = answer_question(_q("What is the total London revenue?"), _deps(cfg, manifest, s))
    assert "verdict" not in [k for k, _ in s.seen] and rec.answer == "Total 7,168."

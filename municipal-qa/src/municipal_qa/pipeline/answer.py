"""Per-question entry point (plan §6.2): route, plan, execute, compose; or the M1 baseline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from municipal_qa.config import Config
from municipal_qa.llm.budget import QuestionBudget
from municipal_qa.llm.client import LLMClient
from municipal_qa.pipeline import composer, evidence, verifier
from municipal_qa.pipeline.context import parse_conventions
from municipal_qa.retrieval.bm25 import PassageStore, search
from municipal_qa.schema import AnswerRecord, Fact, Passage, Plan, Question, Route, SourceInfo


@dataclass
class Deps:
    cfg: Config
    manifest: dict[str, SourceInfo]
    client: LLMClient | None
    store: PassageStore = field(init=False)
    cache_dir: Path | None = None
    profiles: object = None
    retriever: object = None

    def __post_init__(self) -> None:
        self.store = PassageStore(self.manifest, self.cache_dir)
        if self.cfg.pipeline.mode == "planner":
            from municipal_qa.profiling.profile import ProfileStore
            from municipal_qa.retrieval.index import Retriever

            self.profiles = self.profiles or ProfileStore(self.cfg, self.manifest)
            self.retriever = self.retriever or Retriever(
                self.cfg, self.profiles, self.client, passages=self.store
            )


def fallback_text(q: Question) -> str:
    return (
        "The supplied sources listed for this question do not establish a definite answer to: "
        + " ".join(q.question.split())
    )


def answer_question(q: Question, deps: Deps) -> AnswerRecord:
    """Never raises and never returns a blank answer (plan §6.10)."""
    # One budget for the question: the fallback continues the planner path's count.
    budget = QuestionBudget(deps.cfg.budget.max_calls, deps.cfg.budget.max_generated_tokens)
    if deps.cfg.pipeline.mode == "planner":
        try:
            return _answer_planned(q, deps, budget)
        except Exception as e:  # noqa: BLE001
            rec = _answer_baseline(q, deps, budget)
            rec.error = "; ".join(x for x in [f"planner: {type(e).__name__}: {e}", rec.error] if x)
            return rec
    return _answer_baseline(q, deps, budget)


def _answer_baseline(q: Question, deps: Deps, budget: QuestionBudget) -> AnswerRecord:
    passages: list[Passage] = []
    errors: list[str] = []
    try:
        rc = deps.cfg.retrieval
        passages = search(
            deps.store, q.question, q.source_ids, k=rc.k_final, docs_first=rc.docs_first
        )
    except Exception as e:  # noqa: BLE001
        errors.append(f"retrieval: {type(e).__name__}: {e}")
    errors += [
        f"read {sid}: {deps.store.errors[sid]}" for sid in q.source_ids if sid in deps.store.errors
    ]
    answer, fallback = "", True
    if passages and deps.client is not None:
        try:
            answer = composer.compose_passages(q, passages, deps.manifest, deps.client, budget)
            fallback = not answer
        except Exception as e:  # noqa: BLE001
            errors.append(f"compose: {type(e).__name__}: {e}")
    try:
        lines = evidence.from_passages(passages[: deps.cfg.pipeline.evidence_from_top])
    except Exception as e:  # noqa: BLE001
        errors.append(f"evidence: {type(e).__name__}: {e}")
        lines = []
    if not answer:
        answer = fallback_text(q)
        lines = lines[:1]
    try:
        return AnswerRecord(
            question_id=q.id,
            answer=answer,
            evidence=lines,
            calls=budget.records(),
            total_calls=budget.calls_used,
            total_generated_tokens=budget.tokens_used,
            fallback_used=fallback,
            error="; ".join(errors) or None,
        )
    except Exception as e:  # noqa: BLE001
        return AnswerRecord(
            question_id=q.id,
            answer=fallback_text(q),
            evidence=[],
            fallback_used=True,
            error=f"record: {type(e).__name__}: {e}",
        )


# ---------- planner path (plan §6.2) ----------

TEXT_QTYPES = {"semantics", "insufficient"}


def _verified(answer: str, shown: dict[str, str], route: Route, facts: list[Fact], deps: Deps,
              budget: QuestionBudget, errors: list[str]) -> str:  # fmt: skip
    """Plan §6.2 step 9: on a failed check, one rewrite, kept only if it has fewer problems."""
    problems = verifier.check(answer, shown, route, facts)
    if problems and deps.cfg.pipeline.enable_rewrite:
        try:
            fixed = composer.rewrite(shown, answer, problems, deps.client, budget)
        except Exception as e:  # noqa: BLE001
            errors.append(f"rewrite: {type(e).__name__}: {e}")
        else:
            left = verifier.check(fixed, shown, route, facts) if fixed else problems
            if len(left) < len(problems):
                answer, problems = fixed, left
    if problems:
        errors.append("verify: " + " | ".join(problems)[:300])
    return answer


def _answer_planned(q: Question, deps: Deps, budget: QuestionBudget) -> AnswerRecord:
    from municipal_qa.pipeline import executor, planner, router, templates
    from municipal_qa.profiling.profile import render_profiles
    from municipal_qa.tools.registry import ExecContext

    cfg = deps.cfg
    errors: list[str] = []
    conv = parse_conventions(q.context, q.question)
    profiles = deps.profiles.get_many(q.source_ids)
    k = cfg.retrieval.k_final
    try:
        passages = deps.retriever.search(q.question, q.source_ids, k=k)
    except Exception as e:  # noqa: BLE001
        errors.append(f"retrieval: {type(e).__name__}: {e}")
        passages = search(deps.store, q.question, q.source_ids, k=k)
    route = None
    if deps.client is not None:
        try:
            route = router.combine(router.route(q, profiles, passages, deps.client, budget), q)
        except Exception as e:  # noqa: BLE001
            errors.append(f"route: {type(e).__name__}: {e}")
    route = route or router.rule_route(q)
    qtype = route.qtype.value
    if qtype in TEXT_QTYPES:
        try:
            passages = deps.retriever.search(q.question, q.source_ids, k=k, qtype="semantics")
        except Exception as e:  # noqa: BLE001
            errors.append(f"retrieval: {type(e).__name__}: {e}")
    docs_suffice = qtype in TEXT_QTYPES and any(p.kind != "body" for p in passages)
    plan, ex = None, None
    ctx = ExecContext(deps.profiles, conv, list(q.source_ids), retriever=deps.retriever)
    tex = None
    if not docs_suffice:
        try:
            tplan = templates.template_plan(q.question, profiles, ctx, qtype)
        except Exception as e:  # noqa: BLE001
            tplan = None
            errors.append(f"template: {type(e).__name__}: {e}")
        if tplan is not None:
            tex = executor.execute(tplan, ctx, None, 0)
            if not tex.ok:
                bad = [f"{s.op}: {r.error}" for s, r in zip(tex.steps, tex.results, strict=True)
                       if not r.ok]  # fmt: skip
                errors.append(f"template failed, model planner used: {'; '.join(bad)[:300]}")
    if tex is not None and tex.ok:
        plan, ex = Plan(steps=tex.steps, rationale=tplan.rationale), tex
    elif deps.client is not None and not docs_suffice:
        profiles_text = render_profiles(profiles, 6000, q.question)
        try:
            plan = planner.plan(q, route, conv, profiles_text, deps.client, budget, profiles)
        except Exception as e:  # noqa: BLE001
            errors.append(f"plan: {type(e).__name__}: {e}")
    if plan is not None and ex is None:
        base = planner.ops_for(qtype, q.question)
        ops = planner.usable_ops(base, profiles) or base

        def repair(step, error):
            sid = next((step.args.get(k) for k in executor.SOURCE_KEYS if step.args.get(k)), None)
            one = [p for p in profiles if p.source.source_id == sid] or profiles
            text = render_profiles(one, 2500, q.question)
            saved = sorted(ctx.env)
            return planner.repair(q, step, error, saved, text, deps.client, budget, ops, profiles)

        ex = executor.execute(plan, ctx, repair, cfg.pipeline.max_repairs)
        done = zip(ex.steps, ex.results, strict=True)
        errors += [f"step {s.save_as} {s.op}: {r.error}" for s, r in done if not r.ok]
    pairs = ex.facts() if ex else []
    facts = [f for _, f in pairs]
    answer, fallback = "", True
    if deps.client is not None and (pairs or passages):
        try:
            shown = composer.brief(q, route, conv, pairs, passages)
            answer = composer.compose(shown, deps.client, budget)
            fallback = not answer
            if answer:
                answer = _verified(answer, shown, route, facts, deps, budget, errors)
            if answer and composer.asks_yes_no(q.question):
                try:
                    answer = composer.with_verdict(answer, q.question, deps.client, budget)
                except Exception as e:  # noqa: BLE001
                    errors.append(f"verdict: {type(e).__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"compose: {type(e).__name__}: {e}")
    if not answer and facts:
        answer = " ".join(f.claim.rstrip(".") + "." for f in facts[:3])
    lines = evidence.for_answer(answer, facts, passages, text_first=qtype in TEXT_QTYPES)
    if not answer:
        answer, lines = fallback_text(q), lines[:1]
    return AnswerRecord(
        question_id=q.id,
        answer=answer,
        evidence=lines,
        route=route,
        plan=Plan(steps=ex.steps, rationale=plan.rationale) if ex else plan,
        results=ex.results if ex else [],
        calls=budget.records(),
        total_calls=budget.calls_used,
        total_generated_tokens=budget.tokens_used,
        fallback_used=fallback,
        error="; ".join(errors) or None,
    )

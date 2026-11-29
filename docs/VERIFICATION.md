# Verification Report

**Milestone:** full project
**Scope:** Whole project at `c5a49b6` (branch `m2-tools-and-planner`, PR #3 open): all milestones' tasks and Definition-of-Done rows (M0, M1 complete; M2 awaiting verify; M3, M4 not started), all 8 dimensions, Dimension 1 (RUL-01..RUL-19) in full. Working tree at start: `docs/TODO.md` and `docs/VERIFICATION.md` modified by the uncommitted second M2 verify report, plus the long-standing untracked `.claude/` and `docs/CHALLENGE_BRIEF.md`.
**Run audited:** Test `20261127-113054-0d6258e` (600 questions, the last uploaded file, public 0.2377), dev `20261127-205023-77b1c99` (92 questions, current code), and the M1 Test run `20261125-2323-f27f59e` for budgets. No Test run exists on the current code.
**Date:** 2026-11-29
**Blockers:** 0
**Major:** 2
**Minor:** 2
**Verdict:** PASS
**Dimensions not verified:** RUL-08 (no shared generative preprocessing exists); RUL-05's import-scan test (`evaluation/judge.py` not built, T-303); COR-09 (verifier not built, T-301); SUB-01..08 on the current code (only the pre-fix Test file exists); REP-05..07 (README is 11 lines; T-305, T-403; second `ollama pull` for the embedder); ACC-04 (M3, not started); ACC-05 (M4, not started). Checklist Gaps rows: model pull in the rerun, rerun wall-clock limit, Zindi file-size limit (the 990,785-byte file was scored), challenge data in public git history.

## Findings

| # | Severity | Dimension | Location | Finding | Remediation |
|---|---|---|---|---|---|
| 1 | major | 3 | `municipal-qa/src/municipal_qa/tools/table_ops.py:150` (`match_rows`) | **Open since the second M2 pass (T-221).** The containment fallback accepts a stored value contained in the requested text, so a lookup can return and cite a different record (`"A1"`, `"Zone A"`, `"Alp..."` → `A`; `"Bx"` → `B`). Unchanged since that pass. | T-221. |
| 2 | major | 2 | `municipal-qa/src/municipal_qa/llm/prompts/compose.md`; run `20261127-113054-0d6258e` | **Open since the first M2 pass (T-308, M3).** Composed answers talk about "the given facts" (67 of 600 answers in the last uploaded run) and make universal claims from example values; `compose.md` and the answer path are unchanged since that pass, and no verifier exists yet. | T-308 with T-301 (M3). |
| 3 | minor | 3 | `municipal-qa/src/municipal_qa/pipeline/executor.py:114` | **Open since the second M2 pass (T-222).** A literal lookup `value` equal to an earlier step's name is rewritten to `$name`. | T-222. |
| 4 | minor | 8 | `docs/MILESTONES.md` milestone table, row M2 | M2's status reads `awaiting verify` while T-221 and T-222 are open; the tracker rules move a milestone to `awaiting verify` only when every task in it is `[x]`. | T-223: set M2 to `in progress` with a Change log row, and back to `awaiting verify` once T-221/T-222 are done. |

## Commands run

```
$ git status --porcelain            # at start of run
 M docs/TODO.md
 M docs/VERIFICATION.md
?? .claude/
?? docs/CHALLENGE_BRIEF.md
$ git log --oneline -1
c5a49b6 T-218: record that IFC entity tables replace ifc_spaces and ifc_property
```

RUL-01, RUL-02
```
model: qwen3:1.7b
digest: 8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7
parameters: 2,031,739,904 (cap 3,000,000,000) OK
exit 0
21:class ModelTooLarge(LLMError): ...
67:            raise ModelTooLarge(f"{self.llm.model}: total parameter count not reported")
68:        cap = min(self.llm.max_params, rules.MAX_TOTAL_PARAMS)
70:            raise ModelTooLarge(f"{self.llm.model}: {count:,} parameters > cap {cap:,}")
```

RUL-03
```
municipal-qa/src/municipal_qa/llm/client.py:167:            data = self._post("/api/chat", payload)
```

RUL-04
```
97:        if "embedding" not in caps or "completion" in caps:
98:            raise LLMError(f"{name}: capabilities {caps}; an embedding-only encoder is required")
```

RUL-05: `exit 1`. RUL-06: `11 passed in 0.01s`.

RUL-07
```
municipal-qa/src/municipal_qa/llm/client.py:159:            "think": self.llm.think,
municipal-qa/src/municipal_qa/pipeline/router.py:117:    text, _ = client.chat(..., "route", budget, ...
municipal-qa/src/municipal_qa/pipeline/answer.py:117:    text, _ = deps.client.chat(..., "compose", budget)
municipal-qa/src/municipal_qa/pipeline/answer.py:124:    budget = QuestionBudget(deps.cfg.budget.max_calls, deps.cfg.budget.max_generated_tokens)
municipal-qa/src/municipal_qa/pipeline/answer.py:211:    text, _ = deps.client.chat(..., "compose", budget)
municipal-qa/src/municipal_qa/pipeline/planner.py:289:    text, _ = client.chat(..., "plan", budget, ...
municipal-qa/src/municipal_qa/pipeline/planner.py:309:    text, _ = client.chat(..., "repair", budget, ...
9:  think: false
```

RUL-09
```
20261125-2323-f27f59e 600 1 600
20261127-113054-0d6258e 600 5 1295
20261127-205023-77b1c99 92 5 897
all runs on disk: max calls 5 max tokens 1295
```

RUL-10 (src, configs, prompts, tests, dev, notebooks)
```
needles=1355 files=96 prompt_files=7 hits=0
```

RUL-11 `exit 1`; RUL-15 `exit 1`; RUL-18 `exit 1` and `git ls-files Data` empty.

RUL-12
```
OK: dev_questions.csv, 92 rows, 0 problem(s)
```

RUL-13
```
src/municipal_qa/llm/client.py:8:import httpx
src/municipal_qa/config.py:55:        if not rules.is_local_url(v):
src/municipal_qa/llm/client.py:30:        if not rules.is_local_url(cfg.llm.base_url):
```

RUL-14: sources are opened through `SourceInfo.path` from the manifest (readers, `templates.py:166`, `raster_ops.py:34`); `pipeline/run.py` writes only run files.

RUL-16 / RUL-17 / RUL-19
```
Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/
 certifi                    2026.11.20  Mozilla Public License 2.0 (MPL 2.0)
 fqdn                       1.6.0       MPL-2.0
0                                       # fqdn not in the runtime tree
```
(only the two D-024 exceptions; nothing else matched)

SUB-01, SUB-04, SUB-08 (last uploaded file)
```
valid: 600 Test IDs in order, 990,785 bytes
4031
4031
990785
```

SUB-02, SUB-07, COR-01..03, COR-07, TST-05
```
111 passed in 4.46s        # test_submission, test_context, test_spreadsheet, test_markers, test_scorer
43 passed, 311 deselected  # -k "fallback or never or blank or failure or sql"
```

COR-06
```
src/municipal_qa/tools/spatial_ops.py:99:        "repaired with make_valid (Context allows repair)"
src/municipal_qa/tools/spatial_ops.py:108:        sel.geometry = sel.geometry.make_valid()     # inside `if ctx.conventions.repair_geometry:`
```

COR-08
```
src/municipal_qa/readers/delimited.py:112:        f"read_csv(..., header=true, all_varchar=true, "
src/municipal_qa/readers/delimited.py:129:        io.StringIO(text), sep=d.delimiter, dtype=str, keep_default_na=False, na_filter=False
```

Open findings re-confirmed in the source
```
150:    distinct = {c for c in col.unique() if c and (want in c or c in want)}
114:        if isinstance(v, str) and v.strip() in ctx.env and k not in NAME_ARGS:
```

REP-01..04
```
8:  options: {temperature: 0, seed: 42, num_ctx: 8192}
9:  think: false
['answered_this_session', 'answers', 'config', 'finished', 'git', 'max_calls', 'max_generated_tokens', 'model', 'packages', 'passage_cache_code', 'platform', 'python', 'retrieval', 'seed', 'split', 'started', 'status']
rep04 exit 1
municipal-qa/README.md: 11 lines (REP-06 not verified, M3/M4)
```

TST-01
```
354 passed, 1 warning in 27.02s
```

LAY-01, 02, 04, 07, 08
```
(git diff --stat 18669e3..HEAD -- schema.py: empty)
lay02 exit 1
src/municipal_qa/pipeline/evidence.py:19:    return f"{source_id} | ..."
blocks > 5 lines: none
lay08 exit 1; git log (all commits) attribution: exit 1
```

BLD-01..04
```
.../municipal-qa/.venv
All checks passed!
94 files already formatted
check-model evaluate index profile run  setup-data show submit validate
.gitignore:230:municipal-qa/.venv/ · .gitignore:231:municipal-qa/artifacts/ · .gitignore:232:municipal-qa/.env · .gitignore:227:/Data/
```

ACC-01, ACC-02, ACC-05
```
 M0   Foundation   complete
 M1   Baseline Submission   complete
 M2   Tools and Planner   awaiting verify
 M3   Feature Freeze   not started
 M4   Final Package   not started
M0 DoD: 12 done / 12
M1 DoD: 10 done / 10
M2 DoD: 8 done / 8
M3 DoD: 0 done / 8
M4 DoD: 0 done / 5
T-0xx: 23 [x]
T-1xx: 20 [x]
T-2xx: 20 [x], 2 [ ]      # T-221, T-222
T-3xx: 8 [ ]
T-4xx: 6 [ ]
open blockers: B-003 (blocks T-404, M4)
tags: sub-01-2026-11-25, sub-02-2026-11-27
PRs: #3 M2 OPEN, #2 M1 MERGED, #1 M0 MERGED
```

## Dimension summary

| Dimension | Result | Notes |
|---|---|---|
| 1. Competition-rule compliance | PASS | RUL-01..07, 09..19 pass; every budget.csv on disk within caps (max 5 calls, 1,295 tokens). RUL-08 and the RUL-05 test not verified (not built). |
| 2. Submission validity and evidence | PASS with findings | Last uploaded file valid, 4,031 well-formed evidence lines; finding 2 (answer content, T-308). Current code has no Test file yet. |
| 3. Correctness and conventions | PASS with findings | Context, spreadsheet, marker, SQL, fallback tests pass; geometry repair guarded; identifiers as strings; findings 1 and 3 (T-221, T-222). |
| 4. Reproducibility and licensing | PASS (M2 scope) | Seed, temperature, think, manifest with model and embedder digests, no absolute paths, licences clean. README not verified (M3/M4). |
| 5. Tests | PASS | 354 passed. |
| 6. Layering and DRY | PASS | Schema unchanged since M1; one evidence formatter; no comment block over 5 lines; no attribution in code or history. |
| 7. Build and lint | PASS | `.venv` interpreter; `ruff check` and `ruff format --check` clean; all plan §8 commands present; ignore rules hold. |
| 8. Milestone acceptance | PASS with findings | M0 and M1 complete with every task and DoD row `[x]`; M2 has 2 open tasks (finding 4); M3 and M4 not started. |

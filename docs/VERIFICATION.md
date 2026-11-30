# Verification Report

**Milestone:** M2 - Tools and Planner
**Scope:** M2 tasks T-201..T-223 (23 of 23 `[x]`), the 8 Definition-of-Done rows, code changed since the last audited commit `c5a49b6` (`executor.py`, `table_ops.py`, `test_planner.py`, `test_table_ops.py`), and the checklist items those files touch (COR-03, COR-08, COR-10, TST-01..04, LAY-03, LAY-05..08, BLD-01..03, ACC-01..02). Dimension 1 (RUL-01..RUL-19) in full. The remaining Dimension 2, 4 and 6 checks and ACC-03 are carried from `c5a49b6` (their files did not change). Working tree at start: only the long-standing untracked `.claude/` and `docs/CHALLENGE_BRIEF.md`.
**Run audited:** dev `20261127-205023-77b1c99` (92 questions, built before T-221 and T-222) and Test `20261127-113054-0d6258e` (600 questions, the last uploaded file, public 0.2377). No run exists on the current code; budgets were read over all 18 runs on disk.
**Commit audited:** ee66110
**Date:** 2026-11-30
**Blockers:** 0
**Major:** 1
**Minor:** 2
**Verdict:** PASS
**Dimensions not verified:** the effect of T-221 and T-222 on dev plan execution and on any Test answer (no dev or Test run on `ee66110`; both fixes are covered by unit tests only); RUL-08 (no shared generative preprocessing exists); RUL-05's import-scan test (`evaluation/judge.py` not built, T-303); COR-09 (verifier not built, T-301); SUB-01..08 on the current code (only the pre-fix Test file exists); REP-05..07 (README is 11 lines; T-305, T-403; second `ollama pull` for the embedder); ACC-04 (M3); ACC-05 (M4). Checklist Gaps rows: model pull in the rerun, rerun wall-clock limit, Zindi file-size limit, challenge data in public git history.

## Findings

| # | Severity | Dimension | Location | Finding | Remediation |
|---|---|---|---|---|---|
| 1 | major | 2 | `municipal-qa/src/municipal_qa/llm/prompts/compose.md`; run `20261127-113054-0d6258e` | **Carried (T-308, M3).** Composed answers talk about "the given facts" (67 of 600 answers in the last uploaded run) and make universal claims from example values. `compose.md` is not in the diff since `c5a49b6`, and no verifier exists yet. | T-308 with T-301 (M3). |
| 2 | minor | 3 | `municipal-qa/src/municipal_qa/tools/table_ops.py:152` (`match_rows`) | The T-221 containment rule has no word boundary, so a request that is a fragment inside one stored word still returns that record. Probed on the current code: `"Dock"` against `["Paddock", "Quay"]` returns `Paddock` and `"Padd"` returns `Paddock`, each with the note "matched the only name value containing it". The four T-221 probes (`A1`, `Zone A`, `Bx`, `Alp...`) now return nothing, and `test_containment_never_returns_a_different_record` covers them, but not this case. | T-309 (M3 band): require the request to start at a word boundary of the stored value, with a test. |
| 3 | minor | 5 | `municipal-qa/pyproject.toml:69` | `addopts = "-q"` plus the checklist's `pytest -q` command makes the run `-qq`, which prints no `N passed` line (the run ends on the progress dots, and the `-q` summary is gone). The pass count and the "collected 0 items" check cannot be read from the documented proof command. Exit code is still correct. | T-310 (M3 band): drop `-q` from `addopts` or from the proof commands, and confirm a summary line prints. |

## Commands run

```
$ git status --porcelain            # at start of run
?? .claude/
?? docs/CHALLENGE_BRIEF.md
$ git log --oneline -1
ee66110 T-222 (S3): keep literal lookup values literal; M2 awaiting verify
$ git merge-base --is-ancestor c5a49b6 HEAD && echo ANCESTOR
ANCESTOR
$ git diff --name-only c5a49b6..HEAD
docs/TODO.md
docs/VERIFICATION.md
municipal-qa/src/municipal_qa/pipeline/executor.py
municipal-qa/src/municipal_qa/tools/table_ops.py
municipal-qa/tests/test_planner.py
municipal-qa/tests/test_table_ops.py
```

RUL-01, RUL-02
```
model: qwen3:1.7b
digest: 8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7
parameters: 2,031,739,904 (cap 3,000,000,000) OK
quantization: Q4_K_M
exit 0
```

RUL-03 (only `llm/client.py` matches)
```
src/municipal_qa/llm/client.py:167:            data = self._post("/api/chat", payload)
src/municipal_qa/llm/client.py:179:            raise LLMError(f"{purpose}: malformed /api/chat reply: {e}") from e
```

RUL-05: `exit 1` (no match). RUL-06: `...........  [100%]` (11 tests, exit 0).
RUL-11, RUL-15, RUL-18: `exit 1` (no match; `git ls-files ../Data` empty).

RUL-10 (src and configs, prompts included under src)
```
needles=1355 files=63 hits=0
```

RUL-12
```
OK: dev_questions.csv, 92 rows, 0 problem(s)
```

RUL-13
```
src/municipal_qa/llm/client.py:8:import httpx
```

RUL-16
```
Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/
```

RUL-09 (all runs on disk)
```
runs 18 max calls 5 max tokens 1295
```

RUL-17 / RUL-19
```
(licence scan end)          # nothing printed apart from certifi and fqdn
0                           # fqdn not in the runtime tree
```

RUL-04, RUL-07, RUL-14: no file in `client.py`, `router.py`, `planner.py`, `answer.py` changed since `c5a49b6`; the diff touches neither the call path nor the readers (re-read the diff below).

Changed code since `c5a49b6`
```
executor.py:113   calc = spec_group(step.op) == "calc"
executor.py:115   if calc and isinstance(v, str) and v.strip() in ctx.env and k not in NAME_ARGS:
executor.py:117   elif calc and k == "expression" and isinstance(v, str) and names:
table_ops.py:152  distinct = {c for c in col.unique() if c and want in c and len(want) >= max(4, len(c) / 2)}
```

TST-01
```
$ uv run pytest -p no:warnings -o addopts=""
============================= 356 passed in 26.75s =============================
pytest exit 0
$ uv run pytest -q            # as the checklist words it: ends on the progress dots, no summary line (finding 3)
```

BLD-01..03
```
.../municipal-qa/.venv
All checks passed!
94 files already formatted
check-model evaluate index profile run  setup-data show submit validate
```

LAY-08
```
rg -ni "claude|co-authored-by|generated with" municipal-qa   -> exit 1 (no match)
git log --format=%B -n 50 | rg -ni "co-authored-by|claude"  -> exit 1 (no match)
```

T-221 / T-222 probes on the current code
```
Dock        -> ['Paddock']          'Dock' matched the only name value containing it
Padd        -> ['Paddock']          'Padd' matched the only name value containing it
North quay  -> ['North quay study'] 'North quay' matched the only name value containing it
Zone 1      -> ['Zone 1A']          'Zone 1' matched the only name value containing it
```

ACC-01, ACC-02
```
docs/MILESTONES.md M2 DoD rows: 8 [x], 0 open
M2 row: | M2 | Tools and Planner | ... | 5 Dec 2026 | M1 | awaiting verify |
docs/TODO.md T-2xx tasks: 23 [x], 0 not [x]
open blockers: B-003 (T-404, M4); none names an M2 task
```

## Dimension summary

| Dimension | Result | Notes |
|---|---|---|
| 1. Competition-rule compliance | PASS | RUL-01..07, 09..19 pass; all 18 `budget.csv` files within caps (max 5 calls, 1,295 tokens). RUL-08 and the RUL-05 test not verified (not built). |
| 2. Submission validity and evidence | PASS with findings (carried from `c5a49b6`) | No file in this dimension changed. Finding 1 (T-308, M3). No Test file exists on the current code. |
| 3. Correctness and conventions | PASS with findings | T-221 and T-222 confirmed fixed (probes, tests, diff read). Finding 2: containment has no word boundary. COR-03, COR-08, COR-10 unaffected by the diff. |
| 4. Reproducibility and licensing | PASS (M2 scope), carried | Seed, temperature and manifest unchanged; licences re-scanned clean. README not verified (M3/M4). |
| 5. Tests | PASS with a finding | 356 passed, exit 0. Finding 3: the documented command hides the count. |
| 6. Layering and DRY | PASS | Diff adds no schema change, no evidence formatter, no comment block over 5 lines (the two-line comment at `table_ops.py:150-151` and the one-line comment at `executor.py:113` are within limit); no attribution in code or history. |
| 7. Build and lint | PASS | `.venv` interpreter; `ruff check` and `ruff format --check` clean over 94 files; all plan §8 commands present. |
| 8. Milestone acceptance | PASS | All 23 M2 tasks and all 8 DoD rows `[x]`; status `awaiting verify` is consistent; the previous finding on that row (T-223) is fixed. ACC-03 carried: dev evaluation table recorded for `20261127-205023-77b1c99`. |

# Verification Report

**Milestone:** M2 - Tools and Planner
**Scope:** M2 tasks T-201..T-213 and all 8 Definition-of-Done rows; every checklist item the M2 code touches (readers, profiling, tools, retrieval, router/planner/executor/templates, answer path, CLI `profile`/`index`/`evaluate`); Dimension 1 (RUL-01..RUL-19) in full. Branch `m2-tools-and-planner` at `30ee715` (PR #3 open), clean apart from the long-standing untracked `.claude/` and `docs/CHALLENGE_BRIEF.md`.
**Run audited:** `20261127-113054-0d6258e` (Test, 600 questions; the uploaded file, Zindi `1ccsfi9z`, public 0.237693865) and dev run `20261127-110258-4ef62f9` (92 questions, both on clean commits).
**Date:** 2026-11-27
**Blockers:** 0
**Major:** 5
**Minor:** 2
**Verdict:** PASS
**Dimensions not verified:** RUL-08 (no shared generative preprocessing exists); RUL-05's import-scan test (`evaluation/judge.py` not built, T-303); COR-09 (verifier not built, T-301); REP-05..07 partly (Ollama embedder needs a second `ollama pull`, see Gaps; README is M3/M4). Checklist Gaps rows: model pull in the rerun, rerun wall-clock limit, Zindi file-size limit (the 990,785-byte file was scored), challenge data in public git history.

## Findings

| # | Severity | Dimension | Location | Finding | Remediation |
|---|---|---|---|---|---|
| 1 | major | 3, 4 | `retrieval/index.py:100-119`, `:22-31`; run `20261127-113054-0d6258e` | **Dense retrieval was silently off in the uploaded Test run and in every run since T-213.** The index key hashes `code_fingerprint()`, which covers every `readers/*.py`; T-213 (`0f6f815`) edited `readers/ifc.py` after the last `mqa index`, so 0 of 188 sources have vectors at the current key (564 stale `.npy` files on disk). `Retriever.vectors()` then returns `None`, `search` falls back to BM25 only, and nothing in the record, the errors or `run_manifest.json` says so; the manifest also records neither the embedder digest nor the index key. M2 DoD 5 (recall 0.875) was true for the code at T-208 but not for the submitted run. | Rebuild with `mqa index`; make `mqa run` refuse (or at least warn and record) when the configured embedder has no vectors for a question's sources; record embedder name, digest, index key and vector coverage in `run_manifest.json`; key the index on what decides the indexed text rather than every reader file (or rebuild in `mqa run`); add a test that a stale index is reported. |
| 2 | major | 1, 2 | `pipeline/answer.py:125-127`, `:134`, `:220` | **Calls made by the planner path are dropped from the record when it raises.** `_answer_planned` and `_answer_baseline` each create their own `QuestionBudget`; if the planner path raises after its route/plan/repair calls, `answer_question` returns the baseline record, so `calls`, `total_calls` and `budget.csv` undercount. The caps themselves cannot be exceeded (at most 5 planner calls + 1 baseline compose), and the Test run had 0 such records, but the per-question call log is what reviewers check (brief §4.5). | Create one budget in `answer_question` and pass it to both paths, so the fallback continues the same count; test that a planner-path exception after two calls yields `total_calls == 3`. |
| 3 | major | 3 | `readers/ifc.py:427` | **Unguarded `buffer(0)`** on projected body faces when a space has no `FootPrint` representation. The checklist requires every `make_valid`/`buffer(0)` to be guarded by `repair_geometry`; this one is not and has no test. It never ran on the supplied IFC (0 of 285 spaces lack a FootPrint), but a fresh case could take this path. | Build the plan footprint as the union of non-degenerate projected faces without `buffer(0)` (drop faces whose projection has zero area), report any invalid result in the fact note, and add a fixture test for a space with only a body representation. |
| 4 | major | 7 | `pipeline/templates.py:123`; `docs/TODO.md` T-209 part 4–7 rows | **`ruff format --check` fails** (`1 file would be reformatted`). The T-209 rows from part 4 onward and the T-209/T-210 completion row say "ruff clean" but only `ruff check` was run (plan §10 requires both). | `uv run ruff format src/municipal_qa/pipeline/templates.py`; run both commands before every commit. |
| 5 | major | 2 | run `20261127-113054-0d6258e` `answers.jsonl` (e.g. `0109ed59…`, `0070918e…`) | **Composed answers make unsupported claims and talk about the pipeline.** 67 of 600 Test answers say things like "not directly provided in the given facts" instead of answering from the sources; the sampled semantics answer for `0109ed59…` asserts "Every row … has a positive DHP value" from four example values in a column profile. This belongs to card S5 (composer rules §6.8, verifier T-301), not M2, so it is queued in the M3 band. | T-308: tighten `compose.md` (answer in the sources' terms, never mention "facts" or "excerpts", no universal claims from examples), and make the T-301 verifier reject both patterns with one rewrite. |
| 6 | minor | 8 | `docs/MILESTONES.md` M2 DoD 2; plan §6.5 BIM ops | DoD 2 ("every op in plan §6.5 is registered") is ticked, but `ifc_spaces` and `ifc_property` are not registered (54 ops registered; every registered op is named in a test). The T-213 log says space properties are read with table ops on the `IfcSpace` table, but no Decisions row retires the two ops. | Add a Decisions row stating that `IfcSpace` table ops replace `ifc_spaces`/`ifc_property`, or register them as thin wrappers with tests. |
| 7 | minor | 3 | `tools/calc.py:58-65`; run `20261127-113054-0d6258e` | 38 of 2,951 facts in the Test run carry no locator (`calc` 21, `convert_unit` 10, `compare_values` 6, `share` 1): calc ops given literal numbers (typed by the model) produce facts with empty `locators`, against plan §0 rule 5 and COR-10. | Mark facts from literal inputs in their note and keep them out of evidence selection, or refuse literal numeric inputs to calc ops in planner output. |

## Commands run

```
$ git status --porcelain            # at start of run
?? .claude/
?? docs/CHALLENGE_BRIEF.md
$ git log --oneline -1
30ee715 T-212: record the M2 leaderboard score; M2 awaiting verify
```

RUL-01
```
model: qwen3:1.7b
digest: 8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7
parameters: 2,031,739,904 (cap 3,000,000,000) OK
quantization: Q4_K_M
exit 0
```

RUL-03 (`/api/embed` added to the pattern for this audit)
```
municipal-qa/src/municipal_qa/llm/client.py:109:        """Vectors only, from /api/embed; never a generation, so no question budget is used."""
municipal-qa/src/municipal_qa/llm/client.py:116:                "/api/embed",
municipal-qa/src/municipal_qa/llm/client.py:126:                raise LLMError("malformed /api/embed reply")
municipal-qa/src/municipal_qa/llm/client.py:159:            data = self._post("/api/chat", payload)
municipal-qa/src/municipal_qa/llm/client.py:171:            raise LLMError(f"{purpose}: malformed /api/chat reply: {e}") from e
```

RUL-04: `llm/client.py` `check_embedder` refuses an embedder whose `/api/show` capabilities include `completion` or lack `embedding`, and refuses the generative model (`config.py` validator); `granite-embedding:278m` reports `['embedding']`, BERT, 277,451,520 parameters (T-211 log).

RUL-05: `exit 1` (no `judge` under `pipeline/`, `tools/`, `llm/`, `cli.py`; `evaluation/` has no `judge.py`).

RUL-06: `11 passed in 0.01s`

RUL-07 (every chat call site passes the question budget; one budget per question in each path, see finding 2)
```
municipal-qa/src/municipal_qa/pipeline/router.py:117:    text, _ = client.chat([{"role": "user", "content": prompt}], "route", budget,
municipal-qa/src/municipal_qa/pipeline/planner.py:285:    text, _ = client.chat([{"role": "user", "content": prompt}], "plan", budget,
municipal-qa/src/municipal_qa/pipeline/planner.py:305:    text, _ = client.chat([{"role": "user", "content": prompt}], "repair", budget,
municipal-qa/src/municipal_qa/pipeline/answer.py:117:    text, _ = deps.client.chat([{"role": "user", "content": prompt}], "compose", budget)
municipal-qa/src/municipal_qa/pipeline/answer.py:210:    text, _ = deps.client.chat([{"role": "user", "content": prompt}], "compose", budget)
test records that fell back from a raised planner path: 0
```

RUL-09 (all 600 Test rows; all 92 dev rows)
```
600 5 1295
92 5 1082
```

RUL-10 (src, configs, prompts, tests, dev)
```
needles=1355 files=95 prompt_files=7 hits=0
```

RUL-11: `exit 1`. RUL-15: `exit 1`. RUL-18: `exit 1`.

RUL-12
```
OK: dev_questions.csv, 92 rows, 0 problem(s)
examples 8 ids in dev True source sets ['Train']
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

RUL-17 / RUL-19
```
(filtered above; empty = pass)
0
(git diff --stat main..HEAD -- pyproject.toml uv.lock: empty)
```

SUB-01, SUB-02, SUB-04, SUB-05, SUB-07, SUB-08
```
1 warning(s), e.g. file is 990,785 bytes, above the unofficial 256 KiB guidance
valid: 600 Test IDs in order, 990,785 bytes
exit 0
b674a39f899730c485fb439c07d604d6945f0c4f41e1fcdf32c5b9e2a192c752  artifacts/runs/20261127-113054-0d6258e/Submission.md
16 passed in 0.23s
4031
4031
600
src/municipal_qa/pipeline/evidence.py:19:    return f"{source_id} | {clean(locator) or 'file'} | {clean(claim) or 'source consulted'}"
max evidence lines 8 min 2
lines with filename instead of SRC id 0
18 passed, 329 deselected in 0.88s
-rw-r--r--@ 1 Apple  staff  990785 Nov 27 13:07 artifacts/runs/20261127-113054-0d6258e/Submission.md
```

SUB-06 sample (audit only, not tuning)
```
semantics/insufficient 156
-- 0109ed59 | Yes. Every row in Outremont has a positive DHP value. The DHP column in outremont.csv contains values such as 11,00; 18,00; 86,00; 51,00, which are all positive. ...
answers that talk about "facts"/"provided" rather than the sources: 67 of 600
```

COR-01..07, COR-10
```
33 passed in 0.83s                       # test_context.py
39 passed in 3.47s                       # test_spreadsheet.py, test_markers.py
src/municipal_qa/readers/ifc.py:427:        local = shapely.union_all([shapely.Polygon(r).buffer(0) for r in rings if len(r) >= 3])
src/municipal_qa/tools/spatial_ops.py:105:        sel.geometry = sel.geometry.make_valid()     # inside `if ctx.conventions.repair_geometry:`
src/municipal_qa/readers/archive.py:43:   open(target, "wb")                               # extraction into artifacts/, not a source
25 passed, 322 deselected in 1.09s       # -k sql
spaces 285 without FootPrint 0
facts 2951 without locators 38 {'calc': 21, 'convert_unit': 10, 'compare_values': 6, 'share': 1}
```
COR-04: table and calc ops use `Decimal`; raster, point-cloud and geometry measures use float64 then one `Decimal(repr())` conversion (D-051).

REP-01..04 and the index check (finding 1)
```
municipal-qa/.python-version
municipal-qa/pyproject.toml
municipal-qa/uv.lock
8:  options: {temperature: 0, seed: 42, num_ctx: 8192}
9:  think: false
['answered_this_session', 'answers', 'config', 'finished', 'git', 'max_calls', 'max_generated_tokens', 'model', 'packages', 'passage_cache_code', 'platform', 'python', 'seed', 'split', 'started', 'status']
git {'commit': '0d6258edb34df1ef4c247db5964255e368f17485', 'short': '0d6258e', 'dirty': False} seed 42 model qwen3:1.7b 8f68893c685c
embedder in config granite-embedding:278m
embedder digest recorded False index key recorded False
REP-04 exit 1
-rw-r--r--@ 1 Apple  staff       78 Nov 26 21:49 index_manifest.json
sources with vectors at the current index key: 0 of 188
npy files on disk: 564
0f6f815 T-213 (S4): add IFC placement and footprint geometry with ifc_footprint_area
```

TST-01, TST-05, op coverage
```
347 passed, 1 warning in 26.53s
23 passed, 324 deselected in 0.57s
registered 54
in plan, not registered: ['ifc_property', 'ifc_spaces']
registered, no test mentions it: []
(git ls-files tests | challenge-format files: exit 1)
```

LAY-01, LAY-02, LAY-04, LAY-07, LAY-08
```
(git diff --stat main..HEAD -- schema.py: empty)
LAY-02 exit 1
municipal-qa/src/municipal_qa/pipeline/evidence.py:19:    return f"{source_id} | ..."
blocks > 5 lines: none
attribution scans (municipal-qa, commits main..HEAD, PR #3 body): exit 1, exit 1, exit 1
```

BLD-01..04
```
/Users/Apple/.../municipal-qa/.venv
All checks passed!
unformatted: File would be reformatted
   --> src/municipal_qa/pipeline/templates.py:123:15
1 file would be reformatted, 93 files already formatted
check-model evaluate index profile run  setup-data show submit validate
.gitignore:230:municipal-qa/.venv/	municipal-qa/.venv
.gitignore:231:municipal-qa/artifacts/	municipal-qa/artifacts
.gitignore:232:municipal-qa/.env	municipal-qa/.env
.gitignore:227:/Data/	Data/sources
```

ACC-01..03
```
M2 DoD 1..8: all [x]
| M2 | Tools and Planner | ... | awaiting verify |
T-201[x] T-202[x] T-203[x] T-204[x] T-205[x] T-206[x] T-207[x] T-211[x] T-208[x] T-209[x] T-210[x] T-213[x] T-212[x]
open blockers: B-003 only (blocks T-404, M4)
dev run 20261127-110258-4ef62f9: buildings_energy 0.4917, transport 0.5086, urban_greenery 0.6548 (equal-weight overall 0.5517)
PR #3: OPEN
```

Context for the score (not a finding): on the Test run 182 of 446 plans executed fully (0.41) against 66 of 76 on dev (0.87), and templates built 121 of 600 Test plans; D-056 already records that dev scores are optimistic for Test. Public score 0.2377 vs M1 0.2158.

## Dimension summary

| Dimension | Result | Notes |
|---|---|---|
| 1. Competition-rule compliance | PASS | RUL-01, 03, 04, 05 (scan), 06, 07, 09 (600/600 Test rows: max 5 calls, 1,295 tokens), 10, 11, 12, 13, 15, 16, 17, 18, 19 pass. RUL-08 and the RUL-05 test not verified (not built). Finding 2 is an accounting defect, not a cap breach. |
| 2. Submission validity and evidence | PASS with findings | Uploaded file valid, 600 IDs in order, 4,031 well-formed evidence lines, 2–8 per answer, none citing a filename; finding 5 (answer content). |
| 3. Correctness and conventions | PASS with findings | Context, spreadsheet, marker and SQL tests pass; Decimal in table/calc ops; findings 1, 3, 7. |
| 4. Reproducibility and licensing | PASS with findings | Manifest, seed, temperature, digest, clean git; no new dependency; finding 1 (embedder and index not recorded). |
| 5. Tests | PASS | 347 passed; every registered op named in a test; no challenge file under `tests/`. |
| 6. Layering and DRY | PASS | Schema unchanged; one evidence formatter; prompts as templates; no comment block over 5 lines; no attribution. |
| 7. Build and lint | FAIL | `ruff format --check` fails on `templates.py` (finding 4). |
| 8. Milestone acceptance | PASS with findings | All M2 tasks and DoD rows `[x]`; finding 6 (DoD 2 wording). Findings 1–4, 6–7 are queued as M2 tasks T-214..T-219, so M2 has open tasks again and cannot be marked `complete` until they are done. |

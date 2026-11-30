# municipal-qa

Batch question answering over municipal open-data files for the Zindi
GenAI for Good Challenge: Cities Edition. For each Test question it reads the
question's source files, computes numbers in code, asks one small local model
to route, plan and word the answer, and writes `Submission.md` with
code-built evidence lines.

## How it answers a question

1. **Route.** The model classifies the question (lookup, count, compare,
   spatial, semantics, …) as JSON constrained by a schema; keyword rules
   correct it for spatial, raster and semantics questions.
2. **Plan.** Common shapes are planned in code; otherwise the model picks
   operations from a fixed menu (table, calc, spatial, raster, point-cloud,
   BIM, text), again schema-constrained, with up to two repairs.
3. **Execute.** Code runs the plan: readers open files read-only, arithmetic
   uses `Decimal` and rounds once, geometry is measured as published.
4. **Compose.** The model writes 1–4 sentences from the computed facts and
   retrieved passages (BM25 + dense embeddings, fused by reciprocal rank).
5. **Verify.** Code checks the answer: no number missing from what the model
   was shown, one sentence per sub-question, units present, no talk about
   "facts" or guesses. One rewrite call fixes problems. Yes/no questions get
   their verdict from a separate short call that reads the explanation.
6. **Evidence.** `pipeline/evidence.py` builds up to 8 lines
   `SRC_<id> | <locator> | <claim>`; the model never writes evidence.

If any step fails, the question still gets a non-blank answer (fallback to
passages only, then to a fixed text). Every model call is charged to the
question's budget before it is sent.

## Competition rules enforced in code

| Rule | Where |
|---|---|
| One generative model, ≤ 3,000,000,000 parameters (checked via Ollama `/api/show` at startup) | `llm/client.py`, `rules.py` |
| ≤ 15 model calls and ≤ 12,000 generated tokens per question, worst case checked before each call; `think: false` | `llm/budget.py` |
| A model output reused by several questions is charged to each of them | `LLMClient.chat_shared` |
| Only the local Ollama server is contacted; only files in `SourceManifest.csv` are read | `rules.py`, `data/manifest.py` |
| `temperature: 0`, `seed: 42`; git hash, config, model digest, package versions in `run_manifest.json` | `configs/default.yaml`, `pipeline/run.py` |
| No Test or Case ID in code, prompts or config; the dev-only judge is never imported by the run path | `tests/test_layering.py` |

## Models

| Role | Ollama tag | Digest | Parameters | Licence |
|---|---|---|---|---|
| Generative (the only one) | `qwen3:1.7b` (Q4_K_M) | `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7` | 2,031,739,904 | Apache-2.0 |
| Embedder (vectors only) | `granite-embedding:278m` (F16) | `1a37926bf842899cbf90583e3932f3820548716d9d07661ba622199ffe95c552` | 277,451,520 | Apache-2.0 |

## Hardware and runtime

Developed and timed on an Apple M3 Pro (36 GB) with Ollama 0.40.4, uv
0.12.22 and Python 3.12. A 92-question dev run takes about 9 minutes; the
600-question Test run takes about 1.5 to 2 hours, dominated by model calls
(most questions use 3 to 6). Profiling and indexing are cached under
`artifacts/` and rebuilt by the commands below. The organisers' rerun target
is Ubuntu 24.04 with an RTX 4090; nothing here is macOS-specific, and the
embedder runs through Ollama, so no CUDA Python packages are needed.

## Reproduce a submission

Network is needed only for `uv sync` and the two `ollama pull`s.

```bash
git clone <this repository> && cd <repository>/municipal-qa
uv sync                                   # Python 3.12 env in .venv from uv.lock
ollama serve &                            # if Ollama is not already running
ollama pull qwen3:1.7b
ollama pull granite-embedding:278m

cp .env.example .env                      # then set MQA_DATA_DIR to the folder holding
                                          # Train.csv, Test.csv, SourceManifest.csv,
                                          # SourceMaterials.zip

uv run mqa check-model                    # prints model, digest and parameter count
uv run mqa setup-data                     # extracts sources, verifies size and SHA256
uv run mqa profile                        # per-source profiles (cached)
uv run mqa index                          # retrieval index and embeddings (cached)
uv run mqa run --split test               # prints the run ID; --resume <RUN_ID> continues
uv run mqa submit <RUN_ID>                # writes artifacts/runs/<RUN_ID>/Submission.md
uv run mqa validate artifacts/runs/<RUN_ID>/Submission.md
```

A run directory holds `answers.jsonl` (one record per question with route,
plan, tool results and every model call), `budget.csv` (calls and generated
tokens per question), `calls.csv` (one row per charged call), `errors.jsonl`,
`run_manifest.json` and, after `submit`, `Submission.md`.

`mqa submit` keeps the file under `submission.max_bytes` (default 960 KiB):
it shortens evidence claims first, then drops evidence lines, and shortens
answers only as a last resort.

Other commands: `uv run mqa run --split dev` and `uv run mqa evaluate <RUN_ID>`
score the dev set (`dev/`, built only from Train sources);
`uv run mqa show <RUN_ID> <QUESTION_ID>` prints one record; `--mode baseline`
runs the one-call retrieval baseline.

## Tests and lint

```bash
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

Tests use synthetic fixtures; tests that need the challenge data skip when
`MQA_DATA_DIR` is unset.

## Licences

Code: Apache License 2.0 (`../LICENSE`).

Dependencies are permissive (MIT, BSD, Apache-2.0, ISC, PSF, CC0). The one
exception is `certifi` (MPL-2.0, the unmodified CA bundle that `httpx`,
`pyproj`, `pyogrio` and `rasterio` require); `fqdn` (MPL-2.0) arrives only with the
dev-group Jupyter tools. `ifcopenshell` (LGPL),
`odfpy`, `tqdm` and Hugging Face libraries are deliberately not used. List
every installed package and its licence with:

```bash
uv run --with pip-licenses pip-licenses --order=license --format=plain
```

Data: the 188 challenge sources keep their publishers' licences (OGL 3.0,
CC BY 4.0, CC0, Datenlizenz Deutschland Zero 2.0, Licence Ouverte, ODbL, US
public domain and others), listed per file in the `Licence`, `Attribution`
and `Source_URL` columns of `SourceManifest.csv`. No challenge data is stored
in this repository.

## Notebooks

Notebooks live in `notebooks/` and import from the package (`from municipal_qa.config import load_config`); the package never imports a notebook. In VS Code select the `.venv` kernel.

Strip outputs before committing. Run once per clone:

```bash
uv run nbstripout --install
```

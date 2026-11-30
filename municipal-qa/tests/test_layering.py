import ast
import subprocess
import sys
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1] / "src" / "municipal_qa"
INFERENCE = [PKG / "pipeline", PKG / "tools", PKG / "llm", PKG / "cli.py"]


def judge_imports(source: str, module: str) -> list[int]:
    """Lines importing `evaluation.judge`, absolute or relative, as a module or a name."""
    pkg = module.rsplit(".", 1)[0].split(".")
    hits = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = pkg[: len(pkg) - node.level + 1] if node.level else []
            mod = ".".join([*base, *(node.module.split(".") if node.module else [])])
            names = [mod] + [f"{mod}.{a.name}" for a in node.names]
        else:
            continue
        if any(n.endswith("evaluation.judge") or ".evaluation.judge." in n for n in names):
            hits.append(node.lineno)
    return hits


def _files():
    for root in INFERENCE:
        yield from ([root] if root.is_file() else sorted(root.rglob("*.py")))


def test_scan_catches_every_import_form():
    m = "municipal_qa.pipeline.answer"
    for bad in ["import municipal_qa.evaluation.judge", "from municipal_qa.evaluation import judge",
                "from municipal_qa.evaluation.judge import grade", "from ..evaluation import judge",
                "def f():\n    from ..evaluation.judge import grade"]:  # fmt: skip
        assert judge_imports(bad, m), bad
    for ok in ["from municipal_qa.evaluation import scorer", "from . import judge_free",
               "import judge"]:  # fmt: skip
        assert not judge_imports(ok, m), ok


def test_inference_code_never_imports_the_judge():
    files = list(_files())
    assert len(files) > 20 and (PKG / "cli.py") in files
    bad = {}
    for f in files:
        rel = f.relative_to(PKG.parent).with_suffix("")
        if hits := judge_imports(f.read_text("utf-8"), ".".join(rel.parts)):
            bad[str(f)] = hits
    assert bad == {}


@pytest.mark.parametrize("entry", ["municipal_qa.cli", "municipal_qa.pipeline.answer"])
def test_importing_the_run_path_loads_no_judge(entry):
    code = f"import sys, {entry}; print(any('judge' in m for m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"

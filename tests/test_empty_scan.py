"""0 dosya ölçen koşu temiz sonuç gibi görünmez.

Üç durum her komutta ayrılır: dizinde `.py` yok, desenler hiçbirini seçmedi,
dosyalar bulundu ama ayrıştırılamadı. Sağlayıcıya hiç gidilmemelidir; adres bu
yüzden kapalı bir porttur ve gidilirse komut 1 ile biter.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rlens.analysis.scanner import scan_project
from rlens.cli import app
from rlens.config import load_config

EXPECTED = {
    "none": "No Python files found under",
    "pattern": "none is selected by scan.include (src/)",
    "broken": "None of the files found could be parsed.",
}

#: Ölçüm yokken görülmemesi gereken, temiz sonuç gibi okunan sözler.
CLEAN = ("Nothing over threshold", "0 threshold findings", "No classes were measured")


def squash(text: str) -> str:
    """Satır sarması kelimeyi de bölebilir; boşluklar tamamen atılır."""
    return "".join(text.split())


def make(tmp_path: Path, kind: str) -> Path:
    project = tmp_path / kind
    project.mkdir()
    include = "src/" if kind == "pattern" else "."
    (project / "rlens.yaml").write_text(
        "provider:\n  name: ollama\n  model: m\n  base_url: http://127.0.0.1:9\n"
        f'  max_retries: 0\nscan:\n  include: ["{include}"]\n',
        encoding="utf-8",
    )
    if kind == "pattern":
        (project / "m.py").write_text("class A:\n    pass\n", encoding="utf-8")
    if kind == "broken":
        (project / "m.py").write_text("def f(\n", encoding="utf-8")
    return project


def run(*args):
    return CliRunner().invoke(app, [str(arg) for arg in args])


@pytest.mark.parametrize("kind", EXPECTED)
class TestEveryCommandSaysNothingWasMeasured:
    @pytest.mark.parametrize(
        "command", [["scan"], ["advise"], ["explain"], ["explain", "--no-llm"], ["arch"]]
    )
    def test_reason_is_named_and_exit_is_zero(self, tmp_path, kind, command):
        project = make(tmp_path, kind)
        result = run(command[0], project, *command[1:])
        assert result.exit_code == 0, result.output
        shown = squash(result.output)
        assert squash(EXPECTED[kind]) in shown
        assert not [text for text in CLEAN if squash(text) in shown]
        assert ("m.py—syntaxerror" in shown) == (kind == "broken")
        assert not (project / "reports").exists()

    @pytest.mark.parametrize("command", ["scan", "arch"])
    def test_json_stays_on_stdout_and_the_reason_goes_to_stderr(self, tmp_path, kind, command):
        result = run(command, make(tmp_path, kind), "--format", "json")
        assert result.exit_code == 0
        json.loads(result.stdout)
        assert squash(EXPECTED[kind]) in squash(result.stderr)

    @pytest.mark.parametrize("output", ["table", "json"])
    def test_verify_says_why_everything_is_gone(self, tmp_path, kind, output):
        """Yalnız "removed" görmek silinmiş kod sanılır."""
        full = tmp_path / "full"
        full.mkdir()
        (full / "m.py").write_text("class A:\n    def f(self):\n        return 1\n", "utf-8")
        before = tmp_path / "before.json"
        measured = scan_project(full, load_config(search_from=full)).to_dict()
        before.write_text(json.dumps(measured), encoding="utf-8")

        project = make(tmp_path, kind)
        result = run("verify", project, "--before", before, "--no-report", "--format", output)
        assert result.exit_code == 0, result.output
        if output == "json":
            json.loads(result.stdout)
            assert squash(EXPECTED[kind]) in squash(result.stderr)
        else:
            assert squash(EXPECTED[kind]) in squash(result.output)


def test_a_clean_project_still_says_nothing_over_threshold(tmp_path):
    (tmp_path / "m.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "rlens.yaml").write_text(
        "provider:\n  name: ollama\n  model: m\n", encoding="utf-8"
    )
    result = run("advise", tmp_path)
    assert result.exit_code == 0
    assert squash("Nothing over threshold") in squash(result.output)

"""0 dosya ölçen koşu temiz sonuç gibi görünmez.

Üç durum her komutta ayrılır: dizinde `.py` yok, desenler hiçbirini seçmedi,
dosyalar bulundu ama ayrıştırılamadı. Sağlayıcıya hiç gidilmemelidir; adres bu
yüzden kapalı bir porttur ve gidilirse komut 1 ile biter.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from apply_support import git
from typer.testing import CliRunner

from rlens.analysis.scanner import scan_project
from rlens.cli import app
from rlens.config import load_config
from rlens.diff.baseline import BASELINE_FILE, load_baseline, write_baseline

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


# --------------------------------------------------------------------------- #
# Kapılar: ölçülemeyen proje CI'dan geçmez
# --------------------------------------------------------------------------- #

CLASS = "class A:\n    def f(self):\n        return 1\n"
GATE = "nothing was measured now, but"


def report_of(directory: Path, files: dict[str, str]) -> Path:
    """`files` için bir taban raporu; `verify --before` ile verilir."""
    directory.mkdir()
    for name, body in files.items():
        (directory / name).write_text(body, encoding="utf-8")
    measured = scan_project(directory, load_config(search_from=directory)).to_dict()
    path = directory.parent / f"{directory.name}.json"
    path.write_text(json.dumps(measured), encoding="utf-8")
    return path


def verify(project: Path, before: Path, *extra):
    return run("verify", project, "--before", before, *extra)


class TestVerifyGate:
    @pytest.mark.parametrize("output", ["table", "json", "markdown"])
    @pytest.mark.parametrize("kind", EXPECTED)
    def test_an_unmeasured_project_fails_only_with_the_flag(self, tmp_path, kind, output):
        before = report_of(tmp_path / "full", {"m.py": CLASS})
        project = make(tmp_path, kind)

        relaxed = verify(project, before, "--no-report", "--format", output)
        assert relaxed.exit_code == 0, relaxed.output
        assert squash(GATE) not in squash(relaxed.output)

        strict = verify(project, before, "--fail-on-regression", "--format", output)
        assert strict.exit_code == 1, strict.output
        reason = squash(f"Failing: --fail-on-regression: {GATE} the baseline has 1 module.")
        assert reason in squash(strict.stdout if output == "table" else strict.stderr)
        assert squash(EXPECTED[kind]) in squash(strict.output)
        if output != "table":
            assert squash(GATE) not in squash(strict.stdout)
        if output == "json":
            json.loads(strict.stdout)
        assert list((project / "reports").glob("*.json")), "rapor yine yazılmalı"

    def test_an_empty_baseline_does_not_fail(self, tmp_path):
        before = report_of(tmp_path / "bare", {})
        result = verify(make(tmp_path, "none"), before, "--no-report", "--fail-on-regression")
        assert result.exit_code == 0, result.output

    def test_one_measured_module_keeps_the_old_behaviour(self, tmp_path):
        """Biri silindi, biri ayrıştırılamıyor, biri ölçüldü: kapı kırılmaz."""
        files = {"m.py": CLASS, "gone.py": CLASS, "bad.py": CLASS}
        before = report_of(tmp_path / "full", files)
        project = make(tmp_path, "broken")
        (project / "m.py").rename(project / "bad.py")
        (project / "m.py").write_text(CLASS, encoding="utf-8")
        result = verify(project, before, "--no-report", "--fail-on-regression")
        assert result.exit_code == 0, result.output
        assert squash(GATE) not in squash(result.output)


@pytest.fixture(scope="module")
def history(tmp_path_factory):
    """Bütün `diff` durumları tek depoda, birer etiketle. Çalışma ağacı doludur:
    neden, kullanıcının ağacından değil karşılaştırılan revizyondan gelmelidir."""
    root = tmp_path_factory.mktemp("history") / "proj"
    (root / "src").mkdir(parents=True)
    (root / "rlens.yaml").write_text('scan:\n  include: ["src/"]\n', encoding="utf-8")
    git(root, "init", "-q", "-b", "main")

    def commit(tag: str, files: dict[str, str]) -> None:
        for old in root.rglob("*.py"):
            old.unlink()
        for name, body in files.items():
            (root / name).parent.mkdir(exist_ok=True)
            (root / name).write_text(body, encoding="utf-8")
        git(root, "add", "-A")
        git(root, "commit", "-q", "--allow-empty", "-m", tag)
        git(root, "tag", tag)

    three = {"src/m.py": CLASS, "src/gone.py": CLASS, "src/bad.py": CLASS}
    commit("none", {})
    commit("pattern", {"lib/m.py": CLASS})
    commit("broken", {"src/m.py": "def f(\n"})
    commit("partial", {"src/m.py": CLASS, "src/bad.py": "def f(\n"})
    commit("full", three)
    return root


def diff(root: Path, spec: str, *extra):
    return run("diff", spec, "--path", root, *extra)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
class TestDiffGate:
    @pytest.mark.parametrize("kind", EXPECTED)
    def test_the_reason_is_named_with_the_users_path(self, history, kind):
        result = diff(history, f"full..{kind}")
        assert result.exit_code == 0, result.output
        shown = squash(result.output)
        assert squash(EXPECTED[kind]) in shown
        assert squash(GATE) not in shown
        assert "rlens-diff-" not in shown
        if kind != "broken":
            assert squash(f"{history} at {kind}") in shown

    @pytest.mark.parametrize("kind", EXPECTED)
    @pytest.mark.parametrize(
        ("gate", "output"), [("regression", "json"), ("new-violation", "pr-comment")]
    )
    def test_the_gate_fails(self, history, kind, gate, output):
        result = diff(history, f"full..{kind}", "--fail-on", gate, "--format", output)
        assert result.exit_code == 1, result.output
        error = squash(result.stderr)
        assert squash(EXPECTED[kind]) in error
        assert squash(f"Failing: --fail-on {gate}: {GATE} full has 3 modules.") in error
        assert "rlens-diff-" not in result.output
        if output == "json":
            json.loads(result.stdout)
        else:
            assert f"> Nothing was measured at `{kind}`" in result.stdout
            assert str(history) not in result.stdout

    def test_two_empty_sides_say_why_and_pass(self, history):
        result = diff(history, "none..pattern", "--fail-on", "regression")
        assert result.exit_code == 0, result.output
        assert squash(EXPECTED["pattern"]) in squash(result.output)

    @pytest.mark.parametrize("gate", ["regression", "new-violation"])
    def test_one_measured_module_keeps_the_old_behaviour(self, history, gate):
        result = diff(history, "full..partial", "--fail-on", gate, "--format", "pr-comment")
        assert result.exit_code == 0, result.output
        assert "Nothing was measured" not in result.stdout
        assert result.stderr == ""

    @pytest.mark.parametrize(
        ("accepted", "gate", "code"),
        [
            (["smell a @ m:A", "smell b @ m:A"], "new-violation", 1),
            (["smell a @ m:A", "smell b @ m:A"], "regression", 0),
            (["smell a @ m:A", "smell b @ m:A"], "none", 0),
            ([], "new-violation", 0),
            (None, "new-violation", 0),
        ],
    )
    def test_accepted_findings_keep_the_ratchet_closed(
        self, history, tmp_path, accepted, gate, code
    ):
        """Bozuk durum birleşmiş, base de boş: baseline dosyası hâlâ kanıttır."""
        extra = ["--fail-on", gate, "--format", "json"]
        if accepted is not None:
            extra += ["--baseline", write_baseline(tmp_path, set(accepted))]
        result = diff(history, "broken..none", *extra)
        assert result.exit_code == code, result.output
        json.loads(result.stdout)
        line = squash(f"{GATE} {tmp_path / BASELINE_FILE} accepts 2 findings.")
        assert (line in squash(result.stderr)) == (code == 1)

    def test_a_measured_head_ignores_the_new_rule(self, history, tmp_path):
        accepted = write_baseline(tmp_path, {"smell a @ m:A"})
        extra = ["--fail-on", "new-violation", "--baseline", accepted]
        assert diff(history, "none..partial", *extra).exit_code == 0


class TestBaselineUpdate:
    @pytest.mark.parametrize("kind", EXPECTED)
    def test_accepted_findings_survive_an_unmeasured_project(self, tmp_path, kind):
        project = make(tmp_path, kind)
        path = write_baseline(project, {"smell a @ m:A", "smell b @ m:A"})
        before = path.read_bytes()
        result = run("baseline", "update", project)
        assert result.exit_code == 1, result.output
        assert path.read_bytes() == before
        shown = squash(result.output)
        assert squash(EXPECTED[kind]) in shown
        assert squash(f"{path} was not changed. Fix the cause above") in shown
        assert "finding(s)accepted" not in shown

    @pytest.mark.parametrize("kind", EXPECTED)
    def test_no_file_is_written_either(self, tmp_path, kind):
        project = make(tmp_path, kind)
        result = run("baseline", "update", project)
        assert result.exit_code == 1, result.output
        assert not (project / BASELINE_FILE).exists()
        assert squash("was not written") in squash(result.output)

    def test_a_clean_measured_project_writes_an_empty_list(self, tmp_path):
        """Biri ayrıştırılamasa da ölçülen modül varsa davranış aynıdır."""
        project = make(tmp_path, "broken")
        (project / "ok.py").write_text(CLASS, encoding="utf-8")
        result = run("baseline", "update", project)
        assert result.exit_code == 0, result.output
        assert load_baseline(project / BASELINE_FILE) == set()

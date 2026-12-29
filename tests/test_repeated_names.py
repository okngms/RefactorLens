"""Aynı dosyada birden çok kez tanımlanan hedef adı.

`apply` ve `loop` modele sormadan durur, `chartests` durmaz; `verify --advice`
böyle hedefin tahminini isabet oranına katmaz; koku etiketi ikizden bulaşmaz.
"""

from __future__ import annotations

import json
import shutil
import sys

import pytest
from apply_support import FakeProvider, git
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.advise.selector import collect_targets, target_for
from rlens.analysis.scanner import scan_project
from rlens.config import load_config
from rlens.verify.diff import diff_reports
from rlens.verify.prediction import UNVERIFIABLE, check_predictions

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

FUNCTION = "def f(x):\n    if x > 1:\n        return 1\n    return 0\n"
SIMPLE = "def f(x):\n    return 0\n"
CLASS = "class f:\n    def a(self):\n        return 1\n"
STUBS = (
    "from typing import overload\n\n\n@overload\ndef f(x: int) -> int: ...\n"
    "@overload\ndef f(x: str) -> str: ...\n"
)
REPEATED = {
    "functions": (FUNCTION + FUNCTION, "1, 5"),
    "classes": (CLASS + CLASS, "1, 4"),
    "class and function": (FUNCTION + CLASS, "1, 5"),
}
SUGGESTION = {
    "title": "Simplify it",
    "rationale_metric_link": ["CC"],
    "expected_effect": [{"metric": "CC", "direction": "down"}],
    "sketch": "Drop the branch.",
}
ADVICE = {"advices": [{"target": "m:f", "suggestions": [SUGGESTION]}]}
REPLY = json.dumps({"diagnosis": "d", "suggestions": [SUGGESTION], "risk_notes": ""})


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Komutu tek dosyalık depoda, sahte sağlayıcıyla koşar."""
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)

    def invoke(command: str, source: str, *flags: str):
        root = tmp_path / "repo"
        root.mkdir()
        (root / "m.py").write_text(source, encoding="utf-8")
        (root / "rlens.yaml").write_text(
            f'tests:\n  command: \'"{sys.executable}" -B -c "import m"\'\n', encoding="utf-8"
        )
        git(root, "init", "-q", "-b", "main")
        git(root, "add", ".")
        git(root, "commit", "-q", "-m", "initial")
        provider = FakeProvider(REPLY, "x", "x")
        monkeypatch.setattr(cli, "get_provider", lambda config: provider)
        options = ["--target", "m:f", "--model", "m", "--no-cache"]
        if command == "apply":
            advice = tmp_path / "advice.json"
            advice.write_text(json.dumps(ADVICE), encoding="utf-8")
            options += ["--advice", str(advice)]
        if command == "loop":
            options += ["--max-iter", "1"]
        options += ["--output-dir", str(tmp_path / "out"), *flags]
        result = CliRunner().invoke(cli.app, [command, str(root), *options])
        branches = git(root, "branch", "--list", "--format=%(refname:short)")
        return result, provider, branches

    return invoke


@needs_git
class TestCommands:
    @pytest.mark.parametrize("flags", [[], ["--dry-run"]], ids=["real", "dry-run"])
    @pytest.mark.parametrize("command", ["apply", "loop"])
    @pytest.mark.parametrize("kind", REPEATED)
    def test_no_model_is_asked(self, run, kind, command, flags):
        source, lines = REPEATED[kind]
        result, provider, branches = run(command, source, *flags)
        shown = " ".join(result.stderr.split())
        assert result.exit_code == 1, repr(result.exception)
        assert f"Error: m:f is defined 2 times in m.py (lines {lines})" in shown
        assert "Rename one of the definitions." in shown
        assert provider.prompts == []
        assert branches == "main"

    @pytest.mark.parametrize("flags", [[], ["--dry-run"]], ids=["real", "dry-run"])
    @pytest.mark.parametrize("command", ["apply", "loop"])
    def test_overload_stubs_do_not_count(self, run, command, flags):
        result, provider, _ = run(command, STUBS + FUNCTION, *flags)
        assert result.exit_code == 0, result.stderr
        assert bool(provider.prompts) == (not flags)

    @pytest.mark.parametrize("flags", [[], ["--dry-run"]], ids=["real", "dry-run"])
    def test_chartests_goes_on(self, run, flags):
        result, provider, _ = run("chartests", FUNCTION + FUNCTION, *flags)
        assert result.exit_code == 0, result.stderr
        assert len(provider.prompts) == (0 if flags else 1)


def scan(root, source: str, config=None):
    root.mkdir(exist_ok=True)
    (root / "m.py").write_text(source, encoding="utf-8")
    return scan_project(root, config or load_config(search_from=root))


class TestPredictions:
    def report(self, tmp_path, before: str, after: str, advice: dict = ADVICE):
        old = scan(tmp_path / "p", before).to_dict()
        new = scan(tmp_path / "p", after).to_dict()
        delta = diff_reports(old, new)
        assert "repeated" not in delta.to_dict()
        return check_predictions(advice, delta)

    @pytest.mark.parametrize(
        ("before", "after"),
        [
            (FUNCTION + FUNCTION, SIMPLE + FUNCTION),
            (FUNCTION + FUNCTION, SIMPLE),
            (FUNCTION, SIMPLE + FUNCTION),
            (FUNCTION + CLASS, SIMPLE + CLASS),
        ],
        ids=["both", "only before", "only after", "class and function"],
    )
    def test_a_repeated_target_is_left_out_of_the_ratio(self, tmp_path, before, after):
        two = {"advices": ADVICE["advices"] * 2}
        report = self.report(tmp_path, before, after, two)
        assert (report.hits, report.misses, report.unverifiable) == (0, 0, 2)
        assert report.accuracy is None
        check = report.scores[0].checks[0]
        assert check.outcome == UNVERIFIABLE
        assert "m:f is defined more than once" in check.reason

    def test_other_targets_are_still_scored(self, tmp_path):
        other = "def g(x):\n    return 0\n"
        report = self.report(tmp_path, FUNCTION + other + other, SIMPLE + other + other)
        assert (report.hits, report.unverifiable) == (1, 0)

    def test_overload_stubs_do_not_count(self, tmp_path):
        report = self.report(tmp_path, STUBS + FUNCTION, STUBS + SIMPLE)
        assert (report.hits, report.unverifiable) == (1, 0)

    @pytest.mark.parametrize("style", ["markdown", "json", "table"])
    def test_the_reason_is_in_the_report(self, tmp_path, style):
        before = scan(tmp_path / "p", FUNCTION + FUNCTION).to_dict()
        baseline, advice = tmp_path / "before.json", tmp_path / "advice.json"
        baseline.write_text(json.dumps(before), encoding="utf-8")
        advice.write_text(json.dumps(ADVICE), encoding="utf-8")
        (tmp_path / "p" / "m.py").write_text(SIMPLE + FUNCTION, encoding="utf-8")
        options = ["--before", str(baseline), "--advice", str(advice), "--no-report"]
        result = CliRunner().invoke(
            cli.app, ["verify", str(tmp_path / "p"), *options, "--format", style]
        )
        assert result.exit_code == 0, result.stderr
        assert "m:f is defined more than once" in " ".join(result.stdout.split())


class TestSmells:
    BRANCHES = "".join(f"    if x > {i}:\n        return {i}\n" for i in range(12))
    NARROW = f"def f(x):\n{BRANCHES}    return 0\n"
    WIDE = f"def f(x, a, b, c, d, e, g, h):\n{BRANCHES}    return 0\n"

    @pytest.mark.parametrize("source", [NARROW + WIDE, WIDE + NARROW], ids=["last", "first"])
    def test_each_definition_carries_its_own(self, tmp_path, source):
        config = load_config(search_from=tmp_path)
        targets = collect_targets(scan(tmp_path / "p", source, config), config)
        labels = {t.metrics["PARAMS"]: t.smell_labels for t in targets}
        assert labels == {1: [], 8: ["too_many_params"]}

    def test_equal_definitions_get_the_label_once(self, tmp_path):
        config = load_config(search_from=tmp_path)
        report = scan(tmp_path / "p", self.WIDE * 2, config)
        assert target_for(report, config, "m:f").smell_labels == ["too_many_params"]

    def test_without_twins_nothing_changes(self, tmp_path):
        """İkizi olmayan fonksiyonda sonuç, raporda bu adla yazılı kokuların aynısı."""
        config = load_config(search_from=tmp_path)
        long = "".join(f"    x += {i}\n" for i in range(80))
        source = (
            self.WIDE
            + f"def g(x, a, b, c, d, e, h, i):\n{long}{self.BRANCHES}    return x\n"
            + "import typer\napp = typer.Typer()\n\n\n@app.command()\n"
            + self.WIDE.replace("def f", "def cli")
        )
        report = scan(tmp_path / "p", source, config)
        module = report.modules[0]
        seen = set()
        for function in module.functions:
            name = f"m:{function.name}"
            written = [smell for smell in module.smells if smell["target"] == name]
            assert target_for(report, config, name).smells == written
            seen |= {smell["label"] for smell in written}
        assert seen == {"too_many_params", "long_method"}

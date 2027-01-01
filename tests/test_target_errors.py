"""Yanlış hedef, yanlış öneri sırası ve git deposu olmayan yer: hata ne yapılacağını söyler."""

from __future__ import annotations

import json

import pytest
from git_history_support import commit, init, isolate_git
from rich.console import Console
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.analysis.target_names import name_hint, similar_targets
from rlens.cli import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    """Geniş uçbirim; model yok: `get_provider`'a gelinirse test düşer."""
    for name in ("console", "err_console"):
        monkeypatch.setattr(cli, name, Console(width=1000, stderr=name == "err_console"))
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)
    monkeypatch.setattr(cli, "get_provider", lambda config: None)


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "rlens.yaml").write_text("tests: {command: pytest}\n", encoding="utf-8")
    (root / "god.py").write_text(
        "class OrderManager:\n    def run(self):\n        return 1\n", encoding="utf-8"
    )
    (root / "utils.py").write_text("def classify_order(x):\n    return x\n", encoding="utf-8")
    return root


def suggestion(metric="LCOM4"):
    return {"title": "t", "expected_effect": [{"metric": metric, "direction": "down"}]}


def write_advice(tmp_path, *entries):
    path = tmp_path / "advice.json"
    advices = [{"target": name, "suggestions": [suggestion()] * count} for name, count in entries]
    path.write_text(json.dumps({"advices": advices}), encoding="utf-8")
    return path


class TestApplied:
    @pytest.fixture
    def verify(self, project, tmp_path):
        runner.invoke(app, ["scan", str(project)])
        out = tmp_path / "out"

        def run(*applied, advice=None):
            flags = [flag for value in applied for flag in ("--applied", value)]
            if advice is not None:
                flags += ["--advice", str(advice)]
            (before,) = (project / "reports").glob("scan-*.json")
            command = ["verify", str(project), "--before", str(before), "-o", str(out), *flags]
            result = runner.invoke(app, command)
            return result, sorted(out.glob("*")) if out.exists() else []

        return run

    @pytest.mark.parametrize(
        ("applied", "expected"),
        [
            (["OrderManager=1"], ["no advice for it", "god:OrderManager", "Did you mean"]),
            (["god:OrderManager=99"], ["suggestion 99", "has 2 suggestions", "from 1 to 2"]),
            (["god:OrderManager=1,3"], ["suggestion 3", "has 2 suggestions"]),
            (["god:OrderManager=1", "god:Gone=1"], ["--applied names god:Gone"]),
            (["utils:classify_order=1"], ["has 0 suggestions", "no prediction to score"]),
        ],
    )
    def test_an_entry_without_a_match_is_an_error(self, verify, tmp_path, applied, expected):
        advice = write_advice(tmp_path, ("god:OrderManager", 2), ("utils:classify_order", 0))
        result, reports = verify(*applied, advice=advice)
        assert result.exit_code == 1
        assert [text in result.output for text in expected] == [True] * len(expected)
        assert reports == []

    def test_only_the_first_targets_are_listed(self, verify, tmp_path):
        advice = write_advice(tmp_path, *[(f"m{n}:C", 1) for n in range(7)])
        result, _ = verify("x:Y=1", advice=advice)
        assert "Its targets: m0:C, m1:C, m2:C, m3:C, m4:C and 2 more." in result.output

    def test_it_needs_an_advice_file(self, verify):
        result, reports = verify("god:OrderManager=1")
        assert result.exit_code == 1
        assert "--applied needs --advice" in result.output
        assert reports == []

    def test_removed_code_is_not_an_error(self, project, verify, tmp_path):
        """Yalnız öneri dosyasına bakılır; silinen kodun tahmini "unverifiable" kalır."""
        advice = write_advice(tmp_path, ("god:OrderManager", 1))
        (project / "god.py").write_text("", encoding="utf-8")
        result, reports = verify("god:OrderManager=1", advice=advice)
        assert result.exit_code == 0
        assert "could not be verified" in result.output
        assert reports

    def test_a_name_listed_twice_accepts_what_either_entry_has(self, verify, tmp_path):
        advice = write_advice(tmp_path, ("god:OrderManager", 1), ("god:OrderManager", 3))
        assert verify("god:OrderManager=3", advice=advice)[0].exit_code == 0
        assert "has 3 suggestions" in verify("god:OrderManager=4", advice=advice)[0].output


class TestTargetName:
    KNOWN = ["a.god:OrderManager", "a.utils:classify_order", "b.utils:classify_order"]

    @pytest.mark.parametrize(
        ("target", "expected"),
        [
            ("a.utils.classify_order", ["a.utils:classify_order"]),
            # `scan` ortak öneki kırpar; iki dosya uyuyorsa ikisi de söylenir.
            ("utils.classify_order", ["a.utils:classify_order", "b.utils:classify_order"]),
            ("OrderManager", ["a.god:OrderManager"]),
            ("Manager", []),
            ("a.god:OrderManager.run", []),
        ],
    )
    def test_similar_names(self, target, expected):
        assert similar_targets(target, self.KNOWN) == expected

    def test_the_format_is_always_said(self):
        assert "module:Name" in name_hint("nope", self.KNOWN)
        assert "Did you mean" not in name_hint("nope", self.KNOWN)

    @pytest.fixture
    def repository(self, project, tmp_path, monkeypatch):
        isolate_git(monkeypatch, tmp_path / "gitconfig")
        commit(init(project))
        return project

    @pytest.mark.parametrize("dry_run", [["--dry-run"], []], ids=["dry-run", "run"])
    @pytest.mark.parametrize("command", ["loop", "chartests", "apply"])
    def test_a_dotted_name_is_refused_with_the_right_one(
        self, repository, tmp_path, command, dry_run
    ):
        args = [command, str(repository), "--target", "utils.classify_order", *dry_run]
        if command == "apply":
            args += ["--advice", str(write_advice(tmp_path, ("utils:classify_order", 1)))]
        result = runner.invoke(app, args)
        assert result.exit_code == 1
        assert "module:Name" in result.output
        assert "Did you mean `utils:classify_order`?" in result.output


@pytest.mark.parametrize("command", ["diff", "chartests", "apply", "loop"])
def test_outside_a_git_repository(project, tmp_path, monkeypatch, command):
    """`loop` git'i ilk öneriden sonra arar; önerisi burada hazır verilir."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    reply = {"diagnosis": "", "risk_notes": "", "suggestions": [suggestion("LOC")]}

    class Provider:
        name = "groq"

        def generate(self, *args, **kwargs):
            return json.dumps(reply)

    monkeypatch.setattr(cli, "get_provider", lambda config: Provider())
    args = {
        "diff": ["HEAD~1..HEAD", "--path", str(project)],
        "chartests": [str(project), "--target", "utils:classify_order"],
        "loop": [str(project), "--target", "utils:classify_order", "--no-cache"],
        "apply": [str(project), "--advice", str(write_advice(tmp_path, ("god:OrderManager", 1)))],
    }[command]
    result = runner.invoke(app, [command, *args])
    assert result.exit_code == 1
    assert "This command needs a git repository" in result.output
    assert "`apply`" not in result.output

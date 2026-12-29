"""Git PATH'te değilken komutlar: anlaşılır hata, çıkış 1, temiz stdout.

Git'e hiç bakmayan komutlar aynı ortamda çalışmaya devam eder.
"""

from __future__ import annotations

import json
import shutil

import pytest
from apply_support import TARGET, make_repo
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.apply.worktree import ApplyError, GitNotFound, git

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

SUGGESTION = {
    "title": "Split it",
    "rationale_metric_link": ["WMC"],
    "expected_effect": [{"metric": "WMC", "direction": "down"}],
    "sketch": "Extract a helper.",
}
SUITE = """\
name: mini
repeats: 1
temperature: 0.2
conditions:
  - {name: base, arch_context: true, metric_rules: false, max_iter: 1}
targets:
  - {project: shop, target: "app.shop:Pricing", tests: "{python} -m pytest tests -q"}
"""

NEEDS_GIT = {
    "diff": "diff HEAD..HEAD --path REPO",
    "diff-json": "diff HEAD..HEAD --path REPO --format json",
    "diff-pr-comment": "diff HEAD..HEAD --path REPO --format pr-comment",
    "apply": "apply REPO --advice ADVICE --model m",
    "apply-dry-run": "apply REPO --advice ADVICE --dry-run",
    "chartests": "chartests REPO --target TARGET --model m",
    "chartests-dry-run": "chartests REPO --target TARGET --dry-run",
    "loop": "loop REPO --target TARGET --model m",
    "bench-run": "bench run --suite SUITE --root ROOT --out OUT --provider groq --model m",
    "hotspots": "hotspots REPO",
    "hotspots-json": "hotspots REPO --format json",
    "advise-by-hotspot": "advise REPO --by hotspot --model m",
}
WORKS_WITHOUT_GIT = {
    "scan": "scan REPO",
    "arch": "arch REPO",
    "advise": "advise REPO --model m",
    "explain": "explain REPO --no-llm",
    "baseline-update": "baseline update REPO",
    "loop-dry-run": "loop REPO --target TARGET --dry-run",
    "bench-dry-run": "bench run --suite SUITE --root ROOT --dry-run",
}
MACHINE_READABLE = ("diff-json", "diff-pr-comment", "hotspots-json")


class FakeProvider:
    name = "groq"

    def generate(self, system, user, config, temperature=0.2):
        return json.dumps({"diagnosis": "d", "suggestions": [SUGGESTION], "risk_notes": ""})


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Depoyu git varken kurar, komutu git yokken koşar. Ağ, anahtar ve `.env` yok."""
    repo = make_repo(tmp_path)
    advice = {"advices": [{"target": TARGET, "suggestions": [SUGGESTION]}]}
    (tmp_path / "advice.json").write_text(json.dumps(advice), encoding="utf-8")
    (tmp_path / "suite.yaml").write_text(SUITE, encoding="utf-8")
    places = {
        "REPO": str(repo),
        "ADVICE": str(tmp_path / "advice.json"),
        "SUITE": str(tmp_path / "suite.yaml"),
        "ROOT": str(tmp_path),
        "OUT": str(tmp_path / "out"),
        "TARGET": TARGET,
    }
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)
    monkeypatch.setattr(cli, "get_provider", lambda config: FakeProvider())
    monkeypatch.setenv("PATH", "")

    def invoke(command: str):
        return CliRunner().invoke(cli.app, [places.get(word, word) for word in command.split()])

    return invoke


@pytest.mark.parametrize("name", NEEDS_GIT)
def test_the_error_is_readable(run, name):
    result = run(NEEDS_GIT[name])
    shown = " ".join(result.stderr.split())
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert result.exit_code == 1
    assert "Error: `git` was not found." in shown
    assert "on PATH." in shown
    assert ("--by severity" in shown) is (name == "advise-by-hotspot")
    if name in MACHINE_READABLE:
        assert result.stdout == ""


@pytest.mark.parametrize("name", WORKS_WITHOUT_GIT)
def test_the_others_do_not_need_git(run, name):
    result = run(WORKS_WITHOUT_GIT[name])
    assert result.exit_code == 0, result.output
    assert "was not found" not in result.output


@pytest.mark.parametrize("installed", [True, False])
def test_a_missing_directory_is_not_reported_as_missing_git(tmp_path, monkeypatch, installed):
    """İşletim sistemi iki durumda da "dosya bulunamadı" diyebilir."""
    if not installed:
        monkeypatch.setenv("PATH", "")
    with pytest.raises(OSError):
        git(["status"], tmp_path / "gone")


def test_every_apply_error_handler_catches_it():
    assert issubclass(GitNotFound, ApplyError)

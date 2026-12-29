"""`apply`, `chartests`, `loop`: aynı modül adını taşıyan iki dosya (`pkg.py`, `pkg/__init__.py`).

Hedef hangi dosyadaysa o kullanılır; ikisinde de varsa model sorulmadan durulur.
"""

from __future__ import annotations

import json
import shutil
import sys

import pytest
from apply_support import FakeProvider, diff_for, git, reply
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.apply.runner import run_apply
from rlens.apply.worktree import ApplyError
from rlens.config import load_config

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def function(name: str, note: str) -> str:
    return (
        f"def {name}(x):\n    # {note}\n    if x > 1:\n        x += 1\n"
        "    if x > 2:\n        x += 2\n    return x\n"
    )


SOURCES = {
    "pkg.py": function("same", "same, file") + function("only_file", "only in the file"),
    "pkg/__init__.py": function("same", "same, package")
    + function("only_package", "only in the package"),
}
ONLY = [("only_file", "pkg.py"), ("only_package", "pkg/__init__.py")]
SUGGESTION = {
    "title": "Simplify it",
    "rationale_metric_link": ["CC"],
    "expected_effect": [{"metric": "CC", "direction": "down"}],
    "sketch": "Drop the branches.",
}
ADVICE = json.dumps({"diagnosis": "d", "suggestions": [SUGGESTION], "risk_notes": ""})


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "twins"
    command = f'"{sys.executable}" -B -c "import pkg"'
    files = {**SOURCES, "rlens.yaml": f"tests:\n  command: '{command}'\n  timeout: 120\n"}
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "initial")
    return root


def state(root):
    """HEAD, branch'ler, worktree'ler ve çalışma ağacı."""
    return [
        git(root, "rev-parse", "HEAD"),
        git(root, "branch", "--list"),
        git(root, "worktree", "list"),
        git(root, "status", "--porcelain", "--untracked-files=all"),
    ]


def advice_for(name: str) -> dict:
    return {"advices": [{"target": f"pkg:{name}", "suggestions": [SUGGESTION]}]}


def simplified(name: str, path: str) -> str:
    """Hedefin dallarını kaldıran patch, hedefin kendi dosyasında."""
    old = SOURCES[path]
    head, body = old.split(f"def {name}(x):\n")
    rest = body.partition("    return x\n")[2]
    return reply(diff_for(f"{head}def {name}(x):\n    return x\n{rest}", path, old))


@pytest.fixture
def run(repo, tmp_path, monkeypatch):
    """Komutu sahte sağlayıcıyla koşar. Ağ, anahtar ve `.env` yok."""
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)

    def invoke(command: str, name: str, provider: FakeProvider, *flags: str):
        monkeypatch.setattr(cli, "get_provider", lambda config: provider)
        options = ["--target", f"pkg:{name}", "--model", "m", "--no-cache"]
        if command == "apply":
            advice = tmp_path / "advice.json"
            advice.write_text(json.dumps(advice_for(name)), encoding="utf-8")
            options += ["--advice", str(advice)]
        options += ["--output-dir", str(tmp_path / "out"), *flags]
        return CliRunner().invoke(cli.app, [command, str(repo), *options])

    return invoke


@pytest.mark.parametrize(("name", "path"), ONLY)
class TestTheFileThatHasTheTarget:
    def test_apply(self, repo, name, path):
        provider = FakeProvider(simplified(name, path))
        result = run_apply(
            repo, advice_for(name), f"pkg:{name}", 1, load_config(search_from=repo), provider
        )
        assert result.rejections == []
        assert SOURCES[path] in provider.prompts[0]
        assert git(repo, "show", "--name-only", "--format=", result.commit) == path
        # Ölçülen de aynı dosya: 3 -> 1.
        cc = result.entity["metrics"]["CC"]
        assert (cc["before"], cc["after"]) == (3, 1)
        assert result.outcome == "improved"

    def test_loop(self, repo, run, name, path):
        provider = FakeProvider(ADVICE, simplified(name, path))
        result = run("loop", name, provider)
        assert result.exit_code == 0, repr(result.exception)
        branch = git(repo, "branch", "--list", "rlens/*", "--format=%(refname:short)")
        assert git(repo, "diff", "--name-only", "main", branch) == path
        assert len(provider.prompts) == 2

    def test_chartests(self, run, name, path):
        provider = FakeProvider("no tests here")
        result = run("chartests", name, provider)
        assert result.exit_code == 0, repr(result.exception)
        assert SOURCES[path] in provider.prompts[0]


@pytest.mark.parametrize("flags", [[], ["--dry-run"]], ids=["real", "dry-run"])
@pytest.mark.parametrize("command", ["apply", "chartests", "loop"])
def test_in_both_files_no_model_is_asked(repo, run, command, flags):
    before = state(repo)
    provider = FakeProvider(ADVICE, "x", "x")
    result = run(command, "same", provider, *flags)
    shown = " ".join(result.stderr.split())
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert result.exit_code == 1
    assert "Error: pkg:same is defined in more than one file" in shown
    assert "pkg/__init__.py" in shown
    assert "pkg.py" in shown
    assert provider.prompts == []
    assert state(repo) == before


def test_in_neither_file(repo):
    provider = FakeProvider("x")
    config = load_config(search_from=repo)
    with pytest.raises(ApplyError, match="pkg:gone is not in the scanned project"):
        run_apply(repo, advice_for("gone"), "pkg:gone", 1, config, provider)
    assert provider.prompts == []


def test_one_file_is_used_even_without_the_target(repo):
    """Modül adı tek dosyadaysa hedefin raporda olup olmadığına bakılmaz."""
    git(repo, "rm", "-q", "pkg.py")
    git(repo, "commit", "-q", "-m", "one file")
    provider = FakeProvider("no patch", "no patch")
    result = run_apply(
        repo, advice_for("gone"), "pkg:gone", 1, load_config(search_from=repo), provider
    )
    assert result.outcome == "rejected"
    assert SOURCES["pkg/__init__.py"] in provider.prompts[0]

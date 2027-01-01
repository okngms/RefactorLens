"""Modül, sınıf ve fonksiyon adları ekrana olduğu gibi yazılır.

rich `app:key:` içindeki `:key:`'i emojiye çevirir, `[red]` gibi bir dosya adını
da stil etiketi sanıp yutar. İkisi de geçerli ad: `[id].py` sayfa dosyalarında var.
"""

from __future__ import annotations

import pytest
from rich.console import Console
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.advise.context import PromptContext
from rlens.cli import app
from rlens.providers.base import ProviderEmptyReply, ProviderError

runner = CliRunner()

#: Eşik aşan iki fonksiyon: biri emoji kodu, biri dosya adında etiket.
NAMES = ["app:key", "[red]:fire"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    for console in ("console", "err_console"):
        monkeypatch.setattr(cli, console, Console(width=300, stderr=console == "err_console"))
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)
    root = tmp_path / "project"
    root.mkdir()
    wide = "def {}(a, b, c, d, e, f, g):\n    return a\n"
    (root / "app.py").write_text(wide.format("key"), encoding="utf-8")
    (root / "[red].py").write_text("import app\n\n\n" + wide.format("fire"), encoding="utf-8")
    (root / "rlens.yaml").write_text(
        'arch:\n  layers:\n    domain: ["[red].py"]\n    infrastructure: [app.py]\n',
        encoding="utf-8",
    )
    return root


def advise(project, monkeypatch, error: Exception | None = None):
    class Provider:
        name = "groq"

        def generate(self, *args, **kwargs):
            raise error

    monkeypatch.setattr(cli, "get_provider", lambda config: Provider())
    return runner.invoke(app, ["advise", str(project), "--model", "m", "--no-report"]).output


class TestAdvise:
    def test_target_that_cannot_be_located(self, project, monkeypatch):
        def missing(*args):
            raise LookupError("not found")

        monkeypatch.setattr(cli, "build_context", missing)
        output = advise(project, monkeypatch)
        assert [f"Skipping {name}: not found" in output for name in NAMES] == [True, True]

    def test_target_over_the_budget(self, project, monkeypatch):
        monkeypatch.setattr(PromptContext, "estimated_tokens", 99_999)
        output = advise(project, monkeypatch)
        assert [f"Skipping {name}: the prompt is" in output for name in NAMES] == [True, True]

    def test_target_without_a_reply(self, project, monkeypatch):
        output = advise(project, monkeypatch, ProviderEmptyReply("no text"))
        for name in NAMES:
            assert f"asking about {name}…" in output
            assert f"Skipping {name}: no text" in output
            assert f"no suggestions for {name}: no text" in output

    @pytest.mark.parametrize("name", NAMES)
    def test_run_that_stops(self, project, monkeypatch, name):
        keep = "app.py" if name == "app:key" else "[red].py"
        for path in project.glob("*.py"):
            if path.name != keep:
                path.write_text("", encoding="utf-8")
        output = advise(project, monkeypatch, ProviderError("server error"))
        assert f"Stopped at {name}: server error" in output


def test_error_message(capsys):
    cli._fail("Could not create a worktree for app:key: exists")
    assert "for app:key: exists" in " ".join(capsys.readouterr().err.split())


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (["scan", "--no-report"], ["│ [red].fire ", "│ [red]  "]),
        (["arch", "--no-report"], ["│ [red]  │ domain         │ declared", "│ [red] → app "]),
        (["advise", "--dry-run"], ["\n[red]:fire\n"]),
    ],
    ids=lambda value: value[0] if value[0] in ("scan", "arch", "advise") else "",
)
def test_tables_keep_a_bracketed_name(project, command, expected):
    output = runner.invoke(app, [command[0], str(project), *command[1:]]).output
    assert [text in output for text in expected] == [True] * len(expected)
    # arch'ta iki tablo modül adını taşır: katmanlar ve bağlantı ölçütleri.
    if command[0] == "arch":
        assert output.count("│ [red]  │ domain") == 2


def test_verify_keeps_a_bracketed_name(project, tmp_path):
    reports = tmp_path / "reports"
    runner.invoke(app, ["scan", str(project), "-o", str(reports)])
    (before,) = reports.glob("*.json")
    source = project / "[red].py"
    text = source.read_text(encoding="utf-8").replace("g):\n", "g, h):\n")
    source.write_text(text + "\n\ndef smile(a, b, c, d, e, f):\n    return a\n", encoding="utf-8")
    output = runner.invoke(app, ["verify", str(project), "--before", str(before)]).output
    assert "│ [red]:fire " in output
    assert "new: [red]:smile\n" in output
    assert "│ too_many_params @ [red]:smile" in output

"""Faz B1: hata mesajları ve yönlendirme.

Köşeli parantezli yollar rich biçimlendirmesinde kaybolmaz; üç sık hata
(config yok, 0 dosya, sağlayıcı ya da anahtar yok) ne yapılacağını söyler;
`scan` sonunda "sıradaki adım" yalnızca etkileşimli terminalde basılır.
"""

from __future__ import annotations

import io
import json
import re

import pytest
from rich.console import Console
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.cli import app, next_steps
from rlens.config import ProviderConfig, load_config
from rlens.providers import check_ready, get_provider
from rlens.providers.base import ProviderConfigError
from rlens.report.terminal import empty_scan_message

runner = CliRunner()

CLASS = "class A:\n    def f(self):\n        return 1\n"


def settings(name: str, model: str | None) -> ProviderConfig:
    return ProviderConfig(name=name, model=model, base_url=None, timeout_seconds=1, max_retries=0)


#: Boşluk, satır sonu ve rich/typer kutu kenarları. Satır genişliği (COLUMNS)
#: ve tmp yolunun uzunluğu kırılma yerini değiştirir; kutulu hata mesajında
#: kırılan satırın arasına `│` girer.
_LAYOUT = re.compile(r"[\s\u2500-\u257f]+")


def squash(text: str) -> str:
    return _LAYOUT.sub("", text)


def contains(output: str, needle: str) -> bool:
    """Satır sarmasından bağımsız karşılaştırma: iki taraf da sıkıştırılır."""
    return squash(needle) in squash(output)


@pytest.fixture
def bracketed(tmp_path):
    """Adında köşeli parantez olan proje klasörü: rich `[a]`'yı etiket sanar."""
    project = tmp_path / "pr[a]oj"
    project.mkdir()
    return project


class TestMarkupInPaths:
    def test_error_keeps_the_brackets(self, bracketed):
        result = runner.invoke(app, ["verify", str(bracketed)])
        assert result.exit_code == 1
        assert contains(result.output, "pr[a]oj")

    def test_scan_header_keeps_the_brackets(self, bracketed):
        (bracketed / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["scan", str(bracketed)])
        assert result.exit_code == 0
        assert contains(result.output, f"{bracketed} — 1 module")
        assert "pr[a]oj" in squash(result.output).split("Report:")[1]

    def test_empty_scan_keeps_the_brackets(self, bracketed):
        result = runner.invoke(app, ["scan", str(bracketed), "--no-report"])
        assert contains(result.output, "pr[a]oj")

    def test_fail_escapes_markup(self, capsys):
        console = Console(file=io.StringIO(), width=200)
        original = cli.err_console
        cli.err_console = console
        try:
            cli._fail("bad [bold]thing[/bold] at x[1]")
        finally:
            cli.err_console = original
        assert "bad [bold]thing[/bold] at x[1]" in console.file.getvalue()


class TestConfigNotFound:
    def test_missing_config_is_information(self, tmp_path):
        (tmp_path / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report"])
        assert result.exit_code == 0
        assert contains(result.output, "No rlens.yaml found")
        assert contains(result.output, "built-in defaults")

    def test_no_note_when_a_config_exists(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report"])
        assert "No rlens.yaml found" not in result.output

    def test_json_stdout_stays_parseable(self, tmp_path):
        (tmp_path / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report", "--format", "json"])
        assert json.loads(result.stdout)["schema_version"]
        assert "No rlens.yaml found" in result.stderr

    def test_explicit_missing_config_is_an_error(self, tmp_path):
        result = runner.invoke(app, ["scan", str(tmp_path), "--config", str(tmp_path / "x.yaml")])
        assert result.exit_code != 0
        assert contains(result.output, "does not exist")


class TestZeroFiles:
    def test_directory_without_python(self, tmp_path):
        message = empty_scan_message(tmp_path, load_config(search_from=tmp_path))
        assert message == f"No Python files found under {tmp_path}."

    def test_patterns_that_match_nothing_name_the_config(self, tmp_path):
        """Bu depodaki tuzak: kök config'i alt dizin taranınca hiçbir şey seçmez."""
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['src/']\n", encoding="utf-8")
        package = tmp_path / "src" / "pkg"
        package.mkdir(parents=True)
        (package / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["scan", str(package), "--no-report"])
        assert result.exit_code == 0
        for needle in (
            "No Python files found",
            "scan.include (src/)",
            f"settings from {tmp_path / 'rlens.yaml'}",
            "relative to the scanned directory",
        ):
            assert contains(result.output, needle), needle

    def test_only_hidden_files_count_as_none(self, tmp_path):
        (tmp_path / ".venv").mkdir()
        (tmp_path / ".venv" / "m.py").write_text(CLASS, encoding="utf-8")
        message = empty_scan_message(tmp_path, load_config(search_from=tmp_path))
        assert message.endswith("under " + str(tmp_path) + ".")

    def test_json_mode_says_it_on_stderr(self, tmp_path):
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report", "--format", "json"])
        assert json.loads(result.stdout)["modules"] == []
        assert "No Python files found" in result.stderr


class TestProviderNotReady:
    def test_missing_model_names_the_yaml(self):
        adapter = get_provider(settings("groq", None))
        with pytest.raises(ProviderConfigError) as caught:
            check_ready(adapter, settings("groq", None))
        message = str(caught.value)
        assert "provider:\n    name: groq\n    model:" in message
        assert "does not hard-code" in message

    def test_missing_key_points_at_the_project_env(self, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        config = settings("groq", "m")
        with pytest.raises(ProviderConfigError) as caught:
            check_ready(get_provider(config), config)
        message = str(caught.value)
        assert "GROQ_API_KEY" in message
        assert ".env file in your project directory" in message
        assert "never go in rlens.yaml" in message
        assert ".env.example" not in message
        assert "ollama" in message

    def test_ollama_needs_no_key(self, monkeypatch):
        config = settings("ollama", "m")
        check_ready(get_provider(config), config)

    def test_advise_stops_before_asking(self, monkeypatch, tmp_path):
        """Eksik anahtar ilk çağrıdan önce: "asking about" satırı basılmaz."""
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        monkeypatch.chdir(tmp_path)
        project = tmp_path / "p"
        project.mkdir()
        (project / "rlens.yaml").write_text(
            "provider:\n  model: m\nthresholds:\n  nom:\n    warn: 1\n    critical: 2\n",
            encoding="utf-8",
        )
        (project / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["advise", str(project), "--top-n", "1", "--no-cache"])
        assert result.exit_code == 1
        assert "GROQ_API_KEY" in result.output
        assert "asking about" not in result.output


class TestNextSteps:
    def test_findings_point_at_explain_and_advise(self, tmp_path):
        lines = next_steps(tmp_path, findings=3, wrote_report=True)
        assert "rlens explain" in lines[0] and "--no-llm" in lines[0]
        assert "rlens advise" in lines[0]
        assert "rlens verify" in lines[1]

    def test_clean_scan_without_report_says_nothing(self, tmp_path):
        assert next_steps(tmp_path, findings=0, wrote_report=False) == []

    def test_paths_with_spaces_are_quoted(self, tmp_path):
        where = tmp_path / "my project"
        assert f'"{where}"' in next_steps(where, findings=1, wrote_report=False)[0]

    def test_shown_on_an_interactive_terminal(self, tmp_path, monkeypatch):
        (tmp_path / "m.py").write_text(CLASS, encoding="utf-8")
        buffer = io.StringIO()
        monkeypatch.setattr(cli, "console", Console(file=buffer, force_terminal=True, width=300))
        result = runner.invoke(app, ["scan", str(tmp_path)])
        assert result.exit_code == 0
        assert "rlens verify" in buffer.getvalue()

    def test_not_shown_when_piped(self, tmp_path):
        (tmp_path / "m.py").write_text(CLASS, encoding="utf-8")
        result = runner.invoke(app, ["scan", str(tmp_path)])
        assert "rlens verify" not in result.output
        assert "Next:" not in result.output

    def test_not_shown_with_json(self, tmp_path, monkeypatch):
        (tmp_path / "m.py").write_text(CLASS, encoding="utf-8")
        buffer = io.StringIO()
        monkeypatch.setattr(cli, "console", Console(file=buffer, force_terminal=True, width=300))
        result = runner.invoke(app, ["scan", str(tmp_path), "--format", "json"])
        json.loads(result.stdout)
        assert "rlens verify" not in buffer.getvalue() + result.output

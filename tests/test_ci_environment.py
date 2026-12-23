"""`conftest.py` CI'ın renk zorlamasını kapatıyor.

Ayrı bir pytest süreci CI'ın ortam değişkenleriyle başlatılır, çünkü typer
onları içe aktarılırken okur; bu süreçte sonradan tanımlamak bir şey sınamaz.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
#: `--help` metninde seçenek adı ya da cümle arayan testler.
HELP_TESTS = (
    "tests/test_action.py::TestDefinition::test_the_options_it_uses_exist",
    "tests/test_explain_cli.py::TestSurface",
    "tests/test_ci_environment.py::test_help_is_plain_text",
)


def test_help_is_plain_text():
    from typer.testing import CliRunner

    from rlens.cli import app

    result = CliRunner().invoke(app, ["diff", "--help"])
    assert "--fail-on" in result.output
    assert "\x1b" not in result.output


@pytest.mark.parametrize(
    "forced", [{"GITHUB_ACTIONS": "true", "CI": "true"}, {"FORCE_COLOR": "1", "PY_COLORS": "1"}]
)
def test_help_tests_pass_when_the_environment_forces_colour(forced):
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *HELP_TESTS],
        cwd=ROOT,
        env={**os.environ, **forced},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr

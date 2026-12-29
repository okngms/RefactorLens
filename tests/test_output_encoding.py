"""Yönlendirilmiş çıktı: yerel kodlama `→` taşımasa da komut çökmemeli."""

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from rlens.cli import _make_output_safe, main

LAYERED = Path(__file__).resolve().parent.parent / "examples" / "layered_project"


def stream(encoding: str) -> io.TextIOWrapper:
    return io.TextIOWrapper(io.BytesIO(), encoding=encoding)


def written(target: io.TextIOWrapper) -> bytes:
    target.write("a → b ↔ c")
    target.flush()
    return target.buffer.getvalue()


COMMAND = [sys.executable, "-m", "rlens.cli", "arch", str(LAYERED), "--no-report"]


def environment(**env: str) -> dict[str, str]:
    base = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    return {**base, "PYTHONUTF8": "0", **env}


def run(**env: str) -> subprocess.CompletedProcess:
    """Gerçek süreç, gerçek boru; kodlama yerel ayardan ya da `env`'den."""
    return subprocess.run(
        COMMAND, capture_output=True, env=environment(**env), timeout=60, check=False
    )


def test_the_locale_encoding_becomes_utf_8():
    target = stream("cp1254")
    _make_output_safe(target, encoding_chosen=False)
    assert written(target) == "a → b ↔ c".encode()


def test_a_chosen_encoding_is_kept_and_does_not_crash():
    target = stream("cp1254")
    _make_output_safe(target, encoding_chosen=True)
    assert written(target) == b"a ? b ? c"


@pytest.mark.parametrize("target", [None, io.StringIO()])
def test_streams_without_an_encoding_are_left_alone(target):
    _make_output_safe(target, encoding_chosen=False)


def test_piped_tables_are_utf_8():
    """Düzeltmeden önce Windows'ta `UnicodeEncodeError`, çıkış kodu 1."""
    result = run()
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    text = result.stdout.decode("utf-8")
    assert "shared.helpers ↔" in text
    assert "6 violation(s)." in text


def test_piped_tables_survive_a_chosen_ascii_encoding():
    """Her işletim sisteminde aynı çökmeyi üretir."""
    result = run(PYTHONIOENCODING="ascii")
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert b"shared.helpers ?" in result.stdout


@pytest.mark.parametrize("encoding", ["", "cp1254", "cp1252", "ascii"])
def test_a_dry_run_prompt_does_not_crash(tmp_path, encoding):
    """İstem koddan gelir; seçilen kodlamanın taşımadığı karakter komutu düşürmez."""
    (tmp_path / "rlens.yaml").write_text("thresholds: {nom: {warn: 1}}\n", encoding="utf-8")
    source = (
        'class C:\n    def a(self):\n        return ":fire: → 😀"\n    def b(self):\n        pass\n'
    )
    (tmp_path / "m.py").write_text(source, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "rlens.cli", "advise", str(tmp_path), "--dry-run"],
        capture_output=True,
        env=environment(**({"PYTHONIOENCODING": encoding} if encoding else {})),
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert b'return ":fire: ' in result.stdout
    if not encoding:
        assert "→ 😀".encode() in result.stdout


@pytest.mark.parametrize("extra", [[], ["--format", "json"]])
def test_a_reader_that_stops_early_gets_no_traceback(extra):
    """`rlens arch . | head`: okuyan uç çıktı bitmeden kapanır."""
    read, write = os.pipe()
    os.close(read)
    process = subprocess.Popen(
        [*COMMAND, *extra], stdout=write, stderr=subprocess.PIPE, env=environment()
    )
    os.close(write)
    _, errors = process.communicate(timeout=60)
    assert b"Traceback" not in errors and b"Error" not in errors
    assert process.returncode == 1


def test_an_unrelated_os_error_is_not_hidden(monkeypatch):
    def fail():
        raise OSError(22, "Invalid argument")

    monkeypatch.setattr("rlens.cli.app", fail)
    with pytest.raises(OSError, match="Invalid argument"):
        main()

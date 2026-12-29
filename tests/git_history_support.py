"""Tarihi elle verilmiş küçük git depoları kuran yardımcılar (K26 testleri)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

HEAD_DATE = "2026-06-30T12:00:00+00:00"


def isolate_git(monkeypatch, config: Path) -> Path:
    """Kullanıcının git ayarı sonucu etkilemesin."""
    config.write_text("[user]\n\tname = t\n\temail = t@t\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return config


def git(root: Path, *args: str, date: str = HEAD_DATE) -> str:
    # Yazar tarihi bilerek başka: pencere commit tarihine bakar.
    dates = {"GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": "2001-01-01T00:00:00+00:00"}
    done = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        encoding="utf-8",
        check=True,
        env={**os.environ, **dates},
    )
    return done.stdout.strip()


def init(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q", "-b", "main")
    return root


def commit(root: Path, date: str = HEAD_DATE, **options) -> str:
    """`write`: yol -> içerik; `edit`: sonuna satır eklenecekler; `move`, `delete`."""
    for old, new in options.get("move", {}).items():
        (root / new).parent.mkdir(parents=True, exist_ok=True)
        (root / old).rename(root / new)
    for name in options.get("delete", ()):
        (root / name).unlink()
    for name, text in options.get("write", {}).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    for name in options.get("edit", ()):
        with (root / name).open("a", encoding="utf-8") as handle:
            handle.write("# note\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", "x", date=date)
    return git(root, "rev-parse", "HEAD")

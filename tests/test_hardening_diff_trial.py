"""Dış proje denemesi (`experiments/hardening/diff_trial.py`): etiketler ve sayma mantığı."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from diff_trial import RESULT_FILE, load_trial, matched, summary  # noqa: E402

from rlens.diff import moves  # noqa: E402

BODY = "".join(f"    if x == {i}:\n        return '{{0}} {i}'\n" for i in range(8))


def side(root: Path, name: str, **functions: str) -> moves.Side:
    text = "".join(f"def {f}(x):\n{BODY.format(words)}\n" for f, words in functions.items())
    root.mkdir()
    (root / f"{name}.py").write_text(text, encoding="utf-8")
    return moves.read_side(root, [f"{name}.py"])


def test_every_red_commit_has_one_label():
    rows = load_trial()
    assert Counter(row["project"] for row in rows) == {"click": 60, "pipx": 60, "healthchecks": 60}
    assert len({row["commit"] for row in rows}) == 180
    assert all(("label" in row) == bool(row["exit_301"]) for row in rows)
    labels = Counter(row["label"] for row in rows if "label" in row)
    assert labels == {"real": 16, "borderline": 12, "false_alarm": 5}


def test_the_recorded_run_covers_every_commit_without_an_error():
    recorded = json.loads(RESULT_FILE.read_text(encoding="utf-8"))
    rows = load_trial()
    assert [r["commit"] for r in recorded["commits"]] == [r["commit"] for r in rows]
    assert not [r for r in recorded["commits"] if "error" in r]
    assert recorded["summary"] == summary(rows, recorded["commits"])
    assert recorded["summary"]["red"]["now"]["real"] == 16
    assert not [c for c in recorded["summary"]["changed"] if c.endswith("green")]


def test_summary_counts_red_and_names_what_changed():
    rows = [
        {"project": "p", "commit": "a" * 40, "exit_301": 1, "label": "real"},
        {"project": "p", "commit": "b" * 40, "exit_301": 1, "label": "false_alarm"},
        {"project": "p", "commit": "c" * 40, "exit_301": 0},
    ]
    found = summary(rows, [{"exit": 1}, {"exit": 0}, {"exit": 1}])
    assert found["red"]["now"] == {"real": 1, "false_alarm": 0, "green": 1}
    assert found["changed"] == ["p bbbbbbbb false_alarm", "p cccccccc green"]


def test_matching_is_scored_against_the_true_name(tmp_path, monkeypatch):
    monkeypatch.setattr(moves, "STRONG", moves.STRONG)
    before = side(tmp_path / "a", "m", one="first", two="second", gone="third")
    after = side(tmp_path / "b", "m", one="first", two="rewritten", extra="third")
    assert matched(before, after, 0.8) == {"right": 1, "missed": 1, "new_code_matched": 1}

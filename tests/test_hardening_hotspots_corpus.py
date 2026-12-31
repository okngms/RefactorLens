"""`hotspots` korpus ölçümü (`experiments/hardening/hotspots_corpus.py`): saf hesap ve kayıt."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
from git_history_support import commit, git, init, isolate_git

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from hotspots_corpus import (  # noqa: E402
    REASONS,
    RESULT_FILE,
    TABLES_FILE,
    TIMING_FILE,
    Step,
    bulk_commits,
    classify,
    file_reason,
    is_test_file,
    overlap_range,
    parse_follow,
    payload_problems,
    recorded_history,
    split_stderr,
    tables,
    without,
)

from rlens.hotspots.churn import Change, read_history  # noqa: E402


class TestOverlap:
    def test_without_ties_there_is_one_answer(self):
        assert overlap_range({"a", "c"}, {"a": 9, "b": 8, "c": 7}, 2) == (1, 1)

    def test_a_tie_at_the_cut_gives_both_ends(self):
        # a kesin; b, c, d tek yer için eşit. b seçilmişse 2, değilse 1.
        values = {"a": 9, "b": 5, "c": 5, "d": 5}
        assert overlap_range({"a", "b"}, values, 2) == (1, 2)

    def test_a_tie_that_must_include_a_chosen_file(self):
        # Üç eşit dosyadan ikisi girer; ikisi seçilmiş: en az biri ortaktır.
        assert overlap_range({"a", "b"}, {"a": 5, "b": 5, "c": 5}, 2) == (1, 2)

    def test_files_with_value_zero_are_not_ranked(self):
        assert overlap_range({"a", "b"}, {"a": 3, "b": 0}, 10) == (1, 1)
        assert overlap_range({"a"}, {"a": 0}, 10) == (0, 0)


class TestBulk:
    TOUCHED = {
        "a.py": ["all", "two", "one"],
        "b.py": ["all", "two"],
        "c.py": ["all"],
        "d.py": ["all"],
    }

    def test_the_share_must_be_exceeded_not_reached(self):
        assert bulk_commits(self.TOUCHED, 4, 25) == {"all", "two"}
        assert bulk_commits(self.TOUCHED, 4, 50) == {"all"}

    def test_dropped_commits_leave_the_count(self):
        assert without(self.TOUCHED, {"all"}) == {"a.py": 2, "b.py": 1, "c.py": 0, "d.py": 0}


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("test/x.py", True),
        ("pkg/tests/data.py", True),
        ("pkg/test_x.py", True),
        ("pkg/x_test.py", True),
        ("conftest.py", True),
        ("pkg/testing/x.py", False),
        ("pkg/latest.py", False),
        ("contest.py", False),
    ],
)
def test_test_files(path, expected):
    assert is_test_file(path) is expected


SHA = {name: name * 40 for name in "abcd"}


def test_follow_output_with_a_rename():
    text = f"{SHA['a']}\0\nR090\0old.py\0new.py\0{SHA['b']}\0\nM\0old.py\0"
    assert parse_follow(text) == [
        Step(SHA["a"], "R", "new.py", "old.py"),
        Step(SHA["b"], "M", "old.py"),
    ]
    assert parse_follow("") == []


class TestClassify:
    """`c` en yeni, `a` en eski commit."""

    ORDER = {"c": 0, "b": 1, "a": 2}

    def reasons(self, steps, product, log, related=lambda left, right: True):
        return classify(steps, product, log, self.ORDER, related)

    def test_no_difference(self):
        assert self.reasons([Step("a", "M", "x.py")], {"a"}, {"a": [Change("M", "x.py")]}) == {}

    @pytest.mark.parametrize(
        ("step", "entries", "expected"),
        [
            (Step("b", "C", "x.py", "y.py"), [Change("A", "x.py")], "copy"),
            (Step("b", "R", "x.py", "x.pyx"), [Change("A", "x.py")], "non_python_source"),
            (
                Step("b", "R", "x.py", "y.py"),
                [Change("A", "x.py"), Change("R", "z.py", "y.py")],
                "split_rename",
            ),
            (Step("b", "R", "x.py", "y.py"), [Change("R", "x.py", "z.py")], "other_source"),
            (
                Step("b", "R", "x.py", "y.py"),
                [Change("A", "x.py"), Change("D", "y.py")],
                "unexplained",
            ),
        ],
    )
    def test_the_step_the_product_did_not_follow(self, step, entries, expected):
        log = {"b": entries, "a": [Change("M", "y.py")]}
        assert self.reasons([step, Step("a", "M", "y.py")], {"b"}, log) == {"a": expected}

    def test_a_path_whose_file_moved_away_later(self):
        log = {
            "c": [Change("A", "x.py")],
            "b": [Change("R", "z.py", "x.py")],
            "a": [Change("M", "x.py")],
        }
        steps = [Step("c", "A", "x.py"), Step("a", "M", "x.py")]
        assert self.reasons(steps, {"c"}, log) == {"a": "name_reused"}

    def test_a_change_under_the_old_name_on_a_parallel_branch(self):
        log = {"b": [Change("R", "x.py", "y.py")], "c": [Change("M", "y.py")]}
        steps = [Step("b", "R", "x.py", "y.py")]
        parallel = self.reasons(steps, {"b", "c"}, log, related=lambda left, right: False)
        assert parallel == {"c": "parallel_branch"}
        # Aynı fark düz geçmişte açıklanamaz.
        assert self.reasons(steps, {"b", "c"}, log) == {"c": "unexplained"}

    def test_one_unexplained_commit_makes_the_file_unexplained(self):
        assert file_reason({"copy": 5, "unexplained": 1}) == "unexplained"
        assert file_reason({"parallel_branch": 1, "copy": 1}) == "copy"


def payload(**changed) -> dict:
    hotspot = {"rank": 1, "path": "a.py", "changes": 2, "total_complexity": 3, "score": 6}
    return {
        "hotspots": [{**hotspot, **changed}],
        "dormant": [{"path": "b.py", "total_complexity": 2}],
        "commits_in_window": 4,
        "files_scanned": 2,
        "files_not_in_head": [],
        "uncommitted_files": [],
    }


def test_a_sound_report_has_no_problem():
    assert payload_problems(payload()) == []


@pytest.mark.parametrize(
    "changed",
    [
        {"changes": None},
        {"changes": -1, "score": -3},
        {"score": 7},
        {"rank": 2},
        {"path": "b.py"},
        {"changes": 5, "score": 15},
    ],
)
def test_a_wrong_report_is_noticed(changed):
    assert len(payload_problems(payload(**changed))) == 1


def test_python_warnings_are_separated_from_the_tool_output():
    text = (
        'C:\\x\\a.py:3: SyntaxWarning: "\\[" is an invalid escape sequence.\r\n'
        "  '\\[dq]',\r\n"
        "Warning: This is a shallow clone\r\n"
    )
    assert split_stderr(text) == (1, "Warning: This is a shallow clone")
    assert split_stderr("") == (0, "")


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_the_recorded_commits_are_the_ones_the_product_counts(tmp_path, monkeypatch):
    isolate_git(monkeypatch, tmp_path / "config")
    root = init(tmp_path / "repo")
    text = "".join(f"value_{n} = {n}\n" for n in range(20))
    first = commit(root, write={"old.py": text, "other.py": "x = 1\n"})
    moved = commit(root, move={"old.py": "new.py"})
    edited = commit(root, edit=["new.py"])
    history, log, commits = recorded_history(root, 365)
    assert history == read_history(root, 365)
    assert commits == {"new.py": {first, moved, edited}, "other.py": {first}}
    assert [sha for sha, _ in log] == [edited, moved, first]
    assert git(root, "status", "--short") == ""


class TestRecordedRun:
    def test_every_project_ran_and_every_difference_has_a_class(self):
        projects = json.loads(RESULT_FILE.read_text(encoding="utf-8"))["projects"]
        assert len(projects) == 26
        for project in projects.values():
            assert project["exit"] == 0
            assert project["counts"]["compared"] == project["files_scanned"]
            assert {row["reason"] for row in project["counts"]["different"]} <= set(REASONS)

    def test_the_tables_come_from_the_recorded_files(self):
        results = json.loads(RESULT_FILE.read_text(encoding="utf-8"))
        timing = json.loads(TIMING_FILE.read_text(encoding="utf-8"))["projects"]
        assert TABLES_FILE.read_text(encoding="utf-8") == tables(results, timing)

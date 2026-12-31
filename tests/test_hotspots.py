"""`rlens hotspots` (Faz D parça 1; `docs/03` §2.2.1, K26).

Altın depo koddan önce elle kuruldu ve sayıldı. HEAD 2026-06-30 12:00 UTC'de;
365 günlük pencere 2025-06-30 12:00:00'da başlar.

| Commit | Tarih (UTC) | Dokunduğu |
|---|---|---|
| 1 | 2025-06-30 11:59:59 (bir saniye dışarıda) | bütün dosyalar açılır |
| 2 | 2025-06-30 12:00:00 (tam sınırda, içeride) | billing |
| 3 | 2025-09-01 | billing, helpers |
| 4 | 2026-01-01 | helpers.py -> tools.py (içerik aynı) |
| 5 | 2026-03-01 | billing, tools |
| 6 | 2026-06-30 12:00:00 (HEAD) | names |

Elle: billing 3 değişiklik (2, 3, 5) x 4 = 12; tools 3 (3, 4, 5) x 2 = 6; names
1 x 1 = 1. legacy hiç değişmedi, karmaşıklığı 3: dormant. flat da değişmedi ama
dalsız (1): hiçbir listede yok.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from git_history_support import HEAD_DATE, commit, git, init, isolate_git
from typer.testing import CliRunner

from rlens.analysis.scanner import scan_project
from rlens.cli import app
from rlens.config import load_config
from rlens.hotspots import churn
from rlens.hotspots.churn import Change, attribute_changes, in_window

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

# Karmaşıklık = 1 + karar noktası.
BILLING = """def total(items, vip):
    amount = 0
    for item in items:
        if item:
            amount += item
    if vip:
        amount -= 10
    return amount
"""  # for, if, if -> 4
HELPERS = """def first(rows):
    if rows:
        return rows[0]
    return None
"""  # if -> 2
LEGACY = """def parse(text, strict):
    if text and strict:
        return text.strip()
    return text
"""  # if, and -> 3
FLAT = "LIMIT = 10\n"  # 1


@pytest.fixture(autouse=True)
def plain_git(monkeypatch, tmp_path_factory):
    return isolate_git(monkeypatch, tmp_path_factory.mktemp("git") / "config")


def run(*args):
    return CliRunner().invoke(app, ["hotspots", *(str(arg) for arg in args)])


def report(root: Path, *args) -> dict:
    result = run(root, "--format", "json", *args)
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def changes(root: Path, *args) -> dict[str, int]:
    return {item["path"]: item["changes"] for item in report(root, *args)["hotspots"]}


def dormant(root: Path, *args) -> list[str]:
    return [item["path"] for item in report(root, *args)["dormant"]]


def squash(text: str) -> str:
    return "".join(text.split())


@pytest.fixture
def gold(tmp_path) -> Path:
    root = init(tmp_path / "gold")
    first = {
        "billing.py": BILLING,
        "helpers.py": HELPERS,
        "legacy.py": LEGACY,
        "names.py": FLAT,
        "flat.py": "NAME = 'x'\n",
    }
    commit(root, "2025-06-30T11:59:59+00:00", write=first)
    commit(root, "2025-06-30T12:00:00+00:00", edit=["billing.py"])
    commit(root, "2025-09-01T00:00:00+00:00", edit=["billing.py", "helpers.py"])
    commit(root, "2026-01-01T00:00:00+00:00", move={"helpers.py": "tools.py"})
    commit(root, "2026-03-01T00:00:00+00:00", edit=["billing.py", "tools.py"])
    commit(root, HEAD_DATE, edit=["names.py"])
    return root


GOLD = [(1, "billing.py", 3, 4, 12), (2, "tools.py", 3, 2, 6), (3, "names.py", 1, 1, 1)]


def rows(payload: dict) -> list[tuple]:
    keys = ("rank", "path", "changes", "total_complexity", "score")
    return [tuple(item[key] for key in keys) for item in payload["hotspots"]]


class TestGold:
    def test_the_ranking_counted_by_hand(self, gold):
        payload = report(gold)
        assert rows(payload) == GOLD
        assert payload["dormant"] == [
            {"path": "legacy.py", "module": "legacy", "total_complexity": 3}
        ]

    def test_the_report_says_what_was_measured(self, gold):
        payload = report(gold)
        assert list(payload)[:4] == ["schema_version", "rlens_version", "generated_at", "root"]
        assert payload["schema_version"] == 1
        assert payload["head_commit"] == git(gold, "rev-parse", "HEAD")
        assert payload["days"] == 365
        assert payload["window_start"] == "2025-06-30T12:00:00+00:00"
        assert payload["window_end"] == "2026-06-30T12:00:00+00:00"
        assert payload["commits_in_window"] == 5
        assert payload["shallow_clone"] is False
        assert payload["history_complete"] is True
        assert payload["exact_renames_only"] is False
        assert payload["files_scanned"] == 5
        assert payload["uncommitted_files"] == payload["files_not_in_head"] == []
        assert payload["skipped_files"] == []

    def test_a_shorter_window(self, gold):
        # 181 gün: 2025-12-31 12:00'dan beri; 4, 5 ve 6 numaralı commit'ler.
        payload = report(gold, "--days", "181")
        assert rows(payload) == [
            (1, "billing.py", 1, 4, 4),
            (2, "tools.py", 2, 2, 4),
            (3, "names.py", 1, 1, 1),
        ]
        assert dormant(gold, "--days", "1") == ["billing.py", "legacy.py", "tools.py"]

    def test_a_window_longer_than_the_calendar(self, gold):
        assert report(gold, "--days", "99999999")["commits_in_window"] == 6

    def test_equal_scores_go_by_complexity_then_path(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"b.py": HELPERS, "a.py": HELPERS, "c.py": BILLING})
        commit(root, edit=["a.py", "b.py"])
        # a ve b: 2 x 2 = 4; c: 1 x 4 = 4.
        assert [item["path"] for item in report(root)["hotspots"]] == ["c.py", "a.py", "b.py"]

    def test_complexity_is_the_value_scan_reports(self, gold):
        scanned = scan_project(gold, load_config(search_from=gold)).modules
        expected = {m.path: (m.module, m.total_complexity) for m in scanned}
        for item in report(gold)["hotspots"]:
            assert (item["module"], item["total_complexity"]) == expected[item["path"]]

    def test_the_same_commit_gives_the_same_result(self, gold):
        first, second = report(gold), report(gold)
        first.pop("generated_at"), second.pop("generated_at")
        assert first == second

    def test_nothing_is_written_and_the_repository_is_untouched(self, gold):
        index = (gold / ".git" / "index").read_bytes()
        before = sorted(p.name for p in gold.iterdir())
        assert run(gold).exit_code == 0
        assert sorted(p.name for p in gold.iterdir()) == before
        assert (gold / ".git" / "index").read_bytes() == index


class TestTable:
    def test_rows_and_the_reading_note(self, gold):
        result = run(gold)
        assert result.exit_code == 0, result.output
        cells = [
            tuple(cell.strip() for cell in line.strip("│| ").split("│"))
            for line in result.output.splitlines()
            if ".py" in line and "│" in line
        ]
        assert cells == [tuple(str(value) for value in row) for row in GOLD]
        # Terminal genişliği satırları başka yerden sarabilir.
        output = squash_lines(result.output)
        assert "a place to look first, not proof of bad code" in output
        assert "Dormant:" in output and "legacy.py (complexity 3)" in output
        assert "2025-06-30 to 2026-06-30" in output

    def test_top_cuts_the_table_but_not_the_json(self, gold):
        shown = run(gold, "--top", "1").output
        assert "billing.py" in shown and "tools.py" not in shown
        assert "2 more files changed" in squash_lines(shown)
        assert "1 more file changed" in squash_lines(run(gold, "-n", "2").output)
        assert "more file" not in run(gold, "-n", "3").output
        assert len(report(gold, "--top", "1")["hotspots"]) == 3

    @pytest.mark.parametrize("option", ["--top", "--days"])
    def test_zero_is_a_usage_error(self, gold, option):
        assert run(gold, option, "0").exit_code == 2

    def test_unknown_format(self, gold):
        result = run(gold, "--format", "xml")
        assert result.exit_code == 1
        assert "supports --format table or json" in squash_lines(result.output)

    def test_singular(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": HELPERS})
        output = squash_lines(run(root, "--days", "1").output)
        assert "1 file scanned, 1 commit in the last day (" in output

    def test_plural(self, gold):
        output = squash_lines(run(gold).output)
        assert "5 files scanned, 5 commits in the last 365 days" in output

    def test_dormant_shows_five_and_counts_the_rest(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, "2020-01-01T00:00:00+00:00", write={f"d{i}.py": HELPERS for i in range(7)})
        commit(root)
        output = squash_lines(run(root).output)
        assert "d4.py" in output and "d5.py" not in output
        assert "and 2 more" in output
        assert "No scanned file changed" in output
        assert len(dormant(root)) == 7

    def test_no_dormant_section_without_dormant_files(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": HELPERS})
        assert "Dormant:" not in squash_lines(run(root).output)

    def test_square_brackets_in_a_path_survive(self, tmp_path):
        root = init(tmp_path / "r")
        old = {"[bold]/old[red].py": HELPERS}
        commit(root, "2020-01-01T00:00:00+00:00", write=old)
        commit(root, write={"[red]/new[bold].py": HELPERS})
        output = run(root).output
        assert "[red]/new[bold].py" in output
        assert "[bold]/old[red].py" in output

    def test_no_model_or_threshold_words(self, gold):
        output = run(gold).output.lower()
        assert not [word for word in ("warn", "critical", "violation") if word in output]


def squash_lines(text: str) -> str:
    return " ".join(text.split())


class TestRenames:
    def test_two_steps(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING})
        commit(root, move={"a.py": "b.py"})
        commit(root, edit=["b.py"])
        commit(root, move={"b.py": "pkg/c.py"})
        assert changes(root) == {"pkg/c.py": 4}

    def test_a_reused_name_starts_its_own_count(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING})
        commit(root, edit=["a.py"])
        commit(root, move={"a.py": "b.py"})
        commit(root, write={"a.py": LEGACY})
        # b: açılış, düzenleme, taşınma. Yeni a: yalnızca kendi açılışı.
        assert changes(root) == {"b.py": 3, "a.py": 1}

    def test_two_files_swap_names(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING, "b.py": LEGACY})
        commit(root, edit=["a.py"])
        commit(root, move={"a.py": "t.py"})
        commit(root, move={"b.py": "a.py"})
        commit(root, move={"t.py": "b.py"})
        # Bugünkü b eski a: açılış, düzenleme, iki taşınma. Bugünkü a: açılış, taşınma.
        assert changes(root) == {"b.py": 4, "a.py": 2}

    def test_a_move_with_an_edit_counts_once(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, "2020-01-01T00:00:00+00:00", write={"a.py": BILLING})
        commit(root, move={"a.py": "b.py"}, edit=["b.py"])
        assert changes(root) == {"b.py": 1}

    def test_a_parallel_branch_still_using_the_old_name(self, tmp_path):
        """Eski ada yapılan değişiklik, adı başka dalda değişen dosyaya yazılır."""
        for number, (rename_day, edit_day) in enumerate([("01", "02"), ("02", "01")]):
            root = init(tmp_path / f"r{number}")
            commit(root, "2026-01-01T00:00:00+00:00", write={"a.py": BILLING})
            git(root, "switch", "-q", "-c", "side")
            commit(root, f"2026-02-{edit_day}T00:00:00+00:00", edit=["a.py"])
            git(root, "switch", "-q", "main")
            commit(root, f"2026-02-{rename_day}T00:00:00+00:00", move={"a.py": "b.py"})
            git(root, "merge", "-q", "--no-ff", "-m", "merge", "side")
            assert changes(root) == {"b.py": 3}

    def test_a_rename_that_never_reached_head(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, "2026-01-01T00:00:00+00:00", write={"a.py": BILLING})
        git(root, "switch", "-q", "-c", "side")
        commit(root, "2026-02-01T00:00:00+00:00", move={"a.py": "b.py"})
        git(root, "switch", "-q", "main")
        commit(root, "2026-02-02T00:00:00+00:00", edit=["a.py"])
        git(root, "merge", "-q", "-s", "ours", "-m", "merge", "side")
        assert changes(root) == {"a.py": 2}

    def test_a_file_moved_in_from_outside_the_scanned_directory(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"old/a.py": BILLING})
        commit(root, move={"old/a.py": "new/a.py"})
        assert changes(root / "new") == {"a.py": 2}

    def test_deleted_and_created_again_is_one_file(self):
        log = [
            ("3", [Change("A", "a.py")]),
            ("2", [Change("D", "a.py")]),
            ("1", [Change("A", "a.py")]),
        ]
        assert attribute_changes(log, {"a.py"}) == {"a.py": 3}


class TestDeletedThenCreatedAndMoved:
    """Silinen dosya, adın sonraki ilk kullanımıyla aynıdır."""

    def test_the_count_before_the_deletion_is_kept(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING})
        commit(root, edit=["a.py"])
        commit(root, edit=["a.py"])
        commit(root, delete=["a.py"])
        commit(root, write={"a.py": HELPERS})
        commit(root, move={"a.py": "b.py"})
        assert changes(root) == {"b.py": 6}

    def test_not_the_file_that_has_the_name_today(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING})
        commit(root, delete=["a.py"])
        commit(root, write={"a.py": HELPERS})
        commit(root, move={"a.py": "b.py"})
        commit(root, write={"a.py": BILLING})
        assert changes(root) == {"b.py": 4, "a.py": 1}

    def test_a_file_that_moved_away_was_not_deleted(self, tmp_path):
        """a.py taşındı, yeni adıyla silindi: sonradan açılan a.py ayrı dosyadır."""
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING})
        commit(root, move={"a.py": "b.py"})
        commit(root, write={"a.py": HELPERS})
        commit(root, delete=["b.py"])
        assert changes(root) == {"a.py": 1}

    def test_a_parallel_branch_leaves_the_simple_rule(self, tmp_path):
        """Sırayı dallar belirsizleştirir: silinmeden önceki 2 değişiklik sayılmaz."""
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING, "b.py": LEGACY})
        git(root, "switch", "-q", "-c", "side")
        commit(root, delete=["a.py"])
        commit(root, write={"a.py": HELPERS})
        git(root, "switch", "-q", "main")
        commit(root, edit=["b.py"])
        git(root, "merge", "-q", "-m", "merge", "side")
        commit(root, move={"a.py": "c.py"})
        assert changes(root) == {"b.py": 2, "c.py": 2}

    def test_links_that_form_a_ring_end(self):
        """Birleştirme eski adı açmadan geri getirmiş: a.py iki kez aynı addan taşınıyor."""
        moved = [Change("R", "a.py", "x.py")]
        log = [("4", [Change("D", "a.py")]), ("3", moved), ("2", [Change("D", "a.py")])]
        log += [("1", moved), ("0", [Change("A", "x.py")])]
        assert attribute_changes(log, {"b.py"}) == {"b.py": 0}
        log.insert(0, ("5", [Change("A", "a.py")]))
        assert attribute_changes(log, {"a.py"}) == {"a.py": 6}


@pytest.fixture
def crowded(tmp_path, monkeypatch):
    """İki dosya bir commit'te taşınıp düzenleniyor; sınır 1 olunca 2 x 2 taranmaz."""
    monkeypatch.setattr(churn, "RENAME_LIMIT", 1)
    root = init(tmp_path / "r")
    commit(root, write={"a.py": BILLING, "b.py": HELPERS})
    # Dosya adları da değişiyor: git aynı adlıları sınırdan önce eşleştiriyor.
    commit(root, move={"a.py": "c.py", "b.py": "d.py"}, edit=["c.py", "d.py"])
    return root


class TestRenameLimit:
    def test_the_output_says_so(self, crowded):
        payload = report(crowded)
        assert payload["rename_limit_exceeded"] is True
        assert payload["exact_renames_only"] is False
        assert {i["path"]: i["changes"] for i in payload["hotspots"]} == {"c.py": 1, "d.py": 1}
        assert "git's rename limit" in squash_lines(run(crowded).output)
        assert "git's rename limit" in squash_lines(run(crowded, "--format", "json").stderr)

    def test_within_the_limit(self, crowded, monkeypatch):
        monkeypatch.setattr(churn, "RENAME_LIMIT", 2)
        payload = report(crowded)
        assert payload["rename_limit_exceeded"] is False
        assert changes(crowded) == {"c.py": 2, "d.py": 2}
        assert "rename limit" not in squash_lines(run(crowded).output)

    def test_the_sentence_may_be_translated(self, crowded, monkeypatch):
        """Git'in cümlesi çevrilir; tanınan yalnızca içindeki ayar adıdır."""
        plain = churn.git

        def translated(*args, **options):
            done = plain(*args, **options)
            done.stderr = done.stderr and "Warnung: Variable diff.renameLimit auf 2 setzen."
            return done

        monkeypatch.setattr(churn, "git", translated)
        assert report(crowded)["rename_limit_exceeded"] is True


class TestHistory:
    def test_a_deleted_file_is_not_listed(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": HELPERS, "gone.py": BILLING})
        commit(root, delete=["gone.py"])
        assert changes(root) == {"a.py": 1}
        assert dormant(root) == []

    def test_merge_commits_are_not_counted(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": BILLING, "b.py": HELPERS})
        git(root, "switch", "-q", "-c", "side")
        commit(root, edit=["a.py"])
        git(root, "switch", "-q", "main")
        commit(root, edit=["b.py"])
        git(root, "merge", "-q", "--no-ff", "-m", "merge", "side")
        payload = report(root)
        assert {i["path"]: i["changes"] for i in payload["hotspots"]} == {"a.py": 2, "b.py": 2}
        assert payload["commits_in_window"] == 3

    def test_an_old_date_in_the_middle_does_not_stop_the_count(self, tmp_path):
        """`git log --since` ilk eski tarihte durabilir; tarihler sıralı olmayabilir."""
        root = init(tmp_path / "r")
        commit(root, "2026-05-01T00:00:00+00:00", write={"a.py": HELPERS})
        for _ in range(8):
            commit(root, "2019-01-01T00:00:00+00:00", edit=["a.py"])
        commit(root, HEAD_DATE, edit=["a.py"])
        assert changes(root) == {"a.py": 2}

    def test_an_ancestor_dated_after_head_is_counted(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, "2026-08-01T00:00:00+00:00", write={"a.py": HELPERS})
        commit(root, HEAD_DATE, edit=["a.py"])
        assert changes(root) == {"a.py": 2}

    def test_window_bounds(self):
        assert in_window(100, start=100)
        assert not in_window(99, start=100)

    def test_other_branches_do_not_count(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"a.py": HELPERS})
        git(root, "switch", "-q", "-c", "other")
        commit(root, edit=["a.py"])
        git(root, "switch", "-q", "main")
        assert changes(root) == {"a.py": 1}


class TestScope:
    def test_config_decides_the_files_as_in_scan(self, gold):
        (gold / "rlens.yaml").write_text("scan:\n  exclude: ['billing.py']\n", encoding="utf-8")
        assert list(changes(gold)) == ["tools.py", "names.py"]
        other = gold.parent / "other.yaml"
        other.write_text("scan:\n  include: ['billing.py']\n", encoding="utf-8")
        assert list(changes(gold, "--config", other)) == ["billing.py"]

    def test_the_missing_config_note(self, gold):
        assert "No rlens.yaml found" in squash_lines(run(gold).output)
        result = run(gold, "--format", "json")
        assert "No rlens.yaml found" in squash_lines(result.stderr)

    def test_a_subdirectory_of_a_monorepo(self, tmp_path):
        root = init(tmp_path / "mono")
        commit(root, write={"one/app/m.py": BILLING, "two/app/m.py": HELPERS})
        commit(root, edit=["two/app/m.py"])
        assert changes(root / "one") == {"app/m.py": 1}
        assert changes(root / "two" / "app") == {"m.py": 2}
        assert changes(root) == {"one/app/m.py": 1, "two/app/m.py": 2}

    def test_spaces_and_non_ascii(self, tmp_path):
        root = init(tmp_path / "çalışma alanı")
        name = "ödeme modülü/fatura işi.py"
        commit(root, write={name: BILLING})
        commit(root, move={name: "yeni ad/ığdır.py"})
        assert changes(root) == {"yeni ad/ığdır.py": 2}
        assert changes(root / "yeni ad") == {"ığdır.py": 2}

    def test_inside_a_linked_worktree(self, gold, tmp_path):
        linked = tmp_path / "linked"
        git(gold, "worktree", "add", "-q", "--detach", str(linked), "HEAD~1")
        # 5 numaralı commit; pencere onun tarihinden (2026-03-01) geriye, 1'i de kapsar.
        assert changes(linked) == {
            "billing.py": 4,
            "tools.py": 4,
            "names.py": 1,
            "legacy.py": 1,
            "flat.py": 1,
        }

    def test_a_file_that_cannot_be_parsed_is_listed_as_skipped(self, gold):
        commit(gold, write={"broken.py": "def f(\n"})
        assert [item["path"] for item in report(gold)["skipped_files"]] == ["broken.py"]
        assert "1 file skipped" in squash_lines(run(gold).output)


class TestWorkingTree:
    def test_new_and_edited_files_are_not_dormant(self, gold):
        (gold / "fresh.py").write_text(BILLING, encoding="utf-8")
        (gold / "legacy.py").write_text(LEGACY + LEGACY, encoding="utf-8")
        payload = report(gold)
        assert payload["files_not_in_head"] == ["fresh.py"]
        assert payload["uncommitted_files"] == ["legacy.py"]
        assert payload["dormant"] == []
        assert rows(payload) == GOLD
        output = squash_lines(run(gold).output)
        assert "1 scanned file has uncommitted changes" in output
        assert "1 scanned file is not in the last commit" in output

    def test_staged_changes_count_as_uncommitted(self, gold):
        (gold / "billing.py").write_text(BILLING + LEGACY, encoding="utf-8")
        (gold / "fresh.py").write_text(BILLING, encoding="utf-8")
        git(gold, "add", "-A")
        payload = report(gold)
        assert payload["uncommitted_files"] == ["billing.py"]
        assert payload["files_not_in_head"] == ["fresh.py"]
        # Karmaşıklık çalışma ağacından: 4 + 2.
        assert payload["hotspots"][0]["total_complexity"] == 6

    def test_only_scanned_files_are_mentioned(self, tmp_path):
        root = init(tmp_path / "r")
        commit(root, write={"one/a.py": HELPERS, "two/b.py": HELPERS})
        (root / "two" / "b.py").write_text(LEGACY, encoding="utf-8")
        assert report(root / "one")["uncommitted_files"] == []


HOSTILE = """
[core]
	quotePath = true
[color]
	ui = always
[diff]
	renames = false
	renameLimit = 1
	relative = true
	noprefix = true
[log]
	showSignature = true
	showRoot = false
	date = relative
	follow = true
[status]
	relativePaths = true
"""


class TestUserSettings:
    def test_git_settings_do_not_change_the_result(self, gold, plain_git):
        commit(gold, move={"names.py": "pkg/isimler ş.py"})
        before = report(gold)
        plain_git.write_text(plain_git.read_text(encoding="utf-8") + HOSTILE, encoding="utf-8")
        after = report(gold)
        before.pop("generated_at"), after.pop("generated_at")
        assert after == before
        assert {"tools.py", "pkg/isimler ş.py"} <= {item["path"] for item in after["hotspots"]}


def clone(source: Path, target: Path, *options: str) -> Path:
    git(source.parent, "clone", "-q", *options, source.as_uri(), str(target))
    return target


class TestIncompleteHistory:
    def test_shallow_inside_the_window_warns(self, gold, tmp_path):
        shallow = clone(gold, tmp_path / "shallow", "--depth", "2")
        payload = report(shallow)
        assert payload["shallow_clone"] is True
        assert payload["history_complete"] is False
        # Sınır commit'inin ebeveyni yok: bütün dosyaları eklemiş görünürdü, sayılmaz.
        assert rows(payload) == [(1, "names.py", 1, 1, 1)]
        output = squash_lines(run(shallow).output)
        assert "git fetch --unshallow" in output
        assert "unchanged only because" in output
        assert "git fetch --unshallow" in squash_lines(run(shallow, "--format", "json").stderr)

    def test_shallow_before_the_window_is_complete(self, gold, tmp_path):
        # Sınır 5 numaralı commit; 60 günlük pencereden eski.
        shallow = clone(gold, tmp_path / "shallow", "--depth", "2")
        payload = report(shallow, "--days", "60")
        assert payload["shallow_clone"] is True
        assert payload["history_complete"] is True
        assert "unshallow" not in run(shallow, "--days", "60").output

    def test_a_partial_clone_is_read_without_the_network(self, gold, tmp_path):
        """Benzerlik için eksik içerik gerekir; indirilmez, birebir taşımalar izlenir."""
        git(gold, "config", "uploadpack.allowFilter", "true")
        commit(gold, "2026-06-30T12:00:00+00:00", move={"tools.py": "kit.py"}, edit=["kit.py"])
        commit(gold, edit=["kit.py"])
        partial = clone(gold, tmp_path / "partial", "--filter=blob:none")
        missing = ("rev-list", "--objects", "--all", "--missing=print")
        before = git(partial, *missing)
        assert "\n?" in before
        payload = report(partial)
        assert git(partial, *missing) == before
        assert payload["exact_renames_only"] is True
        assert payload["hotspots"][0]["path"] == "billing.py"
        assert "partial clone" in squash_lines(run(partial).output)


class TestErrors:
    def test_not_a_repository(self, tmp_path, monkeypatch):
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        project = tmp_path / "plain"
        project.mkdir()
        (project / "a.py").write_text(HELPERS, encoding="utf-8")
        result = run(project)
        output = squash_lines(result.output)
        assert result.exit_code == 1
        assert "not inside a git repository" in output
        assert "apply" not in output
        assert "plain" in squash(result.output)

    def test_git_is_not_installed(self, gold, monkeypatch):
        monkeypatch.setenv("PATH", "")
        result = run(gold)
        assert result.exit_code == 1
        assert "`git` was not found" in squash_lines(result.output)

    def test_no_commits(self, tmp_path):
        root = init(tmp_path / "r")
        (root / "a.py").write_text(HELPERS, encoding="utf-8")
        result = run(root)
        assert result.exit_code == 1
        assert "has no commits yet" in squash_lines(result.output)

    @pytest.mark.parametrize("kind", ["none", "pattern", "broken"])
    def test_nothing_measured_says_why_and_exits_zero(self, tmp_path, kind):
        root = init(tmp_path / "r")
        files = {"none": {"a.txt": "x"}, "pattern": {"a.py": FLAT}, "broken": {"a.py": "def f(\n"}}
        commit(root, write=files[kind])
        if kind == "pattern":
            (root / "rlens.yaml").write_text("scan:\n  include: ['src/']\n", encoding="utf-8")
        expected = {
            "none": "No Python files found under",
            "pattern": "none is selected by scan.include (src/)",
            "broken": "None of the files found could be parsed.",
        }[kind]
        shown = run(root)
        assert shown.exit_code == 0
        assert squash(expected) in squash(shown.output)
        assert "No scanned file changed" not in shown.output
        machine = run(root, "--format", "json")
        assert json.loads(machine.stdout)["files_scanned"] == 0
        assert squash(expected) in squash(machine.stderr)

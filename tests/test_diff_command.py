"""`rlens diff` ve baseline/ratchet (v2.4 Aşama 5, `docs/02` §8).

Gerçek bir git deposu, iki commit. İkinci commit bir Extract Method yapar ve
yeni bir bulgu ekler (yedi parametreli fonksiyon: `too_many_params` kokusu ve
PARAMS eşik aşımı). Sabitlenenler:

* Kullanıcının ağacı ve HEAD'i değişmez; geçici worktree'ler kalmaz.
* Ratchet: kabul edilmiş bulgular (baseline, yoksa base tarafı) CI'ı kırmaz;
  yalnızca yeni olanlar kırar.
* LLM yok.
"""

from __future__ import annotations

import json
import shutil

import pytest
from apply_support import SHOP, git, make_repo
from typer.testing import CliRunner

from rlens.apply.worktree import ApplyError
from rlens.cli import app
from rlens.config import load_config
from rlens.diff.baseline import BASELINE_FILE, findings, write_baseline
from rlens.diff.compare import moved_findings, run_diff
from rlens.diff.git_refs import parse_range
from rlens.diff.pr_comment import pr_comment

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
runner = CliRunner()

SECOND = (
    SHOP.replace(
        """    def label(self):
        return "pricing"
""",
        """    def label(self):
        return self._name()

    def _name(self):
        return "pricing"
""",
    )
    + """

def ship(a, b, c, d, e, f, g):
    return a
"""
)


@pytest.fixture
def repo(tmp_path):
    root = make_repo(tmp_path)
    git(root, "tag", "v1")
    (root / "app" / "shop.py").write_text(SECOND, encoding="utf-8")
    git(root, "commit", "-qam", "second")
    return root


def diff(repo, spec="v1..HEAD", baseline=None):
    base, head = parse_range(spec)
    return run_diff(repo, base, head, load_config(search_from=repo), baseline=baseline)


class TestRange:
    def test_forms(self):
        assert parse_range("origin/main..HEAD") == ("origin/main", "HEAD")
        assert parse_range("v1..") == ("v1", "HEAD")

    def test_a_single_ref_is_refused(self):
        with pytest.raises(ApplyError, match="base..head"):
            parse_range("main")


class TestDiff:
    def test_metric_and_finding_deltas(self, repo):
        result = diff(repo)
        statuses = {e.qualified_name: e.status for e in result.delta.entities}
        assert statuses["app.shop:ship"] == "added"
        assert "smell too_many_params @ app.shop:ship" in result.new_findings
        assert "threshold app.shop:ship PARAMS" in result.new_findings
        assert result.accepted_from == "base"

    def test_refactorings_between_refs(self, repo):
        kinds = [(r.kind, r.target) for r in diff(repo).refactorings]
        assert ("extract_method", "Pricing._name") in kinds

    def test_the_user_tree_is_untouched_and_no_worktree_is_left(self, repo):
        head = git(repo, "rev-parse", "HEAD")
        diff(repo)
        assert git(repo, "rev-parse", "HEAD") == head
        assert git(repo, "status", "--porcelain") == ""
        assert len(git(repo, "worktree", "list").splitlines()) == 1

    def test_an_unknown_ref_is_an_error(self, repo):
        with pytest.raises(ApplyError, match="nope"):
            diff(repo, "nope..HEAD")


class TestRatchet:
    def test_a_baseline_accepts_existing_findings(self, repo):
        config = load_config(search_from=repo)
        from rlens.analysis.scanner import scan_project

        current = findings(scan_project(repo, config).to_dict(), config)
        path = write_baseline(repo, current)
        assert path.name == BASELINE_FILE
        result = diff(repo, baseline=path)
        assert result.accepted_from == "baseline"
        assert result.new_findings == []

    def test_a_fixed_finding_is_reported(self, repo):
        result = diff(repo, "HEAD..v1")
        assert "smell too_many_params @ app.shop:ship" in result.fixed_findings
        assert result.new_findings == []


class TestDeferredCycle:
    """Import'u fonksiyona taşımak döngüyü çözmez (K21 Karar 3)."""

    @pytest.fixture
    def repo(self, tmp_path):
        root = make_repo(tmp_path)
        config = root / "rlens.yaml"
        text = config.read_text(encoding="utf-8") if config.exists() else ""
        if "arch:" not in text:
            config.write_text(text + "\narch:\n  enabled: true\n", encoding="utf-8")
        (root / "app" / "one.py").write_text("from app import two\n", encoding="utf-8")
        (root / "app" / "two.py").write_text("from app import one\n", encoding="utf-8")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "cycle")
        git(root, "tag", "v1")
        (root / "app" / "two.py").write_text(
            "def f():\n    from app import one\n    return one\n", encoding="utf-8"
        )
        git(root, "commit", "-qam", "defer")
        return root

    def test_it_is_not_a_fixed_finding(self, repo):
        result = diff(repo)
        assert result.deferred_findings == ["violation LV-CYCLE app.one ↔ app.two"]
        assert not [f for f in result.fixed_findings if "LV-CYCLE" in f]
        assert result.to_dict()["deferred_findings"] == result.deferred_findings
        comment = pr_comment(result)
        assert "### Deferred, not resolved (1)" in comment
        assert "Resolved findings" not in comment

    def test_the_table_says_so(self, repo):
        output = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(repo)]).output
        assert "~ violation LV-CYCLE app.one ↔ app.two (deferred, not resolved)" in output


def branches(indent: str, count: int = 12) -> str:
    return "".join(f"{indent}if x == {i}:\n{indent}    return {i}\n" for i in range(count))


class TestComplexityMovedIntoNestedFunctions:
    """Dalları iç fonksiyona taşımak bulguyu kaldırır ama karmaşıklığı azaltmaz (K22)."""

    MOVED = ["threshold app.big:moved CC", "threshold app.big:Big.moved CC"]
    REDUCED = "threshold app.big:reduced CC"
    NOTE = "complexity moved into nested functions, not reduced"

    @pytest.fixture
    def repo(self, tmp_path):
        root = make_repo(tmp_path)
        big = root / "app" / "big.py"
        big.write_text(
            f"def moved(x):\n{branches('    ')}\n\ndef reduced(x):\n{branches('    ')}\n\n"
            f"class Big:\n    def moved(self, x):\n{branches('        ')}",
            encoding="utf-8",
        )
        git(root, "add", "-A")
        git(root, "commit", "-qm", "big")
        git(root, "tag", "v1")
        big.write_text(
            f"def moved(x):\n    def inner():\n{branches('        ')}\n    return inner()\n\n\n"
            f"def reduced(x):\n{branches('    ', 2)}\n\n"
            "class Big:\n    def moved(self, x):\n        def inner():\n"
            f"{branches('            ')}\n        return inner()\n",
            encoding="utf-8",
        )
        git(root, "commit", "-qam", "move")
        return root

    def test_it_stays_resolved_and_is_marked(self, repo):
        result = diff(repo)
        assert set(result.fixed_findings) == {*self.MOVED, self.REDUCED}
        assert set(result.moved_findings) == set(self.MOVED)
        assert result.to_dict()["moved_findings"] == result.moved_findings

    def test_the_ratchet_is_unchanged(self, repo):
        assert diff(repo).new_findings == []
        arguments = ["diff", "v1..HEAD", "--path", str(repo), "--fail-on", "new-violation"]
        assert runner.invoke(app, arguments).exit_code == 0

    def test_the_comment_and_the_table_say_so(self, repo):
        comment = pr_comment(diff(repo))
        assert "### Resolved findings (3)" in comment
        for item in self.MOVED:
            assert f"- `{item}` — {self.NOTE}" in comment
        assert f"- `{self.REDUCED}`\n" in comment

        output = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(repo)]).output
        flat = " ".join(output.split())
        for item in self.MOVED:
            assert f"~ {item} ({self.NOTE})" in flat
        assert f"- {self.REDUCED}" in flat

    def test_long_method_follows_its_cc_finding(self, repo):
        """CC bulgusu duruyorsa `long_method` kısalma yüzünden kalkmıştır: not yok."""
        delta = diff(repo).delta
        smell, cc = "smell long_method @ app.big:moved", self.MOVED[0]
        assert moved_findings({smell, cc}, delta) == sorted([smell, cc])
        assert moved_findings({smell}, delta) == []


class TestPrComment:
    def test_lists_what_a_reviewer_needs(self, repo):
        text = pr_comment(diff(repo))
        assert text.startswith("## RefactorLens")
        assert "New findings (2)" in text
        assert "`threshold app.shop:ship PARAMS`" in text
        assert "extract_method Pricing.label → Pricing._name" in text
        assert "behaviour tests" in text


class TestCli:
    def test_json(self, repo):
        result = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(repo), "--format", "json"])
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["accepted_from"] == "base"
        assert len(payload["new_findings"]) == 2

    def test_table_markers_are_rendered_not_printed_as_markup(self, repo):
        """`markup=False` yüzünden satırlar `[yellow]+[/] smell ...` basılıyordu."""
        added = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(repo)])
        assert added.exit_code == 0, added.output
        assert "  + smell too_many_params @ app.shop:ship" in added.stdout.splitlines()
        fixed = runner.invoke(app, ["diff", "HEAD..v1", "--path", str(repo)])
        assert fixed.exit_code == 0, fixed.output
        assert "  - smell too_many_params @ app.shop:ship" in fixed.stdout.splitlines()
        for output in (added.output, fixed.output):
            assert "[yellow]" not in output
            assert "[green]" not in output
            assert "[/]" not in output

    def test_brackets_in_a_finding_survive_the_table(self, repo, monkeypatch):
        """İşaret renklendirilirken bulgu metni biçim etiketi sayılmamalı."""

        def with_brackets(*args, **kwargs):
            result = run_diff(*args, **kwargs)
            result.new_findings[:] = ["smell x @ app[key]"]
            result.fixed_findings[:] = ["smell y @ app[red]"]
            return result

        monkeypatch.setattr("rlens.cli.run_diff", with_brackets)
        result = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(repo)])
        assert result.exit_code == 0, result.output
        lines = result.stdout.splitlines()
        assert "  + smell x @ app[key]" in lines
        assert "  - smell y @ app[red]" in lines

    def test_fail_on_new_violation(self, repo):
        args = ["diff", "v1..HEAD", "--path", str(repo), "--fail-on", "new-violation"]
        assert runner.invoke(app, args).exit_code == 1
        assert runner.invoke(app, [*args[:4], "--fail-on", "none"]).exit_code == 0

    def test_baseline_update_then_the_ratchet_passes(self, repo):
        result = runner.invoke(app, ["baseline", "update", str(repo)])
        assert result.exit_code == 0, result.output
        payload = json.loads((repo / BASELINE_FILE).read_text(encoding="utf-8"))
        assert payload["schema_version"] == 1
        args = ["diff", "v1..HEAD", "--path", str(repo), "--fail-on", "new-violation"]
        assert runner.invoke(app, args).exit_code == 0

    def test_pr_comment_format(self, repo):
        result = runner.invoke(
            app, ["diff", "v1..HEAD", "--path", str(repo), "--format", "pr-comment"]
        )
        assert result.exit_code == 0, result.output
        assert result.stdout.startswith("## RefactorLens")

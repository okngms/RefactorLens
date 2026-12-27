"""Adı değişen ya da taşınan kodun bulgusu yeni sayılmaz (K24).

Kapı sessizce gevşememeli: eşleşme kesin değilse bulgu yeni kalır. Her örnek
gerçek bir depoda iki commit'tir.
"""

from __future__ import annotations

import json
import shutil

import pytest
from apply_support import git, make_repo
from typer.testing import CliRunner

from rlens.cli import app
from rlens.config import load_config
from rlens.diff.baseline import BASELINE_FILE, findings, write_baseline
from rlens.diff.compare import run_diff
from rlens.diff.moves import former_finding
from rlens.diff.pr_comment import pr_comment

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
runner = CliRunner()


def branchy(name: str, *, count: int = 12, text: str = "value", indent: str = "") -> str:
    """CC eşiğini aşan fonksiyon; `text` gövdeyi başkalarından ayırır."""
    first = "self, x" if indent else "x"
    lines = [f"def {name}({first}):"]
    for i in range(count):
        lines += [f"    if x == {i}:", f"        return '{text} {i}'"]
    return "".join(f"{indent}{line}\n" for line in lines) + "\n\n"


def in_class(name: str, *methods: str) -> str:
    return f"class {name}:\n" + "".join(methods)


def method(name: str, **options) -> str:
    return branchy(name, indent="    ", **options)


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)


def commit(repo, files: dict[str, str | None], tag: str | None = None) -> None:
    for name, text in files.items():
        path = repo / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "change")
    if tag:
        git(repo, "tag", tag)


def compare(repo, before: dict, after: dict, *, baseline=None):
    commit(repo, before, "v1")
    commit(repo, after)
    return run_diff(repo, "v1", "HEAD", load_config(search_from=repo), baseline=baseline)


def moved(result) -> dict[str, str]:
    return {item.source: item.target for item in result.relocated_findings}


def cc(subject: str) -> str:
    return f"threshold {subject} CC"


class TestMovedCode:
    @pytest.mark.parametrize(
        ("before", "after", "old", "new"),
        [
            pytest.param(
                {"app/m.py": branchy("parse")},
                {"app/m.py": branchy("_parse")},
                "app.m:parse",
                "app.m:_parse",
                id="function-renamed",
            ),
            pytest.param(
                {"app/m.py": in_class("C", method("run"))},
                {"app/m.py": in_class("C", method("_run"))},
                "app.m:C.run",
                "app.m:C._run",
                id="method-renamed",
            ),
            pytest.param(
                {"app/m.py": in_class("C", method("run"))},
                {"app/m.py": in_class("D", method("run"))},
                "app.m:C.run",
                "app.m:D.run",
                id="class-renamed",
            ),
            pytest.param(
                {"app/m.py": branchy("parse") + "x = 1\n", "app/n.py": "y = 1\n"},
                {"app/m.py": "x = 1\n", "app/n.py": "y = 1\n" + branchy("parse")},
                "app.m:parse",
                "app.n:parse",
                id="function-moved",
            ),
            pytest.param(
                {"app/m.py": in_class("C", method("run")) + "x = 1\n"},
                {"app/m.py": branchy("run") + "x = 1\n"},
                "app.m:C.run",
                "app.m:run",
                id="method-to-function",
            ),
            pytest.param(
                {"app/m.py": branchy("parse")},
                {"app/m.py": None, "lib/deep/m.py": branchy("parse")},
                "app.m:parse",
                "lib.deep.m:parse",
                id="file-moved",
            ),
        ],
    )
    def test_the_finding_is_moved_not_new_and_not_resolved(self, repo, before, after, old, new):
        result = compare(repo, before, after)
        assert moved(result)[cc(old)] == cc(new)
        assert result.new_findings == []
        assert result.fixed_findings == []

    def test_a_small_edit_during_the_move(self, repo):
        after = branchy("_parse").replace("'value 3'", "'other'")
        result = compare(repo, {"app/m.py": branchy("parse")}, {"app/m.py": after})
        assert cc("app.m:parse") in moved(result)

    def test_a_file_with_a_non_ascii_name(self, repo):
        after = {"app/eski.py": None, "app/yeni_ö.py": branchy("parse")}
        result = compare(repo, {"app/eski.py": branchy("parse")}, after)
        assert moved(result) == {cc("app.eski:parse"): cc("app.yeni_ö:parse")}

    def test_the_users_rename_setting_does_not_matter(self, repo):
        git(repo, "config", "diff.renames", "false")
        after = {"app/m.py": None, "app/n.py": branchy("parse")}
        assert moved(compare(repo, {"app/m.py": branchy("parse")}, after))

    def test_only_the_scanned_directory_is_searched(self, repo):
        commit(repo, {"a/m.py": branchy("parse"), "b/x.py": "x = 1\n"}, "v1")
        commit(repo, {"a/m.py": "", "b/x.py": branchy("parse")})
        result = run_diff(repo / "b", "v1", "HEAD", load_config(search_from=repo))
        assert result.new_findings == [cc("x:parse")]

    def test_a_method_edited_beyond_recognition_follows_its_class(self, repo):
        """Ad aynı, sınıf eşlenmiş: taşınmamış kodda da gövdeye bakılmıyor."""
        rest = [method(f"m{i}", count=20, text=f"t{i}") for i in range(6)]
        before = in_class("C", method("run"), *rest)
        after = in_class("D", method("run", text="rewritten"), *rest)
        result = compare(repo, {"app/m.py": before}, {"app/m.py": after})
        assert moved(result)[cc("app.m:C.run")] == cc("app.m:D.run")

    def test_a_layer_violation_follows_its_file(self, repo):
        config = 'arch:\n  layers:\n    domain: ["domain"]\n    infrastructure: ["infra"]\n'
        user = "from infra import db\n\n\ndef load():\n    return db.get()\n"
        before = {"rlens.yaml": config, "infra/db.py": "def get():\n    return 1\n"}
        result = compare(
            repo,
            {**before, "domain/user.py": user},
            {"domain/user.py": None, "domain/person.py": user},
        )
        violations = {s: t for s, t in moved(result).items() if s.startswith("violation LV-DIR")}
        assert violations == {
            "violation LV-DIR domain.user → infra.db": "violation LV-DIR domain.person → infra.db"
        }
        assert result.new_findings == []


class TestStaysNew:
    """Belirsizlik ya da gerçekten yeni bulgu: kapı düşer."""

    def test_the_old_name_is_still_there(self, repo):
        after = {"app/m.py": branchy("parse") + branchy("copy")}
        result = compare(repo, {"app/m.py": branchy("parse")}, after)
        assert result.new_findings == [cc("app.m:copy")]
        assert result.relocated_findings == []

    def test_the_old_definition_is_kept_under_a_condition(self, repo):
        """Raporda görünmeyen tanım da duruyor sayılır."""
        kept = "if True:\n" + branchy("parse", indent="    ").replace("self, x", "x")
        after = {"app/m.py": kept + branchy("copy")}
        result = compare(repo, {"app/m.py": branchy("parse")}, after)
        assert result.new_findings == [cc("app.m:copy")]

    def test_the_old_file_does_not_parse_any_more(self, repo):
        after = {"app/m.py": branchy("parse") + "def broken(:\n", "app/n.py": branchy("parse")}
        result = compare(repo, {"app/m.py": branchy("parse")}, after)
        assert result.new_findings == [cc("app.n:parse")]

    def test_two_copies_replace_one(self, repo):
        after = {"app/m.py": branchy("first") + branchy("second")}
        result = compare(repo, {"app/m.py": branchy("parse")}, after)
        assert result.new_findings == [cc("app.m:first"), cc("app.m:second")]
        assert result.fixed_findings == [cc("app.m:parse")]

    def test_one_replaces_two_alike(self, repo):
        before = {"app/m.py": branchy("first") + branchy("second")}
        result = compare(repo, before, {"app/m.py": branchy("only")})
        assert result.new_findings == [cc("app.m:only")]

    def test_a_rewritten_body(self, repo):
        after = {"app/m.py": branchy("_parse", text="something else")}
        result = compare(repo, {"app/m.py": branchy("parse")}, after)
        assert result.new_findings == [cc("app.m:_parse")]

    def test_a_copy_of_a_method_that_moved_with_its_class(self, repo):
        """Eski ad bir kez kullanılır: `D.run` izledi, `D.helper` yenidir."""
        rest = [method(f"m{i}", count=20, text=f"t{i}") for i in range(6)]
        before = in_class("C", method("run"), *rest)
        after = in_class("D", method("run", text="rewritten"), method("helper"), *rest)
        result = compare(repo, {"app/m.py": before}, {"app/m.py": after})
        assert result.new_findings == [cc("app.m:D.helper")]

    def test_a_finding_the_old_code_did_not_have(self, repo):
        before = {"app/m.py": branchy("parse", count=8)}
        result = compare(repo, before, {"app/m.py": branchy("_parse", count=10)})
        assert result.new_findings == [cc("app.m:_parse")]
        assert result.former_names["app.m:_parse"] == "app.m:parse"
        assert "`CC` (CC 9→11)" in pr_comment(result)

    def test_a_finding_of_another_kind(self, repo):
        """CC önceden vardı; uzunluğu eşiği aşınca gelen `long_method` yenidir."""
        before = {"app/m.py": branchy("parse", count=17)}
        result = compare(repo, before, {"app/m.py": branchy("_parse", count=20)})
        assert cc("app.m:parse") in moved(result)
        assert result.new_findings == ["smell long_method @ app.m:_parse"]


class TestBaseline:
    def setup(self, repo, accepted):
        commit(repo, {"app/m.py": branchy("parse")}, "v1")
        path = write_baseline(repo, set(accepted))
        commit(repo, {"app/m.py": branchy("_parse")})
        return run_diff(repo, "v1", "HEAD", load_config(search_from=repo), baseline=path)

    def test_an_accepted_finding_stays_accepted(self, repo):
        result = self.setup(repo, [cc("app.m:parse")])
        assert result.new_findings == []
        assert moved(result) == {cc("app.m:parse"): cc("app.m:_parse")}

    def test_the_comment_and_the_table_ask_for_an_update(self, repo):
        result = self.setup(repo, [cc("app.m:parse")])
        assert "`rlens baseline update` in this change" in pr_comment(result)
        output = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(repo)]).output
        assert "run `rlens baseline update` in this change" in " ".join(output.split())

    def test_a_finding_nobody_accepted_is_not_accepted_by_renaming(self, repo):
        result = self.setup(repo, [])
        assert result.new_findings == [cc("app.m:_parse")]
        assert result.relocated_findings == []
        assert result.fixed_findings == []

    def test_an_entry_the_base_no_longer_has(self, repo):
        """Baseline'da duran ama base'de çözülmüş bulgu yeni adla geri gelemez."""
        commit(repo, {"app/m.py": branchy("parse", count=8)}, "v1")
        path = write_baseline(repo, {cc("app.m:parse")})
        commit(repo, {"app/m.py": branchy("_parse", count=10)})
        result = run_diff(repo, "v1", "HEAD", load_config(search_from=repo), baseline=path)
        assert result.new_findings == [cc("app.m:_parse")]

    def test_a_baseline_written_before_still_reads(self, repo):
        payload = {"schema_version": 1, "accepted": [cc("app.m:parse")]}
        path = repo / BASELINE_FILE
        commit(repo, {"app/m.py": branchy("parse")}, "v1")
        path.write_text(json.dumps(payload), encoding="utf-8")
        assert findings({"modules": []}, load_config(search_from=repo)) == set()
        args = ["diff", "v1..HEAD", "--path", str(repo), "--fail-on", "new-violation"]
        assert runner.invoke(app, args).exit_code == 0


class TestOutput:
    @pytest.fixture
    def renamed(self, repo):
        commit(repo, {"app/m.py": branchy("parse")}, "v1")
        commit(repo, {"app/m.py": branchy("_parse")})
        return repo

    def test_the_gate_passes(self, renamed):
        args = ["diff", "v1..HEAD", "--path", str(renamed), "--fail-on", "new-violation"]
        assert runner.invoke(app, args).exit_code == 0

    def test_json(self, renamed):
        args = ["diff", "v1..HEAD", "--path", str(renamed), "--format", "json"]
        payload = json.loads(runner.invoke(app, args).stdout)
        assert payload["schema_version"] == 2
        assert payload["relocated_findings"] == [
            {"from": cc("app.m:parse"), "to": cc("app.m:_parse")}
        ]
        assert payload["new_findings"] == payload["fixed_findings"] == []
        assert payload["moved_findings"] == []

    def test_the_table(self, renamed):
        output = runner.invoke(app, ["diff", "v1..HEAD", "--path", str(renamed)]).output
        flat = " ".join(output.split())
        said = f"~ {cc('app.m:parse')} -> {cc('app.m:_parse')} (the code was renamed or moved"
        assert said in flat
        assert "baseline update" not in flat

    def test_the_comment(self, renamed):
        text = pr_comment(run_diff(renamed, "v1", "HEAD", load_config(search_from=renamed)))
        assert "### Findings moved with the code (1)" in text
        assert "- `app.m:parse` → `app.m:_parse`: threshold `CC` (CC 13)" in text
        assert "No new findings" in text
        assert "Resolved" not in text
        assert "baseline" not in text


class TestFormerFinding:
    NAMES = {"n.x": "o.x", "n.x:f": "o.x:f"}

    @pytest.mark.parametrize(
        ("finding", "former"),
        [
            ("threshold n.x:f CC", "threshold o.x:f CC"),
            ("smell long_method @ n.x:f", "smell long_method @ o.x:f"),
            ("violation LV-DIR n.x → z", "violation LV-DIR o.x → z"),
            # Üyeler kimlikte sıralı: yeni ad sırayı değiştirebilir.
            ("violation LV-CYCLE n.b ↔ n.x", "violation LV-CYCLE n.b ↔ o.x"),
            ("violation LV-CYCLE a ↔ n.x ↔ z", "violation LV-CYCLE a ↔ o.x ↔ z"),
            ("violation LV-DIR a → b", None),
            ("threshold n.x:g CC", None),
        ],
    )
    def test_identity(self, finding, former):
        assert former_finding(finding, self.NAMES) == former

    def test_cycle_members_are_sorted_again(self):
        names = {"b": "z"}
        assert former_finding("violation LV-CYCLE b ↔ c", names) == "violation LV-CYCLE c ↔ z"

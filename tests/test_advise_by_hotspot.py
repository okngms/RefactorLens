"""`rlens advise --by hotspot` (Faz D parça 2; `docs/03` §2.2.1, K26).

Altın depo koddan önce elle kuruldu. `f(n)`: `n` adet `if`, CC = n + 1. Eşik: CC 3'ün
üstü uyarı, 5'in üstü kritik. HEAD 2026-06-30, pencere 365 gün; ilk commit dışarıda.

| Dosya | Fonksiyon (CC) | Toplam karmaşıklık | Değişiklik | Skor |
|---|---|---:|---:|---:|
| busy.py | route (4), send (4) | 1 + 3 + 3 = 7 | 3 | 21 |
| solo.py | solo (8, kritik) | 8 | 1 | 8 |
| pair.py | pair (4) | 4 | 2 | 8 |
| calm.py | calm (6, kritik) | 6 | 1 | 6 |
| frozen.py | frozen (9, kritik) | 9 | 0 | 0 |
| new.py (HEAD'de yok) | new (7, kritik) | 7 | bilinmiyor | 0 |
| flat.py | eşik aşan yok | 1 | 3 | hedef değil |

Sıra turludur: önce her dosyanın ilk hedefi, sonra ikinciler (`send`). Skoru 0 olanlar
bütün turlardan sonradır. `solo` ile `pair` 8'de eşit: önce daha ağır ihlal, yani
varsayılan sıra.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from git_history_support import commit, git, init, isolate_git
from rich.console import Console
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.advise.prompts import format_file_history
from rlens.advise.selector import AdviceTarget
from rlens.hotspots import churn
from rlens.hotspots.score import FileHistory, MeasuredFile

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

OUTSIDE = "2025-06-01T00:00:00+00:00"
CONFIG = "thresholds:\n  cyclomatic_complexity: {warn: 3, critical: 5}\n"

BY_SEVERITY = [
    "frozen:frozen",
    "solo:solo",
    "new:new",
    "calm:calm",
    "busy:route",
    "busy:send",
    "pair:pair",
]
BY_HOTSPOT = [
    "busy:route",
    "solo:solo",
    "pair:pair",
    "calm:calm",
    "busy:send",
    "frozen:frozen",
    "new:new",
]


def function(name: str, branches: int) -> str:
    body = "".join(f"    if x > {n}:\n        x += {n}\n" for n in range(branches))
    return f"def {name}(x):\n{body}    return x\n"


@pytest.fixture(autouse=True)
def plain_git(monkeypatch, tmp_path_factory):
    return isolate_git(monkeypatch, tmp_path_factory.mktemp("git") / "config")


@pytest.fixture
def gold(tmp_path) -> Path:
    root = init(tmp_path / "gold")
    first = {
        "rlens.yaml": CONFIG,
        "busy.py": function("route", 3) + function("send", 3),
        "solo.py": function("solo", 7),
        "pair.py": function("pair", 3),
        "calm.py": function("calm", 5),
        "frozen.py": function("frozen", 8),
        "flat.py": "LIMIT = 1\n",
    }
    commit(root, OUTSIDE, write=first)
    commit(root, "2025-09-01T00:00:00+00:00", edit=["busy.py", "pair.py", "flat.py"])
    commit(root, "2026-01-01T00:00:00+00:00", edit=["busy.py", "pair.py", "solo.py", "flat.py"])
    commit(root, edit=["busy.py", "calm.py", "flat.py"])
    (root / "new.py").write_text(function("new", 6), encoding="utf-8")
    return root


class FakeProvider:
    name = "groq"

    def __init__(self):
        self.users: list[str] = []

    def generate(self, system, user, config, temperature=0.2):
        self.users.append(user)
        suggestion = {
            "title": "Split it",
            "rationale_metric_link": ["CC"],
            "expected_effect": [{"metric": "CC", "direction": "down"}],
            "sketch": "Extract a helper.",
        }
        return json.dumps({"diagnosis": "d", "suggestions": [suggestion], "risk_notes": ""})


@pytest.fixture
def provider(monkeypatch):
    """Ağ, anahtar ve `.env` yok."""
    fake = FakeProvider()
    monkeypatch.setattr(cli, "console", Console(width=100_000))
    monkeypatch.setattr(cli, "load_env_file", lambda path: None)
    monkeypatch.setattr(cli, "check_ready", lambda adapter, config: None)
    monkeypatch.setattr(cli, "get_provider", lambda config: fake)
    return fake


def advise(root: Path, *args):
    options = ["--model", "m", "--top-n", "20", *(str(arg) for arg in args)]
    return CliRunner().invoke(cli.app, ["advise", str(root), *options])


def asked(provider: FakeProvider) -> list[str]:
    return [user.splitlines()[0].split()[1] for user in provider.users]


def advice_report(folder: Path) -> tuple[dict, str]:
    machine = next(folder.glob("advice-*.json")).read_text(encoding="utf-8")
    return json.loads(machine), next(folder.glob("advice-*.md")).read_text(encoding="utf-8")


class TestOrder:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ([], BY_SEVERITY),
            (["--by", "severity"], BY_SEVERITY),
            (["--by", "hotspot"], BY_HOTSPOT),
        ],
        ids=["default", "severity", "hotspot"],
    )
    def test_counted_by_hand(self, gold, provider, args, expected):
        result = advise(gold, "--no-report", *args)
        assert result.exit_code == 0, result.output
        assert asked(provider) == expected

    def test_the_first_target_differs(self, gold, provider):
        advise(gold, "--no-report", "--top-n", "1")
        advise(gold, "--no-report", "--top-n", "1", "--by", "hotspot")
        assert asked(provider) == ["frozen:frozen", "busy:route"]

    def test_the_numbers_are_those_of_the_hotspots_command(self, gold, provider, tmp_path):
        advise(gold, "--by", "hotspot", "-o", tmp_path / "out")
        payload, _ = advice_report(tmp_path / "out")
        shown = CliRunner().invoke(cli.app, ["hotspots", str(gold), "--format", "json"])
        ranked = {
            item["path"]: (item["changes"], item["total_complexity"])
            for item in json.loads(shown.stdout)["hotspots"]
        }
        ours = {
            item["path"]: (item["changes"], item["total_complexity"])
            for item in payload["selection"]["targets"]
            if item["changes"]
        }
        assert ranked.pop("flat.py") == (3, 1)
        assert ours == ranked

    def test_later_rounds_and_a_file_without_changes(self, tmp_path, provider):
        """Üç tur; değişmemiş dosyanın ilk hedefi bile son turdan sonra gelir."""
        root = init(tmp_path / "rounds")
        files = {
            "rlens.yaml": CONFIG,
            "a.py": "".join(function(f"a{n}", 3) for n in (1, 2, 3)),
            "b.py": "".join(function(f"b{n}", 3) for n in (1, 2)),
            "still.py": function("s1", 8) + function("s2", 7),
        }
        commit(root, OUTSIDE, write=files)
        commit(root, edit=["a.py", "b.py"])
        result = advise(root, "--no-report", "--by", "hotspot")
        assert result.exit_code == 0, result.output
        order = ["a:a1", "b:b1", "a:a2", "b:b2", "a:a3", "still:s1", "still:s2"]
        assert asked(provider) == order

    def test_the_same_module_name_in_two_files(self, tmp_path, provider):
        """`pkg.py` ve `pkg/__init__.py`: sayı da kod da kendi dosyasından gelir."""
        root = init(tmp_path / "twins")
        files = {
            "rlens.yaml": CONFIG,
            "pkg.py": function("same", 4) + "# from the file\n",
            "pkg/__init__.py": function("same", 5),
        }
        commit(root, OUTSIDE, write=files)
        commit(root, edit=["pkg.py"])
        commit(root, edit=["pkg.py"])
        commit(root, edit=["pkg/__init__.py"])
        result = advise(root, "--no-report", "--by", "hotspot")
        assert result.exit_code == 0, result.output
        first, second = provider.users
        assert "was changed by 2 commits" in first
        assert "if x > 4" not in first
        assert "was changed by 1 commit in" in second
        assert "if x > 4" in second


class TestDefaultIsUntouched:
    def test_git_is_never_asked(self, gold, provider, monkeypatch):
        def fail(*args, **kwargs):
            raise AssertionError("git was read")

        monkeypatch.setattr(cli, "read_history", fail)
        monkeypatch.setenv("PATH", "")
        result = advise(gold, "--no-report")
        assert result.exit_code == 0, result.output
        assert "Targets ordered by" not in result.output
        assert not any("Change history" in user for user in provider.users)

    def test_naming_the_default_reuses_its_cached_replies(self, gold, provider):
        advise(gold, "--no-report")
        first = list(provider.users)
        advise(gold, "--no-report", "--by", "severity")
        assert provider.users == first

    def test_the_block_is_the_only_difference(self, gold, provider):
        advise(gold, "--no-report")
        advise(gold, "--no-report", "--by", "hotspot")
        plain = dict(zip(BY_SEVERITY, provider.users, strict=False))
        hot = dict(zip(BY_HOTSPOT, provider.users[len(BY_SEVERITY) :], strict=False))
        for name, user in hot.items():
            kept = [part for part in user.split("\n\n") if not part.startswith("## Change history")]
            assert "\n\n".join(kept) == plain[name]
        # Sayısı bilinmeyen dosyanın istemi aynıdır; yanıtı önbellekten gelir.
        assert "new:new" not in hot


class TestBlock:
    def target(self, changes, *, complete=True, kind="function") -> AdviceTarget:
        measured = MeasuredFile("m.py", "m", 9)
        history = FileHistory(measured, changes, 365, complete)
        return AdviceTarget(kind=kind, module="m", name="f", lineno=1, file_history=history)

    @pytest.mark.parametrize(
        ("changes", "complete", "expected"),
        [
            (0, True, "was changed by 0 commits in the 365 days"),
            (1, True, "was changed by 1 commit in the 365 days"),
            (12, True, "was changed by 12 commits in the 365 days"),
            (1, False, "1 commit was found that changed the file that contains this function in"),
            (12, False, "12 commits were found that changed the file that contains this function"),
        ],
    )
    def test_wording(self, changes, complete, expected):
        block = format_file_history(self.target(changes, complete=complete))
        assert expected in block
        assert ("the real number may differ" in block) is not complete
        assert "at least" not in block

    @pytest.mark.parametrize("complete", [True, False])
    @pytest.mark.parametrize("kind", ["class", "function"])
    def test_the_number_belongs_to_the_file(self, kind, complete):
        block = format_file_history(self.target(3, kind=kind, complete=complete))
        assert f"he file that contains this {kind}" in block
        assert f"for the whole file, not for this {kind} alone" in block

    def test_an_unknown_number_is_not_written(self):
        assert format_file_history(self.target(None)) == ""
        assert format_file_history(self.target(0, complete=False)) == ""
        assert format_file_history(replace(self.target(3), file_history=None)) == ""

    @pytest.mark.parametrize("complete", [True, False])
    def test_facts_only(self, complete):
        block = format_file_history(self.target(3, complete=complete)).lower()
        for word in ("hotspot", "score", "rank", "complex", "threshold", "often", "27", "9"):
            assert word not in block

    def test_it_comes_before_the_code(self, gold, provider):
        advise(gold, "--no-report", "--by", "hotspot", "--metric-rules")
        for user in provider.users[:-1]:
            assert user.index("## Change history") < user.index("Code:\n```python")
        assert "new:new" in provider.users[-1]
        assert "## Change history" not in provider.users[-1]


class TestTerminal:
    @pytest.mark.parametrize("args", [["--dry-run"], ["--no-report"]], ids=["dry-run", "real"])
    def test_why_each_target_was_chosen(self, gold, provider, args):
        output = advise(gold, "--by", "hotspot", *args).output
        for line in (
            "1. busy:route (busy.py): 3 x 7 = 21",
            "2. solo:solo (solo.py): 1 x 8 = 8",
            "3. pair:pair (pair.py): 2 x 4 = 8",
            "5. busy:send (busy.py): 3 x 7 = 21",
            "6. frozen:frozen (frozen.py): 0 x 9 = 0",
            "7. new:new (new.py): not in the last commit, no change count",
        ):
            assert line in output
        assert "one per file first" in output
        assert "not proof of worse code" in output
        assert "Warning" not in output

    @pytest.mark.parametrize("args", [["--dry-run"], ["--no-report"]], ids=["dry-run", "real"])
    def test_a_shallow_clone_says_the_count_may_differ(self, gold, provider, tmp_path, args):
        shallow = tmp_path / "shallow"
        git(tmp_path, "clone", "-q", "--depth", "2", gold.as_uri(), str(shallow))
        result = advise(shallow, "--by", "hotspot", *args)
        assert result.exit_code == 0, result.output
        assert "This is a shallow clone" in result.output
        sent = result.output if args == ["--dry-run"] else "\n".join(provider.users)
        assert "1 commit was found that changed the file" in sent
        assert "the real number may differ" in sent
        assert "0 commits" not in sent

    def test_unknown_value(self, gold, provider):
        result = advise(gold, "--by", "age")
        assert result.exit_code == 1
        text = " ".join(result.output.split())
        assert "`rlens advise` supports --by severity or hotspot; got 'age'." in text
        assert provider.users == []


class TestNoHistory:
    @pytest.mark.parametrize("extra", [[], ["--dry-run"]], ids=["real", "dry-run"])
    @pytest.mark.parametrize("kind", ["plain", "empty", "no-git"])
    def test_stops_before_any_call(self, gold, provider, tmp_path, monkeypatch, kind, extra):
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        root = gold
        if kind != "no-git":
            root = tmp_path / kind
            shutil.copytree(gold, root, ignore=shutil.ignore_patterns(".git"))
        if kind == "empty":
            init(root)
        if kind == "no-git":
            monkeypatch.setenv("PATH", "")
        result = advise(root, "--by", "hotspot", *extra)
        text = " ".join(result.output.split())
        assert result.exit_code == 1
        expected = {
            "plain": "not inside a git repository",
            "empty": "has no commits yet",
            "no-git": "`git` was not found",
        }[kind]
        assert expected in text
        assert "`--by severity`, the default, does not need git." in text
        assert "rlens hotspots" not in text
        assert provider.users == []


class TestReport:
    def test_hotspot(self, gold, provider, tmp_path):
        advise(gold, "--by", "hotspot", "-o", tmp_path / "out")
        payload, markdown = advice_report(tmp_path / "out")
        assert payload["schema_version"] == 3
        selection = payload["selection"]
        assert selection["by"] == "hotspot"
        assert selection["window"] == {
            "days": 365,
            "head_commit": git(gold, "rev-parse", "HEAD"),
            "history_complete": True,
            "exact_renames_only": False,
            "rename_limit_exceeded": False,
        }
        rows = [tuple(item.values()) for item in selection["targets"]]
        assert rows[0] == ("busy:route", "busy.py", 3, 7)
        assert rows[-2:] == [("frozen:frozen", "frozen.py", 0, 9), ("new:new", "new.py", None, 7)]
        assert "one per file first: `busy:route` 3 x 7, `solo:solo` 1 x 8, " in markdown
        assert "`new:new` not in the last commit" in markdown
        assert "too low" not in markdown

    def report_of(self, root, provider, tmp_path):
        result = advise(root, "--by", "hotspot", "-o", tmp_path / "out")
        sent = "\n".join(provider.users)
        assert "the real number may differ" in sent
        assert "was changed by" not in sent
        payload, markdown = advice_report(tmp_path / "out")
        return " ".join(result.output.split()), payload["selection"]["window"], markdown

    def test_renames_skipped_by_the_limit(self, gold, provider, tmp_path, monkeypatch):
        monkeypatch.setattr(churn, "RENAME_LIMIT", 1)
        moves = {"busy.py": "hectic.py", "solo.py": "alone.py"}
        commit(gold, move=moves, edit=list(moves.values()))
        output, window, markdown = self.report_of(gold, provider, tmp_path)
        assert "git's rename limit" in output
        assert (window["history_complete"], window["rename_limit_exceeded"]) == (True, True)
        cause = "renames not followed in very large commits"
        assert f"(change counts may be too low or too high: {cause})" in markdown

    @pytest.mark.parametrize(
        ("options", "cause"),
        [
            (["--depth", "3"], "shallow clone"),
            (["--filter=blob:none"], "renames not followed in a partial clone"),
            (
                ["--filter=blob:none", "--depth", "3"],
                "shallow clone, renames not followed in a partial clone",
            ),
        ],
        ids=["shallow", "partial", "both"],
    )
    def test_an_incomplete_clone(self, gold, provider, tmp_path, options, cause):
        commit(gold, move={"busy.py": "hectic.py"}, edit=["hectic.py"])
        commit(gold, edit=["solo.py"])
        git(gold, "config", "uploadpack.allowFilter", "true")
        git(tmp_path, "clone", "-q", *options, gold.as_uri(), "copy")
        _, _, markdown = self.report_of(tmp_path / "copy", provider, tmp_path)
        assert f"(change counts may be too low or too high: {cause})" in markdown

    def test_severity(self, gold, provider, tmp_path):
        advise(gold, "--top-n", "1", "-o", tmp_path / "out")
        payload, markdown = advice_report(tmp_path / "out")
        assert payload["selection"] == {
            "by": "severity",
            "window": None,
            "targets": [
                {
                    "target": "frozen:frozen",
                    "path": "frozen.py",
                    "changes": None,
                    "total_complexity": None,
                }
            ],
        }
        assert "Targets ordered by" not in markdown

    def test_verify_and_apply_read_it(self, gold, provider, tmp_path):
        out = tmp_path / "out"
        run = CliRunner().invoke
        assert run(cli.app, ["scan", str(gold), "-o", str(out)]).exit_code == 0
        advise(gold, "--by", "hotspot", "-o", out)
        advice = str(next(out.glob("advice-*.json")))
        request = run(
            cli.app,
            ["apply", str(gold), "-a", advice, "-t", "busy:route", "--dry-run", "--model", "m"],
        )
        assert request.exit_code == 0, request.output
        assert "Split it" in request.output

        (gold / "busy.py").write_text(function("route", 1) + function("send", 3), encoding="utf-8")
        checked = run(
            cli.app, ["verify", str(gold), "-a", advice, "--no-report", "--before",
                      str(next(out.glob("scan-*.json")))]
        )  # fmt: skip
        assert checked.exit_code == 0, checked.output
        assert "busy:route" in checked.output

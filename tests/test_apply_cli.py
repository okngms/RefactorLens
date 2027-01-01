"""`rlens apply` komut yüzeyi (v2.4 Aşama 1).

Sağlayıcı sahtesiyle değiştirilir; depo ve proje `apply_support` ile kurulur.
"""

from __future__ import annotations

import io
import json
import shutil

import pytest
from apply_support import (
    BROKEN_SHOP,
    IMPROVED_SHOP,
    TARGET,
    FakeProvider,
    advice,
    diff_for,
    git,
    make_repo,
    reply,
    snapshot,
)
from rich.console import Console
from typer.testing import CliRunner

import rlens.cli as cli
from rlens.cli import app

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
runner = CliRunner()


def flat(text: str) -> str:
    return " ".join(text.split())


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)


@pytest.fixture
def advice_file(tmp_path):
    path = tmp_path / "advice.json"
    path.write_text(json.dumps(advice()), encoding="utf-8")
    return path


def invoke(repo, advice_file, monkeypatch, provider, *extra):
    monkeypatch.setattr("rlens.cli.get_provider", lambda config: provider)
    out = repo.parent / "reports"
    return runner.invoke(
        app,
        ["apply", str(repo), "--advice", str(advice_file), "-o", str(out), *extra],
    ), out


class TestApplyCommand:
    def test_success_prints_the_branch_and_writes_a_report(self, repo, advice_file, monkeypatch):
        before = snapshot(repo)
        result, out = invoke(
            repo, advice_file, monkeypatch, FakeProvider(reply(diff_for(IMPROVED_SHOP)))
        )
        assert result.exit_code == 0, result.output
        output = flat(result.output)
        assert "outcome: improved" in output
        assert "rlens/" in output
        assert "never merges" in output
        payload = json.loads(next(out.glob("apply-*.json")).read_text(encoding="utf-8"))
        assert payload["schema_version"] == 1
        assert payload["outcome"] == "improved"
        assert payload["branch"].startswith("rlens/")
        assert list(out.glob("apply-*.md"))
        assert snapshot(repo) == before

    def test_a_broken_patch_says_so(self, repo, advice_file, monkeypatch):
        result, _ = invoke(
            repo, advice_file, monkeypatch, FakeProvider(reply(diff_for(BROKEN_SHOP)))
        )
        assert result.exit_code == 0, result.output
        output = flat(result.output)
        assert "outcome: broken" in output
        assert "no branch was kept" in output

    def test_dry_run_calls_nothing_and_opens_no_worktree(self, repo, advice_file, monkeypatch):
        def refuse(config):
            raise AssertionError("--dry-run must not build a provider")

        monkeypatch.setattr("rlens.cli.get_provider", refuse)
        result = runner.invoke(app, ["apply", str(repo), "--advice", str(advice_file), "--dry-run"])
        assert result.exit_code == 0, result.output
        assert "Replace the branches with a lookup table" in result.output
        assert "class Pricing:" in result.output
        assert "rlens/" not in git(repo, "branch", "--list")

    def test_target_is_required_when_the_advice_has_several(self, repo, tmp_path, monkeypatch):
        doc = advice()
        doc["advices"].append({"target": "app.shop:Other", "suggestions": []})
        path = tmp_path / "two.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        result, _ = invoke(repo, path, monkeypatch, FakeProvider())
        assert result.exit_code == 1
        assert f"--target ({TARGET}, app.shop:Other)" in flat(result.output)

    def test_precondition_errors_exit_one(self, repo, advice_file, monkeypatch):
        (repo / "app" / "shop.py").write_text("x = 1\n", encoding="utf-8")
        result, _ = invoke(repo, advice_file, monkeypatch, FakeProvider())
        assert result.exit_code == 1
        assert "uncommitted changes" in flat(result.output)


REASON = "moving :fire: work to [red]db[/red] is forbidden"


class TestAdviceVerdict:
    """`advise`'ın reddettiği öneri bilmeden uygulanmaz; karar yine kullanıcının (K27)."""

    @pytest.fixture(autouse=True)
    def wide(self, monkeypatch):
        monkeypatch.setattr(cli, "err_console", Console(width=300, stderr=True))

    @pytest.fixture
    def write(self, tmp_path):
        def run(**fields):
            document = advice()
            document["schema_version"] = fields.pop("schema_version", 3)
            document["advices"][0]["suggestions"][0].update(fields)
            path = tmp_path / "advice.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            return path

        return run

    def test_rejected_warns_before_the_request_and_goes_on(self, repo, write, monkeypatch):
        class Watching(FakeProvider):
            def generate(self, *args):
                seen.append(screen.file.getvalue())
                return super().generate(*args)

        seen: list[str] = []
        screen = Console(file=io.StringIO(), width=300)
        monkeypatch.setattr(cli, "err_console", screen)
        provider = Watching(reply(diff_for(IMPROVED_SHOP)))
        path = write(status="rejected", notes=[REASON, "second"])
        result, out = invoke(repo, path, monkeypatch, provider)

        assert result.exit_code == 0, result.output
        warning = (
            f"Warning: `rlens advise` rejected suggestion 1 of {TARGET}; "
            f"`rlens apply` uses it anyway. Reason:\n  - {REASON}\n  - second\n"
        )
        assert seen == [warning]
        payload = json.loads(next(out.glob("apply-*.json")).read_text(encoding="utf-8"))
        assert payload["schema_version"] == 1
        assert payload["outcome"] == "improved"
        assert payload["advice_status"] == "rejected"
        assert payload["advice_notes"] == [REASON, "second"]
        markdown = next(out.glob("apply-*.md")).read_text(encoding="utf-8")
        assert "- Status in the advice: rejected\n" in markdown
        assert f"## Notes from advise\n\n- {REASON}\n- second\n" in markdown

    def test_dry_run_shows_it_outside_the_prompt(self, repo, write):
        def dry_run(path):
            return runner.invoke(app, ["apply", str(repo), "--advice", str(path), "--dry-run"])

        plain = dry_run(write())
        marked = dry_run(write(status="rejected", notes=[REASON]))
        assert marked.exit_code == 0, marked.output
        assert plain.stderr == ""
        assert f"  - {REASON}\n" in marked.stderr
        # İstem aynı: durum ve notlar modele gitmez, önbellek anahtarı değişmez.
        assert marked.stdout == plain.stdout

    def test_notes_of_a_kept_suggestion(self, repo, write, monkeypatch):
        provider = FakeProvider(reply(diff_for(IMPROVED_SHOP)))
        path = write(status="linked", notes=["first\n  line"])
        result, _ = invoke(repo, path, monkeypatch, provider)
        assert result.stderr == (
            f"Notes from `rlens advise` on suggestion 1 of {TARGET}:\n  - first line\n"
        )

    @pytest.mark.parametrize("version", [1, 2, 3])
    @pytest.mark.parametrize(
        "fields",
        [
            {},
            {"status": None, "notes": None},
            {"status": 7, "notes": {"a": 1}},
            {"status": ["rejected"], "notes": [None, 3, "", " "]},
        ],
        ids=["missing", "null", "wrong types", "wrong items"],
    )
    def test_old_and_damaged_files_are_read(self, repo, write, monkeypatch, fields, version):
        provider = FakeProvider(reply(diff_for(IMPROVED_SHOP)))
        path = write(schema_version=version, **fields)
        result, out = invoke(repo, path, monkeypatch, provider)
        assert result.exit_code == 0, result.output
        assert result.stderr == ""
        payload = json.loads(next(out.glob("apply-*.json")).read_text(encoding="utf-8"))
        assert (payload["advice_status"], payload["advice_notes"]) == (None, [])

    def test_rejected_without_a_reason(self, repo, write):
        path = write(status="rejected")
        result = runner.invoke(app, ["apply", str(repo), "--advice", str(path), "--dry-run"])
        assert result.stderr.endswith("uses it anyway. The advice file gives no reason.\n")

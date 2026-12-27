"""GitHub Action (`action/action.yml`).

Action GitHub dışında koşulamaz; ama betikleri girdileri yalnızca env'den aldığı
için yerelde aynen çalıştırılır (`action_support.py`): gerçek git deposu, gerçek
`gh`, sahte API. Burada denenmeyen tek şey GitHub'ın kendisidir; gerçek koşular
`docs/action-denemeleri.md`'dedir.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml
from action_support import ACTION, DENIED, PAT, ROOT, STEPS, FakeGitHub, run_action
from apply_support import SHOP, git, make_repo

COMPARE, COMMENT, GATE = (
    "Compare with the base",
    "Comment on the pull request",
    "Apply the gate",
)
WIDE = "\n\ndef {name}(a, b, c, d, e, f, g):\n    return a\n"


def step(name: str) -> dict:
    return next(s for s in STEPS if s.get("name") == name)


class TestDefinition:
    def test_inputs(self):
        assert set(ACTION["inputs"]) >= {"path", "base", "fail-on", "comment", "version"}
        assert ACTION["inputs"]["fail-on"]["default"] == "none"

    @pytest.mark.parametrize("name", [COMPARE, COMMENT, GATE])
    def test_the_scripts_read_only_their_environment(self, name):
        assert "${{" not in step(name)["run"]

    def test_the_options_it_uses_exist(self):
        """Yalnız 3.0.0'da da olan seçenekler: `version` girdisi onu destekliyor."""
        from typer.testing import CliRunner

        from rlens.cli import app

        used = re.search(r"rlens diff .*?>", step(COMPARE)["run"], re.DOTALL)[0]
        assert set(re.findall(r"--[a-z-]+", used)) == {"--path", "--format", "--fail-on"}
        help_text = CliRunner().invoke(app, ["diff", "--help"]).output
        for option in ("--path", "--format", "--fail-on"):
            assert option in help_text

    def test_the_gate_runs_after_the_comment(self):
        names = [s.get("name") for s in STEPS]
        assert names.index(COMMENT) < names.index(GATE)


class TestWorkflows:
    """Bu depo Action'ı dış bir kullanıcı gibi kullanır: yayımlanmış etiketle."""

    @pytest.fixture
    def workflow(self):
        path = ROOT / ".github" / "workflows" / "refactorlens.yml"
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def test_it_runs_on_pull_requests_with_the_least_permissions(self, workflow):
        assert workflow[True] == "pull_request"  # YAML 1.1 `on`'u True okur
        assert workflow["permissions"] == {"contents": "read", "pull-requests": "write"}

    def test_it_pins_the_released_action_and_the_same_package_version(self, workflow):
        checkout, action = workflow["jobs"]["refactorlens"]["steps"]
        assert checkout["with"] == {"fetch-depth": 0}
        assert action["with"]["fail-on"] == "new-violation"
        assert set(action["with"]) <= set(ACTION["inputs"])
        name, tag = action["uses"].split("@")
        assert name == "okngms/RefactorLens/action"
        assert tag == f"v{action['with']['version']}"

    @pytest.mark.parametrize("page", ["README.md", "action/README.md"])
    def test_the_documented_check_is_named_after_the_tool(self, page):
        """PR'ın kontrol listesinde işin adı görünür; `diff` neyi denetlediğini söylemiyordu."""
        text = (ROOT / page).read_text(encoding="utf-8")
        block = next(b for b in re.findall(r"```yaml\n(.*?)```", text, re.DOTALL) if "jobs:" in b)
        assert list(yaml.safe_load(block)["jobs"]) == ["refactorlens"]

    @pytest.mark.parametrize(
        "page",
        [
            "README.md",
            "action/README.md",
            "action/action.yml",
            ".github/workflows/publish.yml",
            ".github/workflows/refactorlens.yml",
        ],
    )
    def test_official_actions_run_on_a_supported_node(self, page):
        """checkout 5'ten, setup-python 6'dan önce Node 20'de koşuyordu."""
        text = (ROOT / page).read_text(encoding="utf-8")
        used = re.findall(r"actions/(checkout|setup-python)@v(\d+)", text)
        assert used
        assert all(int(major) >= {"checkout": 5, "setup-python": 6}[name] for name, major in used)


needs_tools = pytest.mark.skipif(
    not all(shutil.which(tool) for tool in ("git", "bash", "gh")), reason="needs git, bash and gh"
)


@pytest.fixture
def github():
    server = FakeGitHub()
    yield server
    server.close()


class Project:
    """`main` ve ondan ayrılan bir PR dalı; olay bilgisi GitHub'ınki gibi."""

    def __init__(self, tmp_path: Path, github: FakeGitHub):
        self.root = make_repo(tmp_path)
        self.tmp = tmp_path / "runner"
        self.github = github
        self.base_sha = git(self.root, "rev-parse", "HEAD")
        self.head_sha = ""
        git(self.root, "checkout", "-qb", "feature")

    def commit(self, name: str, text: str) -> str:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text, encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", name)
        return git(self.root, "rev-parse", "HEAD")

    def clean(self):
        self.head_sha = self.commit("app/shop.py", SHOP + "\n# a comment\n")

    def finding(self):
        self.head_sha = self.commit("app/shop.py", SHOP + WIDE.format(name="ship"))

    def merge(self):
        """GitHub'ın birleşim commit'i: ebeveynler (base'in ucu, PR head)."""
        git(self.root, "checkout", "-q", "--detach", "main")
        git(self.root, "merge", "-q", "--no-ff", "-m", "merge", self.head_sha)

    def run(self, cwd: Path | None = None, **inputs):
        event = {"base_sha": self.base_sha, "head_sha": self.head_sha}
        return run_action(cwd or self.root, self.tmp, self.github, **{**event, **inputs})


@pytest.fixture
def project(tmp_path, github):
    return Project(tmp_path, github)


@needs_tools
class TestGate:
    def test_a_new_finding_is_red_and_commented(self, project, github):
        project.finding()
        project.merge()
        run = project.run(fail_on="new-violation")
        assert run.codes == {COMPARE: 0, COMMENT: 0, GATE: 1}
        assert run.outputs["outcome"] == "gate"
        assert run.outputs["exit-code"] == "1"
        assert "The gate failed: fail-on is new-violation" in run.log
        (comment,) = github.comments
        # Satırın biçimi pakete bağlı: aynı test eski sürümle de koşar.
        (finding,) = [x for x in comment["body"].splitlines() if "too_many_params" in x]
        assert "app.shop:ship" in finding
        assert comment["body"].endswith(run.summary)

    def test_fail_on_none_is_green(self, project):
        project.finding()
        run = project.run()
        assert run.green
        assert run.outputs["exit-code"] == "0"

    def test_a_project_that_can_no_longer_be_measured_fails_the_gate(self, project):
        for name in ("shop.py", "__init__.py"):
            (project.root / "app" / name).unlink()
        project.head_sha = project.commit("notes.txt", "nothing left to measure")
        run = project.run(fail_on="new-violation")
        assert run.outputs["outcome"] == "gate"
        assert not run.green
        assert "> Nothing was measured at `HEAD`" in run.summary

    def test_comment_false_writes_nothing(self, project, github):
        project.clean()
        assert COMMENT not in project.run(comment="false").codes
        assert github.pages == github.writes == 0


@needs_tools
class TestReadOnlyToken:
    """Fork PR'ı: yorum yazılamaz, ama sonuç yine kodun sonucudur."""

    @pytest.mark.parametrize("denied", ["graphql", "http"])
    @pytest.mark.parametrize(
        ("change", "fail_on", "green"),
        [("clean", "new-violation", True), ("finding", "none", True)]
        + [("finding", "new-violation", False)],
    )
    def test_the_gate_decides(self, project, github, denied, change, fail_on, green):
        github.denied = denied
        getattr(project, change)()
        run = project.run(fail_on=fail_on)
        assert run.green is green
        assert GATE in run.codes
        (warning,) = re.findall(r"^::warning.*$", run.log, re.MULTILINE)
        assert DENIED in warning
        assert run.summary.startswith("## RefactorLens")
        assert github.writes == 1
        assert github.comments == []

    def test_an_update_that_is_refused_is_a_warning_too(self, project, github):
        project.clean()
        project.run()
        github.denied = "graphql"
        run = project.run()
        assert run.green
        assert "::warning" in run.log

    def test_comments_that_cannot_be_read_are_not_duplicated(self, project, github):
        """Eski yorum bulunamıyorsa yenisi de yazılmaz: her koşuda bir tane birikirdi."""
        github.unreadable = True
        project.clean()
        run = project.run()
        assert run.green
        assert "::warning" in run.log
        assert github.writes == 0


@needs_tools
class TestOwnComment:
    def post(self, project, **inputs):
        project.clean()
        run = project.run(**inputs)
        assert run.green, run.log
        assert "::warning" not in run.log
        return run

    def test_the_second_run_updates_the_first_comment(self, project, github):
        self.post(project)
        project.finding()
        assert project.run().green
        (comment,) = github.comments
        assert "New findings (2" in comment["body"]

    def test_comments_of_others_are_left_alone(self, project, github):
        self.post(project)
        ours = github.comments[0]["body"]
        marker = ours.splitlines()[0]
        others = [
            ("github-actions", "Coverage: 91%"),
            ("github-actions", "## RefactorLens\n\n3.0.0 wrote no marker"),
            ("github-actions", "> " + ours.replace("\n", "\n> ")),
            ("github-actions", f"As posted:\n\n```\n{ours}```"),
            ("github-actions", f"{marker}\nCoverage, with our marker in front"),
            ("octocat", ours),
        ]
        github.comments.clear()
        for author, body in others:
            github.add(author, body)
        for _ in range(2):
            self.post_again(project)
        assert [(c["author"], c["body"]) for c in github.comments[:-1]] == others
        assert github.comments[-1]["body"] == ours

    def post_again(self, project):
        run = project.run()
        assert run.green, run.log
        return run

    def test_it_is_found_on_a_later_page(self, project, github):
        github.page_size = 2
        for number in range(5):
            github.add("octocat", f"review {number}")
        self.post(project)
        assert len(github.comments) == 6
        github.pages = 0
        self.post_again(project)
        assert github.pages == 3
        assert len(github.comments) == 6

    def test_two_paths_keep_two_comments(self, project, github):
        project.commit("lib/__init__.py", "")
        self.post(project, path="app")
        for path in ("lib", "app", "./lib/", "lib"):
            assert project.run(path=path).green
        assert [re.findall("Path: `(.+)`", c["body"]) for c in github.comments] == [
            ["app"],
            ["lib"],
        ]

    def test_another_token_keeps_its_own_comment(self, project, github):
        """`github-token` başka bir hesabınsa "bizim" olan o hesabın yorumudur."""
        self.post(project)
        for _ in range(2):
            assert project.run(github_token=PAT).green
        assert [c["author"] for c in github.comments] == ["github-actions", "octocat"]

    def test_a_comment_edited_on_the_web_is_still_ours(self, project, github):
        self.post(project)
        github.comments[0]["body"] = github.comments[0]["body"].replace("\n", "\r\n")
        self.post_again(project)
        assert len(github.comments) == 1


@needs_tools
class TestBase:
    """main'in PR açıldıktan sonra aldığı bulgular PR'a yazılmaz."""

    @pytest.fixture
    def moved(self, project):
        """main, `base.sha`'dan sonra kendi bulgusunu aldı."""
        project.clean()
        git(project.root, "checkout", "-q", "main")
        project.main_sha = project.commit("app/other.py", WIDE.format(name="mainline").lstrip())
        return project

    def test_a_merge_commit_is_compared_with_the_branch_it_merges_into(self, moved):
        moved.merge()
        run = moved.run(fail_on="new-violation")
        assert run.green, run.summary
        assert "mainline" not in run.summary
        assert moved.main_sha[:8] in run.summary

    def test_a_checked_out_head_is_compared_with_the_merge_base(self, moved):
        fork_point, moved.base_sha = moved.base_sha, moved.main_sha
        git(moved.root, "checkout", "-q", moved.head_sha)
        run = moved.run(fail_on="new-violation")
        assert run.green
        assert "mainline" not in run.summary
        assert fork_point[:8] in run.summary

    def test_a_merge_the_pull_request_made_itself_is_not_githubs(self, moved):
        """PR main'i kendi içine aldı: HEAD bir birleşim ama ikinci ebeveyn PR head'i değil."""
        git(moved.root, "checkout", "-q", "feature")
        git(moved.root, "merge", "-q", "--no-ff", "-m", "update", "main")
        moved.head_sha = git(moved.root, "rev-parse", "HEAD")
        moved.base_sha = moved.main_sha
        run = moved.run(fail_on="new-violation")
        assert run.green
        assert moved.main_sha[:8] in run.summary

    def test_the_input_wins(self, moved):
        git(moved.root, "tag", "v1", moved.base_sha)
        moved.merge()
        run = moved.run(base="v1", fail_on="new-violation")
        assert not run.green
        assert "`v1`" in run.summary
        assert "app.other:mainline" in run.summary

    def shallow(self, project, depth: int, revision: str) -> Path:
        git(project.root, "branch", "-f", "checked-out", revision)
        clone = project.tmp.parent / "clone"
        source = project.root.as_uri()
        depth_arg = f"--depth={depth}"
        git(project.root, "clone", "-q", depth_arg, "-b", "checked-out", source, str(clone))
        return clone

    def test_a_shallow_clone_says_what_to_set(self, moved, github):
        moved.merge()
        run = moved.run(self.shallow(moved, 1, "HEAD"))
        assert run.outputs["outcome"] == "error"
        assert not run.green
        assert "fetch-depth: 0" in run.summary
        assert "fetch-depth: 0" in github.comments[0]["body"]

    def test_a_merge_commit_needs_only_its_parents(self, moved):
        moved.merge()
        assert moved.run(self.shallow(moved, 2, "HEAD"), fail_on="new-violation").green

    def test_a_shallow_head_without_the_base_says_what_to_set(self, moved):
        run = moved.run(self.shallow(moved, 1, moved.head_sha))
        assert not run.green
        assert "fetch-depth: 0" in run.summary

    def test_an_unknown_input_says_what_to_check(self, moved):
        run = moved.run(base="no-such-branch")
        assert not run.green
        assert "'no-such-branch' is not a commit" in run.summary
        assert "origin/main" in run.summary

    def test_no_pull_request_and_no_base(self, project):
        run = project.run(base_sha="", event="push")
        assert not run.green
        assert "No base revision" in run.summary
        assert COMMENT not in run.codes


@needs_tools
class TestToolError:
    """Aracın hatası kapının düşürmesi değildir; nedeni PR'da görünür."""

    def test_the_old_comment_is_replaced_by_the_reason(self, project, github):
        project.clean()
        assert project.run(fail_on="new-violation").green
        project.head_sha = project.commit("rlens.yaml", "scan:\n  inclde: ['.']\n")
        run = project.run(fail_on="new-violation")
        assert run.codes == {COMPARE: 0, COMMENT: 0, GATE: 1}
        assert run.outputs["outcome"] == "error"
        assert "The gate failed" not in run.log
        (comment,) = github.comments
        for text in (comment["body"], run.summary):
            assert "could not finish the comparison" in text
            assert "inclde" in text
            assert "http://github.localhost/o/r/actions/runs/42" in text
            assert "No metric changed" not in text

    def test_it_is_red_with_fail_on_none(self, project):
        project.head_sha = project.commit("rlens.yaml", "scan:\n  inclde: ['.']\n")
        run = project.run()
        assert run.outputs["outcome"] == "error"
        assert not run.green

    def test_a_usage_error_keeps_its_exit_code(self, project):
        project.clean()
        run = project.run(path="missing")
        assert run.outputs["exit-code"] == "2"
        assert "missing" in run.summary

    @pytest.fixture
    def fake_rlens(self, project, monkeypatch):
        """Yalnız biçim için: `rlens` yerine verilen kabuk betiği koşar."""

        def install(script: str):
            folder = project.tmp / "bin"
            folder.mkdir(parents=True)
            (folder / "rlens").write_text(
                "#!/usr/bin/env bash\n" + script, encoding="utf-8", newline="\n"
            )
            (folder / "rlens").chmod(0o755)
            monkeypatch.setenv("PATH", str(Path(sys.executable).parent), prepend=os.pathsep)
            monkeypatch.setattr("action_support.SCRIPTS", folder)

        return install

    def test_the_message_cannot_break_the_comment(self, project, github, fake_rlens):
        fake_rlens(
            "for i in $(seq 200); do printf 'x%.0s' $(seq 600) >&2; echo >&2; done\n"
            "printf '\\033[31mError\\033[0m: ```\\n~~~\\n</details> <!--\\a\\n' >&2\n"
            "printf '@octocat <img src=x>\\n' >&2\nexit 1\n"
        )
        project.clean()
        run = project.run(fail_on="new-violation")
        assert run.outputs["outcome"] == "error"
        body = github.comments[0]["body"]
        reason = body.split("no result.**\n\n")[1].split("\n\n[Job log]")[0].splitlines()
        assert len(reason) == 20
        assert all(line.startswith("    ") and len(line) <= 404 for line in reason)
        assert reason[-4:] == [
            "    Error: ```",
            "    ~~~",
            "    </details> <!--",
            "    @octocat <img src=x>",
        ]
        assert re.search(r"[\x00-\x08\x0b-\x1f\x7f]", body) is None

    def test_a_silent_crash_gives_the_exit_code(self, project, fake_rlens):
        fake_rlens("exit 137\n")
        project.clean()
        run = project.run()
        assert run.outputs["exit-code"] == "137"
        assert "exited with code 137" in run.summary

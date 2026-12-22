"""A7 (`experiments/hardening/defect_history.py`): etiket kuralları elle kurulmuş bir depoda."""

import ast
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from corpus import CorpusProject  # noqa: E402
from defect_history import (  # noqa: E402
    code_changed,
    code_size,
    eligibility,
    in_scope,
    is_fix_subject,
    label,
    scope_excludes,
)

from rlens.analysis.parser import discover_files  # noqa: E402
from rlens.config import DEFAULTS  # noqa: E402


@pytest.mark.parametrize(
    "subject",
    [
        "Fix crash when x is None",
        "fix: handle empty list",
        "fix(parser): handle empty list",
        "fix!: drop old flag",
        "BUG: wrong dtype in concat",
        "Fixes #123",
        "bug-fix for retries",
        "Address regression in 2.1",
        "Fix test failure and add tests",  # kullanıcı düzeltmesi 3: test sözcüğü dışlamaz
        "Fix docs build and changelog",
    ],
)
def test_fix_subjects(subject):
    assert is_fix_subject(subject)


@pytest.mark.parametrize(
    "subject",
    [
        'Revert "Fix crash when x is None"',
        "Reverting fix for #12",
        "Add prefix option",  # tam sözcük: prefix eşleşmez
        "Improve debugger output",
        "Fix typo in message",
        "fix lint",
        "Fix flake8 warnings",
        "Fix type hints in utils",
        "Fix type annotations",
        "Add feature",
        "fixup! something",  # `fixup` listede yok
    ],
)
def test_not_fix_subjects(subject):
    assert not is_fix_subject(subject)


def test_code_size_skips_docstrings_and_comments():
    source = '"""Modül."""\n\n# yorum\ndef f():\n    """Belge\n    iki satır."""\n    return 1\n'
    assert code_size(source, ast.parse(source)) == 2
    one_line = 'def f(): "belge"\n'
    assert code_size(one_line, ast.parse(one_line)) == 1
    only_doc = '"""Yalnızca belge."""\n'
    assert code_size(only_doc, ast.parse(only_doc)) == 0


def test_code_changed():
    base = b'def f():\n    """a"""\n    return 1\n'
    assert code_changed(base, b'def f():\n    """b"""\n    return 1  # yorum\n') == (False, False)
    assert code_changed(base, b"def f():\n    return 2\n") == (True, False)
    assert code_changed(base, None) == (True, False)
    assert code_changed(None, base) == (True, False)
    assert code_changed(b"def (:\n", b"def (:\n  \n") == (True, True)


def test_in_scope_agrees_with_discover_files():
    fixture = REPO_ROOT / "examples" / "messy_project"
    excludes = tuple(DEFAULTS["scan"]["exclude"])
    found = {p.relative_to(fixture).as_posix() for p in discover_files(fixture, (".",), excludes)}
    every = {p.relative_to(fixture).as_posix() for p in fixture.rglob("*.py")}
    chosen = {p for p in every if in_scope(p, ".", excludes)}
    assert chosen == found
    assert any(p.startswith("tests/") for p in every)
    assert in_scope("pkg/a.py", "pkg", excludes) == "a.py"
    assert in_scope("other/a.py", "pkg", excludes) is None
    assert in_scope("pkg/tests/a.py", "pkg", excludes) is None


def test_eligibility():
    assert eligibility(30, 10) is None
    assert eligibility(29, 10)
    assert eligibility(30, 9)
    assert eligibility(30, 21)
    assert eligibility(0, 0, files_in_scope=0) == "scope directory missing at T0"


# --------------------------------------------------------------------------- #
# Elle kurulmuş depo
# --------------------------------------------------------------------------- #

pytestmark_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def git(root: Path, *args: str, date: str | None = None) -> str:
    env = dict(os.environ)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True, env=env
    )
    return done.stdout.strip()


def commit(root: Path, message: str, date: str, files: dict[str, str | None]) -> str:
    for path, text in files.items():
        target = root / path
        if text is None:
            git(root, "rm", "-q", path)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        git(root, "add", path)
    git(root, "commit", "-q", "--allow-empty", "-m", message, date=date)
    return git(root, "rev-parse", "HEAD")


@pytestmark_git
def test_labels_on_a_hand_built_repository(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")

    body = "def f(x):\n    return x\n"
    files = {f"pkg/m{i}.py": body for i in range(5)}
    files["pkg/doc.py"] = '"""Yalnızca belge."""\n'  # kod satırı yok: birim değil
    files["pkg/tests/t.py"] = body  # varsayılan dışlama
    files["other/o.py"] = body  # kapsam dışı
    commit(root, "init", "2024-01-01T00:00:00+00:00", files)
    t0 = commit(root, "Fix early bug", "2024-06-01T00:00:00+00:00", {"pkg/m0.py": body + "#\n"})
    day = "2025-{}-01T00:00:00+00:00"
    # m0: yalnızca docstring değişti, sayılmaz.
    commit(root, "fix: wording", day.format("01"), {"pkg/m0.py": '"""Belge."""\n' + body})
    # m1: gerçek düzeltme, sonra yeniden adlandırılıyor ve ikinci düzeltme yeni adda.
    commit(root, "Fix crash on empty input", day.format("02"), {"pkg/m1.py": body + "y = 1\n"})
    git(root, "mv", "pkg/m1.py", "pkg/renamed.py")
    commit(root, "Rename module", day.format("03"), {})
    commit(root, "fix(io): retry", day.format("04"), {"pkg/renamed.py": body + "y = 2\n"})
    # m2: revert düzeltme sayılmaz; m3: typo düzeltmesi sayılmaz.
    commit(root, 'Revert "Fix thing"', day.format("05"), {"pkg/m2.py": body + "z = 1\n"})
    commit(root, "Fix typo in output", day.format("06"), {"pkg/m3.py": body + "z = 1\n"})
    # m4: önce silinmeden düzeltme, sonra silinme (düzeltme olmayan commit).
    commit(root, "Fix bug in m4", day.format("07"), {"pkg/m4.py": body + "w = 1\n"})
    commit(root, "Drop m4", day.format("08"), {"pkg/m4.py": None})
    # Kapsam dışı dosyalar düzeltme alsa da birim değil.
    commit(root, "Fix tests", day.format("09"), {"pkg/tests/t.py": body + "q = 1\n"})
    end = commit(root, "release", "2025-06-10T00:00:00+00:00", {})

    project = CorpusProject("toy", "x/y", "v1", end, "pkg")
    assert scope_excludes(project) == tuple(DEFAULTS["scan"]["exclude"])
    found = label(root, project, end)

    assert found.t0 == t0  # E'den en az 365 gün önceki en yeni commit
    assert set(found.units) == {f"pkg/m{i}.py" for i in range(5)}
    fixed = {path: len(shas) for path, shas in found.fixes.items() if shas}
    assert fixed == {"pkg/m1.py": 2, "pkg/m4.py": 1}
    assert len(found.fix_commits) == 3
    assert found.counts["window"] == 10
    # Kuralı geçip kod değiştirmeyen ("fix: wording") ne düzeltme ne kaçırma adayı.
    others = {c.subject for c in found.other_commits}
    assert others == {
        "Rename module",
        'Revert "Fix thing"',
        "Fix typo in output",
        "Drop m4",
    }

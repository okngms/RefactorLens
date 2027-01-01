"""Python'un ayrıştırılan kod hakkındaki uyarıları kullanıcıya ve sonuca karışmaz.

`"\\["` gibi bir kaçış için Python uyarı üretir; sınıfı ve metni sürüme göre
değişir (3.12'den önce varsayılan süzgeç göstermez). Bu yüzden testler uyarının
sınıfına ya da metnine değil, varlığına ve sonucun aynı kalmasına bakar; süreç
testleri uyarı süzgecini elle açar ki her sürümde bir şey sınasın.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import warnings

import pytest
from git_history_support import commit, init, isolate_git

from rlens.analysis.parser import parse_file, parse_project, parse_source
from rlens.analysis.refactoring_types import RENAME, detect
from rlens.analysis.scanner import scan_project
from rlens.chartests.generator import validate
from rlens.config import load_config

#: Geçersiz kaçış (düz, bayt, f-string) ve bitişik yazılmış sayı.
NOISY = 'X = "\\["\nY = b"\\["\nZ = f"\\[{X}"\nW = 1or 2\n'

#: Dosyanın kendisi uyarı vermez; annotation string'inin içi ayrıca ayrıştırılır.
NOISY_ANNOTATION = """class Order:
    def total(self):
        return 1


class Printer:
    def show(self, order: "Order | Literal['\\\\[']"):
        return order
"""


@pytest.fixture(params=["always", "error"])
def strict(request):
    """Kullanıcının uyarı ayarı: hepsini göster ya da hataya çevir."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter(request.param)
        yield caught


def test_the_samples_do_make_python_warn():
    """Örnekler uyarı üretmeseydi aşağıdaki testler hiçbir şey sınamazdı."""
    annotation = "Order | Literal['\\[']"
    assert annotation in ast.literal_eval(NOISY_ANNOTATION.split("order: ")[1].split("):")[0])
    for source in [*NOISY.splitlines(), annotation]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            ast.parse(source)
        assert caught, source


class TestParsing:
    def test_a_file_is_parsed_not_skipped(self, strict, tmp_path):
        (tmp_path / "a.py").write_text(NOISY, encoding="utf-8")
        modules, skipped = parse_project(tmp_path)
        assert [module.relative_path for module in modules] == ["a.py"]
        assert skipped == []
        assert strict == []

    def test_a_real_syntax_error_is_still_reported(self, strict, tmp_path):
        path = tmp_path / "a.py"
        path.write_text(NOISY + "def broken(:\n", encoding="utf-8")
        assert parse_file(path, tmp_path).reason.startswith("syntax error (line 5)")
        assert strict == []

    def test_other_warnings_are_left_alone(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            before = list(warnings.filters)
            parse_source(NOISY)
            assert warnings.filters == before
            warnings.warn("not about parsed code", UserWarning, stacklevel=1)
        assert [str(item.message) for item in caught] == ["not about parsed code"]


def test_a_string_annotation_counts_the_same(strict, tmp_path):
    (tmp_path / "a.py").write_text(NOISY_ANNOTATION, encoding="utf-8")
    report = scan_project(tmp_path, load_config(None, search_from=tmp_path))
    dcc = {cls.name: cls.dcc for cls in report.modules[0].classes}
    assert dcc == {"Order": 0, "Printer": 1}
    assert strict == []


def test_refactoring_types_are_still_detected(strict):
    body = "    total = 0\n    for item in items:\n        total += item\n    return total\n"
    before = {"a.py": NOISY + "def old(items):\n" + body}
    after = {"a.py": NOISY + "def new(items):\n" + body}
    assert [found.kind for found in detect(before, after)] == [RENAME]
    assert strict == []


def test_a_generated_test_file_is_accepted(strict, tmp_path):
    """Düşen test ayıklanır: üç ayrıştırma da çalışır."""
    code = NOISY + "\n\ndef test_bad():\n    assert False\n\n\ndef test_good():\n    assert True\n"
    result = validate(code, tmp_path, python=sys.executable, timeout=120)
    assert (result.kept, result.dropped) == (1, ["test_bad"])
    assert strict == []


#: Süzgeç rlens yüklendikten sonra kurulur: bağımlılıkların uyarıları sınanmıyor.
RUN = "import sys, warnings; from rlens.cli import main; {setup}; main()"
SETUPS = {
    "default": "pass",
    "always": "warnings.simplefilter('always')",
    "error": "warnings.simplefilter('error')",
}


@pytest.fixture
def repository(tmp_path, monkeypatch):
    isolate_git(monkeypatch, tmp_path / "gitconfig")
    root = init(tmp_path / "project")
    commit(root, write={"rlens.yaml": "", "a.py": NOISY + "\n\ndef f():\n    return X\n"})
    commit(root, edit=["a.py"])
    return root


class TestCommandLine:
    @pytest.mark.parametrize("setup", SETUPS)
    @pytest.mark.parametrize(
        "command",
        [
            ["scan", ".", "--no-report", "--format", "json"],
            ["arch", ".", "--no-report"],
            ["hotspots", ".", "--days", "36500", "--format", "json"],
            ["explain", ".", "--no-llm", "--no-report"],
            ["diff", "HEAD~1..HEAD"],
        ],
        ids=lambda command: command[0],
    )
    def test_nothing_reaches_the_terminal(self, repository, command, setup):
        done = subprocess.run(
            [sys.executable, "-c", RUN.format(setup=SETUPS[setup]), *command],
            cwd=repository,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
            check=False,
        )
        assert (done.returncode, done.stderr) == (0, "")
        assert "Warning" not in done.stdout
        if command[0] == "scan":
            report = json.loads(done.stdout)
            assert report["skipped_files"] == []
            assert [module["path"] for module in report["modules"]] == ["a.py"]

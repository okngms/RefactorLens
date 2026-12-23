"""K22: iç fonksiyonların karmaşıklığı ikinci değerde; taşımak azaltmak değildir."""

import ast
import json
import sys
from pathlib import Path

import pytest
from rich.console import Console

from rlens.analysis.func_metrics import complexity_with_nested, cyclomatic_complexity
from rlens.analysis.scanner import scan_project
from rlens.config import load_config
from rlens.diff.baseline import findings
from rlens.diff.pr_comment import _changes
from rlens.report.terminal import render_report
from rlens.report.verify import render_verify, verify_markdown
from rlens.verify.diff import IMPROVED, diff_reports

NOTE = "complexity moved into nested functions, not reduced"

#: Elle: 1 + if + for + if + and = 5.
FLAT = """
def f(x):
    if x:
        return 1
    for i in x:
        if i and x:
            return i
"""

#: Elle: dışta 1 + if = 2; içteki dallarla birlikte yine 5.
MOVED = """
def f(x):
    def scan():
        for i in x:
            if i and x:
                return i
    if x:
        return 1
    return scan()
"""

#: Elle: 1 + if = 2; iç fonksiyon yok.
REDUCED = "def f(x):\n    if x:\n        return 1\n"


def as_method(source: str) -> str:
    body = "".join(f"    {line}\n" if line else "\n" for line in source.strip().splitlines())
    return f"class C:\n{body}"


def scan(tmp_path: Path, name: str, source: str) -> dict:
    root = tmp_path / name
    root.mkdir()
    (root / "m.py").write_text(source, encoding="utf-8")
    return scan_project(root, load_config(search_from=root)).to_dict()


class TestValue:
    @pytest.mark.parametrize(
        ("source", "cc", "whole"),
        [
            (FLAT, 5, 5),
            (MOVED, 2, 5),
            (REDUCED, 2, 2),
            # Sıradan dekoratör: dalı yok, değer artmaz.
            ("def d(f):\n    def w(*a):\n        return f(*a)\n    return w\n", 1, 1),
            # İç içe iki düzey ve yerel sınıfın metodu: 1 + while + ifexp.
            (
                "def o(a):\n    class L:\n        def m(self):\n            while a:\n"
                "                pass\n            def deep():\n"
                "                return 1 if a else 2\n",
                1,
                3,
            ),
            # Dekoratör ve varsayılan değer CC'de olduğu gibi sayılmaz.
            ("def o(a):\n    @a(1 or 2)\n    def w(x=3 or 4):\n        pass\n", 1, 1),
        ],
    )
    def test_hand_computed(self, source, cc, whole):
        node = ast.parse(source).body[0]
        assert (cyclomatic_complexity(node), complexity_with_nested(node)) == (cc, whole)

    def test_matches_the_measured_definition(self):
        """Ürün, K22'de ölçülen aday D ile aynı olmalı."""
        hardening = Path(__file__).resolve().parent.parent / "experiments" / "hardening"
        sys.path.insert(0, str(hardening))
        from nested_complexity import decisions

        source = Path(__file__).resolve().parent.parent / "src" / "rlens"
        nodes = [
            node
            for path in source.rglob("*.py")
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        assert any(complexity_with_nested(n) != cyclomatic_complexity(n) for n in nodes)
        assert all(complexity_with_nested(n) == decisions(n) for n in nodes)


class TestReport:
    def test_json_has_it_for_functions_and_methods(self, tmp_path):
        (module,) = scan(tmp_path, "a", MOVED + as_method(MOVED))["modules"]
        for unit in (module["functions"][0], module["classes"][0]["methods"][0]):
            assert unit["cyclomatic_complexity"] == 2
            assert unit["cyclomatic_complexity_with_nested"] == 5
        assert module["classes"][0]["wmc"] == 2

    def test_it_stays_out_of_the_terminal_and_the_findings(self, tmp_path):
        """Ret kuralı tuttu: değer yalnızca JSON'da; uyarı ve bulgular CC'yi kullanır."""
        inner = "".join(f"        if x == {i}:\n            return {i}\n" for i in range(30))
        root = tmp_path / "p"
        root.mkdir()
        (root / "m.py").write_text(
            f"def f(x):\n    def g():\n{inner}    return g\n", encoding="utf-8"
        )
        config = load_config(search_from=root)
        report = scan_project(root, config)
        function = report.modules[0].functions[0]
        assert function.cyclomatic_complexity_with_nested == 31

        console = Console(width=200, no_color=True, record=True)
        assert render_report(report, config, console) == 0
        # Başlıktaki yol çıkarılır: pytest'in klasörü `pytest-316` olabilir.
        text = " ".join(console.export_text().split()).replace(str(root), "")
        assert "31" not in text and "nested" not in text
        assert findings(report.to_dict(), config) == set()


class TestMovingIsNotReducing:
    @pytest.mark.parametrize("wrap", [str, as_method])
    def test_the_row_says_so_and_the_verdict_stays(self, tmp_path, wrap):
        delta = diff_reports(
            scan(tmp_path, "a", wrap(FLAT)),
            scan(tmp_path, "b", wrap(MOVED)),
        )
        (entity,) = delta.entities
        assert entity.moved_to_nested == ("f",)
        assert entity.to_dict()["moved_to_nested"] == ["f"]
        metric = "CC" if entity.kind == "function" else "WMC"
        assert entity.metrics[metric].improved is True

        expected = NOTE if entity.kind == "function" else f"{NOTE} (f)"
        console = Console(width=240, no_color=True, record=True)
        render_verify(delta, console)
        assert expected in console.export_text()
        assert f"{metric} 5→2" in verify_markdown(delta)
        assert expected in verify_markdown(delta)
        assert expected in _changes(entity)

    def test_the_verdict_is_still_improved_when_only_cc_changes(self):
        def report(cc, whole):
            unit = {
                "name": "f",
                "cyclomatic_complexity": cc,
                "cyclomatic_complexity_with_nested": whole,
            }
            return {"schema_version": 4, "modules": [{"module": "m", "functions": [unit]}]}

        (entity,) = diff_reports(report(12, 12), report(4, 12)).entities
        assert entity.summarise() == IMPROVED and entity.nested_note == NOTE
        # Yarısı taşınmış, yarısı azalmış: toplam düştü, not yok.
        (entity,) = diff_reports(report(12, 12), report(4, 9)).entities
        assert entity.nested_note == ""
        # CC artmış: not yok.
        (entity,) = diff_reports(report(4, 4), report(6, 9)).entities
        assert entity.nested_note == ""
        # Alanı olmayan eski rapor: iddia yok.
        (entity,) = diff_reports(report(12, None), report(4, 12)).entities
        assert entity.nested_note == ""

    def test_a_real_reduction_has_no_note(self, tmp_path):
        delta = diff_reports(scan(tmp_path, "a", FLAT), scan(tmp_path, "b", REDUCED))
        assert delta.entities[0].moved_to_nested == ()
        assert NOTE not in verify_markdown(delta)

    def test_methods_sharing_a_name_are_not_matched(self):
        """Property ve setter'ı aynı adı taşır; hangisi hangisi bilinmez."""

        def report(cc):
            unit = {
                "name": "size",
                "cyclomatic_complexity": cc,
                "cyclomatic_complexity_with_nested": 12,
            }
            cls = {"name": "C", "methods": [unit, unit]}
            return {"schema_version": 4, "modules": [{"module": "m", "classes": [cls]}]}

        (entity,) = diff_reports(report(12), report(4)).entities
        assert entity.moved_to_nested == ()

    def test_the_diff_is_json_serialisable(self, tmp_path):
        delta = diff_reports(scan(tmp_path, "a", FLAT), scan(tmp_path, "b", MOVED))
        assert '"moved_to_nested": ["f"]' in json.dumps(delta.to_dict())

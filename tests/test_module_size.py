"""K23: modül boyutu üç alanda; eşiksiz, yalnızca JSON'da."""

import ast
import json
import sys
from pathlib import Path

import pytest

from rlens.analysis.func_metrics import total_complexity
from rlens.analysis.scanner import scan_project
from rlens.config import load_config
from rlens.diff.baseline import findings
from rlens.report.terminal import build_module_table
from rlens.verify.diff import diff_reports

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "examples" / "messy_project"
FIELDS = ("function_count", "class_count", "total_complexity")

#: Kararlar, elle: gövdede ifexp 1; f'de if, for, if, and = 4; __init__'te or 1.
#: Toplam 1 + 6 = 7.
BEFORE = """
import sys
LIMIT = 1 if sys.argv else 2

def f(x):
    if x:
        return 1
    for i in x:
        if i and x:
            return i

class C:
    def __init__(self, a):
        self.a = a or 0
    def m(self):
        return self.a
"""

#: Aynı kod, döngü yardımcı fonksiyonda.
AFTER = BEFORE.replace(
    "    for i in x:\n        if i and x:\n            return i\n",
    "    return scan(x)\n\ndef scan(x):\n"
    "    for i in x:\n        if i and x:\n            return i\n",
)


def scan(tmp_path: Path, name: str, source: str) -> dict:
    root = tmp_path / name
    root.mkdir()
    (root / "m.py").write_text(source, encoding="utf-8")
    return scan_project(root, load_config(search_from=root)).to_dict()


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("", 1),
        ("NAMES = {'a': 1, 'b': 2}\n", 1),
        (BEFORE, 7),
        (AFTER, 7),
        # Koşullu tanım: if + içindeki while.
        ("if X:\n    def f():\n        while X:\n            pass\n", 3),
        # Varsayılan değer ve dekoratör modül yüklenirken çalışır: or, or.
        ("@d(1 or 2)\ndef f(x=3 or 4):\n    pass\n", 3),
        # try/except 1, iki case 2, comprehension 1 + bir koşul 1.
        (
            "try:\n    import a\nexcept ImportError:\n    a = None\n"
            "match a:\n    case 1:\n        pass\n    case _:\n        pass\n"
            "B = [i for i in a if i]\n",
            6,
        ),
    ],
)
def test_total_complexity_by_hand(source, expected):
    assert total_complexity(ast.parse(source)) == expected


def test_report_fields(tmp_path):
    [module] = scan(tmp_path, "p", BEFORE)["modules"]
    assert [module[field] for field in FIELDS] == [1, 1, 7]


def test_counts_follow_the_reported_units(tmp_path):
    """Metot, `@overload` taslağı ve koşullu tanım fonksiyon sayılmaz."""
    source = (
        "from typing import overload\n"
        "@overload\ndef f(x: int) -> int: ...\n"
        "@overload\ndef f(x: str) -> str: ...\n"
        "def f(x):\n    return x\n"
        "if f:\n    def g():\n        pass\n"
        "class C:\n    def m(self):\n        pass\n"
    )
    [module] = scan(tmp_path, "p", source)["modules"]
    assert [module[field] for field in FIELDS] == [1, 1, 2]


def test_matches_the_measured_definition():
    """Ürün, K23'te ölçülen aday M ile ve kendi listeleriyle aynı olmalı."""
    sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))
    from module_size import sizes

    report = scan_project(FIXTURE, load_config(search_from=FIXTURE)).to_dict()
    assert report["modules"]
    for module in report["modules"]:
        tree = ast.parse((FIXTURE / module["path"]).read_text(encoding="utf-8"))
        found = sizes(tree)
        assert [module[field] for field in FIELDS] == [
            found["functions"],
            found["classes"],
            found["M"],
        ]


def test_json_only(tmp_path):
    """Terminalde sütun, ratchet'te bulgu yok; modül ne kadar büyük olursa olsun."""
    body = "".join(f"def f{i}(x):\n    return x or {i}\n\n" for i in range(60))
    (tmp_path / "m.py").write_text(body, encoding="utf-8")
    config = load_config(search_from=tmp_path)
    report = scan_project(tmp_path, config)
    [module] = report.to_dict()["modules"]
    assert [module[field] for field in FIELDS] == [60, 0, 61]
    assert not findings(report.to_dict(), config)

    report.arch_enabled = True  # tablo yalnızca katman analizi açıkken basılır
    table = build_module_table(report)
    assert [column.header for column in table.columns] == ["Module", "Layer", "Ca", "Ce", "I"]


def test_verify_does_not_compare_them(tmp_path):
    """Değer değişse de delta çıkmaz (Karar 4)."""
    before = scan(tmp_path, "a", BEFORE)
    after = scan(tmp_path, "b", BEFORE + "\nEXTRA = 1 if LIMIT else 2\n")
    assert after["modules"][0]["total_complexity"] == 8
    result = json.dumps(diff_reports(before, after).to_dict())
    assert not any(field in result for field in FIELDS)

"""K19: `data_class` adayları (`experiments/hardening/data_class_gate.py`).

Beklenen değerler tanımlardan elle çıkarıldı (`docs/v2-tanim-kararlari.md` K19).
"""

import ast
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from data_class_gate import RULES, candidate, summary  # noqa: E402


def measure(source: str):
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef))
    return candidate(node, project="p", kind="library", path="m.py")


def fired(source: str) -> set[str]:
    found = measure(source)
    return {rule for rule in RULES if found and found.fires(rule)}


PRIVATE = """
class A:
    def __init__(self, x):
        self._x = x

    def x(self):
        return self._x
"""


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (PRIVATE, {"old", "Y0", "Y1", "Y2"}),
        # Attribute public: DAM 0, eski kural kaçırır.
        (PRIVATE.replace("_x", "value"), {"Y0", "Y1", "Y2"}),
        # Kendi verisi yok; okunan ad başka yerden gelir.
        ("class A:\n    def x(self):\n        return self._x\n", {"Y0"}),
        # Alan bildirir ama erişimci başka bir nesneyi okur (graphene deyimi).
        (
            "class A:\n    x = 1\n\n    @staticmethod\n"
            "    def resolve_x(root):\n        return root.x\n",
            {"Y0", "Y1"},
        ),
        # Döndürülen ad sınıfta tanımlı değil (strawberry-django deyimi).
        ("class A:\n    y: int\n\n    def x(self):\n        return self.x\n", {"Y0", "Y1"}),
        # Hesap yapan sınıf hiçbir kurala girmez.
        ("class A:\n    y = 1\n\n    def x(self):\n        return self.y + 1\n", set()),
    ],
)
def test_which_rules_fire(source, expected):
    assert fired(source) == expected


def test_summary_counts_the_classes_whose_lcom4_the_label_explains():
    two = """
class B:
    def __init__(self, x, y):
        self.x_value = x
        self.y_value = y

    def x(self):
        return self.x_value

    def y(self):
        return self.y_value
"""
    result = summary([measure(PRIVATE), measure(two)])
    assert result["old"] == {"classes": 1, "lcom4_at_least_2": 0}
    assert result["Y2"] == {"classes": 2, "lcom4_at_least_2": 1}

"""K22 ölçümü (`experiments/hardening/nested_complexity.py`): elle hesaplanmış değerler."""

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from nested_complexity import decisions, nested_functions, summed  # noqa: E402

from rlens.analysis.func_metrics import cyclomatic_complexity  # noqa: E402


def func(source: str) -> ast.FunctionDef:
    return ast.parse(source).body[0]


FLAT = """
def f(x):
    if x:
        return 1
    for i in x:
        if i and x:
            return i
"""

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


def test_moving_code_into_a_closure_changes_cc_but_not_d():
    """FLAT: 1 + if + for + if + and = 5. MOVED: kendi 2, içteki 4."""
    assert [cyclomatic_complexity(func(s)) for s in (FLAT, MOVED)] == [5, 2]
    assert [decisions(func(s)) for s in (FLAT, MOVED)] == [5, 5]
    assert [summed(func(s)) for s in (FLAT, MOVED)] == [5, 6]


def test_every_depth_and_methods_of_local_classes_count():
    node = func(
        """
def outer():
    if True:
        class Local:
            def method(self, a):
                def deep():
                    return 1 if a else 2
                while a:
                    pass
    return Local
"""
    )
    assert [f.name for f in nested_functions(node)] == ["method", "deep"]
    # outer if, method while, deep ifexp → 1 + 3; S: 2 + 2 + 2.
    assert (cyclomatic_complexity(node), decisions(node), summed(node)) == (2, 4, 6)


def test_a_plain_decorator_gains_nothing_under_d():
    node = func("def deco(f):\n    def wrapper(*a):\n        return f(*a)\n    return wrapper\n")
    assert (cyclomatic_complexity(node), decisions(node), summed(node)) == (1, 1, 2)

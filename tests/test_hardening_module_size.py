"""K23 ölçümü (`experiments/hardening/module_size.py`): elle hesaplanmış değerler."""

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from module_size import sizes, spearman  # noqa: E402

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

AFTER = BEFORE.replace(
    "    for i in x:\n        if i and x:\n            return i\n",
    "    return scan(x)\n\ndef scan(x):\n"
    "    for i in x:\n        if i and x:\n            return i\n",
)


def test_hand_computed_candidates():
    """Kararlar: ifexp 1, f'de 4, __init__'te 1. f = 5, m = 1, __init__ = 2."""
    found = sizes(ast.parse(BEFORE))
    assert (found["functions"], found["classes"], found["methods"]) == (1, 1, 1)
    assert found["every_function"] == 3
    assert (found["R"], found["T"], found["M"]) == (5 + 1, 5 + 1 + 2, 1 + 6)


def test_extracting_a_helper_changes_r_and_t_but_not_m():
    before, after = sizes(ast.parse(BEFORE)), sizes(ast.parse(AFTER))
    assert after["functions"] == 2
    assert after["R"] - before["R"] == after["T"] - before["T"] == 1
    assert after["M"] == before["M"]


def test_a_module_of_data_has_no_complexity():
    found = sizes(ast.parse("NAMES = {'a': 1, 'b': 2}\n"))
    assert (found["R"], found["T"], found["M"]) == (0, 0, 1)


def test_spearman_ranks_ties():
    assert spearman([1, 2, 3], [10, 20, 30]) == 1
    assert spearman([1, 1, 1], [1, 2, 3]) is None

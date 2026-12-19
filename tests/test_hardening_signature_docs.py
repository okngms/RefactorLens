"""K20 ölçümü: dondurulmuş şema 3 LOC'u ve özet (`experiments/hardening/signature_docs.py`)."""

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from signature_docs import schema_3_loc, summarise  # noqa: E402

from rlens.analysis.func_metrics import code_lines, function_loc  # noqa: E402

SOURCE = """def f(
    a: Annotated[
        int,
        Doc("belge"),
    ],
):
    '''Docstring.'''
    return a
"""


def test_schema_3_still_counts_the_embedded_doc():
    """Elle: docstring hariç 7 satır; `Doc` satırı şema 4'te düşer."""
    node, lines = ast.parse(SOURCE).body[0], code_lines(SOURCE)
    assert schema_3_loc(node, lines) == 7
    assert function_loc(node, lines) == 6


def test_summary_counts_both_sides():
    """İki koşul birden: 40 satır ve dallanma. `flat` uzun ama düz."""
    summary = summarise([("long", 12, 60, 30), ("flat", 1, 90, 45), ("same", 12, 50, 50)])
    assert (summary["functions"], summary["changed"]) == (3, 2)
    assert summary["schema_3"] == {
        "total_loc": 200,
        "median_loc": 60,
        "loc_at_least_40": 3,
        "long_method": 2,
    }
    assert summary["schema_4"] == {
        "total_loc": 125,
        "median_loc": 45,
        "loc_at_least_40": 2,
        "long_method": 1,
    }
    assert summary["largest_changes"][0]["name"] == "flat"

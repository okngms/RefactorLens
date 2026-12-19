"""K21 etki ölçümü (`experiments/hardening/import_fix_effect.py`)."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from import_fix_effect import coupling, effect, old_graph  # noqa: E402

from rlens.analysis.parser import parse_project  # noqa: E402
from rlens.config import load_config  # noqa: E402


def test_effect_on_a_hand_checked_package(tmp_path):
    """Eski: `api → graphql` sahte kenarı ve takma ad. Yeni: ikisi de yok."""
    root = tmp_path / "shop"
    files = {
        "rlens.yaml": "arch:\n  enabled: true\n",
        "__init__.py": "",
        "graphql.py": "class Money:\n    pass\n",
        "api.py": "from graphql import Money as M\n\n\nclass Api:\n    price = M()\n",
        "views.py": "from . import api\n",
    }
    for name, text in files.items():
        (tmp_path / "shop").mkdir(exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    modules, _ = parse_project(root, (".",), ())
    # Eski kural köke `from . import api`'yi atar: tek kenar api → graphql.
    assert coupling(old_graph(modules, "shop")) == {
        "__init__": (0, 0),
        "api": (0, 1),
        "graphql": (1, 0),
        "views": (0, 0),
    }
    result = effect(root, load_config(search_from=root), root)
    assert result["modules"] == 4
    # Yeni: views → api ve views → __init__; api → graphql yok.
    assert result["ca"]["up"] == 2 and result["ca"]["down"] == 1
    assert result["ce"]["up"] == 1 and result["ce"]["down"] == 1
    assert result["dcc"]["dcc_changed"] == [["api:Api", 1, 0]]
    assert result["layers"] is None

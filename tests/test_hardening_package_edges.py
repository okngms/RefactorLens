"""K25 ölçümü: `from paket import altmodül` paket kenarı (`package_edges.py`).

`today` dondurulmuş eski kuralla, `A` ürünle aynı olmalı. Ürünün kendi testleri
`test_import_cycles.py::TestPackageEdge`'dedir.
"""

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HARDENING = REPO_ROOT / "experiments" / "hardening"
sys.path.insert(0, str(HARDENING))

from package_edges import (  # noqa: E402
    CANDIDATES,
    MIN_PROJECTS,
    build_graph,
    measure_modules,
    pairs,
    product_with,
    root_differences,
    upgrade_trial,
)
from retired_imports import build_k21_graph  # noqa: E402

from rlens.analysis.imports import build_import_graph, root_package_name  # noqa: E402
from rlens.analysis.parser import parse_project  # noqa: E402
from rlens.analysis.scanner import scan_project  # noqa: E402
from rlens.config import load_config  # noqa: E402


def parsed(root: Path, files: dict[str, str]):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return parse_project(root, (".",), ())[0]


def package_edge(tmp_path: Path, statement: str, init: str = "", where: str = "pkg/user.py") -> str:
    """`where`'deki ifadenin `pkg`'ye kenar kurduğu adaylar; `pkg.mod` kenarı hep olmalı."""
    files = {"pkg/__init__.py": init, "pkg/mod.py": "", "pkg/other.py": "", where: statement}
    modules = parsed(tmp_path, files)
    source = where.removesuffix(".py").replace("/", ".")
    kept = []
    for candidate in CANDIDATES:
        found = {t for s, t in pairs(build_graph(modules, None, candidate)) if s == source}
        if "mod" in statement:
            assert "pkg.mod" in found
        if "pkg" in found:
            kept.append(candidate)
    return " ".join(kept)


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("from . import mod\n", "today"),
        ("from . import mod as m, other\n", "today"),
        ("from pkg import mod\n", "today"),
        ("def f():\n    from . import mod\n", "today"),
        # En az bir ad alt modül değil: nesne ya da taranmayan modül.
        ("from . import mod, thing\n", "today A B"),
        ("from pkg import mod, thing\n", "today A B"),
        ("from pkg import *\n", "today A B"),
        ("from . import *\n", "today A B"),
        # Etkilenmeyen biçimler: hiçbir kuralda pakete kenar kurmazlar.
        ("from .mod import f\n", ""),
        ("import pkg.mod\n", ""),
    ],
)
def test_which_statements_keep_the_package_edge(tmp_path, statement, expected):
    assert package_edge(tmp_path, statement) == expected


def test_a_second_statement_can_still_need_the_package(tmp_path):
    assert package_edge(tmp_path, "from . import mod\nfrom . import thing\n") == "today A B"


def test_from_a_subpackage(tmp_path):
    assert package_edge(tmp_path, "from .. import mod\n", where="pkg/sub/user.py") == "today"


@pytest.mark.parametrize(
    "init",
    [
        "def mod(): ...\n",
        "class mod: ...\n",
        "mod = 1\n",
        "mod: int = 1\n",
        "a, (mod, b) = 1, (2, 3)\n",
        "from .mod import mod\n",
        "from .mod import f as mod\n",
        "from . import other as mod\n",
        "import mod\n",
        "import json as mod\n",
        # Koşullu bağlama yüklemede çalışabilir.
        "try:\n    from .mod import mod\nexcept ImportError:\n    mod = None\n",
        "if x:\n    pass\nelse:\n    mod = 1\n",
        "with x as mod:\n    pass\n",
        "for mod in x:\n    pass\n",
        "from . import mod\nmod = 1\n",
    ],
)
def test_a_shadowing_binding_keeps_the_edge_only_in_b(tmp_path, init):
    assert package_edge(tmp_path, "from . import mod\n", init) == "today B"


@pytest.mark.parametrize(
    "init",
    [
        "from . import mod\n",
        "from . import mod as mod\n",
        "from pkg import mod\n",
        "import pkg.mod as mod\n",
        "import pkg.mod\n",
        "from .mod import f\n",
        "from .mod import *\n",
        "mod: int\n",
        "def f():\n    mod = 1\n",
        "class C:\n    mod = 1\n",
        "if TYPE_CHECKING:\n    from .mod import mod\n",
        "if __name__ == '__main__':\n    mod = 1\n",
    ],
)
def test_these_do_not_shadow(tmp_path, init):
    assert package_edge(tmp_path, "from . import mod\n", init) == "today"


def test_shadowing_of_one_name_is_enough(tmp_path):
    assert package_edge(tmp_path, "from . import other, mod\n", "def mod(): ...\n") == "today B"


#: Her biçim: kökün ve alt paketin `__init__`'i, göreli, mutlak, gölgeli, karışık.
PACKAGE = {
    "__init__.py": "from .cli import main\nfrom . import core\nfrom .core import tool\n",
    "cli.py": "from . import core\nfrom . import tool\n",
    "core.py": "def f():\n    from pkg import tool\n",
    "tool.py": "from pkg import core, main\nfrom .sub import deep\n",
    "sub/__init__.py": "from pkg.sub import deep\nfrom . import side as side\ndeep = 1\n",
    "sub/deep.py": "from pkg import sub\nfrom .. import cli\n",
    "sub/side.py": "from . import deep\nfrom pkg.sub import side\n",
}


class TestScanRoot:
    @pytest.mark.parametrize("candidate", CANDIDATES)
    def test_same_edges_from_both_roots(self, tmp_path, candidate):
        modules = parsed(tmp_path / "pkg", PACKAGE)
        assert root_package_name(tmp_path / "pkg") == "pkg"
        assert root_differences(modules, "pkg", candidate) == 0

    def test_the_rule_applies_to_the_scan_root_itself(self, tmp_path):
        modules = parsed(tmp_path / "pkg", PACKAGE)

        def targets(candidate, source):
            found = pairs(build_graph(modules, "pkg", candidate))
            return {target for origin, target in found if origin == source}

        # `tool`, kökün `__init__`'inde `.core`'dan gelen nesnedir; `core` değildir.
        assert targets("today", "cli") == targets("B", "cli") == {"core", "tool", "__init__"}
        assert targets("A", "cli") == {"core", "tool"}
        # `main` alt modül değil.
        assert "__init__" in targets("A", "tool")
        # Kendi içindeki `from . import core` paketi kendisine bağlamaz.
        assert targets("A", "__init__") == targets("today", "__init__") == {"cli", "core"}

    def test_measure_runs_every_check(self, tmp_path):
        """`today` eski kuralla, `A` ürünle aynı ve kökten bağımsız değilse durur."""
        result = measure_modules(parsed(tmp_path / "pkg", PACKAGE), "pkg")
        assert result["scan_root_differences"] == dict.fromkeys(CANDIDATES, 0)
        # İki yerde fark var: `tool` kökte, `deep` alt pakette gölgeli.
        found = {(row["source"], row["target"]) for row in result["B_not_A"]}
        assert ("cli", "__init__") in found and ("sub.side", "sub") in found


def test_a_is_the_product_and_today_is_the_retired_rule(tmp_path):
    modules = parsed(tmp_path / "pkg", PACKAGE)
    product, retired = build_import_graph(modules, "pkg"), build_k21_graph(modules, "pkg")
    assert build_graph(modules, "pkg", "A") == product
    assert build_graph(modules, "pkg", "today") == retired
    assert product != retired


def test_only_the_module_level_of_the_scan_changes(tmp_path):
    """DCC `_Resolver`'ı kullanır, `_targets`'ı değil: sınıf ölçüleri aynı kalır."""
    parsed(
        tmp_path,
        {
            "rlens.yaml": "{}\n",
            "pkg/__init__.py": "from .shop import Shop\n",
            "pkg/money.py": "class Money: ...\n",
            "pkg/shop.py": (
                "from . import money\nfrom .money import Money as M\n\n\n"
                "class Shop:\n    def f(self):\n        return M(), money.Money()\n"
            ),
        },
    )
    config = load_config(tmp_path / "rlens.yaml")
    reports = {}
    for candidate in ("today", "A"):
        with product_with(candidate):
            reports[candidate] = scan_project(tmp_path, config).to_dict()
    today, a = reports["today"], reports["A"]
    assert [m["classes"] for m in today["modules"]] == [m["classes"] for m in a["modules"]]
    assert next(m for m in a["modules"] if m["module"] == "pkg.shop")["classes"][0]["dcc"] == 1
    assert [v["members"] for v in today["violations"]] == [["pkg", "pkg.shop"]]
    assert a["violations"] == []


@pytest.mark.parametrize("candidate", CANDIDATES)
def test_an_old_baseline_fails_the_gate_when_the_cycle_shrinks(tmp_path, candidate):
    """Yükseltme etkisi: küçülen döngü yeni ad alır, eski baseline onu tanımaz."""
    found = upgrade_trial(tmp_path, candidate)
    assert found["accepted"] == ["violation LV-CYCLE pkg ↔ pkg.a ↔ pkg.b"]
    assert found["gating_without_baseline"] == []
    shrunk = [] if candidate == "today" else ["violation LV-CYCLE pkg.a ↔ pkg.b"]
    assert found["gating_with_baseline"] == shrunk


# --------------------------------------------------------------------------- #
# Kayıtlı korpus ölçümü
# --------------------------------------------------------------------------- #

MEASURED = json.loads((HARDENING / "results" / "package-edges.json").read_text(encoding="utf-8"))
K21 = json.loads((HARDENING / "results" / "cycle-kinds.json").read_text(encoding="utf-8"))


def test_recorded_result_follows_the_selection_rule():
    differs = [n for n, p in MEASURED["projects"].items() if p["firm_differs_B_A"]]
    assert differs == MEASURED["firm_differs_B_A_in"]
    assert MEASURED["chosen"] == ("B" if len(differs) >= MIN_PROJECTS else "A")


def test_recorded_scan_root_differences_are_zero():
    rows = [p["scan_root_differences"] for p in MEASURED["projects"].values()]
    assert len(rows) == 26
    packages = [row for row in rows if row["today"] is not None]
    assert len(packages) == 22
    assert all(row == dict.fromkeys(CANDIDATES, 0) for row in packages)


def test_recorded_result_agrees_with_k21():
    k21 = K21["root_strict"]
    assert MEASURED["today"]["firm"] == k21["D1"]
    assert MEASURED["today"]["deferred"] == k21["deferred_D1"]
    assert MEASURED["today"]["edges"] == K21["edges"]["root_strict"]
    assert MEASURED["A"]["firm"] == k21["D1_no_package_edge"]
    assert MEASURED["k21_disagreements"] == {}


def test_the_decision_document_quotes_the_recorded_numbers():
    text = (REPO_ROOT / "docs" / "v2-tanim-kararlari.md").read_text(encoding="utf-8")
    section = text.split("## K25 ")[1].split("\n## ")[0]

    def cell(candidate: str, key: str) -> str:
        row = MEASURED[candidate][key]
        return " / ".join(
            f"{row[k]:,}".replace(",", " ") for k in ("cycles", "modules", "projects")
        )

    for key in ("firm", "deferred"):
        assert f"| {' | '.join(cell(c, key) for c in CANDIDATES)} |" in section
    edges = (f"{MEASURED[c]['edges']:,}".replace(",", " ") for c in CANDIDATES)
    assert f"| {' | '.join(edges)} |" in section

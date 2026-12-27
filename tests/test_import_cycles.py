"""K21: import çözümü, kesin ve ertelenmiş döngüler, ertelemenin çözüm sayılmaması."""

import ast
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from rich.console import Console

from rlens.advise.selector import select_targets
from rlens.analysis.architecture import LV_CYCLE, analyse_project
from rlens.analysis.imports import (
    ROOT_MODULE,
    build_import_graph,
    import_kinds,
    relative_name,
    root_package_name,
)
from rlens.analysis.parser import parse_project
from rlens.analysis.scanner import scan_project
from rlens.config import load_config
from rlens.report.architecture import render_architecture
from rlens.report.terminal import render_report
from rlens.report.verify import render_verify, verify_markdown
from rlens.verify.diff import diff_reports


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in {"rlens.yaml": "arch:\n  enabled: true\n", **files}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def edges(root: Path) -> set[tuple[str, str]]:
    modules, _ = parse_project(root, (".",), ())
    graph = build_import_graph(modules, root_package=root_package_name(root))
    return {(edge.source, edge.target) for edge in graph.edges}


def arch(root: Path):
    return analyse_project(root, load_config(search_from=root))


def scan(root: Path) -> dict:
    return scan_project(root, load_config(search_from=root)).to_dict()


def text_of(render, *args) -> str:
    console = Console(width=200, no_color=True, record=True)
    render(*args, console)
    return console.export_text()


# --------------------------------------------------------------------------- #
# Ad çözümü: Karar 4, 5, 6
# --------------------------------------------------------------------------- #


class TestAbsoluteImports:
    def test_a_module_inside_a_package_is_not_a_bare_name(self, tmp_path):
        """`app/cli.py`'deki `import json` standart kütüphanedir, `app/json.py` değil."""
        write(
            tmp_path,
            {
                "app/__init__.py": "",
                "app/json.py": "",
                "app/cli.py": "import json\nimport app.json\n",
                "app/core.py": "import json\n",
            },
        )
        assert edges(tmp_path) == {("app.cli", "app.json")}

    def test_bare_name_in_a_package_root_has_no_exception(self, tmp_path):
        """Standart kütüphanede olmayan ad da bağlanmaz (saleor `graphql`)."""
        root = write(
            tmp_path / "shop",
            {
                "__init__.py": "",
                "typing.py": "",
                "graphql/__init__.py": "",
                "api.py": "import typing\nimport graphql\nfrom graphql import parse\n",
                "views.py": "import shop.graphql\nfrom shop.typing import T\n",
            },
        )
        assert edges(root) == {("views", "graphql"), ("views", "typing")}

    def test_a_source_root_without_init_still_matches_by_suffix(self, tmp_path):
        write(
            tmp_path,
            {"src/api.py": "from domain.core import x\n", "src/domain/core.py": "x = 1\n"},
        )
        assert edges(tmp_path) == {("src.api", "src.domain.core")}

    def test_the_root_package_itself_is_a_target(self, tmp_path):
        root = write(
            tmp_path / "flask",
            {
                "__init__.py": "",
                "a.py": "import flask\n",
                "b.py": "from flask import Flask\n",
                "c.py": "from . import x\n",
                "d.py": "import flask.a\n",
            },
        )
        assert edges(root) == {
            ("a", ROOT_MODULE),
            ("b", ROOT_MODULE),
            ("c", ROOT_MODULE),
            ("d", "a"),
        }


class TestRelativeImports:
    @pytest.mark.parametrize("is_package", [False, True])
    @pytest.mark.parametrize("module", ["a", "pkg.a", "pkg.sub.a"])
    @pytest.mark.parametrize("level", [1, 2, 3])
    @pytest.mark.parametrize("name", [None, "models", "models.user"])
    def test_follows_python(self, module, is_package, level, name):
        """Beklenen değer `importlib`'den: kural kendi koduyla sınanmaz."""
        package = f"root.{module}" if is_package else f"root.{module}".rpartition(".")[0]
        try:
            full = importlib.util.resolve_name("." * level + (name or ""), package)
        except ImportError:
            expected = None
        else:
            expected = full.removeprefix("root").removeprefix(".")
        assert relative_name(module, is_package, level, name) == expected

    def test_init_is_its_own_package(self, tmp_path):
        """Düzeltilen hata: `pkg/a/__init__.py`'de `.models`, `pkg.models` oluyordu."""
        write(
            tmp_path,
            {
                "pkg/__init__.py": "",
                "pkg/models.py": "",
                "pkg/a/__init__.py": "from .models import A\n",
                "pkg/a/models.py": "",
            },
        )
        assert edges(tmp_path) == {("pkg.a", "pkg.a.models")}

    def test_a_missing_relative_target_is_not_searched_elsewhere(self, tmp_path):
        write(
            tmp_path,
            {
                "pkg/__init__.py": "",
                "pkg/gone.py": "",
                "pkg/a/__init__.py": "from .gone import y\n",
            },
        )
        assert edges(tmp_path) == set()

    def test_leaving_the_root_and_coming_back(self, tmp_path):
        """Kök `sqlalchemy/orm`: `..orm.context` kökün içidir, `..util` değildir."""
        write(
            tmp_path / "sqlalchemy",
            {
                "__init__.py": "",
                "util.py": "",
                "orm/__init__.py": "",
                "orm/context.py": "",
                "orm/util.py": "",
                "orm/events.py": "from ..orm.context import Q\nfrom ..util import x\n",
            },
        )
        assert edges(tmp_path / "sqlalchemy" / "orm") == {("events", "context")}


def package(tmp_path: Path, statement: str, where: str = "pkg/user.py", init: str = "") -> set[str]:
    """`where`'deki ifadenin kurduğu kenarların hedefleri."""
    files = {"pkg/__init__.py": init, "pkg/mod.py": "", "pkg/other.py": "", where: statement}
    source = where.removesuffix(".py").replace("/", ".").removesuffix(".__init__")
    return {target for origin, target in edges(write(tmp_path, files)) if origin == source}


class TestPackageEdge:
    """K25: `from paket import altmodül` yalnızca alt modüle bağlanır."""

    @pytest.mark.parametrize(
        ("statement", "expected"),
        [
            ("from . import mod\n", {"pkg.mod"}),
            ("from . import mod as m, other\n", {"pkg.mod", "pkg.other"}),
            ("from pkg import mod\n", {"pkg.mod"}),
            # En az bir ad taranan alt modül değil: nesne ya da `*`.
            ("from . import mod, thing\n", {"pkg", "pkg.mod"}),
            ("from pkg import mod, thing\n", {"pkg", "pkg.mod"}),
            ("from . import thing\n", {"pkg"}),
            ("from . import *\n", {"pkg"}),
            ("from pkg import *\n", {"pkg"}),
            # İki ifade tek ifadeyle aynı sonucu verir.
            ("from . import mod\nfrom . import thing\n", {"pkg", "pkg.mod"}),
            # Aynı bağımlılığın diğer yazılışları.
            ("from .mod import f\n", {"pkg.mod"}),
            ("import pkg.mod\n", {"pkg.mod"}),
        ],
    )
    def test_targets(self, tmp_path, statement, expected):
        assert package(tmp_path, statement) == expected

    def test_a_subpackage_is_a_submodule(self, tmp_path):
        files = {"pkg/__init__.py": "", "pkg/sub/__init__.py": "", "pkg/a.py": "from . import sub"}
        assert edges(write(tmp_path, files)) == {("pkg.a", "pkg.sub")}

    def test_from_a_subpackage(self, tmp_path):
        assert package(tmp_path, "from .. import mod\n", "pkg/sub/user.py") == {"pkg.mod"}
        assert package(tmp_path, "from .. import thing\n", "pkg/sub/user.py") == {"pkg"}

    def test_the_init_itself(self, tmp_path):
        assert package(tmp_path, "from . import mod, thing\n", "pkg/__init__.py") == {"pkg.mod"}

    def test_a_module_outside_the_scan_keeps_the_package(self, tmp_path):
        """Dışlanan `gen` nesneden ayırt edilemez."""
        files = {"pkg/__init__.py": "", "pkg/gen.py": "", "pkg/a.py": "from . import gen\n"}
        modules, _ = parse_project(write(tmp_path, files), (".",), ("pkg/gen.py",))
        assert "pkg.gen" not in {module.module for module in modules}
        assert [(e.source, e.target) for e in build_import_graph(modules).edges] == [
            ("pkg.a", "pkg")
        ]

    @pytest.mark.parametrize("statement", ["from . import mod", "from pkg import mod"])
    def test_the_scan_root_follows_the_same_rule(self, tmp_path, statement):
        files = {"__init__.py": "", "mod.py": "", "a.py": f"{statement}\n"}
        assert edges(write(tmp_path / "pkg", files)) == {("a", "mod")}
        (tmp_path / "pkg" / "a.py").write_text(f"{statement}, thing\n", encoding="utf-8")
        assert edges(tmp_path / "pkg") == {("a", "mod"), ("a", ROOT_MODULE)}

    def test_a_deferred_import(self, tmp_path):
        write(
            tmp_path, {"p/__init__.py": "", "p/m.py": "", "p/a.py": "def f():\n    from . import m"}
        )
        graph = arch(tmp_path).graph
        assert [(e.source, e.target, e.weak) for e in graph.edges] == [("p.a", "p.m", True)]
        assert [(d.target, d.kind, d.lineno) for d in graph.deferred_imports] == [
            ("p.m", "function", 2)
        ]

    #: `lib.x` iki yerde var: ad belirsizdir. `lib.y` yalnızca birinde.
    AMBIGUOUS = {"one/lib/x.py": "", "two/lib/x.py": "", "two/lib/y.py": ""}

    def test_an_ambiguous_name_is_not_a_submodule(self, tmp_path):
        files = {**self.AMBIGUOUS, "lib/__init__.py": "", "a.py": "from lib import x\n"}
        modules, _ = parse_project(write(tmp_path, files), (".",), ())
        graph = build_import_graph(modules)
        assert [(e.source, e.target) for e in graph.edges] == [("a", "lib")]

    def test_an_ambiguous_name_alone_stays_unresolved(self, tmp_path):
        files = {**self.AMBIGUOUS, "a.py": "from lib import x\n", "b.py": "from lib import y\n"}
        modules, _ = parse_project(write(tmp_path, files), (".",), ())
        graph = build_import_graph(modules)
        assert [(e.source, e.target) for e in graph.edges] == [("b", "two.lib.y")]
        (unresolved,) = graph.unresolved
        assert (unresolved.source, unresolved.text) == ("a", "from lib import x")
        assert "ambiguous: matches one.lib.x, two.lib.x" in unresolved.reason

    def test_no_false_cycle_through_the_package(self, tmp_path):
        """click fe3ad76e'nin küçük benzeri: `termui`, `_compat` modülünü alıyor."""
        files = {
            "click/__init__.py": "from .core import Command\nfrom .termui import echo\n",
            "click/core.py": "from . import types\nfrom .termui import echo\n",
            "click/termui.py": "from . import _compat\n",
            "click/types.py": "",
            "click/_compat.py": "",
        }
        report = arch(write(tmp_path, files)).report
        assert report.violations == [] and report.deferred_cycles == []

    def test_a_real_cycle_is_still_found_without_the_package(self, tmp_path):
        files = {
            "pkg/__init__.py": "from .a import f\n",
            "pkg/a.py": "from . import b\n",
            "pkg/b.py": "from . import a\n",
        }
        report = arch(write(tmp_path, files)).report
        assert [v.members for v in report.violations] == [("pkg.a", "pkg.b")]

    def test_a_cycle_through_an_object_of_the_package_is_still_found(self, tmp_path):
        files = {"pkg/__init__.py": "from .a import f\nX = 1\n", "pkg/a.py": "from . import X\n"}
        report = arch(write(tmp_path, files)).report
        assert [v.members for v in report.violations] == [("pkg", "pkg.a")]

    def test_coupling(self, tmp_path):
        """`a` → `b`; `pkg` → `a`. Elle: pkg (0, 1), a (1, 1), b (1, 0)."""
        files = {
            "pkg/__init__.py": "from .a import f\n",
            "pkg/a.py": "from . import b\n",
            "pkg/b.py": "",
        }
        metrics = arch(write(tmp_path, files)).metrics
        assert {name: (m.ca, m.ce) for name, m in metrics.items()} == {
            "pkg": (0, 1),
            "pkg.a": (1, 1),
            "pkg.b": (1, 0),
        }


#: Kökü etkileyen her biçim: `__init__`'ten göreli, kardeş, önekli, önekinsiz,
#: takma adlı, fonksiyon içi ve `TYPE_CHECKING`.
PACKAGE = {
    "__init__.py": "from .cli import main\nfrom . import core\n",
    "cli.py": "from . import core, main\nimport json\nimport botocore\n",
    "core.py": "def f():\n    from pkg import main\n    import pkg.sub.deep\n",
    "json.py": "from pkg.sub import thing\n",
    "botocore/__init__.py": "import json\n",
    "sub/__init__.py": "from .deep import thing\nfrom ..core import f\n",
    "sub/deep.py": (
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n    from ..json import x\n"
        "from ...outside import y\nimport pkg\nimport sub\n"
    ),
}


def named_from_above(name: str, package: str) -> str:
    return package if name == ROOT_MODULE else f"{package}.{name}"


class TestScanRoot:
    """Aynı paket kendi ve üst klasöründen taranınca aynı sonucu vermeli."""

    def test_same_edges_and_cycles(self, tmp_path):
        write(tmp_path / "pkg", PACKAGE)
        (tmp_path / "rlens.yaml").write_text("arch:\n  enabled: true\n", encoding="utf-8")
        own, above = arch(tmp_path / "pkg"), arch(tmp_path)

        def full(name):
            return named_from_above(name, "pkg")

        assert {(full(e.source), full(e.target), e.weak, e.lineno) for e in own.graph.edges} == {
            (e.source, e.target, e.weak, e.lineno) for e in above.graph.edges
        }
        assert own.graph.edges

        def shape(result, rename):
            firm = {tuple(sorted(map(rename, v.members))) for v in result.report.violations}
            deferred = {
                (
                    tuple(sorted(map(rename, cycle.members))),
                    frozenset(
                        (rename(i.source), rename(i.target), i.kind, i.lineno)
                        for i in cycle.closing_imports
                    ),
                )
                for cycle in result.report.deferred_cycles
            }
            return firm, deferred

        firm, deferred = shape(own, full)
        assert firm and deferred
        assert (firm, deferred) == shape(above, str)

        coupling = {full(n): (m.ca, m.ce, m.in_cycle) for n, m in own.metrics.items()}
        assert coupling == {n: (m.ca, m.ce, m.in_cycle) for n, m in above.metrics.items()}


# --------------------------------------------------------------------------- #
# Import türleri
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("import a", "top"),
        ("try:\n    import a\nexcept ImportError:\n    pass", "conditional"),
        ("try:\n    pass\nexcept ImportError:\n    import a", "conditional"),
        ("match x:\n    case 1:\n        import a", "conditional"),
        ("class C:\n    import a", "conditional"),
        ("if TYPE_CHECKING:\n    import a", "type_checking"),
        ("if typing.TYPE_CHECKING is True:\n    import a", "type_checking"),
        ("if TYPE_CHECKING:\n    def f():\n        import a", "type_checking"),
        ("if TYPE_CHECKING:\n    pass\nelse:\n    import a", "conditional"),
        ("if not TYPE_CHECKING:\n    import a", "conditional"),
        ("if not TYPE_CHECKING:\n    pass\nelse:\n    import a", "type_checking"),
        ("if x:\n    pass\nelif TYPE_CHECKING:\n    import a", "type_checking"),
        ("if __name__ == '__main__':\n    import a", "script"),
        ("def f():\n    import a", "function"),
        ("def f():\n    if TYPE_CHECKING:\n        import a", "function"),
    ],
)
def test_import_kinds(source, expected):
    assert [kind for _, kind in import_kinds(ast.parse(source))] == [expected]


def test_a_long_elif_chain_does_not_overflow(tmp_path):
    """Ayrıştırıcının kabul ettiği zincirde gezinti özyinelemeye takılmamalı."""
    inner = ast.parse("import a").body[0]
    test = ast.Constant(value=1)
    node: ast.stmt = inner
    for _ in range(sys.getrecursionlimit() * 2):
        node = ast.If(test=test, body=[ast.Pass()], orelse=[node])
    assert [k for _, k in import_kinds(ast.Module(body=[node], type_ignores=[]))] == ["conditional"]


# --------------------------------------------------------------------------- #
# Kesin ve ertelenmiş döngü
# --------------------------------------------------------------------------- #

FIRM = {"a.py": "import b\n", "b.py": "import c\n", "c.py": "import a\n"}
DEFERRED = {**FIRM, "c.py": "def f():\n    import a\n"}


class TestCycles:
    def test_top_level_cycle_is_a_violation(self, tmp_path):
        report = arch(write(tmp_path, FIRM)).report
        assert [v.members for v in report.with_code(LV_CYCLE)] == [("a", "b", "c")]
        assert report.deferred_cycles == []

    def test_deferred_cycle_is_not_a_violation_and_names_the_import(self, tmp_path):
        result = arch(write(tmp_path, DEFERRED))
        assert result.report.violations == []
        assert result.to_dict()["deferred_cycles"] == [
            {
                "members": ["a", "b", "c"],
                "closing_imports": [
                    {"source": "c", "target": "a", "path": "c.py", "lineno": 2, "kind": "function"}
                ],
            }
        ]

    def test_every_closing_import_is_listed(self, tmp_path):
        """Kenar çift başına tektir, kapatan import'lar değil: hepsi taşınmalı."""
        files = {
            "a.py": "import b\n",
            "b.py": (
                "if TYPE_CHECKING:\n    import a\ndef f():\n    import a\ndef g():\n    import a\n"
            ),
        }
        result = arch(write(tmp_path, files))
        (cycle,) = result.report.deferred_cycles
        assert [(i.lineno, i.kind) for i in cycle.closing_imports] == [
            (2, "type_checking"),
            (4, "function"),
            (6, "function"),
        ]
        assert len(result.graph.edges) == 2

    def test_a_firm_cycle_inside_a_deferred_one(self, tmp_path):
        """İkisi de raporlanır; kesin döngünün içindeki ertelenmiş import kanıt değildir."""
        files = {
            "a.py": "import b\nimport c\n",
            "b.py": "import a\ndef f():\n    import a\n",
            "c.py": "def f():\n    import a\n",
        }
        report = arch(write(tmp_path, files)).report
        assert [v.members for v in report.violations] == [("a", "b")]
        (cycle,) = report.deferred_cycles
        assert cycle.members == ("a", "b", "c")
        assert [i.source for i in cycle.closing_imports] == ["c"]

    def test_a_cycle_no_single_import_closes(self, tmp_path):
        files = {"a.py": "def f():\n    import b\n", "b.py": "def f():\n    import a\n"}
        result = arch(write(tmp_path, files))
        assert result.report.deferred_cycles[0].closing_imports == ()
        assert "no single import closes it" in text_of(
            render_architecture, result, load_config(search_from=tmp_path)
        )

    def test_scan_carries_it_outside_violations(self, tmp_path):
        config = load_config(search_from=write(tmp_path, DEFERRED))
        report = scan_project(tmp_path, config)
        assert report.violations == []
        assert report.to_dict()["deferred_cycles"][0]["members"] == ["a", "b", "c"]
        console = Console(width=200, no_color=True, record=True)
        render_report(report, config, console)
        assert "1 deferred import cycle (not a violation)" in console.export_text()
        assert all(not t.violations for t in select_targets(report, config))

    def test_terminal_shows_five_and_counts_the_rest(self, tmp_path):
        body = "".join(f"def f{i}():\n    import a\n" for i in range(7))
        result = arch(write(tmp_path, {"a.py": "import b\n", "b.py": body}))
        text = text_of(render_architecture, result, load_config(search_from=tmp_path))
        assert "Deferred import cycles: 1 (not violations)" in text
        assert "b.py:2 imports a (inside a function)" in text
        assert text.count("imports a (") == 5
        assert "and 2 more (see the JSON report)" in text
        assert "No architecture violations." in text


# --------------------------------------------------------------------------- #
# Karar 3: ertelemek çözmek değildir
# --------------------------------------------------------------------------- #


class TestDeferringIsNotResolving:
    KEY = "LV-CYCLE a ↔ b ↔ c"

    def test_moving_the_import_into_a_function(self, tmp_path):
        before, after = scan(write(tmp_path / "x", FIRM)), scan(write(tmp_path / "y", DEFERRED))
        delta = diff_reports(before, after)
        assert delta.deferred_not_resolved == (self.KEY,)
        assert delta.violations.removed == ()
        assert delta.violations.improved is False
        assert delta.to_dict()["deferred_not_resolved"] == [self.KEY]

        text = text_of(render_verify, delta)
        assert "deferred, not resolved" in text and "gone" not in text
        markdown = verify_markdown(delta)
        assert f"**Violations deferred, not resolved:** {self.KEY}" in markdown
        assert "Violations gone" not in markdown

    def test_removing_the_dependency_resolves_it(self, tmp_path):
        before = scan(write(tmp_path / "x", FIRM))
        after = scan(write(tmp_path / "y", {**FIRM, "c.py": "x = 1\n"}))
        delta = diff_reports(before, after)
        assert delta.violations.removed == (self.KEY,)
        assert delta.deferred_not_resolved == ()

    def test_members_split_over_two_deferred_cycles_are_resolved(self):
        """Tek bir ertelenmiş döngü bütün üyeleri içermeli."""
        cycle = {"code": "LV-CYCLE", "members": ["a", "b", "c"]}
        before = {"schema_version": 4, "violations": [cycle]}
        after = {
            "schema_version": 4,
            "deferred_cycles": [{"members": ["a", "b"]}, {"members": ["c", "d"]}],
        }
        delta = diff_reports(before, after)
        assert delta.violations.removed == (self.KEY,)

    def test_a_kept_cycle_inside_a_deferred_one_is_kept(self):
        cycle = {"code": "LV-CYCLE", "members": ["a", "b"]}
        report = {
            "schema_version": 4,
            "violations": [cycle],
            "deferred_cycles": [{"members": ["a", "b", "c"]}],
        }
        delta = diff_reports(report, report)
        assert delta.violations.kept == ("LV-CYCLE a ↔ b",)
        assert delta.deferred_not_resolved == ()


# --------------------------------------------------------------------------- #
# Korpus
# --------------------------------------------------------------------------- #

REPO_ROOT = Path(__file__).resolve().parent.parent
HARDENING = REPO_ROOT / "experiments" / "hardening"
MEASURED = json.loads((HARDENING / "results" / "cycle-kinds.json").read_text(encoding="utf-8"))


def test_measured_scan_root_differences_are_zero():
    """Kayıtlı korpus ölçümü: kökü paket olan 22 projenin hepsinde fark sıfır."""
    for read in (
        lambda p: p["scan_root_differences"]["root_strict"],
        lambda p: p["product_scan_root_differences"],
    ):
        values = {name: read(p) for name, p in MEASURED["projects"].items()}
        packages = {name: value for name, value in values.items() if value is not None}
        assert len(values) == 26
        assert len(packages) == 22
        assert set(packages.values()) == {0}


@pytest.mark.parametrize(
    "name",
    [n for n, p in MEASURED["projects"].items() if p["product_scan_root_differences"] is not None],
)
def test_scan_root_does_not_matter_on_the_corpus(name, tmp_path):
    """Aynı kontrol ürünün bugünkü koduyla; kayıt eskirse burada görülür."""
    sys.path.insert(0, str(HARDENING))
    from corpus import load_corpus, project_config
    from cycle_kinds import product_scan_root_differences

    project = next(p for p in load_corpus() if p.name == name)
    if not project.scan_root.is_dir():
        pytest.skip("corpus not fetched")
    config = project_config(project, tmp_path)
    modules, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
    assert product_scan_root_differences(modules, root_package_name(project.scan_root)) == 0

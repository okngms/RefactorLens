"""K21 ölçümü: import türleri, ad çözümü ve ertelenmiş döngüler (`cycle_kinds.py`)."""

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from cycle_kinds import (  # noqa: E402
    FixedResolver,
    deferred,
    import_kinds,
    project_edges,
    relative_name,
    scan_root_differences,
)
from stdlib_names import STDLIB_NAMES  # noqa: E402

from rlens.analysis.imports import _Resolver  # noqa: E402
from rlens.analysis.parser import parse_project  # noqa: E402


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("import a", "top"),
        ("try:\n    import a\nexcept ImportError:\n    pass", "conditional"),
        ("class C:\n    import a", "conditional"),
        ("if sys.platform == 'win32':\n    import a", "conditional"),
        ("if TYPE_CHECKING:\n    import a", "type_checking"),
        ("if typing.TYPE_CHECKING:\n    import a", "type_checking"),
        ("if TYPE_CHECKING is True:\n    import a", "type_checking"),
        ("if TYPE_CHECKING:\n    pass\nelse:\n    import a", "conditional"),
        ("if not TYPE_CHECKING:\n    import a", "conditional"),
        ("if __name__ == '__main__':\n    import a", "script"),
        ("def f():\n    import a", "function"),
        ("class C:\n    def f(self):\n        import a", "function"),
        ("def f():\n    if TYPE_CHECKING:\n        import a", "function"),
    ],
)
def test_import_kinds(source, expected):
    assert [kind for _, kind in import_kinds(ast.parse(source))] == [expected]


class TestFixedResolver:
    def test_module_inside_a_package_is_not_importable_bare(self):
        resolver = FixedResolver(("app", "app.json", "app.prices"), None, False)
        assert resolver.resolve("json")[0] is None
        assert resolver.resolve("prices")[0] is None
        assert resolver.resolve("app.json")[0] == "app.json"

    def test_source_root_without_init_still_works(self):
        """`src/` paket değildir: `domain.entities` oradan import edilir."""
        resolver = FixedResolver(("src.domain", "src.domain.entities"), None, False)
        assert resolver.resolve("domain.entities")[0] == "src.domain.entities"

    def test_stdlib_name_when_the_scan_root_is_a_package(self):
        resolver = FixedResolver(("typing", "botocore"), "flask", True)
        assert resolver.resolve("typing")[0] is None
        assert resolver.resolve("flask.typing")[0] == "typing"
        # awscli paketi `botocore`'u takma adla sunar; stdlib dışı tam ad kalır.
        assert resolver.resolve("botocore")[0] == "botocore"


def test_deferred_cycle_names_the_import_that_closes_it():
    """a → b → c yükleme anında; c, a'yı fonksiyon içinde çağırıyor. d dışarıda."""
    edges = [
        ("a", "b", "top", 1, False),
        ("b", "c", "top", 1, False),
        ("c", "a", "function", 7, False),
        ("a", "d", "function", 9, False),
    ]
    result = deferred(["a", "b", "c", "d"], edges, ("top",))
    assert (result["cycles"], result["modules"]) == (1, 3)
    assert result["closing_imports"] == {"function": 1}


def test_a_strict_cycle_is_not_also_deferred():
    edges = [("a", "b", "top", 1, False), ("b", "a", "top", 1, False)]
    edges.append(("a", "b", "function", 5, False))
    assert deferred(["a", "b"], edges, ("top",))["cycles"] == 0


@pytest.mark.parametrize("is_package", [False, True])
@pytest.mark.parametrize("module", ["a", "pkg.a", "pkg.sub.a"])
@pytest.mark.parametrize("level", [1, 2, 3])
@pytest.mark.parametrize("name", [None, "models", "models.user"])
def test_relative_name_follows_python(module, is_package, level, name):
    """Beklenen değer `importlib`'den: kural ürünün kendi koduyla sınanmaz."""
    package = f"root.{module}" if is_package else f"root.{module}".rpartition(".")[0]
    try:
        full = importlib.util.resolve_name("." * level + (name or ""), package)
    except ImportError:
        expected = None
    else:
        expected = full.removeprefix("root").removeprefix(".")
    assert relative_name(module, is_package, level, name) == expected


@pytest.mark.parametrize(
    ("name", "expected"), [("orm", ""), ("orm.mapper", "mapper"), ("util", None), (None, None)]
)
def test_relative_import_leaves_the_root_and_comes_back(name, expected):
    """Kök `sqlalchemy/orm`: `..orm.mapper` kökün içidir, `..util` değildir."""
    assert relative_name("events", False, 2, name, "sqlalchemy.orm") == expected


def test_edges_do_not_depend_on_the_scan_root(tmp_path):
    """Karar 6: paketin kendisi ya da üst klasörü taransın, kenarlar aynı."""
    (tmp_path / "__init__.py").write_text("from .cli import main\n", encoding="utf-8")
    (tmp_path / "cli.py").write_text("from . import core\nimport json\n", encoding="utf-8")
    (tmp_path / "core.py").write_text("from pkg import main\n", encoding="utf-8")
    (tmp_path / "json.py").write_text("", encoding="utf-8")
    parsed, _ = parse_project(tmp_path, ["."], [])
    names = tuple(m.module for m in parsed)
    plain, fixed = _Resolver(names, "pkg"), FixedResolver(names, "pkg", True)
    edges = project_edges(parsed, plain, fixed, exact_relative=True, root_package="pkg")
    assert {(e[0], e[1]) for e in edges} == {
        ("__init__", "cli"),
        ("cli", "__init__"),
        ("cli", "core"),
        ("core", "__init__"),
    }
    assert scan_root_differences(parsed, edges, "pkg") == 0


def test_relative_imports_bind_exactly(tmp_path):
    """Saleor'daki durum: `dataloaders/__init__`'in `.utils`'i üst paketin `utils`'i değil."""
    files = {
        "__init__.py": "",
        "cli.py": "from . import core\n",
        "core.py": "from ..outside import x\n",
        "app/__init__.py": "",
        "app/utils.py": "",
        "app/outside.py": "",
        "app/dataloaders/__init__.py": "from .utils import x\nfrom .gone import y\n",
        "app/dataloaders/utils.py": "",
        "app/gone.py": "",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    parsed, _ = parse_project(tmp_path, ["."], [])
    names = tuple(m.module for m in parsed)
    plain, fixed = _Resolver(names, "root"), FixedResolver(names, "root", True)
    edges = project_edges(parsed, plain, fixed, exact_relative=True)
    # Elle: `.gone` ve `..outside` yok; aynı adlı başka modüle bağlanmazlar.
    assert {(e[0], e[1]) for e in edges} == {
        ("cli", "core"),
        ("app.dataloaders", "app.dataloaders.utils"),
    }


def test_stdlib_list_does_not_depend_on_the_running_python():
    assert {"typing", "distutils", "cgi", "tomllib", "compression"} <= STDLIB_NAMES


@pytest.mark.skipif(sys.version_info >= (3, 15), reason="the list covers 3.11-3.14")
def test_stdlib_list_covers_the_running_python():
    public = {n for n in sys.stdlib_module_names if not n.startswith("_")}
    assert public <= STDLIB_NAMES

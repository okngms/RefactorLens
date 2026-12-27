"""Modül düzeyi import grafiği.

Katman analizinin temeli budur: kim kimi import ediyor. Grafik yalnızca
**proje-içi** kenarları içerir; standart kütüphane ve üçüncü parti importlar
mimari bir şey söylemez.

İki zorluk var ve ikisi de burada karara bağlanır.

**İsim çözümü.** Tarayıcı modülleri yola göre adlandırır
(`src.domain.entities`), ama kod `from domain.entities import Order` yazar —
çünkü çalışma zamanında `src/` yolun kökündedir. Bu ikisini eşlemek gerekir.
Eşleme belirsizse kenar **kurulmaz** ve `unresolved` listesine yazılır; yanlış
kenar, olmayan kenardan kötüdür çünkü olmayan bir ihlal üretir. Göreli
import'ta eşleme yoktur: Python'un kuralıyla tam ada çevrilir (K21).

**Paket kenarı.** `from . import x`, `x` alt modülse yalnızca `x`'e bağlanır;
`from .x import f` ve `import pkg.x` de paketin `__init__`'ine kenar kurmaz. `x`
bir nesne ya da taranmayan bir modülse bağımlılık `__init__`'edir (K25).

**Ertelenmiş importlar.** Modül gövdesinin en üstünde durmayan import gerçek bir
bağımlılıktır ama farklı ağırlıktadır: çoğu zaman döngüyü kırmak için bilerek
oraya konmuştur. Kenar `weak` işaretlenir, her geçişi türüyle (fonksiyon,
`TYPE_CHECKING`, `__main__` bloğu, koşul) `deferred_imports`'ta durur.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from rlens.analysis.parser import ParsedModule

#: Tarama kökünün kendi `__init__.py`'sinin modül adı (`parser.module_name`).
ROOT_MODULE = "__init__"

#: Import türleri. `TOP` dışındakiler ertelenmiştir (`ImportEdge.weak`).
TOP = "top"
CONDITIONAL = "conditional"
TYPE_CHECKING = "type_checking"
SCRIPT = "script"
FUNCTION = "function"


@dataclass(frozen=True)
class ImportEdge:
    """Bir modülden diğerine bağımlılık."""

    source: str
    target: str
    weak: bool
    """Ertelenmiş mi? Modül gövdesinin en üstündeki importlar güçlüdür."""

    lineno: int

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "target": self.target,
            "weak": self.weak,
            "lineno": self.lineno,
        }


@dataclass(frozen=True)
class DeferredImport:
    """Modül gövdesinin en üstünde olmayan tek bir import ifadesi.

    Kenarlar çift başına birleşir; bunlar birleşmez, çünkü bir döngüyü çözmek
    isteyen her geçişi görmelidir.
    """

    source: str
    target: str
    kind: str
    lineno: int


@dataclass(frozen=True)
class UnresolvedImport:
    """Proje-içi olabilecek ama kesin eşlenemeyen import."""

    source: str
    text: str
    lineno: int
    reason: str


@dataclass
class ImportGraph:
    """Proje-içi modül bağımlılıkları."""

    modules: tuple[str, ...]
    edges: list[ImportEdge] = field(default_factory=list)
    unresolved: list[UnresolvedImport] = field(default_factory=list)
    deferred_imports: list[DeferredImport] = field(default_factory=list)

    def imports_of(self, module: str, *, include_weak: bool = True) -> set[str]:
        """Bu modülün bağımlı olduğu modüller (efferent)."""
        return {
            edge.target
            for edge in self.edges
            if edge.source == module and (include_weak or not edge.weak)
        }

    def importers_of(self, module: str, *, include_weak: bool = True) -> set[str]:
        """Bu modülü import eden modüller (afferent)."""
        return {
            edge.source
            for edge in self.edges
            if edge.target == module and (include_weak or not edge.weak)
        }

    def adjacency(self, *, include_weak: bool = True) -> dict[str, set[str]]:
        """Her modül için hedef kümesi. Kenarsız modüller de anahtar olarak yer alır."""
        result: dict[str, set[str]] = {module: set() for module in self.modules}
        for edge in self.edges:
            if include_weak or not edge.weak:
                result.setdefault(edge.source, set()).add(edge.target)
        return result

    def edges_between(self, source: str, target: str) -> list[ImportEdge]:
        return [e for e in self.edges if e.source == source and e.target == target]

    def to_dict(self) -> dict:
        return {
            "modules": list(self.modules),
            "edges": [edge.to_dict() for edge in self.edges],
            "unresolved": [
                {"source": u.source, "text": u.text, "lineno": u.lineno, "reason": u.reason}
                for u in self.unresolved
            ],
        }


class _Resolver:
    """Mutlak import'taki adı proje modülüne eşler (K21 Karar 4 ve 6).

    Sonuç, aynı paketin kendi klasöründen mi üst klasöründen mi tarandığına
    bağlı değildir.

    **Tarama kökü paketse** (`rlens arch src/rlens`) modül adları paket önekini
    taşımaz (`verify.diff`) ama kod taşır (`rlens.verify.diff`). Yalnızca kökün
    tam adıyla (`pandas.core`, bkz. `root_package_name`) başlayan ad eşleşir;
    kökün kendisi `ROOT_MODULE`'dür. Önekinsiz ad kökteki aynı adlı modüle
    **bağlanmaz**: `flask/cli.py`'deki `import typing`, `flask/typing.py`
    değildir. Python 3'ün mutlak import kuralı budur.

    **Kök paket değilse** sırayla:

    1. **Tam eşleşme.** `domain.entities` diye bir modül var mı?
    2. **Kök adı kırpma.** Yalnızca bilinen kök adı; rastgele önek atmak
       `os.path`'i proje modülüne eşleyebilirdi.
    3. **Sonek eşleşmesi.** `src.domain.entities` gibi tek bir modül bu adla
       bitiyor mu? Kırpılan kısım bir paketin içine giriyorsa aday sayılmaz:
       `json`, `pkg.json` olamaz. Birden fazla aday belirsizdir, kenar kurulmaz.
    """

    def __init__(self, modules: tuple[str, ...], root_package: str | None = None):
        self._modules = set(modules)
        self._root_package = root_package
        self._root_is_package = ROOT_MODULE in self._modules
        self._by_suffix: dict[str, list[str]] = {}
        for module in modules:
            parts = module.split(".")
            for index in range(len(parts)):
                self._by_suffix.setdefault(".".join(parts[index:]), []).append(module)

    def _importable(self, module: str, name: str) -> bool:
        """Sonekten önceki kısım paket değil de kaynak dizini mi (`src/`)?"""
        parts = module[: -len(name) - 1].split(".")
        return not any(".".join(parts[: i + 1]) in self._modules for i in range(len(parts)))

    def _strip_root(self, name: str) -> str | None:
        if self._root_package is None:
            return None
        if name == self._root_package and self._root_is_package:
            return ROOT_MODULE
        stripped = name.removeprefix(self._root_package + ".")
        return stripped if stripped != name and stripped in self._modules else None

    def resolve(self, name: str) -> tuple[str | None, str]:
        """Returns: (modül adı ya da None, neden)."""
        if not name:
            return None, "empty import target"
        if name in self._modules and not self._root_is_package:
            return name, ""
        stripped = self._strip_root(name)
        if stripped is not None:
            return stripped, ""
        if self._root_is_package:
            return None, "not a project module"
        candidates = [m for m in self._by_suffix.get(name, []) if self._importable(m, name)]
        if len(candidates) == 1:
            return candidates[0], ""
        if len(candidates) > 1:
            return None, f"ambiguous: matches {', '.join(sorted(candidates))}"
        return None, "not a project module"


def root_package_name(root: Path) -> str:
    """Tarama kökünün kodda yazıldığı haliyle paket adı.

    `pandas/core` hem kendisi hem üst dizini `__init__.py` taşıdığı için
    `pandas.core` döner: kod `from pandas.core.frame import ...` yazar. Zincir,
    `__init__.py` taşımayan ilk üst dizinde durur.

    Kök paket değilse dizin adı döner — `root.name` kullanan eski davranışla
    aynı. Namespace paketleri (`__init__.py`'siz) zincire giremez; bu
    en-iyi-çabadır ve bu durumda da eski davranış korunur.
    """
    root = root.resolve()
    if not (root / "__init__.py").is_file():
        return root.name
    parts: list[str] = []
    current = root
    while (current / "__init__.py").is_file() and current.name:
        parts.append(current.name)
        current = current.parent
    return ".".join(reversed(parts))


def project_module_predicate(
    modules: Iterable[str], root_package: str | None = None
) -> Callable[[str], bool]:
    """Bir mutlak import adının proje modülü olup olmadığını söyleyen yüklem.

    Import grafiğiyle **aynı** eşleme kuralını kullanır (`_Resolver`); DCC'nin
    takma ad çözümü ile mimari analizi bir modülün proje içi olup olmadığında
    ayrışmasın diye. Belirsiz sonek eşleşmesi proje modülü sayılmaz.
    """
    resolver = _Resolver(tuple(modules), root_package)
    return lambda name: resolver.resolve(name)[0] is not None


def _is_type_checking(test: ast.expr) -> bool:
    """`TYPE_CHECKING`, `typing.TYPE_CHECKING` ve `TYPE_CHECKING is True`."""
    if isinstance(test, ast.Compare) and isinstance(test.comparators[0], ast.Constant):
        return test.comparators[0].value is True and _is_type_checking(test.left)
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _is_main_guard(test: ast.expr) -> bool:
    return isinstance(test, ast.Compare) and any(
        isinstance(side, ast.Name) and side.id == "__name__"
        for side in (test.left, *test.comparators)
    )


def _branches(node: ast.If) -> tuple[str, str]:
    """Modül düzeyindeki bir `if`'in gövdesinin ve `else`'inin import türü."""
    negated = isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)
    if _is_type_checking(node.test.operand if negated else node.test):
        return (CONDITIONAL, TYPE_CHECKING) if negated else (TYPE_CHECKING, CONDITIONAL)
    return (SCRIPT if _is_main_guard(node.test) else CONDITIONAL), CONDITIONAL


def import_kinds(tree: ast.Module) -> list[tuple[ast.Import | ast.ImportFrom, str]]:
    """Modüldeki her import ve türü, kaynak sırasıyla.

    Yığınla gezer: uzun `elif` zincirinde özyineleme taşardı. İfadelere inilmez,
    import yalnızca deyimdir.
    """
    found: list[tuple[ast.Import | ast.ImportFrom, str]] = []
    stack: list[tuple[ast.AST, str]] = [(node, TOP) for node in reversed(tree.body)]
    while stack:
        node, kind = stack.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found.append((node, kind))
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # `TYPE_CHECKING` altındaki fonksiyon da hiç çalışmaz.
            kind = kind if kind in (TYPE_CHECKING, SCRIPT) else FUNCTION
        elif kind == TOP:
            kind = CONDITIONAL
        children: list[tuple[ast.AST, str]]
        if isinstance(node, ast.If) and kind == CONDITIONAL:
            body, orelse = _branches(node)
            children = [(n, body) for n in node.body] + [(n, orelse) for n in node.orelse]
        else:
            children = [
                (child, kind)
                for child in ast.iter_child_nodes(node)
                if not isinstance(child, ast.expr)
            ]
        stack.extend(reversed(children))
    return found


def relative_name(
    module: str, is_package: bool, level: int, name: str | None, root: str = ""
) -> str | None:
    """Göreli import'un köke göre tam adı; kökün kendisi `""`, kökün dışı `None`.

    Python'un kuralı (K21 Karar 5): tek nokta modülün **paketidir**.
    `__init__.py`'de paket modülün kendisi, diğer dosyalarda bir üstüdür; her ek
    nokta bir üst pakettir. `root` kökün paket adıdır (`sqlalchemy.orm`): import
    kökün dışına çıkıp geri girebilir (`from ..orm import mapper`).
    """
    above = root.split(".") if root else []
    parts = above + ([] if module == ROOT_MODULE else module.split("."))
    package = parts if is_package else parts[:-1]
    if level - 1 > len(package):
        return None
    base = package[: len(package) - (level - 1)] + (name.split(".") if name else [])
    if base[: len(above)] != above:
        return None
    return ".".join(base[len(above) :])


def _targets(
    module: ParsedModule,
    node: ast.Import | ast.ImportFrom,
    resolver: _Resolver,
    known: set[str],
    root: str,
) -> tuple[list[str], list[str]]:
    """Returns: (bağlandığı modüller, çözülememe nedenleri).

    `from pkg import a, b` alt modül olan her ada kenar kurar. Pakete kenar ancak en
    az bir ad taranan bir alt modül değilse kurulur: o ad `__init__`'ten gelir (K25).
    """
    resolve = resolver.resolve
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    elif node.level == 0:
        names = [node.module or "", *(f"{node.module}.{alias.name}" for alias in node.names)]
    else:
        # Göreli import'ta belirsizlik yoktur: ad tamdır, yalnızca tam eşleşir.
        is_package = Path(module.path).name == "__init__.py"
        base = relative_name(module.module, is_package, node.level, node.module, root)
        if base is None:
            return [], []
        prefix = f"{base}." if base else ""
        names = [base or ROOT_MODULE, *(prefix + alias.name for alias in node.names)]

        def resolve(name: str) -> tuple[str | None, str]:
            return (name, "") if name in known else (None, "not a project module")

    resolved = [resolve(name) for name in names]
    reasons = [
        f"{name}: {reason}"
        for name, (target, reason) in zip(names, resolved, strict=True)
        if target is None and reason != "not a project module"
    ]
    targets = [target for target, _ in resolved]
    if isinstance(node, ast.ImportFrom) and None not in targets[1:]:
        del targets[0]
    return [target for target in targets if target is not None], reasons


def build_import_graph(modules: list[ParsedModule], root_package: str | None = None) -> ImportGraph:
    """Ayrıştırılmış modüllerden proje-içi import grafiğini kurar.

    Args:
        modules: Ayrıştırılmış modüller.
        root_package: Tarama kökünün paket adı. `rlens arch src/rlens`
            çalıştırıldığında modül adları paket önekini taşımaz ama kod taşır;
            bu ad verilirse kırpılarak eşleme yapılır.
    """
    names = tuple(module.module for module in modules)
    known = set(names)
    resolver = _Resolver(names, root_package)
    root = root_package if root_package and ROOT_MODULE in known else ""
    graph = ImportGraph(modules=names)
    seen: set[tuple[str, str, bool]] = set()
    deferred: set[DeferredImport] = set()

    for module in modules:
        for node, kind in import_kinds(module.tree):
            found, reasons = _targets(module, node, resolver, known, root)
            targets = [name for name in found if name != module.module]

            for name in targets:
                if kind != TOP:
                    deferred.add(DeferredImport(module.module, name, kind, node.lineno))
                key = (module.module, name, kind != TOP)
                if key in seen:
                    continue
                seen.add(key)
                graph.edges.append(
                    ImportEdge(
                        source=module.module, target=name, weak=kind != TOP, lineno=node.lineno
                    )
                )

            if not targets and reasons:
                graph.unresolved.append(
                    UnresolvedImport(
                        source=module.module,
                        text=ast.unparse(node),
                        lineno=node.lineno,
                        reason="; ".join(reasons),
                    )
                )

    graph.edges.sort(key=lambda e: (e.source, e.target, e.lineno))
    graph.deferred_imports = sorted(deferred, key=lambda d: (d.source, d.lineno, d.target, d.kind))
    return graph

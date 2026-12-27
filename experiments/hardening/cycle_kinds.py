"""K21: import döngülerinin ayrımı, yükleme anında kapanan ve ertelenmiş.

Bugünkü `LV-CYCLE` bütün import'ları eşit sayar. Her import önce türüne ayrılır:

    top            modül gövdesinde doğrudan
    conditional    modül gövdesindeki `if`/`try`/`with`/`for` ya da sınıf gövdesi
                   içinde; yükleme anında çalışır (ya da çalışabilir)
    type_checking  `if TYPE_CHECKING:` altında; çalışma zamanında hiç çalışmaz
    script         `if __name__ == "__main__":` altında; import edilince çalışmaz
    function       fonksiyon içinde; çağrılınca çalışır

(`script` ilk ölçümden sonra ayrıldı: rich'te `conditional`'ın bütün etkisi bu
bloklardandı.)

Adaylar, kesin döngünün hangi kenarlardan kurulduğuna göre (ölçümden önce yazıldı):

    today  bütün kenarlar
    D1     yalnızca `top` (yol haritasının tanımı, `ImportEdge.weak == False`)
    D2     `top` + `conditional` (yükleme anında çalışan her şey)

Seçim kuralı: D2, D1'in kesin döngü modüllerini en az 3 projede değiştiriyorsa
D2 önerilir; değiştirmiyorsa yol haritasının daha basit tanımı D1.

Ertelenmiş döngü: bütün kenarlarla bulunan bileşen, aynı modül kümesiyle kesin
döngü olarak bulunmuyorsa. Onu doğrudan kapatan import: `u → v`, kesin kenarlarla
`v`'den `u`'ya yol var.

**Ad çözümü: beş varyant.** `current` ürünün bugünkü grafiği, `k4` Karar 4,
`k5` Karar 4 + Karar 5, `root` ayrıca kökün kendi `__init__`'ine kenar (Karar
6), `root_strict` ayrıca kök paketken önekinsiz mutlak adı bağlamaz. **K21'in ürünü
`root_strict`'ti**; betik bunu dondurulmuş grafikle (`retired_imports.build_k21_graph`)
her projede denetler. Ürün K25'ten beri paket kenarını yalnızca nesne
alınınca kurar. `current` ürünün K21'den önceki grafiğidir ve `retired_imports.py`'den kurulur.
Karar 4 ilk ölçümde çıktı: bugünkü çözücü mutlak `import typing`'i proje
paketinin içindeki `typing.py`'ye bağlıyor. `FixedResolver` iki
eşlemeyi reddeder (yalnızca mutlak import'ta):

    sonek    `json` → `pkg.json`, `pkg` bir paketse: paketin içindeki modül
             önekinsiz import edilemez
    stdlib   `typing` → `typing`, tarama kökünün kendisi paketse ve ad standart
             kütüphanedeyse (sabit liste, `stdlib_names.py`)

Karar 5'i ilk ölçüm kaçırdı, kullanıcı buldu: ürünün `_absolute_name`'i
`__init__.py`'deki göreli import'u bir seviye fazla yukarı çıkarıyor ve kök
paketteki `from . import x`'i atıyor. Betik aynı fonksiyonu kullandığı için
kendi sağlaması bunu göremedi. `k5`, göreli import'u `relative_name` ile tam
ada çevirir ve yalnızca tam eşler. `relative_name` Python'un kendi kuralıyla
(`importlib.util.resolve_name`) test edilir, ürünle değil.

`root`: `from . import x` (kökte) ve `from flask import x` kökün `__init__`'ine de
bağlanır; aynı paket bir üst klasörden taranınca o kenar zaten vardır.

**Tarama kökünden bağımsızlık.** `scan_root_differences`, aynı dosyaları bir üst
klasörden taranmış gibi adlandırır ve değişen kenarları sayar.

`no_package_edge`: `from pkg import altmodül`
`pkg`'ye kenar kurmasa kaç kesin döngü kalırdı.

    python experiments/hardening/cycle_kinds.py

Önce `corpus.py fetch`. Çıktı: `results/cycle-kinds.json`.
"""

from __future__ import annotations

import ast
import json
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from compare_radon import HERE
from corpus import INVENTORY_FILE, CorpusProject, load_corpus, project_config
from retired_imports import _absolute_name, _Resolver, build_k21_graph
from stdlib_names import STDLIB_NAMES

from rlens.analysis.architecture import detect_deferred_cycles
from rlens.analysis.graph import cycles
from rlens.analysis.imports import build_import_graph, root_package_name
from rlens.analysis.parser import ParsedModule

RESULT_FILE = HERE / "results" / "cycle-kinds.json"
WORKERS = 4
KINDS = ("top", "conditional", "type_checking", "script", "function")
CANDIDATES = {"today": KINDS, "D1": ("top",), "D2": ("top", "conditional")}

#: (kaynak, hedef, tür, satır, yalnızca paket kenarı mı)
Edge = tuple[str, str, str, int, bool]


class FixedResolver(_Resolver):
    """Paket içindeki modülü önekinsiz mutlak import'a bağlamayan çözücü."""

    def __init__(self, modules: tuple[str, ...], root_package: str | None, root_is_package: bool):
        super().__init__(modules, root_package)
        self._root_is_package = root_is_package

    def _importable(self, module: str, name: str) -> bool:
        prefix = module[: -len(name) - 1].split(".")
        return not self._root_is_package and not any(
            ".".join(prefix[: index + 1]) in self._modules for index in range(len(prefix))
        )

    def resolve(self, name: str) -> tuple[str | None, str]:
        if name in self._modules:
            if self._root_is_package and name.split(".")[0] in STDLIB_NAMES:
                return None, "not a project module"
            return name, ""
        for prefix in self._root_prefixes():
            if name.startswith(prefix + ".") and name[len(prefix) + 1 :] in self._modules:
                return name[len(prefix) + 1 :], ""
        candidates = [m for m in self._by_suffix.get(name, []) if self._importable(m, name)]
        if len(candidates) == 1:
            return candidates[0], ""
        return None, "ambiguous" if candidates else "not a project module"


class StrictResolver(FixedResolver):
    """Kök paketken önekinsiz mutlak ad hiçbir modüle bağlanmaz."""

    def resolve(self, name: str) -> tuple[str | None, str]:
        if self._root_is_package and name in self._modules:
            return None, "not a project module"
        return super().resolve(name)


def _type_checking(test: ast.expr) -> bool:
    """`TYPE_CHECKING`, `typing.TYPE_CHECKING` ve `TYPE_CHECKING is True`."""
    if isinstance(test, ast.Compare) and isinstance(test.comparators[0], ast.Constant):
        return test.comparators[0].value is True and _type_checking(test.left)
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _main_guard(test: ast.expr) -> bool:
    return isinstance(test, ast.Compare) and any(
        isinstance(side, ast.Name) and side.id == "__name__"
        for side in (test.left, *test.comparators)
    )


def import_kinds(tree: ast.Module) -> list[tuple[ast.Import | ast.ImportFrom, str]]:
    """Modüldeki her import ve türü; en içteki değil, en kısıtlayıcı bağlam geçerli."""
    found: list[tuple[ast.Import | ast.ImportFrom, str]] = []

    def visit(node: ast.AST, kind: str) -> None:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found.append((node, kind))
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            kind = kind if kind in ("type_checking", "script") else "function"
        elif kind == "top" and not isinstance(node, ast.Module):
            kind = "conditional"
        if isinstance(node, ast.If) and kind == "conditional":
            negated = isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)
            test = node.test.operand if negated else node.test
            guarded = _type_checking(test)
            inside = "type_checking" if guarded and not negated else kind
            for child in node.body:
                visit(child, "script" if _main_guard(node.test) else inside)
            for child in node.orelse:
                visit(child, "type_checking" if guarded and negated else kind)
            return
        for child in ast.iter_child_nodes(node):
            visit(child, kind)

    visit(tree, "top")
    return found


#: Tarama kökünün kendi `__init__.py`'sinin modül adı (`parser.module_name`).
ROOT_MODULE = "__init__"


def relative_name(
    module: str, is_package: bool, level: int, name: str | None, root: str = ""
) -> str | None:
    """Göreli import'un köke göre tam adı; kökün kendisi `""`, kökün dışı `None`.

    Python'un kuralı: tek nokta modülün **paketidir**. `__init__.py`'de paket
    modülün kendisi, diğer dosyalarda bir üstüdür; her ek nokta bir üst pakettir.
    `root` kökün paket adıdır (`sqlalchemy.orm`): import kökün dışına çıkıp geri
    girebilir (`from ..orm import mapper`).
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


def project_edges(
    modules: list[ParsedModule],
    plain: _Resolver,
    resolver: _Resolver,
    *,
    exact_relative: bool = False,
    root_package: str | None = None,
) -> list[Edge]:
    """Her import için ayrı kenar, türüyle.

    `exact_relative` kapalıyken eski kural geçerlidir: göreli import'u eski
    `_absolute_name``  çevirir, `plain` çözer. Açıkken
    `relative_name` çevirir ve ad yalnızca tam eşleşir (Karar 5). `root_package`
    verilirse kök paketin import'u `ROOT_MODULE`'e kenar kurar (`root` varyantı).
    """
    known = {module.module for module in modules}

    def exact(name: str) -> tuple[str | None, str]:
        return (name if name in known else None), ""

    edges: list[Edge] = []
    for module in modules:
        for node, kind in import_kinds(module.tree):
            relative = isinstance(node, ast.ImportFrom) and node.level > 0
            resolve = (plain if relative else resolver).resolve
            if isinstance(node, ast.Import):
                base, names = None, [alias.name for alias in node.names]
            else:
                if relative and exact_relative:
                    is_package = Path(module.path).name == "__init__.py"
                    base = relative_name(
                        module.module, is_package, node.level, node.module, root_package or ""
                    )
                    resolve = exact
                else:
                    base = _absolute_name(module, node)
                if base is None:
                    continue
                names = [f"{base}.{alias.name}".lstrip(".") for alias in node.names]
            resolved = [resolve(name)[0] for name in names]
            pairs = [(name, target, False) for name, target in zip(names, resolved, strict=True)]
            if base is not None:
                pairs.append((base, resolve(base)[0], all(resolved)))
            if root_package and (root_package in names or base in ("", root_package)):
                pairs.append((root_package, ROOT_MODULE, all(resolved)))
            for _, target, package_only in pairs:
                if target is not None and target != module.module:
                    edges.append((module.module, target, kind, node.lineno, package_only))
    return edges


def adjacency(modules: list[str], edges: list[Edge], kinds: tuple[str, ...]) -> dict:
    result: dict[str, set[str]] = {module: set() for module in modules}
    for edge in edges:
        if edge[2] in kinds:
            result[edge[0]].add(edge[1])
    return result


def reachable(graph: dict[str, set[str]], start: str) -> set[str]:
    seen, stack = {start}, [start]
    while stack:
        for target in graph[stack.pop()] - seen:
            seen.add(target)
            stack.append(target)
    return seen


def count(components) -> dict:
    sizes = [len(c) for c in components]
    return {"cycles": len(sizes), "modules": sum(sizes), "largest": max(sizes, default=0)}


def deferred(modules: list[str], edges: list[Edge], kinds: tuple[str, ...]) -> dict:
    """Ertelenmiş döngüler ve onları kapatan import'lar, verilen kesin tanımla."""
    strict_graph = adjacency(modules, edges, kinds)
    strict = set(cycles(strict_graph))
    owner = {m: c for c in strict for m in c}
    found = [c for c in cycles(adjacency(modules, edges, KINDS)) if c not in strict]
    reach: dict[str, set[str]] = {}
    closers: Counter = Counter()
    per_cycle, no_direct, contains_strict = [], 0, 0
    for component in found:
        direct = set()
        for source, target, kind, line, _ in edges:
            if kind in kinds or source not in component or target not in component:
                continue
            if owner.get(source) is not None and owner.get(source) == owner.get(target):
                continue  # zaten kesin döngünün içinde; onu bu import kapatmıyor
            if target not in reach:
                reach[target] = reachable(strict_graph, target)
            if source in reach[target]:
                direct.add((source, target, line, kind))
        closers.update(kind for *_, kind in direct)
        per_cycle.append(len(direct))
        no_direct += not direct
        contains_strict += any(c < component for c in strict)
    return {
        **count(found),
        "contains_strict_cycle": contains_strict,
        "closing_imports": dict(sorted(closers.items())),
        "closing_per_cycle_max": max(per_cycle, default=0),
        "without_direct_closer": no_direct,
    }


def measure(project: CorpusProject) -> tuple[str, dict]:
    from rlens.analysis.parser import parse_project

    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    parsed, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
    root = root_package_name(project.scan_root)
    names = [m.module for m in parsed]
    plain = _Resolver(tuple(names), root)
    fixed = FixedResolver(tuple(names), root, (project.scan_root / "__init__.py").is_file())
    edges = project_edges(parsed, plain, plain)
    package = root if ROOT_MODULE in names else None
    strict = StrictResolver(tuple(names), root, package is not None)
    variants = {
        "current": edges,
        "k4": project_edges(parsed, plain, fixed),
        "k5": project_edges(parsed, plain, fixed, exact_relative=True),
        "root": project_edges(parsed, plain, fixed, exact_relative=True, root_package=package),
        "root_strict": project_edges(
            parsed, plain, strict, exact_relative=True, root_package=package
        ),
    }

    # Sağlama: seçilen varyant (`root_strict`) K21'in grafiğiyle ve döngüleriyle aynı,
    # o grafik tarama köküne bağlı değil.
    product = build_k21_graph(parsed, root_package=root)
    ours = {(s, t, kind != "top") for s, t, kind, *_ in variants["root_strict"]}
    if ours != {(e.source, e.target, e.weak) for e in product.edges}:
        raise RuntimeError(f"{project.name}: edges disagree with build_k21_graph")
    expected = deferred(names, variants["root_strict"], CANDIDATES["D1"])
    found = detect_deferred_cycles(product, {})
    closing = Counter(item.kind for cycle in found for item in cycle.closing_imports)
    if (len(found), dict(closing)) != (expected["cycles"], expected["closing_imports"]):
        raise RuntimeError(f"{project.name}: deferred cycles disagree with the product")
    differences = product_scan_root_differences(parsed, package, build_k21_graph)
    if differences:
        raise RuntimeError(f"{project.name}: {differences} edges depend on the scan root")

    pairs = {name: {(e[0], e[1]) for e in group} for name, group in variants.items()}
    return project.name, {
        "modules": len(names),
        "edges": {name: len(found) for name, found in pairs.items()},
        "k4_lost": len(pairs["current"] - pairs["k4"]),
        "k4_gained": len(pairs["k4"] - pairs["current"]),
        "k5_lost": len(pairs["k4"] - pairs["k5"]),
        "k5_gained": len(pairs["k5"] - pairs["k4"]),
        "root_gained": len(pairs["root"] - pairs["k5"]),
        "strict_lost": len(pairs["root"] - pairs["root_strict"]),
        "scan_root_differences": {
            name: scan_root_differences(parsed, variants[name], package)
            for name in ("root", "root_strict")
        },
        "product_scan_root_differences": differences,
        **{name: classify(names, group) for name, group in variants.items()},
    }


def _above(modules: list[ParsedModule], package: str) -> list[ParsedModule]:
    """Aynı dosyalar, bir üst klasörden taranmış gibi adlandırılmış."""
    return [
        replace(m, module=package if m.module == ROOT_MODULE else f"{package}.{m.module}")
        for m in modules
    ]


def product_scan_root_differences(
    modules: list[ParsedModule], package: str | None, build=build_import_graph
) -> int | None:
    """`build`'in grafiğinde tarama köküne bağlı kenar sayısı; kök paket değilse `None`."""
    if package is None:
        return None

    def shape(graph, prefix: str) -> set[tuple]:
        def full(name: str) -> str:
            return name if not prefix else package if name == ROOT_MODULE else f"{prefix}{name}"

        return {(full(e.source), full(e.target), e.weak, e.lineno) for e in graph.edges} | {
            (full(d.source), full(d.target), d.kind, d.lineno) for d in graph.deferred_imports
        }

    own = shape(build(modules, root_package=package), f"{package}.")
    return len(own ^ shape(build(_above(modules, package)), ""))


def scan_root_differences(
    modules: list[ParsedModule], edges: list[Edge], package: str | None
) -> int | None:
    """Aynı paket üst klasörden taransaydı değişecek kenar sayısı; kök paket değilse `None`."""
    if package is None:
        return None

    def above(name: str) -> str:
        return package if name == ROOT_MODULE else f"{package}.{name}"

    moved = _above(modules, package)
    names = tuple(module.module for module in moved)
    plain, fixed = _Resolver(names, None), FixedResolver(names, None, False)
    from_above = {e[:4] for e in project_edges(moved, plain, fixed, exact_relative=True)}
    return len({(above(e[0]), above(e[1]), e[2], e[3]) for e in edges} ^ from_above)


def classify(names: list[str], edges: list[Edge]) -> dict:
    """Bir kenar kümesiyle bütün adayların sayıları."""
    strict = {k: cycles(adjacency(names, edges, CANDIDATES[k])) for k in ("D1", "D2")}
    without_package = [e for e in edges if not e[4]]
    top_pairs = {(s, t) for s, t, kind, *_ in edges if kind == "top"}
    inside = {(s, t) for s, t, kind, *_ in edges if kind == "function"} - top_pairs
    top = adjacency(names, edges, ("top",))
    reach = {t: reachable(top, t) for _, t in inside}
    return {
        "edges_by_kind": dict(
            sorted(Counter(k for _, _, k in {(s, t, k) for s, t, k, *_ in edges}).items())
        ),
        "today": count(cycles(adjacency(names, edges, KINDS))),
        "D1": count(strict["D1"]),
        "D2": count(strict["D2"]),
        "D2_differs": set(strict["D1"]) != set(strict["D2"]),
        "deferred_D1": deferred(names, edges, CANDIDATES["D1"]),
        "deferred_D2": deferred(names, edges, CANDIDATES["D2"]),
        "function_only_edges": len(inside),
        "function_only_edges_closing": sum(s in reach[t] for s, t in inside),
        "D1_no_package_edge": count(cycles(adjacency(names, without_package, CANDIDATES["D1"]))),
    }


def total(projects: dict[str, dict], key: str) -> dict:
    rows = [entry[key] for entry in projects.values()]
    return {
        "cycles": sum(r["cycles"] for r in rows),
        "modules": sum(r["modules"] for r in rows),
        "projects": sum(r["cycles"] > 0 for r in rows),
    }


def main() -> int:
    corpus = load_corpus()
    missing = [p.name for p in corpus if not p.scan_root.is_dir()]
    if missing:
        print(f"not fetched: {', '.join(missing)} — run `corpus.py fetch` first")
        return 1
    inventory = json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))["projects"]
    order = sorted(corpus, key=lambda p: -inventory[p.name]["modules"])
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        measured = dict(pool.map(measure, order))
    projects = {p.name: measured[p.name] for p in corpus}
    keys = ("today", "D1", "D2", "deferred_D1", "deferred_D2", "D1_no_package_edge")
    variants = ("current", "k4", "k5", "root", "root_strict")
    result: dict = {
        "edges": {v: sum(p["edges"][v] for p in projects.values()) for v in variants},
        **{
            key: sum(p[key] for p in projects.values())
            for key in (
                "k4_lost",
                "k4_gained",
                "k5_lost",
                "k5_gained",
                "root_gained",
                "strict_lost",
            )
        },
    }
    result["scan_root_differences"] = {
        v: {n: d for n, p in projects.items() if (d := p["scan_root_differences"][v])}
        for v in ("root", "root_strict")
    }
    for variant in variants:
        rows = {name: p[variant] for name, p in projects.items()}
        differs = [name for name, entry in rows.items() if entry["D2_differs"]]
        result[variant] = {
            **{key: total(rows, key) for key in keys},
            "closing_imports_D1": dict(
                sum(
                    (Counter(r["deferred_D1"]["closing_imports"]) for r in rows.values()), Counter()
                )
            ),
            "without_direct_closer_D1": sum(
                r["deferred_D1"]["without_direct_closer"] for r in rows.values()
            ),
            "contains_strict_D1": sum(
                r["deferred_D1"]["contains_strict_cycle"] for r in rows.values()
            ),
            "function_only_edges": sum(r["function_only_edges"] for r in rows.values()),
            "function_only_edges_closing": sum(
                r["function_only_edges_closing"] for r in rows.values()
            ),
            "D2_differs_in": differs,
            "chosen": "D2" if len(differs) >= 3 else "D1",
        }
    result["projects"] = projects
    RESULT_FILE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for variant in variants:
        print(variant, json.dumps(result[variant]))
    print({k: v for k, v in result.items() if k not in (*variants, "projects")})
    for name, p in projects.items():
        cells = [
            f"{p[v][k]['cycles']}/{p[v][k]['modules']}"
            for v in variants
            for k in ("D1", "D2", "deferred_D1")
        ]
        print(
            f"{name:<17}",
            *(f"{c:>7}" for c in cells),
            f"-{p['k4_lost']}",
            f"-{p['k5_lost']}+{p['k5_gained']}",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())

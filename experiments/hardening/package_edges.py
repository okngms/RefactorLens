"""K25: `from paket import altmodül` pakete kenar kurmalı mı?

K25'ten önce `from . import x`, `x` bir alt modül olsa da hem `x`'e hem paketin
`__init__`'ine kenar kuruyordu. `__init__` alt modüllerini import ettiği için bu
kenar çoğu zaman kesin döngü kapatıyordu. Karar A oldu ve ürüne girdi; betik ölçümü
yeniden üretir.

**Adaylar (ölçümden önce yazıldı).** Yalnızca `from <paket> import ad1, ad2`
biçimi değişir. `import a.b`, `from a.b import f` ve `from pkg import *` aynı
kalır; alt modülün kendi kenarı her adayda kurulur.

    today  K25'ten önceki ürün: paket kenarı her zaman var
    A      ifadedeki bütün adlar taranan alt modülse paket kenarı kurulmaz; en az
           biri değilse (nesne, `*`, taranmayan modül) kurulur
    B      A gibi, ama paketin `__init__.py`'si o adı modül düzeyinde açıkça başka
           bir şeye bağlıyorsa paket kenarı kalır: Python önce özniteliğe bakar

**B'de bağlama sayılanlar:** `def`, `class`, `type`, değerli atama, `for` ve
`with ... as` hedefi, import. Ad paketin kendi alt modülüne bağlanıyorsa
(`from . import x`, `import pkg.x as x`) bağlama sayılmaz. Sayılmayanlar: `from
.y import *` (ad açıkça yazılı değil), değersiz annotation, `:=`, `global`, modül
düzeyi `__getattr__`, `del`. Adın birden çok bağlaması varsa biri yeter.

**Koşullu bağlama sayılır:** `if`/`try`/`with`/`for`/`while`/`match` içindeki
bağlama yüklemede çalışabilir ve yanlış silinen kenar gerçek bir bağımlılığı
gizler. `if TYPE_CHECKING:` ve `if __name__ == "__main__":` altındaki sayılmaz,
paket import edilince çalışmaz.

**Seçim kuralı (ölçümden önce yazıldı, K21'dekinin aynısı).** B, kesin döngülerin
(D1) modül kümelerini A'ya göre en az 3 projede değiştiriyorsa B; değiştirmiyorsa
daha basit olan A.

**Denetimler (tutmazsa betik durur).** Kurallar bu dosyada bağımsız yazılıdır.
`today` dondurulmuş eski kuralla (`retired_imports.build_k21_graph`), `A` ürünün
kendisiyle birebir aynı olmalı: kenar, satır, ertelenmiş import, çözülemeyen, kesin ve
ertelenmiş döngü. Üç kuralın da kenarları, aynı dosyalar bir üst klasörden taranmış
gibi adlandırılınca değişmemeli (K21 Karar 6).

    python experiments/hardening/package_edges.py

Önce `corpus.py fetch` ve `diff_trial.py fetch`. Proje sonuçları
`.cache/_package-edges/`'e yazılır; kesilen koşu oradan sürer, betik ya da
ürünün import kodu değişince baştan ölçülür. Çıktı: `results/package-edges.json`.
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from compare_radon import CACHE_DIR, HERE
from corpus import INVENTORY_FILE, CorpusProject, load_corpus, project_config
from cycle_kinds import _above
from retired_imports import build_k21_graph

from rlens.analysis import architecture, imports, scanner
from rlens.analysis.architecture import analyse_project, detect_cycles, detect_deferred_cycles
from rlens.analysis.graph import cycles, module_metrics
from rlens.analysis.imports import (
    ROOT_MODULE,
    SCRIPT,
    TYPE_CHECKING,
    ImportGraph,
    build_import_graph,
    relative_name,
    root_package_name,
)
from rlens.analysis.parser import ParsedModule, parse_project
from rlens.config import load_config
from rlens.diff.baseline import findings, write_baseline
from rlens.diff.compare import run_diff
from rlens.diff.git_refs import checkout

RESULT_FILE = HERE / "results" / "package-edges.json"
K21_FILE = HERE / "results" / "cycle-kinds.json"
PARTIAL_DIR = CACHE_DIR / "_package-edges"
REPO_ROOT = HERE.parent.parent
CLICK = CACHE_DIR / "_diff-trial" / "click"
CLICK_COMMIT = "fe3ad76e5807e7a401ed7520f051071c6ae1fa6e"
WORKERS = 4
CANDIDATES = ("today", "A", "B")
#: B'nin seçilmesi için kesin döngülerin değişmesi gereken en az proje sayısı.
MIN_PROJECTS = 3

Resolve = Callable[[str], tuple[str | None, str]]


# --------------------------------------------------------------------------- #
# Kural
# --------------------------------------------------------------------------- #


def _resolve_from(
    module: ParsedModule, node: ast.ImportFrom, resolve: Resolve, known: set[str], root: str
) -> tuple[str | None, list[tuple[str, str | None]], list[str]]:
    """`from X import a, b`: X'in modülü, her adın alt modülü (yoksa `None`), nedenler."""
    if node.level > 0:
        is_package = Path(module.path).name == "__init__.py"
        base = relative_name(module.module, is_package, node.level, node.module, root)
        if base is None:
            return None, [], []

        def resolve(name: str) -> tuple[str | None, str]:
            return (name if name in known else None), ""

        package = resolve(base or ROOT_MODULE)
    else:
        base = node.module or ""
        package = resolve(base)
    prefix = f"{base}." if base else ""
    found = [(alias.name, resolve(prefix + alias.name)) for alias in node.names]
    reasons = [
        f"{name}: {reason}"
        for name, (target, reason) in [
            (base, package),
            *((prefix + name, result) for name, result in found),
        ]
        if target is None and reason and reason != "not a project module"
    ]
    return package[0], [(name, target) for name, (target, _) in found], reasons


def _module_level(tree: ast.Module) -> Iterator[ast.stmt]:
    """Paket yüklenirken çalışabilen deyimler; fonksiyon ve sınıfların içine inmez."""
    stack: list[ast.AST] = list(reversed(tree.body))
    while stack:
        node = stack.pop()
        if isinstance(node, ast.stmt):
            yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.expr)):
            continue
        children = list(ast.iter_child_nodes(node))
        if isinstance(node, ast.If):
            never = (TYPE_CHECKING, SCRIPT)
            body, orelse = imports._branches(node)
            children = [*(node.body if body not in never else [])]
            children += node.orelse if orelse not in never else []
        stack.extend(reversed(children))


def _stored(target: ast.expr) -> set[str]:
    return {
        node.id
        for node in ast.walk(target)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }


def shadowed_names(
    package: ParsedModule, resolve: Resolve, known: set[str], root: str
) -> frozenset[str]:
    """`__init__.py`'nin kendi alt modülünden başka bir şeye bağladığı adlar."""
    prefix = "" if package.module == ROOT_MODULE else f"{package.module}."
    bound: set[str] = set()
    for node in _module_level(package.tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                bound |= _stored(target)
        elif (
            isinstance(node, ast.AnnAssign)
            and node.value is not None
            or isinstance(node, (ast.For, ast.AsyncFor))
        ):
            bound |= _stored(node.target)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                bound |= _stored(item.optional_vars) if item.optional_vars else set()
        elif isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.partition(".")[0]
                target = resolve(alias.name if alias.asname else name)[0]
                if target != prefix + name:
                    bound.add(name)
        elif isinstance(node, ast.ImportFrom):
            _, members, _ = _resolve_from(package, node, resolve, known, root)
            targets = dict(members)
            for alias in node.names:
                name = alias.asname or alias.name
                if targets.get(alias.name) != prefix + name:
                    bound.add(name)
        elif type(node).__name__ == "TypeAlias":  # Python 3.12
            bound |= _stored(node.name)
    return frozenset(bound)


def targets_rule(candidate: str, modules: list[ParsedModule]) -> Callable:
    """Ürünün `_targets`'ının adaya göre, ondan bağımsız yazılmış karşılığı."""
    by_name = {module.module: module for module in modules}
    shadowed: dict[str, frozenset[str]] = {}

    def keeps_package(package, members, resolver, known, root) -> bool:
        if candidate == "today" or any(target is None for _, target in members):
            return True
        if candidate == "A":
            return False
        if package not in shadowed:
            shadowed[package] = shadowed_names(by_name[package], resolver.resolve, known, root)
        return any(name in shadowed[package] for name, _ in members)

    def targets(module, node, resolver, known, root):
        if isinstance(node, ast.Import):
            results = [(alias.name, *resolver.resolve(alias.name)) for alias in node.names]
            return [target for _, target, _ in results if target is not None], [
                f"{name}: {reason}"
                for name, target, reason in results
                if target is None and reason != "not a project module"
            ]
        package, members, reasons = _resolve_from(module, node, resolver.resolve, known, root)
        found = [target for _, target in members if target is not None]
        if package is not None and keeps_package(package, members, resolver, known, root):
            found.insert(0, package)
        return found, reasons

    return targets


def build_graph(
    modules: list[ParsedModule], root_package: str | None, candidate: str
) -> ImportGraph:
    """Ürünün `build_import_graph`'ı, yalnızca hedef kuralı adayınki."""
    with patch.object(imports, "_targets", targets_rule(candidate, modules)):
        return build_import_graph(modules, root_package)


@contextmanager
def product_with(candidate: str) -> Iterator[None]:
    """`scan`, `arch` ve `diff`'i aday kuralla çalıştırır; `A` ürünün kendisidir."""
    if candidate == "A":
        yield
        return

    def build(modules, root_package=None):
        return build_graph(modules, root_package, candidate)

    with (
        patch.object(architecture, "build_import_graph", build),
        patch.object(scanner, "build_import_graph", build),
    ):
        yield


# --------------------------------------------------------------------------- #
# Ölçüm
# --------------------------------------------------------------------------- #


def shape(graph: ImportGraph, rename: Callable[[str], str] = str) -> set[tuple]:
    """Kenarlar ve ertelenmiş import'lar, karşılaştırılabilir biçimde."""
    return {(rename(e.source), rename(e.target), e.weak, e.lineno) for e in graph.edges} | {
        (rename(d.source), rename(d.target), d.kind, d.lineno) for d in graph.deferred_imports
    }


def root_differences(
    modules: list[ParsedModule], package: str | None, candidate: str
) -> int | None:
    """Tarama köküne bağlı kenar sayısı; kök paket değilse `None`."""
    if package is None:
        return None
    own = shape(
        build_graph(modules, package, candidate),
        lambda name: package if name == ROOT_MODULE else f"{package}.{name}",
    )
    return len(own ^ shape(build_graph(_above(modules, package), None, candidate)))


def pairs(graph: ImportGraph) -> set[tuple[str, str]]:
    return {(edge.source, edge.target) for edge in graph.edges}


def firm(graph: ImportGraph) -> set[frozenset[str]]:
    return set(cycles(graph.adjacency(include_weak=False)))


def count(components) -> dict:
    sizes = [len(component) for component in components]
    return {"cycles": len(sizes), "modules": sum(sizes)}


def named(components) -> list[list[str]]:
    return sorted(sorted(component) for component in components)


def coupling_effect(old: ImportGraph, new: ImportGraph) -> dict:
    """Ca, Ce ve instability'si değişen modüller, en büyük üç değişiklikle."""
    before, after = module_metrics(old), module_metrics(new)
    entry: dict = {}
    for name in ("ca", "ce"):
        change = {m: getattr(after[m], name) - getattr(before[m], name) for m in before}
        largest = sorted((m for m in change if change[m]), key=lambda m: (-abs(change[m]), m))[:3]
        entry[name] = {
            "up": sum(value > 0 for value in change.values()),
            "down": sum(value < 0 for value in change.values()),
            "largest": [[m, getattr(before[m], name), getattr(after[m], name)] for m in largest],
        }
    entry["ca_or_ce"] = sum(
        (before[m].ca, before[m].ce) != (after[m].ca, after[m].ce) for m in before
    )
    entry["instability"] = sum(before[m].instability != after[m].instability for m in before)
    entry["instability_to_null"] = sum(
        before[m].instability is not None and after[m].instability is None for m in before
    )
    return entry


def shadow_differences(modules: list[ParsedModule], a: ImportGraph, b: ImportGraph) -> list[dict]:
    """B'nin A'dan fazla kurduğu her kenar ve onu kurduran ifade."""
    extra = {(e.source, e.target, e.lineno) for e in b.edges} - {
        (e.source, e.target, e.lineno) for e in a.edges
    }
    missing = pairs(b) - pairs(a)
    by_name = {module.module: module for module in modules}
    found = []
    for source, target, line in sorted(extra):
        if (source, target) not in missing:
            continue
        text = next(
            ast.unparse(node)
            for node, _ in imports.import_kinds(by_name[source].tree)
            if node.lineno == line
        )
        found.append({"source": source, "target": target, "line": line, "import": text})
    return found


def star_statements(modules: list[ParsedModule], root: str) -> dict:
    """A'nın paket kenarını kurmadığı ifadeler; `*` alan paketlerden gelenler tek tek.

    B `*`'ın getirdiği adı bilmez; adın alt modül mü nesne mi olduğu bu listede elle
    okundu (K25).
    """
    by_name = {module.module: module for module in modules}
    known = set(by_name)
    resolver = imports._Resolver(tuple(by_name), root)
    inside = root if ROOT_MODULE in known else ""
    starred = {
        module.module
        for module in modules
        for node in _module_level(module.tree)
        if isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names)
    }
    total, found = 0, []
    for module in modules:
        for node, _ in imports.import_kinds(module.tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            package, members, _ = _resolve_from(module, node, resolver.resolve, known, inside)
            if package in (None, module.module) or any(target is None for _, target in members):
                continue
            total += 1
            if package in starred:
                found.append([module.module, node.lineno, package, [name for name, _ in members]])
    return {"statements": total, "from_star_packages": found}


def removed_cycles(today: ImportGraph, candidate: ImportGraph) -> list[dict]:
    """Aynı modül kümesiyle artık bulunmayan döngüler ve içlerinden silinen kenarlar."""
    left, gone = firm(candidate), pairs(today) - pairs(candidate)
    strong = {(e.source, e.target): e.lineno for e in today.edges if not e.weak}
    return [
        {
            "members": members,
            "left": named(c for c in left if c <= set(members)),
            "removed_edges": sorted(
                [source, target, line]
                for (source, target), line in strong.items()
                if (source, target) in gone and source in members and target in members
            ),
        }
        for members in named(firm(today) - left)
    ]


def check_same(name: str, ours: ImportGraph, expected: ImportGraph) -> None:
    """Bu dosyanın kuralı beklenen grafikle ve döngüleriyle aynı değilse durur."""
    if ours != expected:
        raise RuntimeError(f"{name}: edges disagree with {'the product' if name == 'A' else 'K21'}")
    if {frozenset(v.members) for v in detect_cycles(expected, {})} != firm(ours):
        raise RuntimeError(f"{name}: cycles disagree")
    if detect_deferred_cycles(expected, {}) != detect_deferred_cycles(ours, {}):
        raise RuntimeError(f"{name}: deferred cycles disagree")


def measure_modules(modules: list[ParsedModule], root: str) -> dict:
    """Bir projenin üç kuralla ölçümü."""
    names = {module.module for module in modules}
    package = root if ROOT_MODULE in names else None
    graphs = {name: build_graph(modules, root, name) for name in CANDIDATES}
    today = graphs["today"]
    check_same("today", today, build_k21_graph(modules, root_package=root))
    check_same("A", graphs["A"], build_import_graph(modules, root_package=root))
    differences = {name: root_differences(modules, package, name) for name in CANDIDATES}
    if any(differences.values()):
        raise RuntimeError(f"edges depend on the scan root: {differences}")

    result: dict = {"modules": len(names), "scan_root_differences": differences}
    for name, graph in graphs.items():
        deferred = detect_deferred_cycles(graph, {})
        result[name] = {
            "edges": len(pairs(graph)),
            "firm": count(firm(graph)),
            "deferred": count(cycle.members for cycle in deferred),
        }
        if name != "today":
            result[name] |= {
                "removed_edges": len(pairs(today) - pairs(graph)),
                "coupling": coupling_effect(today, graph),
                "removed_cycles": removed_cycles(today, graph),
                "new_cycle_names": named(firm(graph) - firm(today)),
            }
    result["B_not_A"] = shadow_differences(modules, graphs["A"], graphs["B"])
    result["A_drops"] = star_statements(modules, root)
    result["firm_differs_B_A"] = firm(graphs["A"]) != firm(graphs["B"])
    return result


def measure(project: CorpusProject) -> dict:
    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    modules, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
    try:
        return measure_modules(modules, root_package_name(project.scan_root))
    except RuntimeError as exc:
        raise RuntimeError(f"{project.name}: {exc}") from exc


def layers(root: Path) -> dict:
    """Katman beyan eden bir projede ihlal türü başına sayı."""
    found = {}
    for candidate in CANDIDATES:
        with product_with(candidate):
            report = analyse_project(root, load_config(search_from=root)).report
        found[candidate] = {
            "LV-DIR": len(report.with_code("LV-DIR")),
            "LV-SKIP": len(report.with_code("LV-SKIP")),
            "LV-CYCLE": len(report.with_code("LV-CYCLE")),
            "keys": sorted(f"{v.code} {v.source} {v.target}" for v in report.violations),
        }
    return {
        **{name: {k: v for k, v in row.items() if k != "keys"} for name, row in found.items()},
        "same_violations": all(row["keys"] == found["today"]["keys"] for row in found.values()),
    }


def _git(root: Path, *arguments: str) -> None:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
    subprocess.run(["git", *identity, *arguments], cwd=root, check=True, capture_output=True)


#: Gerçek döngü `a ↔ b`; `b`'nin `from . import a`'sı K25'ten önce paketi de ekliyordu.
UPGRADE_PROJECT = {
    "rlens.yaml": "{}\n",
    "pkg/__init__.py": "from .a import f\n",
    "pkg/a.py": "from .b import g\n\n\ndef f():\n    return g\n",
    "pkg/b.py": "from . import a\n\n\ndef g():\n    return a.f\n",
}


def upgrade_trial(workdir: Path, candidate: str) -> dict:
    """Baseline'ı K25'ten önce yazılmış projede, döngüyle ilgisiz bir commit'in kapısı."""
    for name, text in UPGRADE_PROJECT.items():
        path = workdir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(workdir, "init", "-q")
    _git(workdir, "add", ".")
    _git(workdir, "commit", "-qm", "base")
    config = load_config(workdir / "rlens.yaml")
    with product_with("today"):
        accepted = findings(scanner.scan_project(workdir, config).to_dict(), config)
    baseline = write_baseline(workdir, accepted)
    (workdir / "pkg" / "c.py").write_text("x = 1\n", encoding="utf-8")
    _git(workdir, "add", ".")
    _git(workdir, "commit", "-qm", "unrelated")
    with product_with(candidate):
        with_file = run_diff(workdir, "HEAD^", "HEAD", config, baseline=baseline)
        without = run_diff(workdir, "HEAD^", "HEAD", config)
    return {
        "accepted": sorted(accepted),
        "gating_with_baseline": with_file.gating_findings,
        "gating_without_baseline": without.gating_findings,
    }


def click_trial() -> dict:
    """click fe3ad76e ve ebeveyninin kesin döngüleri, `diff`'in kapısıyla."""
    found: dict = {}
    with tempfile.TemporaryDirectory() as scratch:
        # Klon bu deponun içinde: config aranırsa kökteki `rlens.yaml` bulunur.
        path = Path(scratch) / "rlens.yaml"
        path.write_text("{}\n", encoding="utf-8")
        config = load_config(path)
        for candidate in CANDIDATES:
            found[candidate] = {}
            with product_with(candidate):
                for name, ref in (("parent", f"{CLICK_COMMIT}^1"), ("commit", CLICK_COMMIT)):
                    with checkout(CLICK, ref) as tree:
                        report = analyse_project(tree, config).report
                    found[candidate][name] = [list(v.members) for v in report.with_code("LV-CYCLE")]
                diff = run_diff(CLICK, f"{CLICK_COMMIT}^1", CLICK_COMMIT, config)
            found[candidate]["gating_findings"] = diff.gating_findings
    return found


# --------------------------------------------------------------------------- #
# Toplam
# --------------------------------------------------------------------------- #


def total(projects: dict[str, dict], candidate: str) -> dict:
    rows = {name: entry[candidate] for name, entry in projects.items()}

    def cells(key: str) -> dict:
        return {
            "cycles": sum(row[key]["cycles"] for row in rows.values()),
            "modules": sum(row[key]["modules"] for row in rows.values()),
            "projects": sum(row[key]["cycles"] > 0 for row in rows.values()),
        }

    result = {
        "edges": sum(row["edges"] for row in rows.values()),
        "firm": cells("firm"),
        "deferred": cells("deferred"),
    }
    if candidate == "today":
        return result
    coupling = [row["coupling"] for row in rows.values()]
    renamed = {name: len(row["new_cycle_names"]) for name, row in rows.items()}
    return {
        **result,
        "removed_edges": sum(row["removed_edges"] for row in rows.values()),
        "coupling": {
            **{
                f"{name}_{way}": sum(row[name][way] for row in coupling)
                for name in ("ca", "ce")
                for way in ("up", "down")
            },
            **{
                key: sum(row[key] for row in coupling)
                for key in ("ca_or_ce", "instability", "instability_to_null")
            },
        },
        "removed_cycles": sum(len(row["removed_cycles"]) for row in rows.values()),
        "removed_cycles_with_a_rest": sum(
            bool(cycle["left"]) for row in rows.values() for cycle in row["removed_cycles"]
        ),
        "new_cycle_names": sum(renamed.values()),
        "projects_with_new_cycle_names": [name for name, number in renamed.items() if number],
    }


def digest() -> str:
    """Ara sonucun geçerliliği: betiğin, eski kuralın ve ürünün import kodunun özeti."""
    sources = [Path(__file__), HERE / "retired_imports.py"]
    sources += [Path(module.__file__) for module in (imports, architecture)]
    return hashlib.sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()


def measure_corpus(corpus: list[CorpusProject]) -> dict[str, dict]:
    """Bütün projeler; biten her proje hemen kaydedilir, kesilen koşu sürer."""
    PARTIAL_DIR.mkdir(parents=True, exist_ok=True)
    current, measured = digest(), {}
    for project in corpus:
        path = PARTIAL_DIR / f"{project.name}.json"
        if path.is_file():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["digest"] == current:
                measured[project.name] = saved["result"]
    inventory = json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))["projects"]
    waiting = [p for p in corpus if p.name not in measured]
    waiting.sort(key=lambda p: -inventory[p.name]["modules"])
    print(f"{len(measured)} projects resumed, {len(waiting)} to measure", flush=True)
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        running = {pool.submit(measure, project): project.name for project in waiting}
        for future in as_completed(running):
            name = running[future]
            measured[name] = future.result()
            payload = {"digest": current, "result": measured[name]}
            (PARTIAL_DIR / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
            print(name, flush=True)
    return {project.name: measured[project.name] for project in corpus}


def k21_disagreements(projects: dict[str, dict]) -> dict[str, list]:
    """A'nın, K21'deki `D1_no_package_edge` sayısından ayrıldığı projeler."""
    recorded = json.loads(K21_FILE.read_text(encoding="utf-8"))["projects"]
    found = {}
    for name, entry in projects.items():
        old = recorded[name]["root_strict"]["D1_no_package_edge"]
        ours = entry["A"]["firm"]
        if (old["cycles"], old["modules"]) != (ours["cycles"], ours["modules"]):
            found[name] = [old, ours]
    return found


def main() -> int:
    corpus = load_corpus()
    missing = [p.name for p in corpus if not p.scan_root.is_dir()]
    if missing or not CLICK.is_dir():
        print(f"not fetched: {', '.join(missing) or 'diff_trial.py clones'}")
        return 1
    projects = measure_corpus(corpus)
    differs = [name for name, entry in projects.items() if entry["firm_differs_B_A"]]
    upgrade = {}
    for candidate in CANDIDATES:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as workdir:
            upgrade[candidate] = upgrade_trial(Path(workdir), candidate)
    result = {
        "modules": sum(entry["modules"] for entry in projects.values()),
        **{candidate: total(projects, candidate) for candidate in CANDIDATES},
        "B_not_A_edges": sum(len(entry["B_not_A"]) for entry in projects.values()),
        "A_drops": {
            "statements": sum(entry["A_drops"]["statements"] for entry in projects.values()),
            "from_star_packages": sum(
                len(entry["A_drops"]["from_star_packages"]) for entry in projects.values()
            ),
        },
        "firm_differs_B_A_in": differs,
        "chosen": "B" if len(differs) >= MIN_PROJECTS else "A",
        "k21_disagreements": k21_disagreements(projects),
        "layers": {
            "examples/layered_project": layers(REPO_ROOT / "examples" / "layered_project"),
            "this repository": layers(REPO_ROOT),
        },
        "click_fe3ad76e": click_trial(),
        "upgrade": upgrade,
        "projects": projects,
    }
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    RESULT_FILE.write_text(text, encoding="utf-8", newline="\n")
    shown = {key: value for key, value in result.items() if key != "projects"}
    print(json.dumps(shown, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""K21 Karar 4-6'nın etkisi: Ca/Ce, katman ihlalleri ve DCC, eski ve yeni import çözümüyle.

Eski kenarlar `cycle_kinds.project_edges`'in `current` varyantıdır
(`retired_imports.py`); yeniler K21'in grafiği (`retired_imports.build_k21_graph`).
K25'in etkisi burada değil, `package_edges.py`'dedir.

* **Ca/Ce:** kaç modülün değeri değişti, hangi yönde ve en çok ne kadar.
* **DCC:** yalnızca `from x import C as D` takma adları proje modülü kararına
  bağlıdır; kararı değişen takma adın bulunduğu modüllerin sınıfları iki kez ölçülür.
* **Katman:** korpus projeleri katman beyan etmediği için, beyanı olanlarda
  (import-linter) ve `examples/layered_project`'te ihlal kümeleri karşılaştırılır.

    python experiments/hardening/import_fix_effect.py

Önce `corpus.py fetch`. Çıktı: `results/import-fix-effect.json`.
"""

from __future__ import annotations

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from compare_radon import HERE
from corpus import INVENTORY_FILE, CorpusProject, load_corpus, project_config
from cycle_kinds import WORKERS, project_edges
from retired_imports import _Resolver, build_k21_graph

from rlens.analysis.architecture import (
    assign_declared_layers,
    detect_edge_violations,
)
from rlens.analysis.class_metrics import (
    class_aliases,
    collect_class_names,
    dcc,
    iter_module_classes,
)
from rlens.analysis.imports import (
    ImportEdge,
    ImportGraph,
    project_module_predicate,
    root_package_name,
)
from rlens.analysis.parser import ParsedModule, parse_project
from rlens.config import Config, load_config
from rlens.integrations.importlinter import apply_to_arch, read_import_linter

RESULT_FILE = HERE / "results" / "import-fix-effect.json"
LAYERED = HERE.parent.parent / "examples" / "layered_project"


def old_graph(modules: list[ParsedModule], root_package: str) -> ImportGraph:
    """K21'den önceki grafik; kenar kimliği (kaynak, hedef, zayıf mı)."""
    names = tuple(module.module for module in modules)
    plain = _Resolver(names, root_package)
    keys = {
        (source, target, kind != "top"): line
        for source, target, kind, line, _ in reversed(project_edges(modules, plain, plain))
    }
    return ImportGraph(names, [ImportEdge(*key, line) for key, line in sorted(keys.items())])


def coupling(graph: ImportGraph) -> dict[str, tuple[int, int]]:
    """Modül → (Ca, Ce)."""
    pairs = {(edge.source, edge.target) for edge in graph.edges}
    result = {module: [0, 0] for module in graph.modules}
    for source, target in pairs:
        result[target][0] += 1
        result[source][1] += 1
    return {module: (ca, ce) for module, (ca, ce) in result.items()}


def coupling_effect(old: ImportGraph, new: ImportGraph) -> dict:
    before, after = coupling(old), coupling(new)
    entry: dict = {"modules": len(before)}
    for index, name in enumerate(("ca", "ce")):
        deltas = {m: after[m][index] - before[m][index] for m in before}
        worst = max(deltas, key=lambda m: (abs(deltas[m]), m))
        entry[name] = {
            "up": sum(d > 0 for d in deltas.values()),
            "down": sum(d < 0 for d in deltas.values()),
            "largest": [worst, before[worst][index], after[worst][index]],
        }
    entry["either_changed"] = sum(before[m] != after[m] for m in before)
    return entry


def dcc_effect(modules: list[ParsedModule], root_package: str) -> dict:
    """Takma ad kararı değişen modüllerde DCC'si değişen sınıflar."""
    names = tuple(module.module for module in modules)
    classes = collect_class_names([module.tree for module in modules])
    retired = _Resolver(names, root_package)
    current = project_module_predicate(names, root_package)
    changed: list[list] = []
    aliases = total = 0
    for module in modules:
        nodes = list(iter_module_classes(module.tree))
        total += len(nodes)
        before = class_aliases(module.tree, classes, lambda n: retired.resolve(n)[0] is not None)
        after = class_aliases(module.tree, classes, current)
        if before == after:
            continue
        aliases += len(before.items() ^ after.items())
        for node in nodes:
            values = [dcc(node, classes, before), dcc(node, classes, after)]
            if values[0] != values[1]:
                changed.append([f"{module.module}:{node.name}", *values])
    return {"classes": total, "aliases_changed": aliases, "dcc_changed": changed}


def layer_effect(
    root: Path, modules: list[ParsedModule], old: ImportGraph, new: ImportGraph, config: Config
) -> dict | None:
    """Beyan edilmiş katmanlarda `LV-DIR`/`LV-SKIP` kümesi; beyan yoksa `None`."""
    arch, _ = apply_to_arch(config.arch, read_import_linter(root))
    if not arch.has_declaration:
        return None
    layers = assign_declared_layers(modules, arch)
    found = [
        {(v.code, v.source, v.target) for v in detect_edge_violations(g, layers, arch.scheme)}
        for g in (old, new)
    ]
    return {
        "old": len(found[0]),
        "new": len(found[1]),
        "lost": sorted(found[0] - found[1]),
        "gained": sorted(found[1] - found[0]),
    }


def effect(root: Path, config: Config, layer_root: Path) -> dict:
    parsed, _ = parse_project(root, config.scan.include, config.scan.exclude)
    package = root_package_name(root)
    old, new = old_graph(parsed, package), build_k21_graph(parsed, root_package=package)
    return {
        **coupling_effect(old, new),
        "dcc": dcc_effect(parsed, package),
        "layers": layer_effect(layer_root, parsed, old, new, config),
    }


def measure(project: CorpusProject) -> tuple[str, dict]:
    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    return project.name, effect(project.scan_root, config, project.scan_root)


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
    rows = projects.values()
    result = {
        "modules": sum(r["modules"] for r in rows),
        "modules_changed": sum(r["either_changed"] for r in rows),
        "projects_changed": sum(r["either_changed"] > 0 for r in rows),
        **{
            f"{name}_{way}": sum(r[name][way] for r in rows)
            for name in ("ca", "ce")
            for way in ("up", "down")
        },
        "classes": sum(r["dcc"]["classes"] for r in rows),
        "aliases_changed": sum(r["dcc"]["aliases_changed"] for r in rows),
        "dcc_changed": sum(len(r["dcc"]["dcc_changed"]) for r in rows),
        "projects_with_layers": [n for n, r in projects.items() if r["layers"] is not None],
        "layered_fixture": effect(LAYERED, load_config(search_from=LAYERED), LAYERED)["layers"],
        "projects": projects,
    }
    RESULT_FILE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "projects"}, indent=1))
    for name, r in projects.items():
        print(
            f"{name:<17} changed {r['either_changed']:>4}/{r['modules']:<4}"
            f" ca {r['ca']['largest']} ce {r['ce']['largest']} dcc {r['dcc']['dcc_changed'][:4]}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())

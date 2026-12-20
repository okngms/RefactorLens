"""K22: iç içe fonksiyonların karmaşıklığı raporda görünmüyor; ikinci bir değer ne verirdi.

CC yalnızca fonksiyonun kendi kapsamını sayar ve **değişmez**. Adaylar (ölçümden
önce yazıldı), içteki tanımlar dahil:

    D  1 + bütün karar noktaları. İçteki fonksiyonun kendi `+1`'i eklenmez.
       Kodu iç fonksiyona taşımak değeri değiştirmez.
    S  fonksiyonun ve içindeki her fonksiyonun CC'lerinin toplamı. Her iç
       fonksiyon, dalı olmasa da 1 ekler.

Seçim ölçüme değil özelliğe dayanır: ikinci değerin işi, dalları iç fonksiyona
taşımanın CC'yi düşürmesini görünür kılmaktır; bunu yalnızca D'nin değişmezliği
sağlar. Ölçüm iki adayın ne kadar ayrıştığını gösterir.

"İçteki": fonksiyonun gövdesindeki her derinlikte fonksiyon ve içteki sınıfların
metotları. CC'nin kuralı aynen uygulanır: yalnızca gövde, dekoratör ve varsayılan
değer sayılmaz.

Ayrıca: içtekileri **ayrı birim** olarak raporlamak kaç birim ve uyarı eklerdi;
eşiği aşanların kaçını bugün başka bir uyarı yakalıyor; değer tek bir iç
fonksiyondan mı geliyor, birikmeden mi; WMC'ye etkisi.

    python experiments/hardening/nested_complexity.py

Önce `corpus.py fetch`. Çıktı: `results/nested-complexity.json`.
"""

from __future__ import annotations

import ast
import json
import random
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from compare_radon import HERE
from corpus import INVENTORY_FILE, CorpusProject, load_corpus, project_config

from rlens.analysis.class_metrics import class_methods, iter_module_classes
from rlens.analysis.func_metrics import (
    code_lines,
    cyclomatic_complexity,
    function_loc,
    iter_module_functions,
    max_nesting,
)
from rlens.config import DEFAULTS

RESULT_FILE = HERE / "results" / "nested-complexity.json"
WORKERS = 4
SEED = 22
SAMPLE = 12
CC = DEFAULTS["thresholds"]["cyclomatic_complexity"]
NESTING = DEFAULTS["thresholds"]["max_nesting"]["warn"]
LONG = DEFAULTS["smells"]["long_method"]["loc"]
WMC = DEFAULTS["thresholds"]["wmc"]["warn"]
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def nested_functions(node: ast.AST) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Gövdedeki her derinlikte fonksiyon; içteki sınıfların metotları dahil."""
    return [
        child
        for statement in node.body
        for child in ast.walk(statement)
        if isinstance(child, FUNCTIONS)
    ]


def decisions(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """Aday D."""
    return 1 + sum(cyclomatic_complexity(f) - 1 for f in (node, *nested_functions(node)))


def summed(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """Aday S."""
    return sum(cyclomatic_complexity(f) for f in (node, *nested_functions(node)))


def measure(project: CorpusProject) -> tuple[str, dict]:
    from rlens.analysis.parser import parse_project

    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    modules, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
    units, classes = [], []
    for module in modules:
        lines = code_lines(module.source)

        def row(name: str, node, module=module, lines=lines) -> dict:
            inner = nested_functions(node)
            own = [cyclomatic_complexity(f) for f in inner]
            return {
                "name": f"{module.module}:{name}",
                "path": module.relative_path,
                "lineno": node.lineno,
                "cc": cyclomatic_complexity(node),
                "d": decisions(node),
                "s": summed(node),
                "nested": len(inner),
                "nested_max": max(own, default=0),
                "nested_warn": sum(v >= CC["warn"] for v in own),
                "duplicate_names": len(inner) - len({f.name for f in inner}),
                "loc": function_loc(node, lines),
                "nesting": max_nesting(node),
            }

        units += [row(n.name, n) for n in iter_module_functions(module.tree)]
        for cls in iter_module_classes(module.tree):
            rows = [row(f"{cls.name}.{m.name}", m) for m in class_methods(cls)]
            units += rows
            classes.append((sum(r["cc"] for r in rows), sum(r["d"] for r in rows)))
    return project.name, {"units": units, "classes": classes}


def summarise(units: list[dict]) -> dict:
    """Bir birim kümesinin sayıları."""
    closures = [u for u in units if u["nested"]]
    hidden = [u for u in units if u["cc"] < CC["warn"] <= u["d"]]
    return {
        "units": len(units),
        "with_nested": len(closures),
        "nested_functions": sum(u["nested"] for u in units),
        "d_differs": sum(u["d"] != u["cc"] for u in units),
        "s_differs": sum(u["s"] != u["cc"] for u in units),
        "warn": {k: sum(u[k] >= CC["warn"] for u in units) for k in ("cc", "d", "s")},
        "critical": {k: sum(u[k] >= CC["critical"] for u in units) for k in ("cc", "d", "s")},
        "hidden": len(hidden),
        "hidden_critical": sum(u["cc"] < CC["critical"] <= u["d"] for u in units),
        "hidden_to_critical": sum(u["d"] >= CC["critical"] for u in hidden),
        # Gizli kalanı bugün başka bir şey gösteriyor mu?
        "hidden_flagged_by_nesting": sum(u["nesting"] >= NESTING for u in hidden),
        "hidden_long": sum(u["loc"] >= LONG for u in hidden),
        "hidden_unflagged": sum(u["nesting"] < NESTING for u in hidden),
        # Tek bir iç fonksiyon mu, birikme mi?
        "hidden_single_nested_warn": sum(u["nested_warn"] > 0 for u in hidden),
        "hidden_by_nested_count": dict(
            sorted(Counter(min(u["nested"], 6) for u in hidden).items())
        ),
        # Ayrı birim seçeneği.
        "nested_warn": sum(u["nested_warn"] for u in units),
        "units_with_duplicate_nested_names": sum(u["duplicate_names"] > 0 for u in units),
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
    everything = [{**unit, "project": p.name} for p in corpus for unit in measured[p.name]["units"]]
    classes = [pair for p in corpus for pair in measured[p.name]["classes"]]
    hidden = [u for u in everything if u["cc"] < CC["warn"] <= u["d"]]
    projects = {p.name: summarise(measured[p.name]["units"]) for p in corpus}
    result = {
        "thresholds": {"cc": CC, "max_nesting": NESTING, "long_method_loc": LONG, "wmc": WMC},
        "total": summarise(everything),
        "hidden_projects": sum(entry["hidden"] > 0 for entry in projects.values()),
        "s_only_crossings": sum(u["d"] < CC["warn"] <= u["s"] for u in everything),
        "wmc": {
            "classes_changed": sum(a != b for a, b in classes),
            "warn_today": sum(a >= WMC for a, _ in classes),
            "warn_with_d": sum(b >= WMC for _, b in classes),
        },
        "largest": sorted(hidden, key=lambda u: (-u["d"], u["name"]))[:10],
        "sample": random.Random(SEED).sample(
            sorted(hidden, key=lambda u: (u["project"], u["name"], u["lineno"])),
            min(SAMPLE, len(hidden)),
        ),
        "projects": projects,
    }
    RESULT_FILE.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "projects"}, indent=1))
    for name, entry in projects.items():
        print(f"{name:<17} {entry['hidden']:>3} {entry['with_nested']:>5} {entry['warn']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

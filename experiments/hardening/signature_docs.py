"""K20: imzaya gömülü `Doc("...")` belgesi LOC'tan çıkınca ne değişiyor.

Aynı commit'ler üzerinde şema 3 LOC'u (`schema_3_loc`, dondurulmuş) ile ürünün
bugünkü `function_loc`'u karşılaştırılır. Birimler `rlens scan`'inkiyle aynı:
modül düzeyi fonksiyonlar ve sınıf metotları.

    python experiments/hardening/signature_docs.py

Önce `corpus.py fetch`. Çıktı: `results/signature-docs.json`.
"""

from __future__ import annotations

import ast
import json
import statistics
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from compare_radon import HERE
from corpus import INVENTORY_FILE, CorpusProject, load_corpus, project_config

from rlens.analysis.class_metrics import class_methods, iter_module_classes
from rlens.analysis.func_metrics import (
    _docstring_lines,
    code_lines,
    cyclomatic_complexity,
    function_loc,
    iter_module_functions,
)
from rlens.config import DEFAULTS

RESULT_FILE = HERE / "results" / "signature-docs.json"
WORKERS = 4
LONG_LOC = DEFAULTS["smells"]["long_method"]["loc"]
LONG_CC = DEFAULTS["thresholds"]["cyclomatic_complexity"]["warn"]
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def schema_3_loc(node: ast.FunctionDef | ast.AsyncFunctionDef, lines: frozenset[int]) -> int:
    """K1'in şema 3'teki hali: yalnızca docstring'ler hariç. Değiştirilmez."""
    span = set(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    excluded: set[int] = set()
    for child in ast.walk(node):
        if isinstance(child, DEFINITIONS):
            excluded |= _docstring_lines(child, child.lineno)
    return len((span & lines) - excluded)


def measure(project: CorpusProject) -> tuple[str, list[tuple[str, int, int, int]]]:
    """(proje, [(ad, CC, şema 3 LOC, şema 4 LOC)])."""
    from rlens.analysis.parser import parse_project

    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    modules, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
    rows = []
    for module in modules:
        lines = code_lines(module.source)
        units = [(f"{module.module}:{n.name}", n) for n in iter_module_functions(module.tree)]
        for cls in iter_module_classes(module.tree):
            units += [(f"{module.module}:{cls.name}.{m.name}", m) for m in class_methods(cls)]
        rows += [
            (name, cyclomatic_complexity(n), schema_3_loc(n, lines), function_loc(n, lines))
            for name, n in units
        ]
    return project.name, rows


def summarise(rows: list[tuple[str, int, int, int]]) -> dict:
    """Bir projenin önce/sonra sayıları; değişen fonksiyonlar büyükten küçüğe."""
    changed = sorted((r for r in rows if r[2] != r[3]), key=lambda r: (r[3] - r[2], r[0]))

    def side(column: int) -> dict:
        values = [row[column] for row in rows]
        return {
            "total_loc": sum(values),
            "median_loc": statistics.median(values) if values else None,
            "loc_at_least_40": sum(value >= LONG_LOC for value in values),
            "long_method": sum(r[column] >= LONG_LOC and r[1] >= LONG_CC for r in rows),
        }

    return {
        "functions": len(rows),
        "changed": len(changed),
        "schema_3": side(2),
        "schema_4": side(3),
        "largest_changes": [
            {"name": name, "cc": cc, "schema_3": old, "schema_4": new}
            for name, cc, old, new in changed[:5]
        ],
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

    summary = {p.name: summarise(measured[p.name]) for p in corpus}
    # Sağlama: şema 4 sütunu `rlens scan`'in envanterdeki koku sayısını vermeli.
    problems = [
        f"{name}: {entry['schema_4']['long_method']} vs {expected}"
        for name, entry in summary.items()
        if entry["schema_4"]["long_method"]
        != (expected := inventory[name]["smells"].get("long_method", 0))
    ]
    if problems:
        print("disagrees with corpus-inventory.json: " + "; ".join(problems))
        return 1
    result = {
        "unchanged_projects": sorted(n for n, entry in summary.items() if not entry["changed"]),
        "projects": {n: entry for n, entry in summary.items() if entry["changed"]},
    }
    RESULT_FILE.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

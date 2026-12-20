"""K23: modül boyutu. Fonksiyon sayısı, sınıf sayısı ve toplam karmaşıklık, eşiksiz.

Toplam karmaşıklığın adayları (ölçümden önce yazıldı):

    R  raporda görünen birimlerin CC toplamı (modül fonksiyonları + sınıfların
       WMC'si). Okuyan rapordan kendisi de toplayabilir. Dunder metotlar, iç
       fonksiyonlar, koşullu tanımlar (K5) ve modül gövdesi dışarıda kalır.
    T  dosyadaki her fonksiyonun CC toplamı, her yerdekiler dahil. Fonksiyon
       başına 1 eklendiği için yardımcı çıkarmak değeri artırır.
    M  1 + dosyadaki bütün karar noktaları; K22'nin kuralının modüle uygulanması.
       Kodu aynı dosyada başka fonksiyona taşımak değeri değiştirmez.

Seçim özelliğe dayanır: fonksiyon sayısı zaten ayrı raporlandığı için toplamın
onu tekrar saymaması ve dosya içi taşımalarda değişmemesi istenir; bunu
yalnızca M sağlar. Ölçüm adayların ne kadar ayrıştığını ve değerin satır
sayısından farklı bir şey söyleyip söylemediğini gösterir.

Sorular: yol haritasındaki 83 modül yeniden üretiliyor mu; büyük modüllerin
kaçında bugün hiç bulgu yok; sıra korelasyonu (Spearman, proje başına, medyan)
adaylar ve LOC arasında ne; dağılım ne.

    python experiments/hardening/module_size.py

Önce `corpus.py fetch`. Çıktı: `results/module-size.json`.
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
from rlens.analysis.func_metrics import code_lines, cyclomatic_complexity, iter_module_functions

RESULT_FILE = HERE / "results" / "module-size.json"
WORKERS = 4
#: Her biri tek yol açan düğümler; `cyclomatic_complexity` ile aynı liste.
SINGLE = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.IfExp,
    ast.ExceptHandler,
    ast.match_case,
)
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
#: Yol haritasındaki tarama notunun sınırları; ürün eşiği değildir.
MANY_FUNCTIONS, MUCH_CC = 20, 50
MIN_MODULES = 10


def decision_points(node: ast.AST) -> int:
    """Düğümün kendisi ve altındaki her karar noktası; CC ile aynı düğümler (`04` §2)."""
    total = 0
    for child in ast.walk(node):
        if isinstance(child, SINGLE):
            total += 1
        elif isinstance(child, ast.BoolOp):
            total += len(child.values) - 1
        elif isinstance(child, ast.comprehension):
            total += 1 + len(child.ifs)
    return total


def sizes(tree: ast.Module) -> dict[str, int]:
    functions, classes = iter_module_functions(tree), iter_module_classes(tree)
    methods = [method for cls in classes for method in class_methods(cls)]
    every = [node for node in ast.walk(tree) if isinstance(node, FUNCTIONS)]
    return {
        "functions": len(functions),
        "classes": len(classes),
        "methods": len(methods),
        "every_function": len(every),
        "R": sum(cyclomatic_complexity(node) for node in (*functions, *methods)),
        "T": sum(cyclomatic_complexity(node) for node in every),
        "M": 1 + decision_points(tree),
    }


def measure(project: CorpusProject) -> tuple[str, list[dict]]:
    from rlens.analysis.scanner import scan_project_with_sources
    from rlens.diff.baseline import findings

    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    result = scan_project_with_sources(project.scan_root, config)
    found = [f.split(" ")[1:] for f in findings(result.report.to_dict(), config)]
    flagged: dict[str, set[str]] = {}
    for parts in found:
        # `threshold mod:Ad METRİK`, `smell etiket @ mod:Ad`; ihlaller modüle ait değil.
        for part in parts:
            if ":" in part:
                module, _, unit = part.partition(":")
                flagged.setdefault(module, set()).add(unit)
    rows = []
    for module in result.modules:
        units = flagged.get(module.module, set())
        top = {node.name for node in iter_module_functions(module.tree)}
        rows.append(
            {
                "module": module.module,
                "loc": len(code_lines(module.source)),
                **sizes(module.tree),
                "flagged": len(units),
                "flagged_functions": len(units & top),
            }
        )
    return project.name, rows


def spearman(xs: list[float], ys: list[float]) -> float | None:
    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=values.__getitem__)
        result = [0.0] * len(values)
        start = 0
        while start < len(order):
            end = start
            while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
                end += 1
            for position in range(start, end + 1):
                result[order[position]] = (start + end) / 2
            start = end + 1
        return result

    if len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    return statistics.correlation(ranks(xs), ranks(ys))


def percentiles(values: list[int]) -> dict[str, int]:
    ordered = sorted(values)
    return {f"p{p}": ordered[min(len(ordered) - 1, len(ordered) * p // 100)] for p in (50, 90, 99)}


def large(rows: list[dict], functions: str, total: str) -> dict:
    chosen = [r for r in rows if r[functions] >= MANY_FUNCTIONS and r[total] >= MUCH_CC]
    return {
        "modules": len(chosen),
        "projects": len({r["project"] for r in chosen}),
        "nothing_flagged": len([r for r in chosen if not r["flagged"]]),
        "no_function_flagged": len([r for r in chosen if not r["flagged_functions"]]),
    }


def summarise(projects: dict[str, list[dict]]) -> dict:
    rows = [{**row, "project": name} for name, found in projects.items() for row in found]
    correlations = {}
    for a, b in (("M", "R"), ("M", "T"), ("M", "loc"), ("M", "functions"), ("T", "functions")):
        values = [
            value
            for found in projects.values()
            if len(found) >= MIN_MODULES
            and (value := spearman([r[a] for r in found], [r[b] for r in found])) is not None
        ]
        correlations[f"{a}~{b}"] = {
            "median": round(statistics.median(values), 3),
            "min": round(min(values), 3),
            "projects": len(values),
        }
    keys = ("module", "project", "loc", "functions", "classes", "methods", "R", "T", "M", "flagged")
    by_loc = sorted(rows, key=lambda r: (-r["loc"], r["module"]))
    tenth = by_loc[: len(rows) // 100]
    return {
        "modules": len(rows),
        "large": {
            f"{functions}+{total}": large(rows, functions, total)
            for functions in ("functions", "every_function")
            for total in ("R", "T", "M")
        },
        "distribution": {
            key: percentiles([r[key] for r in rows])
            for key in ("functions", "classes", "loc", "R", "T", "M")
        },
        "totals": {key: sum(r[key] for r in rows) for key in ("R", "T", "M")},
        "without_decisions": sum(r["M"] == 1 for r in rows),
        "R_is_zero_but_M_is_not": sum(r["R"] == 0 and r["M"] > 1 for r in rows),
        "spearman": correlations,
        "longest_1_percent": {
            "modules": len(tenth),
            "M_below_50": sum(r["M"] < MUCH_CC for r in tenth),
        },
        "largest_M": [{k: r[k] for k in keys} for r in sorted(rows, key=lambda r: -r["M"])[:8]],
        "long_without_decisions": [
            {k: r[k] for k in keys} for r in by_loc if r["M"] < 10 and r["loc"] >= 500
        ][:8],
        "largest_unflagged": [
            {k: r[k] for k in keys} for r in sorted(rows, key=lambda r: -r["M"]) if not r["flagged"]
        ][:8],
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
    result = summarise(projects)
    result["per_project"] = {
        name: {
            "modules": len(rows),
            "large": sum(r["functions"] >= MANY_FUNCTIONS and r["M"] >= MUCH_CC for r in rows),
            "M": percentiles([r["M"] for r in rows]),
        }
        for name, rows in projects.items()
    }
    RESULT_FILE.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "per_project"}, indent=1))
    print({name: entry["large"] for name, entry in result["per_project"].items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())

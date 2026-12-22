"""A7 ana ölçüm (ön kayıt `defect-history.md` §4-§6, adım 4).

`defect_history.py` etiketleri ve birimleri verir; bu betik `T0`'daki kodu
bugünkü `rlens` ile ölçer, dosya düzeyinde metrikleri çıkarır ve ön kaydın
istatistiklerini hesaplar: boyut eşlemeli uyum `C`, eşlemeli risk farkı `RF`,
lojistik regresyon işareti, üç denetim, karar kuralı ve duyarlılık denetimleri.

    python experiments/hardening/defect_measure.py

Önce `defect_history.py fetch`. Çıktı: `results/defect-history.json`.
İstatistik işlevleri saftır ve `tests/test_hardening_defect_measure.py`'de elle
hesaplanmış örneklerle sınanır.
"""

from __future__ import annotations

import bisect
import io
import json
import math
import random
import statistics
import sys
import tarfile
import tempfile
from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from compare_radon import HERE
from corpus import CorpusProject, load_corpus, project_config
from defect_history import (
    HISTORY_DIR,
    MIN_PROJECTS,
    commit_time,
    eligibility,
    git,
    history_repo,
    label,
)

RESULT_FILE = HERE / "results" / "defect-history.json"
WORKERS = 4
SEED = 20261222

#: Ön kayıt §5.
CALIPER, NARROW_CALIPER = 1.25, 1.10
MIN_PAIRS, MIN_PAIRED_POSITIVES = 100, 10
SIZE_SIGNAL_AUC, SIZE_RESIDUAL_C = 0.60, 0.53
MIN_RF_FILES, MIN_RF_PROJECTS = 20, 5
BOOTSTRAP = 10_000
#: Ön kayıt §6.
EFFECT_C, EFFECT_RF = 0.55, 0.10
#: Ön kayıt §5 duyarlılık; sapma 3.
SHORT_WINDOW = timedelta(days=182)
BACKPORT_HEAVY = ("pandas", "saleor")

#: Ön kayıt §4. Doğrulayıcılar karar verir; gerisi keşiftir.
CONFIRMATORY = ("lcom4", "total_complexity")
EXPLORATORY = (
    "cc",
    "cc_with_nested",
    "nesting",
    "params",
    "function_loc",
    "wmc",
    "nom",
    "dcc",
    "ca",
    "ce",
    "function_count",
    "class_count",
    "long_method",
    "too_many_params",
    "feature_envy_candidate",
    "findings",
    "prior_changes",
    "prior_changes_x_total_complexity",
)

#: %95 iki yanlı t değerleri, serbestlik derecesi 1-30.
T_975 = (
    12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
    2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
    2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042,
)  # fmt: skip


# --------------------------------------------------------------------------- #
# İstatistik (saf)
# --------------------------------------------------------------------------- #


@dataclass
class Unit:
    path: str
    size: int
    fixed: bool
    fixes: int = 0
    metrics: dict[str, float | None] = field(default_factory=dict)
    g1: bool = False  # god_class etiketli sınıfı var
    g2: bool = False  # boyut koşulunu geçip yalnızca LCOM4 < 3 yüzünden etiketsiz sınıfı var


def within(a: int, b: int, caliper: float) -> bool:
    """Büyük olan küçüğün en fazla `caliper` katı mı."""
    small, large = sorted((a, b))
    return large <= small * caliper


def matched_pairs(units: Sequence[Unit], caliper: float) -> list[tuple[int, int]]:
    """(düzeltme alan, almayan) indeks çiftleri; boyutları sınır içinde."""
    positives = [i for i, u in enumerate(units) if u.fixed]
    negatives = [i for i, u in enumerate(units) if not u.fixed]
    return [
        (p, n)
        for p in positives
        for n in negatives
        if within(units[p].size, units[n].size, caliper)
    ]


def concordance(
    units: Sequence[Unit], pairs: Sequence[tuple[int, int]], value: Callable[[Unit], float | None]
) -> tuple[float | None, int, int]:
    """(C, sayılan çift, çiftlerdeki farklı düzeltme alan dosya). Eşitlik yarım sayılır."""
    score, counted, positives = 0.0, 0, set()
    for p, n in pairs:
        a, b = value(units[p]), value(units[n])
        if a is None or b is None:
            continue
        counted += 1
        positives.add(p)
        score += 1.0 if a > b else 0.5 if a == b else 0.0
    return (score / counted if counted else None), counted, len(positives)


def auc(positives: Sequence[float], negatives: Sequence[float]) -> float | None:
    """Mann-Whitney AUC; eşitlik yarım."""
    if not positives or not negatives:
        return None
    ordered = sorted(negatives)
    score = 0.0
    for value in positives:
        below = bisect.bisect_left(ordered, value)
        equal = bisect.bisect_right(ordered, value) - below
        score += below + 0.5 * equal
    return score / (len(positives) * len(negatives))


def t_interval(values: Sequence[float]) -> tuple[float, float, float]:
    """Ortalama ve %95 t aralığı (en az iki değer)."""
    mean = statistics.fmean(values)
    if len(values) < 2:
        return mean, mean, mean
    half = T_975[min(len(values) - 1, len(T_975)) - 1] * statistics.stdev(values)
    half /= math.sqrt(len(values))
    return mean, mean - half, mean + half


def _standardise(column: list[float]) -> list[float] | None:
    sd = statistics.pstdev(column)
    if sd == 0:
        return None
    mean = statistics.fmean(column)
    return [(x - mean) / sd for x in column]


def _solve3(a: list[list[float]], b: list[float]) -> list[float] | None:
    """3x3 doğrusal sistem, kısmi pivotla Gauss eleme."""
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(3):
            if r != col:
                factor = m[r][col] / m[col][col]
                m[r] = [x - factor * y for x, y in zip(m[r], m[col], strict=True)]
    return [m[i][3] / m[i][i] for i in range(3)]


def logistic(x1: list[float], x2: list[float], y: list[int]) -> list[float] | None:
    """y ~ 1 + x1 + x2, standartlaştırılmış; katsayılar ya da yakınsamazsa `None`."""
    z1, z2 = _standardise(x1), _standardise(x2)
    if z1 is None or z2 is None or len(set(y)) < 2:
        return None
    rows = [(1.0, a, b) for a, b in zip(z1, z2, strict=True)]
    beta = [0.0, 0.0, 0.0]
    for _ in range(100):
        grad = [0.0] * 3
        hess = [[0.0] * 3 for _ in range(3)]
        for row, target in zip(rows, y, strict=True):
            eta = sum(b * x for b, x in zip(beta, row, strict=True))
            p = 1 / (1 + math.exp(-max(min(eta, 35), -35)))
            w = p * (1 - p)
            for i in range(3):
                grad[i] += (target - p) * row[i]
                for j in range(3):
                    hess[i][j] += w * row[i] * row[j]
        step = _solve3(hess, grad)
        if step is None:
            return None
        beta = [b + s for b, s in zip(beta, step, strict=True)]
        if any(abs(b) > 20 for b in beta):
            return None  # ayrışma
        if max(abs(s) for s in step) < 1e-8:
            return beta
    return None


def risk_differences(
    units: Sequence[Unit], flagged: Callable[[Unit], bool], caliper: float
) -> tuple[list[float], int]:
    """Etiketli her dosya için sonuç − eşlerinin ortalama sonucu; eşsiz dosya sayısı.

    Eşler ne G1'de ne G2'de olan, boyutu sınır içindeki dosyalardır (§5).
    """
    controls = [u for u in units if not u.g1 and not u.g2]
    found, unmatched = [], 0
    for unit in units:
        if not flagged(unit):
            continue
        peers = [c.fixed for c in controls if within(unit.size, c.size, caliper)]
        if not peers:
            unmatched += 1
            continue
        found.append(float(unit.fixed) - statistics.fmean(peers))
    return found, unmatched


def bootstrap_mean(groups: Sequence[Sequence[float]], reps: int = BOOTSTRAP) -> tuple[float, float]:
    """Projeleri yeniden örnekleyerek havuzlanmış ortalamanın %95 yüzdelik aralığı."""
    rng = random.Random(SEED)
    means = []
    for _ in range(reps):
        pooled = [v for _ in groups for v in rng.choice(groups)]
        if pooled:
            means.append(statistics.fmean(pooled))
    means.sort()
    return means[int(0.025 * len(means))], means[min(len(means) - 1, int(0.975 * len(means)))]


def verdict_c(
    mean: float, lo: float, hi: float, share_above: float, sign: float | None, projects: int
) -> str:
    """Ön kayıt §6, LCOM4 ve `total_complexity` için."""
    if projects < MIN_PROJECTS:
        return "Belirsiz"
    if sign is not None and mean != 0.5 and (sign > 0) != (mean > 0.5):
        return "Belirsiz"  # §5: regresyon işareti ana ölçüyle çelişiyor
    if mean >= EFFECT_C and lo > 0.5 and share_above >= 2 / 3 and sign is not None and sign > 0:
        return "Var"
    if hi < EFFECT_C:
        return "Yok (ters yönde)" if hi < 0.5 else "Yok"
    return "Belirsiz"


def verdict_rf(mean: float, lo: float, hi: float, files: int, projects: int) -> str:
    """Ön kayıt §6, G1 ve G2 için."""
    if files < MIN_RF_FILES or projects < MIN_RF_PROJECTS:
        return "Belirsiz"
    if mean >= EFFECT_RF and lo > 0:
        return "Var"
    if hi < EFFECT_RF:
        return "Yok"
    return "Belirsiz"


A8_TABLE = {
    ("Var", "Yok"): "LCOM4 koşulu işini yapıyor; kapı kalır.",
    ("Var", "Var"): "LCOM4 koşulu hatalı dosyaları eliyor; kapıdan çıkarılması önerilir.",
    ("Yok", "Var"): "Koşul ters çalışıyor; kapının yeniden tanımı önerilir.",
    ("Yok", "Yok"): "god_class bir risk işareti değil; etiketin yeniden tanımı ya da bilgi "
    "düzeyine indirilmesi önerilir.",
    ("Var", "Belirsiz"): "Kapı kalır; LCOM4 koşulu hakkında sonuç yok.",
}


def a8_row(g1: str, g2: str) -> str:
    return A8_TABLE.get((g1, g2), "A7, A8'i belirlemez; eldeki kanıt K17'dir.")


def check_size_signal(mean_auc: float) -> bool:
    return mean_auc >= SIZE_SIGNAL_AUC


def choose_caliper(size_c: Callable[[float], float]) -> float | None:
    """Denetim 2: boyutun kendi C'si ≤ 0,53 olan sınır; ikisi de aşarsa `None`."""
    for caliper in (CALIPER, NARROW_CALIPER):
        if size_c(caliper) <= SIZE_RESIDUAL_C:
            return caliper
    return None


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    def ranks(values: Sequence[float]) -> list[float]:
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


# --------------------------------------------------------------------------- #
# Dosya düzeyinde metrikler
# --------------------------------------------------------------------------- #


def _max(values) -> float | None:
    found = [v for v in values if v is not None]
    return max(found) if found else None


def is_g2(cls: dict) -> bool:
    """Boyut koşulunu geçip yalnızca LCOM4 < 3 yüzünden `god_class` almayan sınıf."""
    labels = {smell["label"] for smell in cls.get("smells", [])}
    return (
        "god_class" not in labels
        and (cls.get("nom") or 0) >= 20
        and (cls.get("wmc") or 0) >= 50
        and cls.get("lcom4") is not None
        and cls["lcom4"] < 3
    )


def file_metrics(module: dict, findings: int, prior: int) -> tuple[dict, bool, bool]:
    """Bir modül kaydından dosyanın metrikleri: en yüksek değer (§4)."""
    classes = module.get("classes", [])
    functions = [*module.get("functions", []), *(m for c in classes for m in c.get("methods", []))]
    labels = Counter(s["label"] for s in module.get("smells", []))
    for cls in classes:
        labels.update(s["label"] for s in cls.get("smells", []))
    g1 = any(s["label"] == "god_class" for c in classes for s in c.get("smells", []))
    g2 = not g1 and any(is_g2(c) for c in classes)
    total = module.get("total_complexity")
    metrics = {
        "lcom4": _max(c.get("lcom4") for c in classes),
        "total_complexity": total,
        "cc": _max(f.get("cyclomatic_complexity") for f in functions),
        "cc_with_nested": _max(f.get("cyclomatic_complexity_with_nested") for f in functions),
        "nesting": _max(f.get("max_nesting") for f in functions),
        "params": _max(f.get("param_count") for f in functions),
        "function_loc": _max(f.get("loc") for f in functions),
        "wmc": _max(c.get("wmc") for c in classes),
        "nom": _max(c.get("nom") for c in classes),
        "dcc": _max(c.get("dcc") for c in classes),
        "ca": module.get("ca"),
        "ce": module.get("ce"),
        "function_count": module.get("function_count"),
        "class_count": module.get("class_count"),
        "long_method": labels["long_method"],
        "too_many_params": labels["too_many_params"],
        "feature_envy_candidate": labels["feature_envy_candidate"],
        "findings": findings,
        "prior_changes": prior,
        "prior_changes_x_total_complexity": prior * total if total is not None else None,
    }
    return metrics, g1, g2


def findings_by_module(report: dict, config) -> Counter:
    from rlens.diff.baseline import findings

    counts: Counter = Counter()
    for finding in findings(report, config):
        modules = {part.partition(":")[0] for part in finding.split(" ")[1:] if ":" in part}
        counts.update(modules)  # ihlaller iki modülü anar; ikisine de sayılır
    return counts


# --------------------------------------------------------------------------- #
# Veri
# --------------------------------------------------------------------------- #


def extract_t0(repo: Path, t0: str, scope: str, target: Path) -> None:
    marker = target / ".a7-t0"
    if marker.exists() and marker.read_text().strip() == t0:
        return
    target.mkdir(parents=True, exist_ok=True)
    paths = [] if scope.strip("/") in ("", ".") else ["--", scope.strip("/")]
    data = git_bytes(repo, "archive", "--format=tar", t0, *paths)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(target, filter="data")
    marker.write_text(t0 + "\n")


def git_bytes(repo: Path, *args: str) -> bytes:
    import subprocess

    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def prior_changes(repo: Path, t0: str) -> Counter:
    """`T0`'dan önceki 12 ayda her yolu değiştiren, birleştirme olmayan commit sayısı.

    Yeniden adlandırma geriye doğru izlenmez; yol `T0`'daki adıyla sayılır.
    """
    since = (commit_time(repo, t0) - timedelta(days=365)).isoformat()
    out = git(
        repo, "log", "--no-merges", "--format=tformat:@@@", "--name-only", f"--since={since}", t0
    )
    counts: Counter = Counter()
    for line in out.splitlines():
        if line and not line.startswith("@@@"):
            counts[line] += 1
    return counts


def outcome(found, path: str) -> tuple[bool, int]:
    shas = found.fixes.get(path, [])
    return bool(shas), len(shas)


def measure_project(project: CorpusProject) -> dict:
    from rlens.analysis.scanner import scan_project_with_sources

    repo = history_repo(project)
    primary = label(repo, project, project.commit)
    if eligibility(len(primary.units), sum(bool(s) for s in primary.fixes.values()), 1):
        return {"name": project.name, "eligible": False}
    short = label(repo, project, project.commit, window=SHORT_WINDOW)
    no_mass = label(repo, project, project.commit, mass_edit=None)

    target = HISTORY_DIR / f"{project.name}@t0"
    extract_t0(repo, primary.t0, project.scope, target)
    scope = project.scope.strip("/")
    scan_root = target if scope in ("", ".") else target / scope
    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    report = scan_project_with_sources(scan_root, config).report.to_dict()
    counted = findings_by_module(report, config)
    prior = prior_changes(repo, primary.t0)

    rows, unscanned = [], set(primary.units)
    for module in report["modules"]:
        path = module["path"] if scope in ("", ".") else f"{scope}/{module['path']}"
        if path not in primary.units:
            continue
        unscanned.discard(path)
        metrics, g1, g2 = file_metrics(module, counted[module["module"]], prior[path])
        rows.append(
            {
                "path": path,
                "size": primary.units[path],
                "fixes": len(primary.fixes[path]),
                "fixes_6m": len(short.fixes[path]),
                "fixes_no_mass": len(no_mass.fixes[path]),
                "g1": g1,
                "g2": g2,
                "metrics": metrics,
            }
        )
    return {
        "name": project.name,
        "eligible": True,
        "units": len(primary.units),
        "scanned": len(rows),
        "unscanned": sorted(unscanned),
        "rows": rows,
    }


def units_of(rows: list[dict], outcome_key: str = "fixes") -> list[Unit]:
    return [
        Unit(
            r["path"], r["size"], r[outcome_key] > 0, r[outcome_key], r["metrics"], r["g1"], r["g2"]
        )
        for r in rows
    ]


# --------------------------------------------------------------------------- #
# Analiz
# --------------------------------------------------------------------------- #


def metric_getter(name: str) -> Callable[[Unit], float | None]:
    if name == "size":
        return lambda u: u.size
    return lambda u: u.metrics.get(name)


def analyse_metric(projects: dict[str, list[Unit]], name: str, caliper: float) -> dict:
    get = metric_getter(name)
    per_project, signs, raw = {}, [], {}
    for project, units in projects.items():
        pairs = matched_pairs(units, caliper)
        c, n_pairs, n_pos = concordance(units, pairs, get)
        valued = [u for u in units if get(u) is not None]
        raw_auc = auc([get(u) for u in valued if u.fixed], [get(u) for u in valued if not u.fixed])
        if raw_auc is not None:
            raw[project] = raw_auc
        if c is None or n_pairs < MIN_PAIRS or n_pos < MIN_PAIRED_POSITIVES:
            continue
        per_project[project] = c
        if name != "size":
            beta = logistic(
                [math.log(u.size) for u in valued],
                [math.log1p(get(u)) for u in valued],
                [int(u.fixed) for u in valued],
            )
            if beta is not None:
                signs.append(beta[2])
    values = list(per_project.values())
    result: dict = {
        "projects": len(values),
        "per_project": {k: round(v, 4) for k, v in per_project.items()},
        "raw_auc_mean": round(statistics.fmean(raw.values()), 4) if raw else None,
        "raw_auc_projects": len(raw),
    }
    if values:
        mean, lo, hi = t_interval(values)
        result.update(
            mean=round(mean, 4),
            lo=round(lo, 4),
            hi=round(hi, 4),
            above_half=sum(v > 0.5 for v in values),
            regression_projects=len(signs),
            regression_mean=round(statistics.fmean(signs), 4) if signs else None,
        )
        sign = statistics.fmean(signs) if signs else None
        result["verdict"] = verdict_c(
            mean, lo, hi, result["above_half"] / len(values), sign, len(values)
        )
    else:
        result["verdict"] = "Belirsiz"
    return result


def analyse_rf(projects: dict[str, list[Unit]], group: str, caliper: float) -> dict:
    flag = (lambda u: u.g1) if group == "G1" else (lambda u: u.g2)
    groups, unmatched, flagged = {}, 0, 0
    for project, units in projects.items():
        values, missing = risk_differences(units, flag, caliper)
        flagged += sum(flag(u) for u in units)
        unmatched += missing
        if values:
            groups[project] = values
    files = sum(len(v) for v in groups.values())
    result: dict = {
        "flagged": flagged,
        "matched": files,
        "unmatched": unmatched,
        "projects": len(groups),
        "per_project": {k: [len(v), round(statistics.fmean(v), 4)] for k, v in groups.items()},
    }
    if files:
        mean = statistics.fmean(v for vs in groups.values() for v in vs)
        lo, hi = bootstrap_mean(list(groups.values()))
        result.update(mean=round(mean, 4), lo=round(lo, 4), hi=round(hi, 4))
        result["verdict"] = verdict_rf(mean, lo, hi, files, len(groups))
    else:
        result["verdict"] = "Belirsiz"
    return result


def direction_c(entry: dict) -> str | None:
    if "mean" not in entry:
        return None
    return "+" if entry["mean"] > 0.5 else "-" if entry["mean"] < 0.5 else "0"


def direction_rf(entry: dict) -> str | None:
    if "mean" not in entry:
        return None
    return "+" if entry["mean"] > 0 else "-" if entry["mean"] < 0 else "0"


def confirmatory(projects: dict[str, list[Unit]], caliper: float) -> dict:
    found = {name: analyse_metric(projects, name, caliper) for name in CONFIRMATORY}
    found.update({group: analyse_rf(projects, group, caliper) for group in ("G1", "G2")})
    return found


def add_random(projects: dict[str, list[Unit]]) -> None:
    rng = random.Random(SEED)
    for name in sorted(projects):
        for unit in sorted(projects[name], key=lambda u: u.path):
            unit.metrics["random"] = rng.random()


def analyse(measured: list[dict]) -> dict:
    data = {m["name"]: m["rows"] for m in measured if m.get("eligible")}
    projects = {name: units_of(rows) for name, rows in data.items()}
    add_random(projects)

    size_auc = analyse_metric(projects, "size", CALIPER)["raw_auc_mean"]

    def size_c(caliper: float) -> float:
        return analyse_metric(projects, "size", caliper)["mean"]

    checks = {
        "size_signal": {"raw_auc_mean": size_auc, "passed": check_size_signal(size_auc)},
        "size_residual": {
            "c_at_1.25": round(size_c(CALIPER), 4),
            "c_at_1.10": round(size_c(NARROW_CALIPER), 4),
        },
    }
    caliper = choose_caliper(size_c)
    checks["size_residual"]["caliper"] = caliper
    checks["size_residual"]["passed"] = caliper is not None
    use = caliper or CALIPER
    control = analyse_metric(projects, "random", use)
    checks["random_control"] = {k: control.get(k) for k in ("mean", "lo", "hi", "projects")} | {
        "passed": control["lo"] <= 0.5 <= control["hi"]
    }
    valid = all(check["passed"] for check in checks.values())

    main = confirmatory(projects, use)
    if not valid:
        for entry in main.values():
            entry["verdict"] = "Belirsiz (denetim tutmadı)"
    result = {
        "projects": sorted(projects),
        "files": sum(len(u) for u in projects.values()),
        "checks": checks,
        "caliper": use,
        "valid": valid,
        "confirmatory": main,
        "a8": a8_row(main["G1"]["verdict"], main["G2"]["verdict"]),
        "exploratory": {name: analyse_metric(projects, name, use) for name in EXPLORATORY},
        "size": analyse_metric(projects, "size", use),
    }

    variants = {
        "window_6_months": {n: units_of(r, "fixes_6m") for n, r in data.items()},
        "no_mass_edit_rule": {n: units_of(r, "fixes_no_mass") for n, r in data.items()},
        "caliper_1.10": projects,
        "caliper_1.50": projects,
        "without_pandas_saleor": {n: u for n, u in projects.items() if n not in BACKPORT_HEAVY},
    }
    calipers = {"caliper_1.10": NARROW_CALIPER, "caliper_1.50": 1.50}
    sensitivity = {}
    for key, units in variants.items():
        found = confirmatory(units, calipers.get(key, use))
        sensitivity[key] = {
            name: {
                "direction": direction_rf(entry) if name in ("G1", "G2") else direction_c(entry),
                "verdict": entry["verdict"],
                "mean": entry.get("mean"),
                "projects": entry.get("projects"),
            }
            for name, entry in found.items()
        }
    for name in CONFIRMATORY:
        rhos = []
        for units in projects.values():
            valued = [u for u in units if u.metrics.get(name) is not None]
            rho = spearman([u.metrics[name] for u in valued], [u.fixes for u in valued])
            if rho is not None:
                rhos.append(rho)
        sensitivity.setdefault("spearman_with_fix_count", {})[name] = {
            "median": round(statistics.median(rhos), 4) if rhos else None,
            "projects": len(rhos),
        }
    result["sensitivity"] = sensitivity
    return result


def main() -> int:
    corpus = load_corpus()
    missing = [p.name for p in corpus if not history_repo(p).is_dir()]
    if missing:
        print(f"no history: {', '.join(missing)} — run `defect_history.py fetch` first")
        return 1
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        measured = list(pool.map(measure_project, corpus))
    result = analyse(measured)
    result["coverage"] = {
        m["name"]: {"units": m["units"], "scanned": m["scanned"], "unscanned": m["unscanned"]}
        for m in measured
        if m.get("eligible")
    }
    RESULT_FILE.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: result[k] for k in ("checks", "caliper", "valid", "a8")}, indent=1))
    for name, entry in result["confirmatory"].items():
        print(name, {k: v for k, v in entry.items() if k != "per_project"})
    return 0


if __name__ == "__main__":
    sys.exit(main())

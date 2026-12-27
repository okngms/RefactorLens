"""`rlens diff --fail-on new-violation`'ı gerçek commit'lerde koşar. Rapor: `diff-trial.md`.

    python experiments/hardening/diff_trial.py fetch
    python experiments/hardening/diff_trial.py run [--only a,b] [--rlens YOL]
    python experiments/hardening/diff_trial.py similarity [--only a,b]

`diff-trial-labels.json` commit listesini, 3.0.1'in sonucunu ve kırmızıların elle
verilmiş etiketlerini taşır; hiçbir komut onu değiştirmez.

* `fetch`: üç projeyi `.cache/_diff-trial/<ad>` altına klonlar.
* `run`: her commit'te `diff C^1..C`; çıkış kodu ve bulgular
  `results/diff-trial.json`'a yazılır, 3.0.1'den farklı olanlar basılır.
  `--rlens` başka bir kurulumu koşar (3.0.1 sonucunu yeniden üretmek için).
* `similarity`: K24'teki satır benzerliği eşiğinin ölçümü,
  `results/diff-trial-similarity.json`.

Projelerin kodu hiçbir çıktıya yazılmaz.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from compare_radon import CACHE_DIR, HERE

from rlens.diff import moves
from rlens.diff.git_refs import checkout, touched_python_files
from rlens.diff.moves import Side

REPOSITORIES = {
    "click": "https://github.com/pallets/click",
    "pipx": "https://github.com/pypa/pipx",
    "healthchecks": "https://github.com/healthchecks/healthchecks",
}
CLONES = CACHE_DIR / "_diff-trial"
LABELS_FILE = HERE / "diff-trial-labels.json"
RESULT_FILE = HERE / "results" / "diff-trial.json"
SIMILARITY_FILE = HERE / "results" / "diff-trial-similarity.json"
WORKERS = 6

#: Commit seçimi: en az bir `.py` dosyası bu klasörlerin dışında olmalı.
OUT_OF_SCOPE = re.compile(r"(^|/)(tests?|migrations|docs|examples)/")
#: Benzerlik ölçümünde sayılan en küçük fonksiyon (satır, parametreler dahil).
MIN_LINES = 10
LIMITS = (0.5, 0.6, 0.7, 0.8, 0.9)
RENAMED = "__renamed"


def load_trial(only: set[str] | None = None) -> list[dict]:
    rows = json.loads(LABELS_FILE.read_text(encoding="utf-8"))
    return [row for row in rows if only is None or row["project"] in only]


def fetch() -> None:
    CLONES.mkdir(parents=True, exist_ok=True)
    for name, url in REPOSITORIES.items():
        if not (CLONES / name).exists():
            subprocess.run(["git", "clone", "-q", url, str(CLONES / name)], check=True)
        print(name)


def run_one(row: dict, rlens: str, config: Path) -> dict:
    commit = row["commit"]
    command = [rlens, "diff", f"{commit}^1..{commit}", "--config", str(config)]
    done = subprocess.run(
        [*command, "--format", "json", "--fail-on", "new-violation"],
        cwd=CLONES / row["project"],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    result = {"project": row["project"], "commit": commit, "exit": done.returncode}
    try:
        report = json.loads(done.stdout)
    except json.JSONDecodeError:
        return {**result, "error": done.stderr[-400:]}
    keys = ("new_findings", "non_gating_findings", "relocated_findings")
    return {**result, **{key: report[key] for key in keys if key in report}}


def summary(rows: list[dict], results: list[dict]) -> dict:
    """Etiket başına kırmızı sayısı ve 3.0.1'den ayrılan commit'ler."""
    red: dict[str, Counter] = {"3.0.1": Counter(), "now": Counter()}
    changed = []
    for row, result in zip(rows, results, strict=True):
        label = row.get("label", "green")
        red["3.0.1"][label] += bool(row["exit_301"])
        red["now"][label] += bool(result["exit"])
        if bool(row["exit_301"]) != bool(result["exit"]):
            changed.append(f"{row['project']} {row['commit'][:8]} {label}")
    return {"red": {k: dict(v) for k, v in red.items()}, "changed": changed}


def run(only: set[str] | None, rlens: str) -> None:
    rows = load_trial(only)
    with tempfile.TemporaryDirectory() as scratch:
        # Klonlar bu deponun içinde: config aranırsa kökteki `rlens.yaml` bulunur.
        config = Path(scratch) / "rlens.yaml"
        config.write_text("{}\n", encoding="utf-8")
        with ThreadPoolExecutor(WORKERS) as pool:
            results = list(pool.map(lambda row: run_one(row, rlens, config), rows))
    found = summary(rows, results)
    print(json.dumps(found, indent=2))
    print("errors:", sum("error" in result for result in results))
    if only is None:
        write(RESULT_FILE, {"summary": found, "commits": results})


def renamed(side: Side) -> Side:
    """Aynı kod, bütün adlar değişmiş: hiçbir birim kabından ya da adından tanınamaz."""
    units = {
        f"{subject}{RENAMED}": replace(unit, member=f"{unit.member}{RENAMED}", container="")
        for subject, unit in side.units.items()
    }
    return Side(units=units, defined=set(units))


def matched(before: Side, after: Side, strong: float) -> Counter:
    """Doğru cevabı bilinen eşleme: iki tarafta da olan fonksiyonun adı kendisidir."""
    after = renamed(after)
    moves.STRONG = strong
    found = moves.former_names(before, after)
    counts: Counter = Counter()
    for subject, unit in after.units.items():
        if unit.kind != moves.FUNCTION or unit.lines.total() < MIN_LINES:
            continue
        true_name = subject.removesuffix(RENAMED)
        source = found.get(subject)
        if true_name not in before.units:
            counts["new_code_matched" if source else "new_code_unmatched"] += 1
        elif source is None:
            counts["missed"] += 1
        else:
            counts["right" if source == true_name else "wrong"] += 1
    return counts


def measure(row: dict) -> dict[str, Counter]:
    root, commit = CLONES / row["project"], row["commit"]
    touched = touched_python_files(root, f"{commit}^1", commit)
    with checkout(root, f"{commit}^1") as old, checkout(root, commit) as new:
        before, after = (
            moves.read_side(tree, [n for n in touched if (tree / n).is_file()])
            for tree in (old, new)
        )
    return {str(limit): matched(before, after, limit) for limit in LIMITS}


def measure_similarity(only: set[str] | None) -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        measured = list(pool.map(measure, load_trial(only)))
    found = {
        str(limit): dict(sorted(sum((m[str(limit)] for m in measured), Counter()).items()))
        for limit in LIMITS
    }
    print(json.dumps(found, indent=2))
    if only is None:
        write(SIMILARITY_FILE, found)


def write(path: Path, payload: dict) -> None:
    text = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch", "run", "similarity"])
    parser.add_argument("--only", help="Virgülle ayrılmış proje adları; sonuç dosyası yazılmaz.")
    parser.add_argument("--rlens", default=str(Path(sys.executable).parent / "rlens"))
    args = parser.parse_args()
    only = set(args.only.split(",")) if args.only else None
    if args.command == "fetch":
        fetch()
    elif args.command == "run":
        run(only, args.rlens)
    else:
        measure_similarity(only)


if __name__ == "__main__":
    main()

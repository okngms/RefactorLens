"""`hotspots` korpusta: sağlamlık, sayım doğruluğu, sıralamanın duyarlılığı (K26).

    python experiments/hardening/hotspots_corpus.py [--only a,b] [--budget 240]

Sorular, yöntem ve sonuç: `hotspots-corpus.md`. Önce `corpus.py fetch` değil
`defect_history.py fetch` gerekir (`.cache/_history`); bu betik ağa çıkmaz ve o
klonlara yazmaz: nesnelerini paylaşan ayrı depoları `.cache/_hotspots/trees`'te kurar.

Ara sonuçlar `.cache/_hotspots/` altındadır. Süre bütçesi biterse betik 2 ile çıkar;
aynı komut kaldığı yerden sürer. Hepsi bitince yazılanlar:

* `results/hotspots-corpus.json`, `results/hotspots-corpus-tables.md`: aynı girdiyle
  birebir aynı çıkar.
* `results/hotspots-corpus-timing.json`: süreler, ortama bağlı.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import warnings
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from unittest.mock import patch

from compare_radon import CACHE_DIR, HERE
from corpus import CorpusProject, load_corpus
from defect_history import history_repo

from rlens.analysis import func_metrics, parser
from rlens.config import load_config
from rlens.hotspots import churn, score
from rlens.report import hotspots as report_hotspots

RESULT_FILE = HERE / "results" / "hotspots-corpus.json"
TABLES_FILE = HERE / "results" / "hotspots-corpus-tables.md"
TIMING_FILE = HERE / "results" / "hotspots-corpus-timing.json"
WORK_DIR = CACHE_DIR / "_hotspots"

WORKERS = 4
TOP = 10
WINDOWS = (180, 365, 730)
BASE = 365
#: Taranan dosyaların bu yüzdesinden **çoğunu** değiştiren commit topludur.
BULK_PERCENTS = (10, 25, 50)
#: Toplu commit özetinin ayrıca verildiği proje boyutu.
LARGE_PROJECT = 100

#: Aynı dosyanın kopya ya da bölünme olarak ayrıştığı sınıflar.
COPY_REASONS = ("copy", "split_rename", "other_source")
#: K26'da ve `docs/commands.md`'de yazılı sınırlar.
LIMIT_REASONS = ("non_python_source", "name_reused", "parallel_branch")
UNEXPLAINED = "unexplained"
REASONS = (*COPY_REASONS, *LIMIT_REASONS, UNEXPLAINED)

_SHA = re.compile(r"[0-9a-f]{40}")
#: Python'un taranan kod için stderr'e yazdığı uyarı: başlık ve girintili kaynak satırı.
_PYTHON_WARNING = re.compile(r"^.+:\d+: \w+Warning: .*(?:\n[ \t].*)?\n?", re.MULTILINE)


# --------------------------------------------------------------------------- #
# Saf hesap
# --------------------------------------------------------------------------- #


def overlap_range(chosen: Collection[str], values: Mapping[str, int], size: int) -> tuple[int, int]:
    """`chosen` ile, `values`'a göre ilk `size` dosyanın ortak sayısı: (en az, en çok).

    Sınırdaki değerde eşitlik varsa hangisinin ilk `size`'a gireceği belli değildir;
    keyfi bozmak yerine iki uç verilir. Değeri 0 olan dosya sıralanmaz.
    """
    ranked = sorted((value for value in values.values() if value > 0), reverse=True)
    if not ranked or size < 1:
        return 0, 0
    cut = ranked[min(size, len(ranked)) - 1]
    above = {name for name, value in values.items() if value > cut}
    tied = {name for name, value in values.items() if value == cut}
    slots = min(size, len(ranked)) - len(above)
    sure = len(above.intersection(chosen))
    shared = len(tied.intersection(chosen))
    return sure + max(0, slots - (len(tied) - shared)), sure + min(slots, shared)


def is_test_file(path: str) -> bool:
    *folders, name = path.split("/")
    return (
        bool({"test", "tests"}.intersection(folders))
        or name in ("tests.py", "conftest.py")
        or name.startswith("test_")
        or name.endswith("_test.py")
    )


def bulk_commits(touched: Mapping[str, Collection[str]], files: int, percent: int) -> set[str]:
    """Taranan `files` dosyanın yüzde `percent`'inden çoğunu değiştiren commit'ler.

    `touched`: taranan dosya -> onu değiştiren commit'ler.
    """
    sizes = Counter(sha for commits in touched.values() for sha in set(commits))
    return {sha for sha, count in sizes.items() if count * 100 > percent * files}


def without(touched: Mapping[str, Collection[str]], dropped: Collection[str]) -> dict[str, int]:
    return {name: len(set(commits) - set(dropped)) for name, commits in touched.items()}


@dataclass(frozen=True)
class Step:
    """`git log --follow` satırı: commit, durum harfi, yol ve varsa kaynak."""

    commit: str
    status: str
    path: str
    source: str | None = None


def parse_follow(text: str) -> list[Step]:
    """`git log --follow --name-status -z --format=%H`; yeniden eskiye."""
    steps: list[Step] = []
    tokens = iter(token.strip("\n") for token in text.split("\0"))
    commit = ""
    for token in tokens:
        if not token:
            continue
        if _SHA.fullmatch(token):
            commit = token
        elif token[0] in "RC":
            source = next(tokens)
            steps.append(Step(commit, token[0], next(tokens), source))
        else:
            steps.append(Step(commit, token[0], next(tokens)))
    return steps


def hop_reason(step: Step, entries: Iterable[churn.Change]) -> str | None:
    """`--follow`'un ad değiştirdiği adımı ürün neden izlemedi; izlediyse `None`."""
    renames = [entry for entry in entries if entry.status == "R"]
    if any(e.source == step.source and e.path == step.path for e in renames):
        return None
    if any(e.path == step.path for e in renames):
        return "other_source"
    if step.status == "C":
        return "copy"
    if not (step.source or "").lower().endswith(".py"):
        return "non_python_source"
    if any(e.source == step.source for e in renames):
        return "split_rename"
    return UNEXPLAINED


def classify(
    steps: list[Step],
    product: Collection[str],
    log: Mapping[str, list[churn.Change]],
    order: Mapping[str, int],
    related: Callable[[str, str], bool],
) -> dict[str, str]:
    """Bir dosyada iki yolun ayrıştığı commit -> neden; aynıysa boş.

    `product`: ürünün saydığı commit'ler. `order`: ürünün yürüyüş sırası (yeniden
    eskiye). `related(a, b)`: biri ötekinin atası mı.
    """
    followed = {step.commit for step in steps}
    hops = [step for step in steps if step.source]
    lost = [(step, why) for step in hops if (why := hop_reason(step, log.get(step.commit, [])))]
    names = {name for step in steps for name in (step.path, step.source) if name}
    position = {step.commit: at for at, step in reversed(list(enumerate(steps)))}
    found: dict[str, str] = {}

    for commit in followed - set(product):
        at = position[commit]
        reason = next((why for hop, why in lost if position[hop.commit] < at), None)
        if reason is None and _reused(steps[at], commit, log, order):
            reason = "name_reused"
        found[commit] = reason or UNEXPLAINED

    for commit in set(product) - followed:
        entries = log.get(commit, [])
        reason = next((why for hop, why in lost if related(commit, hop.commit)), None)
        if reason is None:
            touched = {name for e in entries for name in (e.path, e.source) if name}
            renames = {hop.commit for hop in hops} | {
                sha
                for sha in product
                for e in log.get(sha, [])
                if e.status == "R" and names.intersection((e.path, e.source))
            }
            if touched & names and any(not related(commit, sha) for sha in renames - {commit}):
                reason = "parallel_branch"
        found[commit] = reason or UNEXPLAINED
    return found


def _reused(
    step: Step, commit: str, log: Mapping[str, list[churn.Change]], order: Mapping[str, int]
) -> bool:
    """Bu commit'ten sonra yoldaki dosya başka ada taşınmış mı."""
    limit = order.get(commit, len(order))
    return any(
        entry.status == "R" and entry.source == step.path and order[sha] < limit
        for sha, entries in log.items()
        for entry in entries
    )


def file_reason(reasons: Collection[str]) -> str:
    """Dosyanın sınıfı: açıklanamayan bir commit varsa dosya açıklanamamıştır."""
    for reason in (UNEXPLAINED, *REASONS):
        if reason in reasons:
            return reason
    raise ValueError("no difference to classify")


def split_stderr(text: str) -> tuple[int, str]:
    """(Python'un taranan koda verdiği uyarı sayısı, geri kalan stderr)."""
    rest, count = _PYTHON_WARNING.subn("", text.replace("\r\n", "\n"))
    return count, rest.strip()


def payload_problems(payload: dict) -> list[str]:
    """`hotspots --format json` çıktısında olmaması gerekenler."""
    problems: list[str] = []

    def nulls(value: object, where: str) -> None:
        if value is None:
            problems.append(f"null: {where}")
        elif isinstance(value, dict):
            for key, item in value.items():
                nulls(item, f"{where}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                nulls(item, f"{where}[{index}]")

    nulls(payload, "report")
    if problems:
        return problems
    ranked, dormant = payload["hotspots"], payload["dormant"]
    for at, item in enumerate(ranked, 1):
        if item["changes"] < 1 or item["total_complexity"] < 1:
            problems.append(f"not positive: {item['path']}")
        if item["score"] != item["changes"] * item["total_complexity"] or item["rank"] != at:
            problems.append(f"wrong score or rank: {item['path']}")
        if item["changes"] > payload["commits_in_window"]:
            problems.append(f"more changes than commits: {item['path']}")
    scores = [item["score"] for item in ranked]
    if scores != sorted(scores, reverse=True):
        problems.append("not sorted by score")
    paths = [item["path"] for item in [*ranked, *dormant]]
    if len(paths) != len(set(paths)):
        problems.append("a file is listed twice")
    if len(paths) + len(payload["files_not_in_head"]) > payload["files_scanned"]:
        problems.append("more files listed than scanned")
    for key in ("uncommitted_files", "files_not_in_head"):
        if payload[key]:
            problems.append(f"{key} on a clean checkout: {len(payload[key])}")
    return problems


# --------------------------------------------------------------------------- #
# Git ve ürün
# --------------------------------------------------------------------------- #


def isolate_git() -> None:
    """Kullanıcının ve sistemin git ayarı sonucu değiştirmesin; ağ kapalı."""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    empty = WORK_DIR / "gitconfig"
    empty.write_text("", encoding="utf-8")
    os.environ.update(
        GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="none"
    )


def git(repo: Path, *args: str, stdin: str | None = None) -> str:
    done = subprocess.run(
        ["git", *args],
        cwd=repo,
        input=stdin.encode() if stdin is not None else None,
        capture_output=True,
    )
    if done.returncode:
        raise RuntimeError(f"{repo.name}: git {args[0]}: {done.stderr.decode(errors='replace')}")
    return done.stdout.decode("utf-8", errors="replace")


def tree_of(project: CorpusProject) -> Path:
    return WORK_DIR / "trees" / project.name


def prepare_tree(project: CorpusProject) -> None:
    """`_history` nesnelerini paylaşan, kendi çalışma ağacı olan depo."""
    tree = tree_of(project)
    marker = tree / ".git" / "hotspots-ready"
    if marker.exists() and marker.read_text() == project.commit:
        return
    source = history_repo(project) / ".git"
    tree.mkdir(parents=True, exist_ok=True)
    git(tree, "init", "-q")
    alternates = tree / ".git" / "objects" / "info" / "alternates"
    alternates.write_bytes(f"{(source / 'objects').as_posix()}\n".encode())  # CRLF yolu bozar
    if (source / "shallow").exists():
        shutil.copyfile(source / "shallow", tree / ".git" / "shallow")
    git(tree, "config", "core.longpaths", "true")
    git(tree, "checkout", "-q", "--force", "--detach", project.commit)
    marker.write_text(project.commit)


def default_config() -> Path:
    """Boş config: yukarı doğru arama bu deponun `rlens.yaml`'ını bulurdu."""
    path = WORK_DIR / "default.rlens.yaml"
    path.write_text("{}\n", encoding="utf-8")
    return path


def run_cli(tree: Path, config: Path, *args: str) -> tuple[int, float, str, str]:
    command = "from rlens.cli import app; app()"
    started = time.perf_counter()
    done = subprocess.run(
        [sys.executable, "-c", command, "hotspots", str(tree), "-c", str(config), *args],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "COLUMNS": "200"},
    )
    seconds = time.perf_counter() - started
    return done.returncode, seconds, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")


class _Recorder(churn._Identities):
    """Ürünün sayımı; yanında hangi commit'leri saydığını da tutar."""

    commits: dict[str, set[str]]

    def counts(self) -> dict[str, int]:
        found = super().counts()
        by_path: dict[object, set[str]] = {}
        by_next_use: dict[object, set[str]] = {}
        for key, commits in self.touched.items():
            by_path.setdefault(key if key in self.live else key[0], set()).update(commits)
            by_next_use.setdefault(self._today(key), set()).update(commits)
        _Recorder.commits = {}
        for name in self.live:
            old, new = by_path.get(name, set()), by_next_use.get(name, set())
            _Recorder.commits[name] = new if self._sure(old | new) else old
        # `counts`'un bu kopyası üründen sapmışsa sonuç üretilmez.
        if {name: len(shas) for name, shas in _Recorder.commits.items()} != found:
            raise RuntimeError("the recorded commits do not match the product's counts")
        return found


def recorded_history(root: Path, days: int) -> tuple[churn.History, list, dict[str, set[str]]]:
    """`read_history`, okuduğu commit farkları ve dosya başına saydığı commit'ler."""
    logs = []
    original = churn.attribute_changes

    def attribute(log, head_files, certain=None):
        logs.append(log)
        return original(log, head_files, certain)

    with (
        patch.object(churn, "_Identities", _Recorder),
        patch.object(churn, "attribute_changes", attribute),
    ):
        history = churn.read_history(root, days)
    return history, logs[0], _Recorder.commits


def expected_warnings(tree: Path, history: churn.History, log: list) -> dict[str, bool]:
    """Uyarıların ürün kodundan bağımsız beklenen değeri."""
    start = int(history.window_start.timestamp())
    shallow = tree / ".git" / "shallow"
    boundary = set(shallow.read_text().split()) if shallow.exists() else set()
    # `shallow` dosyası HEAD'den erişilmeyen, inmemiş commit de adlandırabilir (nanogpt).
    walk = [line.split() for line in git(tree, "log", "--format=%H %ct", "HEAD").splitlines()]
    dates = [int(stamp) for sha, stamp in walk if sha in boundary]
    exact = git(
        tree,
        *("diff-tree", "--stdin", "-r", "--root", "--name-status", "-z", "-M100%"),
        *("--", ":(top,icase)*.py"),
        stdin="".join(f"{sha}\n" for sha, _ in log),
    )
    largest = 0
    for _, entries in churn._parse_changes(exact):
        kinds = Counter(entry.status for entry in entries)
        largest = max(largest, kinds["A"] * kinds["D"])
    return {
        "shallow": any(date >= start for date in dates),
        "exact_renames_only": False,
        "rename_limit_exceeded": largest > churn.RENAME_LIMIT**2,
    }


def warning_state(history: churn.History) -> dict[str, bool]:
    return {
        "shallow": not history.complete,
        "exact_renames_only": history.exact_renames_only,
        "rename_limit_exceeded": history.rename_limit_exceeded,
    }


def measure(project: CorpusProject) -> dict:
    """Ürünün bir projedeki çıktısı ve sonraki soruların ham girdisi."""
    tree, config_file = tree_of(project), default_config()
    problems = []
    code, _, stdout, stderr = run_cli(tree, config_file, "--format", "json")
    if code:
        return {"exit": code, "problems": [stderr.strip()[-500:]]}
    payload = json.loads(stdout)
    problems += payload_problems(payload)
    python_warnings, notes = split_stderr(stderr)
    table_code, _, _, table_stderr = run_cli(tree, config_file)
    # Tablo biçiminde rlens'in uyarıları stdout'tadır; stderr boş olmalı.
    if table_code or split_stderr(table_stderr)[1]:
        problems.append(f"table output: exit {table_code}: {split_stderr(table_stderr)[1][-300:]}")

    config = load_config(config_file)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        modules, _ = parser.parse_project(tree, config.scan.include, config.scan.exclude)
    files = [
        score.MeasuredFile(m.relative_path, m.module, func_metrics.total_complexity(m.tree))
        for m in modules
    ]
    oldest = min(map(int, git(tree, "log", "--format=%ct", "HEAD").split()))
    windows, touched, log = {}, {}, []
    for days in WINDOWS:
        history, read, commits = recorded_history(tree, days)
        expected, shown = expected_warnings(tree, history, read), warning_state(history)
        if expected != shown:
            problems.append(f"{days} days: warnings {shown}, expected {expected}")
        windows[days] = {
            "commits": history.commits,
            "warnings": sorted(name for name, on in shown.items() if on),
            "history_reaches": history.complete
            and (history.shallow or oldest <= history.window_start.timestamp()),
            "top": [item.file.path for item in score.rank(files, history.changes)[:TOP]],
        }
        if days == BASE:
            touched, log = commits, read
            if len(re.findall("^Warning: ", notes, re.MULTILINE)) != sum(shown.values()):
                problems.append("printed warnings do not match the report")
            ranked = [[h.file.path, h.changes, h.score] for h in score.rank(files, history.changes)]
            if ranked != [[h["path"], h["changes"], h["score"]] for h in payload["hotspots"]]:
                problems.append("the command and the module disagree")
    head_date = int(git(tree, "show", "-s", "--format=%ct", "HEAD"))
    return {
        "exit": code,
        "problems": problems,
        "python_warnings": python_warnings,
        "skipped": payload["skipped_files"],
        "history_days": (head_date - oldest) // churn.SECONDS_PER_DAY,
        "head_date": head_date,
        "dormant": len(payload["dormant"]),
        "ranked": len(payload["hotspots"]),
        "complexity": {item.path: item.total_complexity for item in files},
        "windows": windows,
        "touched": {item.path: sorted(touched[item.path]) for item in files},
        "log": [[sha, [[e.status, e.path, e.source] for e in entries]] for sha, entries in log],
    }


def follow(project: CorpusProject, path: str, start: int) -> list[Step]:
    text = git(
        tree_of(project),
        *("log", "--follow", "--no-merges", f"--since-as-filter=@{start}"),
        *("--name-status", "-z", "--format=%H", "--", path),
    )
    return parse_follow(text)


# --------------------------------------------------------------------------- #
# Ara sonuç
# --------------------------------------------------------------------------- #


def measure_key(project: CorpusProject) -> str:
    """Betik ya da ölçülen kod değişirse eski ara sonuç kullanılmaz."""
    sources = [Path(__file__)] + [
        Path(module.__file__) for module in (churn, score, report_hotspots, func_metrics, parser)
    ]
    digest = hashlib.sha256(project.commit.encode())
    for source in sources:
        digest.update(source.read_bytes())
    return digest.hexdigest()


def load_partial(kind: str, name: str, key: str) -> dict | None:
    path = WORK_DIR / kind / f"{name}.json"
    if not path.exists():
        return None
    saved = json.loads(path.read_text(encoding="utf-8"))
    return saved["data"] if saved["key"] == key else None


def save_partial(kind: str, name: str, key: str, data: dict) -> None:
    path = WORK_DIR / kind / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"key": key, "data": data}), encoding="utf-8")
    temporary.replace(path)


def measured(project: CorpusProject) -> dict:
    """Ölçümün ara sonucu; JSON anahtarları metin olduğu için hep dosyadan okunur."""
    key = measure_key(project)
    found = load_partial("measured", project.name, key)
    if found is None:
        prepare_tree(project)
        save_partial("measured", project.name, key, measure(project))
        found = load_partial("measured", project.name, key)
    return found


def collect_follow(project: CorpusProject, data: dict, deadline: float) -> dict | None:
    """Taranan her dosyanın `--follow` izi; süre biterse `None`, bulunanlar saklanır."""
    key = f"{project.commit} {BASE} {git(HERE, '--version').strip()}"
    found = load_partial("follow", project.name, key) or {}
    waiting = [path for path in data["complexity"] if path not in found]
    start = data["head_date"] - BASE * churn.SECONDS_PER_DAY
    with ThreadPoolExecutor(WORKERS) as pool:
        for at in range(0, len(waiting), 200):
            if time.monotonic() > deadline:
                return None
            batch = waiting[at : at + 200]
            for path, steps in zip(
                batch, pool.map(lambda p: follow(project, p, start), batch), strict=True
            ):
                found[path] = [[s.commit, s.status, s.path, s.source] for s in steps]
            save_partial("follow", project.name, key, found)
    return found


def time_project(project: CorpusProject) -> dict:
    tree, config = tree_of(project), default_config()
    git_seconds = []
    for _ in range(3):
        started = time.perf_counter()
        churn.read_history(tree, BASE)
        git_seconds.append(time.perf_counter() - started)
    _, total, _, _ = run_cli(tree, config, "--format", "json")
    return {"git": round(max(git_seconds), 2), "total": round(total, 1)}


# --------------------------------------------------------------------------- #
# Sonuç
# --------------------------------------------------------------------------- #


def compare_counts(project: CorpusProject, data: dict, traces: dict) -> dict:
    log = {sha: [churn.Change(*entry) for entry in entries] for sha, entries in data["log"]}
    order = {sha: at for at, (sha, _) in enumerate(data["log"])}
    tree = tree_of(project)
    known: dict[tuple[str, str], bool] = {}

    def is_ancestor(old: str, new: str) -> bool:
        if (old, new) not in known:
            command = ["git", "merge-base", "--is-ancestor", old, new]
            known[old, new] = subprocess.run(command, cwd=tree).returncode == 0
        return known[old, new]

    def related(left: str, right: str) -> bool:
        return is_ancestor(left, right) or is_ancestor(right, left)

    different = []
    for path, product in data["touched"].items():
        steps = [Step(*entry) for entry in traces[path]]
        if {step.commit for step in steps} == set(product):
            continue
        reasons = Counter(classify(steps, product, log, order, related).values())
        different.append(
            {
                "path": path,
                "product": len(product),
                "follow": len({step.commit for step in steps}),
                "reason": file_reason(reasons),
                "commits": dict(sorted(reasons.items())),
                "in_top": path in data["windows"][str(BASE)]["top"],
            }
        )
    files = [score.MeasuredFile(path, "", value) for path, value in data["complexity"].items()]
    by_follow = {path: len({step[0] for step in traces[path]}) for path in data["touched"]}
    top = [item.file.path for item in score.rank(files, by_follow)[:TOP]]
    return {
        "compared": len(data["touched"]),
        "different": different,
        "shared_with_follow": len(set(top) & set(data["windows"][str(BASE)]["top"])),
    }


def summarise(data: dict) -> dict:
    """Soru 3-5: ilk 10'un neyle ne kadar ortak olduğu."""
    top = data["windows"][str(BASE)]["top"]
    complexity, touched = data["complexity"], data["touched"]
    changes = without(touched, ())
    files = [score.MeasuredFile(path, "", value) for path, value in complexity.items()]
    bulk = {}
    for percent in BULK_PERCENTS:
        dropped = bulk_commits(touched, len(files), percent)
        kept = [h.file.path for h in score.rank(files, without(touched, dropped))[:TOP]]
        bulk[percent] = {
            "commits": len(dropped),
            "shared": len(set(kept) & set(top)),
            "same_first": kept[:1] == top[:1],
        }
    return {
        "top": [[path, changes[path], complexity[path]] for path in top],
        "shared_complexity": overlap_range(top, complexity, TOP),
        "shared_changes": overlap_range(top, changes, TOP),
        "test_files": sum(map(is_test_file, top)),
        "test_files_scanned": sum(map(is_test_file, complexity)),
        "windows": {
            days: {
                "shared": len(set(window["top"]) & set(top)),
                "same_first": window["top"][:1] == top[:1],
                "size": len(window["top"]),
                "commits": window["commits"],
                "history_reaches": window["history_reaches"],
                "warnings": window["warnings"],
            }
            for days, window in data["windows"].items()
        },
        "bulk": bulk,
    }


def result_of(project: CorpusProject, data: dict, traces: dict) -> dict:
    return {
        "type": project.type,
        "commit": project.commit,
        "exit": data["exit"],
        "problems": data["problems"],
        "python_warnings": data["python_warnings"],
        "skipped": data["skipped"],
        "history_days": data["history_days"],
        "files_scanned": len(data["complexity"]),
        "ranked": data["ranked"],
        "dormant": data["dormant"],
        "counts": compare_counts(project, data, traces),
        **summarise(data),
    }


def _shared(pair: Iterable[int]) -> str:
    low, high = pair
    return str(low) if low == high else f"{low}-{high}"


def _spread(values: list[float]) -> str:
    return f"{median(values):g} | {min(values)} | {max(values)}" if values else "— | — | —"


def tables(results: dict, timing: dict) -> str:
    projects = results["projects"]
    lines = [
        "# `hotspots` korpusta (üretilmiş)",
        "",
        "`hotspots_corpus.py` çıktısı; açıklama `hotspots-corpus.md`'de. Süreler ortama bağlı.",
        "",
        "## 1. Sağlamlık",
        "",
        "| Proje | Geçmiş (gün) | Dosya | Commit (365) | Çıkış | Sorun | Python uyarısı "
        "| Atlanan | rlens uyarısı | Git sn | Toplam sn |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|",
    ]
    for name, p in projects.items():
        warned = sorted(
            {f"{w} ({days})" for days, x in p["windows"].items() for w in x["warnings"]}
        )
        lines.append(
            f"| {name} | {p['history_days']} | {p['files_scanned']} "
            f"| {p['windows'][str(BASE)]['commits']} | {p['exit']} | {len(p['problems'])} "
            f"| {p['python_warnings']} | {len(p['skipped'])} | {', '.join(warned) or '—'} "
            f"| {timing[name]['git']} | {timing[name]['total']} |"
        )
    lines += ["", "## 2. Sayım: `git log --follow` ile farkı olan dosyalar", ""]
    lines += [
        "| Proje | Karşılaştırılan | Farklı | İlk 10'da | `--follow` ile ilk 10'da ortak | "
        + " | ".join(REASONS)
        + " |",
        "|---|---:|---:|---:|---:|" + "---:|" * len(REASONS),
    ]
    totals: Counter[str] = Counter()
    for name, p in projects.items():
        rows = p["counts"]["different"]
        kinds = Counter(row["reason"] for row in rows)
        in_top = sum(row["in_top"] for row in rows)
        totals.update(kinds)
        totals.update(compared=p["counts"]["compared"], different=len(rows), in_top=in_top)
        same = f"{p['counts']['shared_with_follow']} / {len(p['top'])}"
        cells = [p["counts"]["compared"], len(rows), in_top, same, *(kinds[r] for r in REASONS)]
        lines.append(f"| {name} | " + " | ".join(map(str, cells)) + " |")
    cells = [totals[key] for key in ("compared", "different", "in_top")]
    cells += ["—", *(totals[reason] for reason in REASONS)]
    lines.append("| **Toplam** | " + " | ".join(map(str, cells)) + " |")

    lines += [
        *("", "## 3-4. İlk 10: öteki sıralamalarla ve pencerelerle ortak dosya", ""),
        "`*`: geçmiş o pencereye yetmiyor (sığ klonun sınırı içeride ya da proje daha genç).",
        "",
        "| Proje | İlk 10 | Karmaşıklıkla | Değişiklikle | Dormant | Test | 180 | 730 | İlk sıra |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, p in projects.items():
        shown = [
            f"{p['windows'][days]['shared']}{'' if p['windows'][days]['history_reaches'] else '*'}"
            for days in ("180", "730")
        ]
        first = "—"
        if p["top"]:
            path, changes, complexity = p["top"][0]
            first = f"`{path}` {changes} × {complexity}"
        lines.append(
            f"| {name} | {len(p['top'])} | {_shared(p['shared_complexity'])} "
            f"| {_shared(p['shared_changes'])} | {p['dormant']} | {p['test_files']} "
            f"| {shown[0]} | {shown[1]} | {first} |"
        )
    lines += [
        *("", "## 5. Toplu commit'ler çıkarılınca", ""),
        "Hücre: çıkarılan commit / ilk 10'da ortak dosya. `!`: ilk sıra değişti.",
        "",
        "| Proje | Dosya | İlk 10 | " + " | ".join(f">%{p}" for p in BULK_PERCENTS) + " |",
        "|---|---:|---:|" + "---:|" * len(BULK_PERCENTS),
    ]
    for name, p in projects.items():
        cells = [
            f"{b['commits']} / {b['shared']}{'' if b['same_first'] else ' !'}"
            for b in p["bulk"].values()
        ]
        lines.append(
            f"| {name} | {p['files_scanned']} | {len(p['top'])} | " + " | ".join(cells) + " |"
        )
    return "\n".join([*lines, *_summary(projects)]) + "\n"


def _summary(projects: dict) -> list[str]:
    """Yalnız ilk 10'u dolu projeler: ortak sayısı ancak onlarda karşılaştırılabilir."""
    full = [p for p in projects.values() if len(p["top"]) == TOP]
    large = [p for p in full if p["files_scanned"] >= LARGE_PROJECT]
    rows: list[tuple[str, list]] = [
        ("Karmaşıklıkla (en az)", [p["shared_complexity"][0] for p in full]),
        ("Karmaşıklıkla (en çok)", [p["shared_complexity"][1] for p in full]),
        ("Değişiklikle (en az)", [p["shared_changes"][0] for p in full]),
        ("Değişiklikle (en çok)", [p["shared_changes"][1] for p in full]),
        *(
            (
                f"{days} gün (geçmişi yeten)",
                [
                    p["windows"][days]["shared"]
                    for p in full
                    if p["windows"][days]["history_reaches"]
                ],
            )
            for days in ("180", "730")
        ),
        *(
            (f"Toplu >%{n} çıkınca", [p["bulk"][str(n)]["shared"] for p in full])
            for n in BULK_PERCENTS
        ),
        *(
            (
                f"Toplu >%{n} çıkınca, en az {LARGE_PROJECT} dosya",
                [p["bulk"][str(n)]["shared"] for p in large],
            )
            for n in BULK_PERCENTS
        ),
    ]
    tests = sum(p["test_files"] for p in full)
    return [
        *("", "## Özet: ilk 10'u dolu projelerde ortak dosya sayısı", ""),
        "| Karşılaştırma | Proje | Ortanca | En az | En çok | 10'da 10 |",
        "|---|---:|---:|---:|---:|---:|",
        *(f"| {label} | {len(v)} | {_spread(v)} | {v.count(TOP)} |" for label, v in rows),
        "",
        f"İlk 10'lardaki test dosyası: {tests} / {TOP * len(full)}.",
    ]


def main(argv: list[str] | None = None) -> int:
    args_parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args_parser.add_argument("--only", default="", help="comma-separated project names")
    args_parser.add_argument("--budget", type=int, default=240, help="seconds before pausing")
    args = args_parser.parse_args(argv)
    deadline = time.monotonic() + args.budget
    corpus = load_corpus()
    if args.only:
        wanted = set(args.only.split(","))
        corpus = [project for project in corpus if project.name in wanted]
    missing = [p.name for p in corpus if not (history_repo(p) / ".git").is_dir()]
    if missing:
        print(f"no history for: {', '.join(missing)}; run `defect_history.py fetch` first")
        return 1

    isolate_git()
    with ProcessPoolExecutor(WORKERS, initializer=isolate_git) as pool:
        data = dict(zip((p.name for p in corpus), pool.map(measured, corpus), strict=True))
    failed = [name for name, entry in data.items() if entry["exit"]]
    if failed:
        print("the command failed: " + "; ".join(f"{n}: {data[n]['problems']}" for n in failed))
        return 1
    print(f"measured: {len(data)} projects", flush=True)

    results, timing = {}, {}
    for project in corpus:
        entry = data[project.name]
        traces = collect_follow(project, entry, deadline)
        if traces is None:
            print(f"paused at {project.name}; run the same command again")
            return 2
        results[project.name] = result_of(project, entry, traces)
        rows = results[project.name]["counts"]["different"]
        print(f"{project.name}: {len(traces)} files, {len(rows)} different", flush=True)
    for project in corpus:
        key = measure_key(project)
        timing[project.name] = load_partial("timing", project.name, key)
        if timing[project.name] is None:
            if time.monotonic() > deadline:
                print("paused at timing; run the same command again")
                return 2
            timing[project.name] = time_project(project)
            save_partial("timing", project.name, key, timing[project.name])

    # JSON'dan geçir: tablo, kaydedilen dosyadan da birebir üretilebilsin.
    output = json.loads(json.dumps({"git": git(HERE, "--version").strip(), "projects": results}))
    text = tables(output, timing)
    if args.only:
        print(text)
        return 0
    RESULT_FILE.write_text(
        json.dumps(output, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    TABLES_FILE.write_text(text, encoding="utf-8")
    note = "wall-clock seconds, one project at a time; environment-dependent"
    TIMING_FILE.write_text(
        json.dumps({"note": note, "projects": timing}, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

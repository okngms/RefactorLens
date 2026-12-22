"""A7: hata geçmişiyle doğrulama. Ön kayıt: `defect-history.md` (onay 2026-12-22).

Bu dosya ön kaydın §9 adım 1-3'ünü yapar: geçmişi indirir, `T0`'daki birimleri
ve penceredeki hata düzeltmelerini bulur, uygunluğu sayar ve etiket sınaması
için örneklem çeker. **Metrik hesaplamaz ve sonuçla birleştirmez**; ana ölçüm
kullanıcı onayından sonra ayrı bir adımdır.

    python experiments/hardening/defect_history.py fetch [--only a,b]
    python experiments/hardening/defect_history.py labels [--only a,b]

Önce `corpus.py fetch` (sabitlenmiş commit'in tarihi oradan okunur). Geçmiş
`.cache/_history/<ad>` altına iner; korpusun kopyalarına dokunulmaz.
Çıktılar: `results/defect-history-labels.json` (proje başına sayımlar),
`defect-label-sample.json` (okunacak commit'ler).
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from compare_radon import CACHE_DIR, HERE
from corpus import CorpusProject, load_corpus

from rlens.analysis.func_metrics import code_lines
from rlens.analysis.parser import ALWAYS_EXCLUDED_DIRS, _is_hidden, _matches
from rlens.config import DEFAULTS

HISTORY_DIR = CACHE_DIR / "_history"
RESULT_FILE = HERE / "results" / "defect-history-labels.json"
SAMPLE_FILE = HERE / "defect-label-sample.json"

#: Ön kayıt §2: pencere 12 ay; geçmiş E'den 25 ay öncesine kadar.
WINDOW = timedelta(days=365)
HISTORY = timedelta(days=760)
#: Ön kayıt §2 kural 3: kapsamda bundan fazla `.py` değiştiren commit toplu düzenlemedir.
MASS_EDIT = 20
#: Ön kayıt §3.
MIN_UNITS, MIN_EACH, MIN_PROJECTS = 30, 10, 8
#: Ön kayıt §2: proje başına okunan düzeltme ve kaçırma örneği; ikinci tur yedeği.
SAMPLE_FIX, SAMPLE_MISS = 8, 4
WORKERS = 4

# Ön kayıt §2, kullanıcı düzeltmeleriyle (2026-12-22). `\b` tam sözcük demektir:
# `prefix` ve `debugger` eşleşmez; `fix:`, `fix(scope):`, `fix!:` eşleşir.
FIX_WORDS = re.compile(
    r"\b(?:fix|fixes|fixed|fixing|bug|bugs|bugfix|bugfixes|hotfix|regression"
    r"|crash|crashes|crashed)\b",
    re.IGNORECASE,
)
NOT_FIX_WORDS = re.compile(
    r"\b(?:typos?|spelling|grammar|whitespace|lint|linting|flake8|pylint|isort"
    r"|type\s+hints?|type\s+annotations?)\b",
    re.IGNORECASE,
)


def is_fix_subject(subject: str) -> bool:
    """Kural 0-2: ilk satır `Revert` ile başlamaz, düzeltme sözcüğü var, dışlanan yok."""
    if subject.lstrip().lower().startswith("revert"):
        return False
    return bool(FIX_WORDS.search(subject)) and not NOT_FIX_WORDS.search(subject)


# --------------------------------------------------------------------------- #
# Kapsam, boyut, kod değişikliği
# --------------------------------------------------------------------------- #


def scope_excludes(project: CorpusProject) -> tuple[str, ...]:
    """`corpus.project_config` ile aynı dışlamalar: varsayılan + projenin ekleri."""
    return (*DEFAULTS["scan"]["exclude"], *(f"{name}/" for name in project.excludes))


def in_scope(path: str, scope: str, excludes: Iterable[str]) -> str | None:
    """Depo yolu taramaya giriyorsa kapsam köküne göre yolu, girmiyorsa `None`.

    `parser.discover_files` ile aynı kurallar; o dosya sisteminde gezer, bu
    git'in yol listesine uygulanır.
    """
    scope = scope.strip("/")
    if scope in ("", "."):
        relative = path
    elif path.startswith(scope + "/"):
        relative = path[len(scope) + 1 :]
    else:
        return None
    if not relative.endswith(".py"):
        return None
    parts = relative.split("/")[:-1]
    if any(part in ALWAYS_EXCLUDED_DIRS or _is_hidden(part) for part in parts):
        return None
    if any(_matches(relative, pattern) for pattern in excludes):
        return None
    return relative


_DOCUMENTED = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _docstring(node: ast.AST) -> ast.Expr | None:
    body = getattr(node, "body", None)
    if not body:
        return None
    first = body[0]
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        return first
    return None


def code_size(source: str, tree: ast.Module) -> int:
    """Kod token'ı taşıyan satırlar, docstring'ler hariç (ön kayıt §2; K1, dosyaya)."""
    lines = set(code_lines(source))
    for node in ast.walk(tree):
        if not isinstance(node, _DOCUMENTED):
            continue
        doc = _docstring(node)
        if doc is None:
            continue
        if not isinstance(node, ast.Module) and doc.lineno == node.lineno:
            continue  # `def f(): "belge"`: satırda kod da var
        lines -= set(range(doc.lineno, (doc.end_lineno or doc.lineno) + 1))
    return len(lines)


def _strip_docstrings(tree: ast.Module) -> ast.Module:
    for node in ast.walk(tree):
        if isinstance(node, _DOCUMENTED) and _docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return tree


def parse(data: bytes) -> tuple[str, ast.Module] | None:
    try:
        source = data.decode("utf-8")
        return source, ast.parse(source)
    except (UnicodeDecodeError, SyntaxError, ValueError, RecursionError):
        return None


def code_changed(before: bytes | None, after: bytes | None) -> tuple[bool, bool]:
    """(kodu değişti mi, ayrıştırılamadığı için metinle mi karar verildi).

    Docstring'leri çıkarılmış `ast` karşılaştırılır: yorum, biçim ve belge
    değişikliği sayılmaz. Eklenen ya da silinen dosya değişmiş sayılır.
    """
    if before is None or after is None:
        return before is not after, False
    old, new = parse(before), parse(after)
    if old is None or new is None:
        return before != after, True
    dump = ast.dump(_strip_docstrings(old[1])), ast.dump(_strip_docstrings(new[1]))
    return dump[0] != dump[1], False


# --------------------------------------------------------------------------- #
# Git
# --------------------------------------------------------------------------- #


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "core.quotepath=off", "-C", str(repo), *args],
        capture_output=True,
        check=True,
    )
    return done.stdout.decode("utf-8", errors="replace")


class Blobs:
    """`git cat-file --batch` üzerinden dosya içerikleri; yok ise `None`."""

    def __init__(self, repo: Path) -> None:
        self._process = subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    def get(self, revision: str, path: str) -> bytes | None:
        assert self._process.stdin and self._process.stdout
        self._process.stdin.write(f"{revision}:{path}\n".encode())
        self._process.stdin.flush()
        header = self._process.stdout.readline()
        if header.rstrip().endswith(b"missing") or header.rstrip().endswith(b"ambiguous"):
            return None
        size = int(header.split()[2])
        data = self._process.stdout.read(size)
        self._process.stdout.read(1)
        return data

    def close(self) -> None:
        assert self._process.stdin
        self._process.stdin.close()
        self._process.wait()


@dataclass
class Change:
    status: str  # A, M, D, R, C, T
    old: str | None
    new: str | None


@dataclass
class Commit:
    sha: str
    parents: list[str]
    subject: str
    date: datetime | None = None
    changes: list[Change] = field(default_factory=list)


def _unquote(path: str) -> str:
    if path.startswith('"') and path.endswith('"'):
        return path[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
    return path


_STATUS = re.compile(r"^([ACDMRTUXB])(\d*)\t(.*)$")


def window_commits(repo: Path, t0: str, end: str) -> list[Commit]:
    """`git log --no-merges T0..E`, ebeveynler önce (`--topo-order --reverse`)."""
    out = git(
        repo,
        "log",
        "--no-merges",
        "--topo-order",
        "--reverse",
        "-M",
        "--name-status",
        "--format=@@@%H %P%n%cI%n%s",
        f"{t0}..{end}",
    )
    commits: list[Commit] = []
    lines = iter(out.splitlines())
    for line in lines:
        if line.startswith("@@@"):
            sha, *parents = line[3:].split()
            date = datetime.fromisoformat(next(lines, "").strip())
            commits.append(Commit(sha, parents, next(lines, ""), date))
            continue
        match = _STATUS.match(line)
        if not match or not commits:
            continue
        status, _, rest = match.groups()
        paths = [_unquote(p) for p in rest.split("\t")]
        if status in ("R", "C"):
            commits[-1].changes.append(Change(status, paths[0], paths[1]))
        elif status == "A":
            commits[-1].changes.append(Change(status, None, paths[0]))
        elif status == "D":
            commits[-1].changes.append(Change(status, paths[0], None))
        else:
            commits[-1].changes.append(Change(status, paths[0], paths[0]))
    return commits


def commit_time(repo: Path, revision: str) -> datetime:
    return datetime.fromisoformat(git(repo, "log", "-1", "--format=%cI", revision).strip())


def snapshot(repo: Path, end: str) -> str:
    """`T0`: E'nin ilk ebeveyn zincirinde, E'den en az 365 gün önceki en yeni commit."""
    limit = commit_time(repo, end) - WINDOW
    found = git(
        repo, "rev-list", "--first-parent", "-n", "1", f"--before={limit.isoformat()}", end
    ).strip()
    if not found:
        raise LookupError("history does not reach 365 days before the pinned commit")
    return found


def shallow_commits(repo: Path) -> set[str]:
    path = repo / ".git" / "shallow"
    return set(path.read_text().split()) if path.exists() else set()


# --------------------------------------------------------------------------- #
# Etiket
# --------------------------------------------------------------------------- #


@dataclass
class Labels:
    t0: str
    units: dict[str, int]  # depo yolu (T0) -> boyut
    fixes: dict[str, list[str]]  # depo yolu (T0) -> kodunu değiştiren düzeltme commit'leri
    counts: dict[str, int]
    fix_commits: list[str]  # kural 0-3'ü geçen ve bir birimin kodunu değiştirenler
    other_commits: list[Commit]  # kuralı geçmeyen, bir birimin bulunduğu dosyaya dokunanlar
    commits: dict[str, Commit]


def population(repo: Path, t0: str, project: CorpusProject, blobs: Blobs) -> tuple[dict, dict]:
    excludes = scope_excludes(project)
    units: dict[str, int] = {}
    counts = {"files_in_scope": 0, "unparsable": 0, "no_code": 0}
    names = git(repo, "ls-tree", "-r", "-z", "--name-only", t0).split("\0")
    for path in names:
        if not path or in_scope(path, project.scope, excludes) is None:
            continue
        counts["files_in_scope"] += 1
        parsed = parse(blobs.get(t0, path) or b"")
        if parsed is None:
            counts["unparsable"] += 1
            continue
        size = code_size(*parsed)
        if size == 0:
            counts["no_code"] += 1
            continue
        units[path] = size
    return units, counts


def label(
    repo: Path,
    project: CorpusProject,
    end: str,
    *,
    mass_edit: int | None = MASS_EDIT,
    window: timedelta | None = None,
) -> Labels:
    """Birimler ve düzeltme etiketleri.

    `mass_edit=None` toplu düzenleme kuralını kapatır; `window` pencereyi
    `T0`'dan sonra o süreyle sınırlar (ön kayıt §5 duyarlılık denetimleri).
    Yeniden adlandırmalar pencere dışında da izlenir.
    """
    blobs = Blobs(repo)
    try:
        t0 = snapshot(repo, end)
        units, counts = population(repo, t0, project, blobs)
        excludes = scope_excludes(project)
        shallow = shallow_commits(repo)
        identity = {path: path for path in units}  # bugünkü yol -> T0'daki yol
        fixes: dict[str, list[str]] = {path: [] for path in units}
        fix_commits: list[str] = []
        other: list[Commit] = []
        commits = window_commits(repo, t0, end)
        tally = dict.fromkeys(
            ("window", "boundary", "fix_subject", "mass_edit", "fix", "fix_text_compare"), 0
        )
        tally["window"] = len(commits)
        until = commit_time(repo, t0) + window if window else None
        for commit in commits:
            scoped = sum(
                1
                for change in commit.changes
                if any(p and in_scope(p, project.scope, excludes) for p in (change.old, change.new))
            )
            subject_ok = is_fix_subject(commit.subject)
            boundary = commit.sha in shallow or not commit.parents
            tally["boundary"] += boundary
            tally["fix_subject"] += subject_ok
            mass = mass_edit is not None and scoped > mass_edit
            tally["mass_edit"] += subject_ok and mass
            late = until is not None and commit.date is not None and commit.date > until
            is_fix = subject_ok and not mass and not boundary and not late
            touched = fixed_here = False
            for change in commit.changes:
                tracked = identity.get(change.old) if change.old else None
                if tracked is None:
                    continue
                touched = True
                if is_fix:
                    before = blobs.get(commit.parents[0], change.old)
                    after = blobs.get(commit.sha, change.new) if change.new else None
                    changed, by_text = code_changed(before, after)
                    tally["fix_text_compare"] += by_text
                    if changed:
                        fixes[tracked].append(commit.sha)
                        fixed_here = True
                if change.status == "R" and change.new:
                    identity[change.new] = identity.pop(change.old)
                elif change.status == "D":
                    identity.pop(change.old, None)
            if fixed_here:
                fix_commits.append(commit.sha)
                tally["fix"] += 1
            elif touched and not is_fix and not boundary:
                other.append(commit)
        counts.update(tally)
        return Labels(t0, units, fixes, counts, fix_commits, other, {c.sha: c for c in commits})
    finally:
        blobs.close()


def changes_code_of_unit(repo: Path, commit: Commit, units: dict[str, int], blobs: Blobs) -> bool:
    """Kaçırma örneklemi için: commit bir birimin kodunu değiştiriyor mu.

    Yeniden adlandırma zinciri burada izlenmez; yalnızca T0'daki yollar.
    """
    for change in commit.changes:
        if change.old in units:
            before = blobs.get(commit.parents[0], change.old)
            after = blobs.get(commit.sha, change.new) if change.new else None
            if code_changed(before, after)[0]:
                return True
    return False


def order_key(project: str, sha: str) -> str:
    return hashlib.sha256(f"{project}{sha}".encode()).hexdigest()


def eligibility(units: int, fixed: int, files_in_scope: int = 1) -> str | None:
    """Ön kayıt §3; uygunsa `None`, değilse nedeni."""
    if files_in_scope == 0:
        return "scope directory missing at T0"
    if units < MIN_UNITS:
        return f"{units} units < {MIN_UNITS}"
    if fixed < MIN_EACH:
        return f"{fixed} fixed units < {MIN_EACH}"
    if units - fixed < MIN_EACH:
        return f"{units - fixed} unfixed units < {MIN_EACH}"
    return None


# --------------------------------------------------------------------------- #
# Komutlar
# --------------------------------------------------------------------------- #


def history_repo(project: CorpusProject) -> Path:
    return HISTORY_DIR / project.name


def fetch_history(project: CorpusProject) -> str:
    repo = history_repo(project)
    end_time = commit_time(project.checkout, project.commit)
    since = (end_time - HISTORY).date().isoformat()
    marker = repo / ".git" / "a7-since"
    if marker.exists() and marker.read_text().strip() == since:
        return f"{project.name}: cached"
    repo.mkdir(parents=True, exist_ok=True)
    if not (repo / ".git").exists():
        git(repo, "init", "-q")
        git(repo, "remote", "add", "origin", f"https://github.com/{project.repo}")
    git(repo, "fetch", "-q", f"--shallow-since={since}", "origin", project.commit)
    git(repo, "cat-file", "-e", f"{project.commit}^{{commit}}")
    marker.write_text(since + "\n")
    return f"{project.name}: since {since}"


def project_labels(project: CorpusProject) -> tuple[str, dict, list[dict]]:
    repo = history_repo(project)
    found = label(repo, project, project.commit)
    fixed = sum(bool(shas) for shas in found.fixes.values())
    reason = eligibility(len(found.units), fixed, found.counts["files_in_scope"])
    summary = {
        "t0": found.t0,
        "t0_date": commit_time(repo, found.t0).date().isoformat(),
        "end_date": commit_time(repo, project.commit).date().isoformat(),
        **found.counts,
        "units": len(found.units),
        "fixed_units": fixed,
        "eligible": reason is None,
        "reason": reason,
    }
    sample: list[dict] = []
    if reason is None:
        fix_order = sorted(found.fix_commits, key=lambda sha: order_key(project.name, sha))
        for rank, sha in enumerate(fix_order[: 2 * SAMPLE_FIX]):
            sample.append(
                {
                    "project": project.name,
                    "commit": sha,
                    "kind": "fix",
                    "round": 1 if rank < SAMPLE_FIX else 2,
                    "subject": found.commits[sha].subject,
                }
            )
        blobs = Blobs(repo)
        try:
            misses = 0
            for commit in sorted(found.other_commits, key=lambda c: order_key(project.name, c.sha)):
                if misses == SAMPLE_MISS:
                    break
                if changes_code_of_unit(repo, commit, found.units, blobs):
                    misses += 1
                    sample.append(
                        {
                            "project": project.name,
                            "commit": commit.sha,
                            "kind": "miss",
                            "round": 1,
                            "subject": commit.subject,
                        }
                    )
        finally:
            blobs.close()
    return project.name, summary, sample


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("fetch", "labels"))
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)
    projects = load_corpus()
    if args.only:
        wanted = set(args.only.split(","))
        projects = [p for p in projects if p.name in wanted]
    missing = [p.name for p in projects if not p.checkout.is_dir()]
    if missing:
        print(f"not fetched: {', '.join(missing)} — run `corpus.py fetch` first")
        return 1
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        if args.command == "fetch":
            for line in pool.map(fetch_history, projects):
                print(line, flush=True)
            return 0
        results = list(pool.map(project_labels, projects))
    summaries = {name: summary for name, summary, _ in results}
    eligible = [name for name, summary in summaries.items() if summary["eligible"]]
    output = {
        "eligible_projects": len(eligible),
        "enough_projects": len(eligible) >= MIN_PROJECTS,
        "projects": summaries,
    }
    RESULT_FILE.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    sample = [entry for _, _, entries in results for entry in entries]
    SAMPLE_FILE.write_text(
        json.dumps(sample, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for name, summary in summaries.items():
        print(
            f"{name:18} units {summary['units']:5} fixed {summary['fixed_units']:5} "
            f"fix commits {summary['fix']:5} / window {summary['window']:5}  "
            f"{'eligible' if summary['eligible'] else summary['reason']}"
        )
    print(f"eligible: {len(eligible)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Git geçmişinden dosya başına değişiklik sayısı (K26).

Yalnızca okur ve yalnızca yereldir. Git'in *plumbing* komutları kullanılır
(`rev-list`, `diff-tree`, `ls-tree`): `git log` kullanıcının `diff.renames`,
`log.showSignature`, `log.showRoot` gibi ayarlarına uyar, sayı makineden makineye
değişirdi.

Pencere süzgeci `git log --since` değildir: o, geçmişte geriye yürürken eski
tarihli commit'lerde durabilir; rebase ya da yanlış saat yüzünden tarihler sıralı
olmayabilir. `--since-as-filter` ise git 2.37 ister. Bütün commit'lerin tarihi
okunur (ucuz), dosya farkı yalnızca penceredekiler için hesaplanır.
"""

from __future__ import annotations

import re
import subprocess
from collections import defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import count
from pathlib import Path

from rlens.apply.worktree import GitNotFound, git

SECONDS_PER_DAY = 86_400

#: `hotspots --days` varsayılanı ve `advise --by hotspot`'un sabit penceresi.
#: 365, A7'de ölçülen penceredir (K26).
DEFAULT_WINDOW_DAYS = 365

#: Benzerlik taramasının sınırı. Sabittir: git'in varsayılanı sürüme, kullanıcının
#: `diff.renameLimit`'i makineye göre değişir. 1000, git 2.41'in varsayılanı.
RENAME_LIMIT = 1000

#: Kısmi klonda (`--filter=blob:none`) git eksik içeriği kendiliğinden indirir.
#: Bu komut ağa çıkmaz: hiçbir taşıma protokolüne izin verilmez.
#: Tek tek yazılır, çünkü kullanıcının `protocol.https.allow` ayarı geneli ezer.
_PROTOCOLS = ("", "file.", "git.", "http.", "https.", "ssh.")
_LOCAL_ONLY = [
    "--no-optional-locks",
    *(part for name in _PROTOCOLS for part in ("-c", f"protocol.{name}allow=never")),
]

_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


class HotspotError(Exception):
    """Değişiklik sayısı okunamıyor; mesaj kullanıcıya gösterilir."""


@dataclass(frozen=True)
class Change:
    """Bir commit'in bir dosyaya yaptığı: git'in durum harfi ve yollar."""

    status: str
    path: str
    source: str | None = None
    """Yeniden adlandırmada eski yol."""


@dataclass(frozen=True)
class History:
    """Bir tarama kökünün değişiklik sayıları; yollar tarama köküne göredir."""

    head_commit: str
    days: int
    window_start: datetime
    window_end: datetime
    commits: int
    """Penceredeki, birleştirme olmayan ve farkı okunabilen commit sayısı."""

    changes: dict[str, int]
    """HEAD'deki her `.py` dosyası; hiç değişmemiş olan 0'dır."""

    uncommitted: frozenset[str]
    shallow: bool
    complete: bool
    """Sığ klonun sınırı pencerenin içine düşüyorsa yanlış."""

    exact_renames_only: bool
    rename_limit_exceeded: bool
    """Bir commit'te benzerlik taraması atlandı (`RENAME_LIMIT`)."""

    @property
    def counts_complete(self) -> bool:
        """Yanlışsa sayı eksik de fazla da olabilir: sığ klon ya da izlenemeyen taşıma.

        Fazlası, eski adı sonradan başka bir dosya aldıysa olur.
        """
        return self.complete and not self.exact_renames_only and not self.rename_limit_exceeded


def _git(args: list[str], cwd: Path, *, stdin: str | None = None) -> subprocess.CompletedProcess:
    try:
        return git([*_LOCAL_ONLY, *args], cwd, check=False, stdin=stdin)
    except GitNotFound as exc:
        raise HotspotError(
            "`git` was not found. Changes are counted from the git history; "
            "install git and make sure it is on PATH."
        ) from exc


def _read(args: list[str], cwd: Path, *, stdin: str | None = None) -> str:
    done = _git(args, cwd, stdin=stdin)
    if done.returncode != 0:
        raise HotspotError(f"`git {args[0]}` failed: {done.stderr.strip()}")
    return done.stdout


def _names(text: str) -> list[str]:
    return [name for name in text.split("\0") if name]


def _locate(path: Path) -> tuple[Path, str]:
    """Deponun kökü ve tarama kökünün ona göre öneki (`""` ya da `alt/dizin/`)."""
    done = _git(["rev-parse", "--show-toplevel", "--show-prefix"], path)
    if done.returncode != 0:
        # Nedeni git söyler: depo olmayabilir, ya da başka kullanıcınındır.
        reason = (done.stderr.strip().splitlines() or ["no reason given"])[0]
        raise HotspotError(
            f"{path} is not inside a git repository that git can read ({reason}). "
            "How often each file changed is read from the git history; "
            "`rlens scan` works without one."
        )
    top, _, prefix = done.stdout.partition("\n")
    return Path(top), prefix.removesuffix("\n")


def in_window(timestamp: int, *, start: int) -> bool:
    """Yalnızca alt sınır: HEAD'in atası, tarihi ondan sonra görünse de önce yapılmıştır."""
    return timestamp >= start


def _moment(timestamp: int) -> datetime:
    return datetime.fromtimestamp(timestamp, UTC)


def _shallow_boundary(top: Path) -> frozenset[str]:
    """Sığ klonda ebeveyni indirilmemiş commit'ler; tam klonda boş."""
    recorded = Path(_read(["rev-parse", "--git-path", "shallow"], top).removesuffix("\n"))
    target = recorded if recorded.is_absolute() else top / recorded
    if not target.is_file():
        return frozenset()
    return frozenset(target.read_text(encoding="ascii").split())


def _parse_changes(text: str) -> list[tuple[str, list[Change]]]:
    """`diff-tree --stdin --name-status -z`: commit, sonra durum ve yol(lar)."""
    log: list[tuple[str, list[Change]]] = []
    tokens = iter(_names(text))
    for token in tokens:
        if _COMMIT.fullmatch(token):
            log.append((token, []))
        elif token[0] in "RC":
            source = next(tokens)
            log[-1][1].append(Change(token[0], next(tokens), source))
        else:
            log[-1][1].append(Change(token[0], next(tokens)))
    return log


@dataclass(frozen=True)
class _Changes:
    log: list[tuple[str, list[Change]]]
    exact_only: bool = False
    limit_exceeded: bool = False


def _read_changes(top: Path, commits: list[str]) -> _Changes:
    """Commit'lerin `.py` farkları ve taşımaların ne kadar izlenebildiği.

    Bütün depoya bakılır: tarama kökünün dışından taşınan dosyanın eski adı
    başka dizindedir.
    """
    if not commits:
        return _Changes([])
    base = ["diff-tree", "--stdin", "-r", "--root", "--name-status", "-z", f"-l{RENAME_LIMIT}"]
    paths = ["--", ":(top,icase)*.py"]
    stdin = "".join(f"{commit}\n" for commit in commits)
    done = _git([*base, "-M", *paths], top, stdin=stdin)
    if done.returncode == 0:
        # Git taramayı atladığını yalnızca stderr'de söyler. Cümle dile göre değişir,
        # içindeki ayar adı değişmez.
        limited = "diff.renameLimit" in done.stderr
        return _Changes(_parse_changes(done.stdout), limit_exceeded=limited)
    # Kısmi klon: benzerlik için gereken içerik yerelde yok, kimlik karşılaştırması
    # içeriksiz de yapılır.
    exact = _read([*base, "-M100%", *paths], top, stdin=stdin)
    return _Changes(_parse_changes(exact), exact_only=True)


def _without_parallel(walk: Iterable[tuple[str, Sequence[str]]]) -> set[str]:
    """Yanında paralel dal olmayan commit'ler: ötekilerin hepsi atası ya da torunudur.

    `walk` çocuktan ebeveyne sıralı (commit, ebeveynler).
    """
    walk = list(walk)
    known = {commit for commit, _ in walk}
    found, waiting = set(), set()
    for commit, parents in walk:
        waiting.discard(commit)
        if not waiting:
            found.add(commit)
        waiting |= known.intersection(parents)
    return found


class _Identities:
    """Geriye yürürken yolların bugün hangi dosya olduğu.

    Kimlik, HEAD'deki dosyada yolun kendisidir; ötekilerde (yol, sıra) çifti.
    """

    def __init__(self, head_files: Collection[str], certain: Collection[str] | None) -> None:
        self.live = frozenset(head_files)
        self.touched: dict[object, set[str]] = defaultdict(set)
        self._names: dict[str, object] = {name: name for name in self.live}
        self._joined: dict[object, object] = {}
        self._certain = certain
        self._opened: dict[str, tuple[str, object]] = {}
        self._next_use: dict[object, object] = {}
        self._serial = count()

    def of(self, path: str) -> object:
        key = self._names.setdefault(path, (path, next(self._serial)))
        while key in self._joined:
            key = self._joined[key]
        return key

    def close(self, path: str, commit: str) -> None:
        """Bu ad burada açıldı: daha eski kullanımı başka bir dosyadır."""
        self._opened[path] = commit, self.of(path)
        del self._names[path]

    def delete(self, path: str, commit: str) -> None:
        """Silinen dosya, yolun sonraki ilk kullanımıyla aynıdır."""
        if path not in self._names and path in self._opened:
            opening, opened = self._opened[path]
            if self._sure({commit, opening}):
                self._next_use[self.of(path)] = opened

    def rename(self, source: str, target: object) -> None:
        """Daha eski commit'lerde `source` adını taşıyan dosya `target`'tır."""
        if source in self._names:
            current = self.of(source)
            if current in self.live and target not in self.live:
                return  # Bu taşıma HEAD'e ulaşmadı; dosya eski adıyla yaşıyor.
            if current not in self.live and current != target:
                self._joined[current] = target
                self.touched[target] |= self.touched.pop(current, set())
        self._names[source] = target

    def counts(self) -> dict[str, int]:
        by_path: dict[object, set[str]] = defaultdict(set)
        by_next_use: dict[object, set[str]] = defaultdict(set)
        for key, commits in self.touched.items():
            # Silinip yeniden açılan yol: eski kullanımı da aynı dosyaya yazılır.
            by_path[key if key in self.live else key[0]] |= commits
            by_next_use[self._today(key)] |= commits
        found = {}
        for name in self.live:
            sure = self._sure(by_path[name] | by_next_use[name])
            found[name] = len((by_next_use if sure else by_path)[name])
        return found

    def _sure(self, commits: set[str]) -> bool:
        return self._certain is None or commits.issubset(self._certain)

    def _today(self, key: object) -> object:
        """Silinen dosya sonraki ilk kullanımdır, o sonra taşınmış olsa da."""
        seen = set()
        # Birleştirme dosyayı geri getirmişse bağlar halka olabilir.
        while key not in seen and (key in self._next_use or key in self._joined):
            seen.add(key)
            key = self._joined.get(key) or self._next_use[key]
        return key if key in self.live else key[0]


def attribute_changes(
    log: Iterable[tuple[str, list[Change]]],
    head_files: Collection[str],
    certain: Collection[str] | None = None,
) -> dict[str, int]:
    """Her değişikliği dosyanın **bugünkü** adına yazar; commit başına en çok bir kez.

    `log` çocuktan ebeveyne sıralıdır. Geriye giderken `A -> B` görülünce, daha
    eski commit'lerdeki `A` bugünkü `B`'dir. `A` adıyla sonradan açılan dosya ayrı
    sayılır. Bir yol silinip yeniden açıldıysa tek dosyadır: aynı yerdeki kod
    değişmiştir.

    Silinen dosya yolun sonraki **ilk** kullanımıdır, o dosya sonra taşınmış olsa da.
    Paralel dallarda hangisinin ilk olduğu bilinemez: kural yalnızca bütün
    değişiklikleri `certain` içinde olan dosyaya uygulanır (verilmezse hepsine),
    ötekilerde eski kullanım bugün o yolda duran dosyaya yazılır.

    Paralel dal eski adı kullanmayı sürdürmüş olabilir ve sırada taşımadan önce
    gelebilir; bugün var olmayan bu ad, taşıma görülünce yeni adla birleşir.
    """
    files = _Identities(head_files, certain)
    for commit, entries in log:
        for entry in entries:
            if entry.status == "D":
                files.delete(entry.path, commit)
            files.touched[files.of(entry.path)].add(commit)
        moves = [(e.source, files.of(e.path)) for e in entries if e.status == "R"]
        for entry in entries:
            if entry.status in "AR":
                files.close(entry.path, commit)
        for source, target in moves:
            files.rename(source, target)
    return files.counts()


@dataclass(frozen=True)
class _Window:
    head_commit: str
    start: int
    end: int
    counted: list[str]
    """Çocuktan ebeveyne sıralı, birleştirme olmayan, farkı okunabilen commit'ler."""

    certain: set[str]
    """Yanında paralel dal olmayanlar."""

    shallow: bool
    complete: bool


def _read_window(top: Path, days: int) -> _Window:
    if _git(["rev-parse", "--verify", "--quiet", "HEAD^{commit}"], top).returncode != 0:
        raise HotspotError(
            f"The git repository at {top} has no commits yet, so there are no changes to count."
        )
    walk = _read(["rev-list", "--topo-order", "--timestamp", "--parents", "HEAD"], top)
    commits = [(int(line[0]), line[1], line[2:]) for line in map(str.split, walk.splitlines())]
    end, head, _ = commits[0]
    start = max(0, end - days * SECONDS_PER_DAY)
    recent = [(sha, parents) for stamp, sha, parents in commits if in_window(stamp, start=start)]
    # Sınır commit'inin ebeveyni yok: farkı alınsa bütün dosyaları eklemiş görünürdü.
    boundary = _shallow_boundary(top)
    readable = [(sha, parents) for sha, parents in recent if sha not in boundary]
    return _Window(
        head_commit=head,
        start=start,
        end=end,
        counted=[sha for sha, parents in readable if len(parents) < 2],
        certain=_without_parallel(recent),
        shallow=bool(boundary),
        complete=len(readable) == len(recent),
    )


def read_history(path: Path, days: int) -> History:
    """`path` altındaki dosyaların son `days` gündeki değişiklik sayıları.

    Gün HEAD'in commit tarihinden geriye sayılır: aynı commit her gün aynı sonucu
    verir.
    """
    top, prefix = _locate(path)
    window = _read_window(top, days)
    read = _read_changes(top, window.counted)
    tree = _read(["ls-tree", "-r", "--full-tree", "--name-only", "-z", "HEAD"], top)
    head_files = {name for name in _names(tree) if name.lower().endswith(".py")}
    edited = _names(_read(["diff", "--name-only", "--no-renames", "-z", "HEAD", "--"], top))

    def scoped(names: Iterable[str]) -> list[str]:
        return [name for name in names if name.startswith(prefix)]

    counts = attribute_changes(read.log, head_files, window.certain)
    return History(
        head_commit=window.head_commit,
        days=days,
        window_start=_moment(window.start),
        window_end=_moment(window.end),
        commits=len(window.counted),
        changes={name.removeprefix(prefix): counts[name] for name in scoped(counts)},
        uncommitted=frozenset(
            name.removeprefix(prefix) for name in scoped(head_files.intersection(edited))
        ),
        shallow=window.shallow,
        complete=window.complete,
        exact_renames_only=read.exact_only,
        rename_limit_exceeded=read.limit_exceeded,
    )

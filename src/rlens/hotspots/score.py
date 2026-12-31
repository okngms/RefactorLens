"""Hotspot sırası: değişiklik sayısı × modülün toplam karmaşıklığı (K26).

Eşik, uyarı ve koku yoktur; çıktı yalnızca bir sıralamadır. Karmaşıklık çalışma
ağacındaki koddan, değişiklik sayısı commit'lerden gelir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from rlens import __version__
from rlens.analysis.func_metrics import total_complexity
from rlens.analysis.parser import parse_project
from rlens.config import Config
from rlens.hotspots.churn import History, read_history

#: `hotspots` çıktısının biçimi; öteki raporlardan ayrı sayılır (`docs/04` §1).
HOTSPOTS_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class MeasuredFile:
    path: str
    module: str
    total_complexity: int


@dataclass(frozen=True)
class Hotspot:
    file: MeasuredFile
    changes: int

    @property
    def score(self) -> int:
        return self.changes * self.file.total_complexity


@dataclass(frozen=True)
class FileHistory:
    """Bir dosyanın sıralamadaki yeri; `advise --by hotspot` bunu kullanır."""

    file: MeasuredFile
    changes: int | None
    """`None`: dosya HEAD'de yok, sayı bilinmiyor."""

    days: int
    counts_complete: bool

    @property
    def score(self) -> int:
        return Hotspot(self.file, self.changes or 0).score


@dataclass
class HotspotReport:
    root: str
    days: int
    history: History
    files_scanned: int
    hotspots: list[Hotspot] = field(default_factory=list)
    dormant: list[MeasuredFile] = field(default_factory=list)
    uncommitted: list[str] = field(default_factory=list)
    not_in_head: list[str] = field(default_factory=list)
    skipped_files: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "schema_version": HOTSPOTS_SCHEMA_VERSION,
            "rlens_version": __version__,
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "root": self.root,
            "head_commit": self.history.head_commit,
            "days": self.days,
            "window_start": self.history.window_start.isoformat(),
            "window_end": self.history.window_end.isoformat(),
            "commits_in_window": self.history.commits,
            "shallow_clone": self.history.shallow,
            "history_complete": self.history.complete,
            "exact_renames_only": self.history.exact_renames_only,
            "rename_limit_exceeded": self.history.rename_limit_exceeded,
            "files_scanned": self.files_scanned,
            "uncommitted_files": list(self.uncommitted),
            "files_not_in_head": list(self.not_in_head),
            "hotspots": [
                {
                    "rank": rank,
                    "path": item.file.path,
                    "module": item.file.module,
                    "changes": item.changes,
                    "total_complexity": item.file.total_complexity,
                    "score": item.score,
                }
                for rank, item in enumerate(self.hotspots, 1)
            ],
            "dormant": [
                {
                    "path": item.path,
                    "module": item.module,
                    "total_complexity": item.total_complexity,
                }
                for item in self.dormant
            ],
            "skipped_files": list(self.skipped_files),
        }


def rank(files: list[MeasuredFile], changes: dict[str, int]) -> list[Hotspot]:
    """Skor sırası; eşitlikte karmaşık olan, sonra yol. Değişmemiş dosya girmez."""
    found = [Hotspot(item, changes[item.path]) for item in files if changes.get(item.path)]
    return sorted(found, key=lambda h: (-h.score, -h.file.total_complexity, h.file.path))


def file_histories(files: list[MeasuredFile], history: History) -> dict[str, FileHistory]:
    """Yol -> geçmiş; hiç değişmemiş ve HEAD'de olmayan dosyalar dahil.

    Anahtar yoldur, modül adı değil: `pkg.py` ile `pkg/__init__.py` aynı adı taşır.
    """
    return {
        item.path: FileHistory(
            item, history.changes.get(item.path), history.days, history.counts_complete
        )
        for item in files
    }


def dormant_files(files: list[MeasuredFile], history: History) -> list[MeasuredFile]:
    """Pencerede hiç değişmemiş, dallı dosyalar.

    HEAD'de olmayan dosyanın geçmişi yoktur, düzenlenmekte olan ise şu anda
    değişiyordur; ikisi de "dokunulmuyor" sayılmaz.
    """
    found = [
        item
        for item in files
        if history.changes.get(item.path) == 0
        and item.total_complexity > 1
        and item.path not in history.uncommitted
    ]
    return sorted(found, key=lambda item: (-item.total_complexity, item.path))


def find_hotspots(root: Path, config: Config, *, days: int) -> HotspotReport:
    """`scan` ile aynı dosyalar, aynı `total_complexity`; metriklerin kalanı ölçülmez."""
    root = Path(root).resolve()
    history = read_history(root, days)
    modules, skipped = parse_project(root, config.scan.include, config.scan.exclude)
    files = [
        MeasuredFile(module.relative_path, module.module, total_complexity(module.tree))
        for module in modules
    ]
    return HotspotReport(
        root=str(root),
        days=days,
        history=history,
        files_scanned=len(files),
        hotspots=rank(files, history.changes),
        dormant=dormant_files(files, history),
        uncommitted=[item.path for item in files if item.path in history.uncommitted],
        not_in_head=[item.path for item in files if item.path not in history.changes],
        skipped_files=[item.to_dict() for item in skipped],
    )

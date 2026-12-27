"""İki ref'i tarayıp karşılaştırmak (`docs/02` §8).

İki taraf da **bugünkü** config ile taranır: aynı kural, iki kod. Taranan
yol depo köküne göre aynıdır. Fark `verify` ile aynı hesaplanır (metrik
deltası, ihlal ve koku kümeleri, Goodhart); ek olarak değişen Python
dosyalarında refactoring türü tespit edilir ve ratchet bulguları çıkarılır.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rlens.analysis.refactoring_types import Detection, detect
from rlens.analysis.scanner import scan_project
from rlens.analysis.smells import LONG_METHOD
from rlens.apply.worktree import repository_root
from rlens.config import Config
from rlens.diff.baseline import findings, is_gating, load_baseline, measures
from rlens.diff.git_refs import (
    changed_python_files,
    checkout,
    resolve,
    touched_python_files,
)
from rlens.diff.moves import former_finding, former_names, read_side
from rlens.report.empty import empty_scan_message
from rlens.verify import goodhart as goodhart_module
from rlens.verify.diff import REGRESSED, ProjectDelta, diff_reports

#: 2: adı değişen ya da taşınan kodun bulgusu `new_findings` ve `fixed_findings`'te
#: değil `relocated_findings`'tedir (K24).
DIFF_SCHEMA_VERSION = 2


@dataclass(frozen=True)
class Relocation:
    """Kodla birlikte adı değişen bulgu: aynı bulgunun eski ve yeni kimliği."""

    source: str
    target: str

    def to_dict(self) -> dict:
        return {"from": self.source, "to": self.target}


@dataclass
class DiffResult:
    base: str
    head: str
    base_commit: str
    head_commit: str
    delta: ProjectDelta
    goodhart: object
    refactorings: list[Detection] = field(default_factory=list)
    new_findings: list[str] = field(default_factory=list)
    fixed_findings: list[str] = field(default_factory=list)
    moved_findings: list[str] = field(default_factory=list)
    """`fixed_findings`'in alt kümesi: karmaşıklığı iç fonksiyona taşındığı için
    kalkan bulgular (K22). Listeden ve sayımdan çıkmazlar, notla gösterilirler."""

    relocated_findings: list[Relocation] = field(default_factory=list)
    """Adı değişen ya da taşınan kodda önceden de olan bulgular (K24). Ne yeni ne
    çözülmüştür. `moved_findings` ile karıştırılmamalı: o, karmaşıklığın iç
    fonksiyona taşınmasıdır."""

    deferred_findings: list[str] = field(default_factory=list)
    """Artık modül başında kapanmayan ama çözülmemiş döngüler (K21 Karar 3)."""

    accepted_from: str = "base"
    """`baseline` ya da `base`: yeni bulgular neye göre yeni."""

    baseline_findings: int = 0
    """Baseline dosyasının kabul ettiği bulgu sayısı; dosya yoksa 0."""

    base_modules: int = 0
    head_modules: int = 0
    empty_message: str = ""
    """`head`'de hiç dosya bulunmadıysa nedeni. Tarama kopyası silindiği için
    burada saklanır. `accepted_from`'dan sonraki alanlar JSON raporuna girmez."""

    skipped_files: list[dict] = field(default_factory=list)
    """`head`'de ayrıştırılamayan dosyalar."""

    former_names: dict[str, str] = field(default_factory=dict)
    """Yeni ad → eski ad."""

    before_measures: dict[str, dict] = field(default_factory=dict)
    after_measures: dict[str, dict] = field(default_factory=dict)

    @property
    def gating_findings(self) -> list[str]:
        """`new_findings`'in `--fail-on new-violation`'ı düşürenleri."""
        return [item for item in self.new_findings if is_gating(item)]

    @property
    def regressed(self) -> bool:
        return any(entity.summarise() == REGRESSED for entity in self.delta.entities)

    def to_dict(self) -> dict:
        return {
            "schema_version": DIFF_SCHEMA_VERSION,
            "base": self.base,
            "head": self.head,
            "base_commit": self.base_commit,
            "head_commit": self.head_commit,
            "delta": self.delta.to_dict(),
            "goodhart": self.goodhart.to_dict(),
            "refactorings": [d.to_dict() for d in self.refactorings],
            "accepted_from": self.accepted_from,
            "new_findings": list(self.new_findings),
            "non_gating_findings": [f for f in self.new_findings if not is_gating(f)],
            "fixed_findings": list(self.fixed_findings),
            "moved_findings": list(self.moved_findings),
            "relocated_findings": [item.to_dict() for item in self.relocated_findings],
            "deferred_findings": list(self.deferred_findings),
        }


def _sources(base: Path, names: list[str]) -> dict[str, str]:
    sources = {}
    for name in names:
        path = base / name
        if path.is_file():
            sources[name] = path.read_text(encoding="utf-8", errors="replace")
    return sources


def moved_findings(fixed: set[str], delta: ProjectDelta) -> list[str]:
    """Kalkmış CC bulguları arasında kodu yalnızca yer değiştirmiş olanlar.

    `long_method` CC koşuluna da bağlıdır; aynı fonksiyonun CC bulgusuyla birlikte
    kalktıysa nedeni aynıdır. CC bulgusu duruyorsa kısaldığı için kalkmıştır.
    """
    moved: list[str] = []
    for entity in delta.entities:
        for subject in entity.moved_subjects:
            if f"threshold {subject} CC" in fixed:
                moved.append(f"threshold {subject} CC")
                moved += [f for f in (f"smell {LONG_METHOD} @ {subject}",) if f in fixed]
    return sorted(moved)


def _names_across(
    old_root: Path, new_root: Path, touched: list[str], before: dict, after: dict
) -> dict[str, str]:
    """Taranan ve değişen dosyalarda yeni ad → eski ad."""

    def scanned(report: dict) -> set[str]:
        return {item["path"] for item in [*report["modules"], *report["skipped_files"]]}

    return former_names(
        read_side(old_root, scanned(before).intersection(touched)),
        read_side(new_root, scanned(after).intersection(touched)),
    )


def run_diff(
    path: Path, base: str, head: str, config: Config, *, baseline: Path | None = None
) -> DiffResult:
    root = repository_root(path)
    prefix = Path(path).resolve().relative_to(root)
    changed = [
        name
        for name in changed_python_files(root, base, head)
        if prefix == Path(".") or Path(name).is_relative_to(prefix)
    ]
    touched = [
        Path(name).relative_to(prefix).as_posix()
        for name in touched_python_files(root, base, head)
        if Path(name).is_relative_to(prefix)
    ]
    with checkout(root, base) as old_tree, checkout(root, head) as new_tree:
        before = scan_project(old_tree / prefix, config).to_dict()
        after = scan_project(new_tree / prefix, config).to_dict()
        empty_message = ""
        if not after["modules"] and not after["skipped_files"]:
            shown = f"{Path(path).resolve()} at {head}"
            empty_message = empty_scan_message(new_tree / prefix, config, shown=shown)
        refactorings = detect(_sources(old_tree, changed), _sources(new_tree, changed))
        existing, current = findings(before, config), findings(after, config)
        names = {}
        if current - existing:
            names = _names_across(old_tree / prefix, new_tree / prefix, touched, before, after)

    delta = diff_reports(before, after)
    accepted = load_baseline(baseline) if baseline else existing
    former = {item: former_finding(item, names) for item in current - existing}
    former = {item: source for item, source in former.items() if source in existing}
    # Baseline'ın kabul etmediği bulgu ad değiştirince kabul edilmiş olmaz.
    unaccepted = {item for item, source in former.items() if source not in accepted}
    new = {f for f in current - accepted if f not in former or f in unaccepted}
    deferred = {f"violation {key}" for key in delta.deferred_not_resolved}
    fixed = existing - current - deferred - set(former.values())
    return DiffResult(
        base=base,
        head=head,
        base_commit=resolve(root, base),
        head_commit=resolve(root, head),
        delta=delta,
        goodhart=goodhart_module.detect(before, after, delta.entities),
        refactorings=refactorings,
        new_findings=sorted(new),
        fixed_findings=sorted(fixed),
        moved_findings=moved_findings(fixed, delta),
        relocated_findings=[
            Relocation(former[item], item) for item in sorted(former) if item not in new
        ],
        deferred_findings=sorted(deferred),
        accepted_from="baseline" if baseline else "base",
        baseline_findings=len(accepted) if baseline else 0,
        base_modules=len(before["modules"]),
        head_modules=len(after["modules"]),
        empty_message=empty_message,
        skipped_files=after["skipped_files"],
        former_names=names,
        before_measures=measures(before),
        after_measures=measures(after),
    )

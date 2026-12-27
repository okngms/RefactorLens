"""PR yorumu: bir gözden geçirenin bilmesi gerekenler, kısa (`docs/02` §8).

Yorum ham eşik sayısı içermez; bulgu adını ve ölçülen değerin değişimini
söyler. Davranış testleri hatırlatması her yorumda: metrik iyileşmesi
testler geçmeden bir şey ifade etmez (invariant).
"""

from __future__ import annotations

import re

from rlens.diff.baseline import CANDIDATE_NOTE, is_gating
from rlens.diff.compare import DiffResult
from rlens.diff.finding_lines import group, heading, line, split
from rlens.verify.diff import ADDED, IMPROVED, MIXED, NESTED_NOTE, REGRESSED, REMOVED

#: Yorumda gösterilen en fazla satır; tamamı JSON raporunda.
MAX_ROWS = 15

_ORDER = {REGRESSED: 0, MIXED: 1, IMPROVED: 2, ADDED: 3, REMOVED: 4}


def _changes(entity) -> str:
    changes = ", ".join(
        f"{name} {delta.before}→{delta.after}" for name, delta in entity.changed_metrics.items()
    )
    return "; ".join(filter(None, [changes, entity.nested_note]))


def _limited(lines: list[str]) -> list[str]:
    if len(lines) <= MAX_ROWS:
        return lines
    return [*lines[:MAX_ROWS], f"- … and {len(lines) - MAX_ROWS} more (see the JSON report)"]


def _new_findings(result: DiffResult, source: str) -> list[str]:
    # Kapıyı düşürenler önce: satır sınırı onları gizlemesin.
    groups = sorted(group(result.new_findings), key=lambda found: not is_gating(found[0]))
    rows = []
    for found in groups:
        subject = split(found[0])[1]
        before = result.before_measures.get(result.former_names.get(subject, subject))
        row = line(found, before, result.after_measures.get(subject))
        rows.append(row if is_gating(found[0]) else f"{row} — {CANDIDATE_NOTE}")
    title = heading("New findings", len(result.new_findings), len(rows))
    return [title, "", f"Not in {source}:", "", *_limited(rows), ""]


def _resolved_findings(result: DiffResult) -> list[str]:
    rows = []
    for found in group(result.fixed_findings):
        subject = split(found[0])[1]
        measured = result.before_measures.get(subject), result.after_measures.get(subject)
        note = f" — {NESTED_NOTE}" if set(found) & set(result.moved_findings) else ""
        rows.append(line(found, *measured) + note)
    title = heading("Resolved findings", len(result.fixed_findings), len(rows))
    return [title, "", *_limited(rows), ""]


def _relocated_findings(result: DiffResult) -> list[str]:
    sources = {item.target: item.source for item in result.relocated_findings}
    rows = []
    for found in group(sources):
        subject, former = split(found[0])[1], split(sources[found[0]])[1]
        measured = result.before_measures.get(former), result.after_measures.get(subject)
        rows.append(line(found, *measured, former=former))
    lines = [
        heading("Findings moved with the code", len(sources), len(rows)),
        "",
        "The code was renamed or moved and had these findings before. They are not new:",
        "",
        *_limited(rows),
        "",
    ]
    if result.accepted_from == "baseline":
        lines += [
            "The baseline may still list the old names. Run `rlens baseline update` in this "
            "change; otherwise the next comparison reports these findings as new.",
            "",
        ]
    return lines


def _short(revision: str, commit: str) -> str:
    """SHA ise kısası; dal ya da etiket adı olduğu gibi."""
    is_sha = re.fullmatch(r"[0-9a-f]{4,64}", revision) and commit.startswith(revision)
    return commit[:8] if is_sha else revision


def _side(revision: str, commit: str) -> str:
    name = _short(revision, commit)
    return f"`{name}`" if name == commit[:8] else f"`{name}` ({commit[:8]})"


def pr_comment(result: DiffResult) -> str:
    base = _short(result.base, result.base_commit)
    head = _short(result.head, result.head_commit)
    lines = [
        "## RefactorLens",
        "",
        f"{_side(result.base, result.base_commit)} → {_side(result.head, result.head_commit)}",
        "",
    ]
    if not result.delta.comparable:
        lines += [f"> Not comparable: {result.delta.incompatibility}", ""]

    if not result.head_modules:
        lines += [
            f"> Nothing was measured at `{head}`: no Python file was found, selected "
            "by `scan.include` or parsed. The command's log says which.",
            "",
        ]

    entities = sorted(
        (e for e in result.delta.entities if e.summarise() in _ORDER),
        key=lambda e: (_ORDER[e.summarise()], e.qualified_name),
    )
    if entities:
        rows = ["| Entity | Verdict | Changed metrics |", "|---|---|---|"]
        rows += [
            f"| `{e.qualified_name}` | {e.summarise()} | {_changes(e) or '—'} |"
            for e in entities[:MAX_ROWS]
        ]
        if len(entities) > MAX_ROWS:
            rows.append(f"| … {len(entities) - MAX_ROWS} more | | |")
        lines += ["### Metric changes", "", *rows, ""]
    else:
        lines += ["No metric changed.", ""]

    source = "the baseline" if result.accepted_from == "baseline" else f"`{base}`"
    if result.new_findings:
        lines += _new_findings(result, source)
    elif result.delta.comparable and result.head_modules:
        # Ölçülmeyen kod için "yok" denmez: ayrıştırılamayan dosya sayısı söylenir.
        line = f"No new findings compared with {source}."
        if result.skipped_files:
            count = len(result.skipped_files)
            line += f" Not measured: {count} file{'s' if count > 1 else ''} that did not parse."
        lines += [line, ""]
    if result.relocated_findings:
        lines += _relocated_findings(result)
    if result.fixed_findings:
        lines += _resolved_findings(result)
    if result.deferred_findings:
        lines += [
            f"### Deferred, not resolved ({len(result.deferred_findings)})",
            "",
            "The cycle no longer closes at module top level, but the dependency is still there:",
            "",
            *_limited([f"- `{item}`" for item in result.deferred_findings]),
            "",
        ]
    if result.refactorings:
        rows = []
        for item in result.refactorings:
            row = f"- {item.kind} {item.source} → {item.target} ({item.confidence:.2f})"
            wrappers = item.details.get("delegating_wrappers")
            if wrappers:
                row += f"; delegating wrappers left: {', '.join(wrappers)}"
            rows.append(row)
        lines += ["### Refactorings detected", "", *_limited(rows), ""]
    suspicious = result.goodhart.suspicious
    if suspicious:
        lines += [
            f"### Suspicious improvements ({len(suspicious)})",
            "",
            "Metrics improved while the public interface lost members:",
            "",
            *_limited([f"- `{check.qualified_name}`: {check.reason}" for check in suspicious]),
            "",
        ]
    lines += [
        "<sub>Metrics only mean something if the behaviour tests still pass. "
        "Generated by RefactorLens without any model call.</sub>",
        "",
    ]
    return "\n".join(lines)

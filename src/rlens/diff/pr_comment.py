"""PR yorumu: bir gözden geçirenin bilmesi gerekenler, kısa (`docs/02` §8).

Yorum ham eşik sayısı içermez; bulgu adını ve ölçülen değerin değişimini
söyler. Davranış testleri hatırlatması her yorumda: metrik iyileşmesi
testler geçmeden bir şey ifade etmez (invariant).
"""

from __future__ import annotations

import re

from rlens.diff.compare import DiffResult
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
        lines += [
            f"### New findings ({len(result.new_findings)})",
            "",
            f"Not in {source}:",
            "",
            *_limited([f"- `{item}`" for item in result.new_findings]),
            "",
        ]
    elif result.delta.comparable and result.head_modules:
        # Ölçülmeyen kod için "yok" denmez: ayrıştırılamayan dosya sayısı söylenir.
        line = f"No new findings compared with {source}."
        if result.skipped_files:
            count = len(result.skipped_files)
            line += f" Not measured: {count} file{'s' if count > 1 else ''} that did not parse."
        lines += [line, ""]
    if result.fixed_findings:
        lines += [
            f"### Resolved findings ({len(result.fixed_findings)})",
            "",
            *_limited(
                [
                    f"- `{item}`" + (f" — {NESTED_NOTE}" if item in result.moved_findings else "")
                    for item in result.fixed_findings
                ]
            ),
            "",
        ]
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

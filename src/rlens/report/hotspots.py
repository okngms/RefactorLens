"""`hotspots` çıktısı: sıralama tablosu ve sayının sınırlarını söyleyen notlar."""

from __future__ import annotations

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from rlens.advise.selector import AdviceTarget
from rlens.hotspots.churn import RENAME_LIMIT, History
from rlens.hotspots.score import HotspotReport
from rlens.report.empty import render_skipped

#: Terminalde gösterilecek en fazla dormant dosya; tamamı JSON'da.
MAX_DORMANT_SHOWN = 5

READING_NOTE = (
    "Score = changes x complexity. It ranks complex code that changes often: "
    "a place to look first, not proof of bad code."
)


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def history_warnings(history: History) -> list[str]:
    """Değişiklik sayısının yanlış olabileceği durumlar."""
    found = []
    if not history.complete:
        found.append(
            "This is a shallow clone and its history starts inside the window, so changes "
            "are missing. Counts can be too low, or too high for a file that took the old name "
            "of another one, and a file can look unchanged only because its history was not "
            "fetched. Run `git fetch --unshallow` for the full history."
        )
    if history.exact_renames_only:
        found.append(
            "This is a partial clone without old file contents, and rlens does not download "
            "them. Only files renamed without any edit were followed; a file renamed and "
            "edited in one commit counts from that commit on. Its earlier changes are missing, "
            "or counted for another file that now has its old name."
        )
    if history.rename_limit_exceeded:
        found.append(
            "At least one commit adds and deletes too many Python files to compare them all "
            f"(git's rename limit, {RENAME_LIMIT} here). A file renamed and edited there may not "
            "have been followed; its earlier changes are then missing, or counted for another "
            "file that now has its old name."
        )
    return found


def _render_warnings(history: History, console: Console) -> None:
    for warning in history_warnings(history):
        console.print(f"[yellow]Warning:[/] {escape(warning)}", highlight=False)


def render_selection(targets: list[AdviceTarget], history: History, console: Console) -> None:
    """`advise --by hotspot`: seçilen hedefler ve dosyalarının skoru."""
    console.print(
        "Targets ordered by file changes x complexity, one per file first, then the second "
        f"of each file and so on; {history.days} days up to the last commit ("
        f"{history.window_start:%Y-%m-%d} to {history.window_end:%Y-%m-%d}):",
        highlight=False,
    )
    for number, target in enumerate(targets, 1):
        found = target.file_history
        reason = (
            "not in the last commit, no change count"
            if found.changes is None
            else f"{found.changes} x {found.file.total_complexity} = {found.score}"
        )
        console.print(
            f"  {number}. {target.qualified_name} ({target.path}): {reason}",
            markup=False,
            highlight=False,
        )
    console.print(
        "Only code over a threshold is listed. The order says where to look first; "
        "it is not proof of worse code.",
        highlight=False,
    )
    _render_warnings(history, console)


def _working_tree_notes(report: HotspotReport) -> list[str]:
    found = []
    if edited := len(report.uncommitted):
        found.append(
            f"{_count(edited, 'scanned file')} {'has' if edited == 1 else 'have'} uncommitted "
            "changes: complexity is measured on the files as they are now, changes are "
            "counted from commits."
        )
    if new := len(report.not_in_head):
        found.append(
            f"{_count(new, 'scanned file')} {'is' if new == 1 else 'are'} not in the last "
            "commit (new, renamed, ignored or in a submodule) and not ranked."
        )
    return found


def _render_table(report: HotspotReport, top: int, console: Console) -> None:
    if not report.hotspots:
        console.print("No scanned file changed in this window.")
        return
    table = Table(title="Hotspots", title_justify="left", header_style="bold")
    table.add_column("#", justify="right")
    table.add_column("File", overflow="fold")
    for column in ("Changes", "Complexity", "Score"):
        table.add_column(column, justify="right")
    for number, item in enumerate(report.hotspots[:top], 1):
        table.add_row(
            str(number),
            escape(item.file.path),
            str(item.changes),
            str(item.file.total_complexity),
            str(item.score),
        )
    console.print(table)
    if (rest := len(report.hotspots) - top) > 0:
        console.print(f"[dim]{_count(rest, 'more file')} changed; use --top to see more.[/dim]")
    console.print(READING_NOTE, highlight=False)


def _render_dormant(report: HotspotReport, console: Console) -> None:
    if not report.dormant:
        return
    console.print("\n[bold]Dormant[/bold]: not changed in this window, most complex first.")
    for item in report.dormant[:MAX_DORMANT_SHOWN]:
        console.print(
            f"  {item.path} (complexity {item.total_complexity})", markup=False, highlight=False
        )
    if (rest := len(report.dormant) - MAX_DORMANT_SHOWN) > 0:
        console.print(f"  [dim]… and {rest} more[/dim]")


def render_hotspots(report: HotspotReport, top: int, console: Console) -> None:
    window = report.history
    days = "day" if report.days == 1 else f"{report.days} days"
    console.print(
        f"{_count(report.files_scanned, 'file')} scanned, "
        f"{_count(window.commits, 'commit')} in the last {days} "
        f"({window.window_start:%Y-%m-%d} to {window.window_end:%Y-%m-%d}, the date of the "
        "last commit; merges not counted).",
        highlight=False,
    )
    _render_warnings(window, console)
    _render_table(report, top, console)
    _render_dormant(report, console)
    for note in _working_tree_notes(report):
        console.print(f"[dim]{escape(note)}[/dim]", highlight=False)
    render_skipped(report.skipped_files, console)

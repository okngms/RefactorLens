"""Hiç modül ölçülmeyen tarama: nedeni söyleyen ortak çıktı.

0 dosyalı bir tarama "temiz" görünmemelidir. `scan`, `advise`, `explain`, `arch`
ve `verify` aynı üç durumu aynı sözlerle ayırır: dizinde `.py` yok, desenler
hiçbirini seçmedi, dosyalar bulundu ama ayrıştırılamadı.
"""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.markup import escape

from rlens.analysis.parser import discover_files
from rlens.config import Config

#: Terminalde gösterilecek en fazla atlanan dosya; tamamı JSON raporunda.
MAX_SKIPPED_SHOWN = 5


def empty_scan_message(root, config: Config) -> str:
    """0 dosyalı taramada nedeni söyler: dizinde `.py` yok mu, desenler mi eşleşmedi?

    Desenler taranan dizine görelidir; proje kökü için yazılmış bir config alt
    dizin taranınca hiçbir şey eşleştirmez (bu depoda `rlens scan src/rlens`).
    """
    root = Path(root)
    if not discover_files(root):
        return f"No Python files found under {root}."
    source = f"from {config.source_path}" if config.source_path else "built-in defaults"
    include = ", ".join(config.scan.include) or "."
    exclude = ", ".join(config.scan.exclude) or "nothing"
    return (
        f"No Python files found: {root} has .py files, but none is selected by "
        f"scan.include ({include}) once scan.exclude ({exclude}) is applied; settings "
        f"{source}. The patterns are relative to the scanned directory, so a config written for "
        "a project root matches nothing when you scan a subdirectory: scan the root, "
        "or pass --config."
    )


def render_skipped(skipped: list[dict], console: Console) -> None:
    """Atlanan dosyaları listeler. Kullanıcı neyin ölçülmediğini bilmelidir."""
    if not skipped:
        return
    count = len(skipped)
    console.print(f"[yellow]{count} {'file' if count == 1 else 'files'} skipped:[/]")
    for item in skipped[:MAX_SKIPPED_SHOWN]:
        console.print(f"  [dim]{escape(str(item['path']))} — {escape(str(item['reason']))}[/dim]")
    if count > MAX_SKIPPED_SHOWN:
        console.print(f"  [dim]… and {count - MAX_SKIPPED_SHOWN} more[/dim]")


def render_empty_scan(root, skipped: list[dict], config: Config, console: Console) -> None:
    """Hiç modül ölçülmediğinde nedenini basar.

    Dosya bulunup ayrıştırılamadıysa sorun config'te değil kodda olabilir; bu
    iki durumu ayırmak kullanıcıyı doğru yere yönlendirir.
    """
    if skipped:
        console.print("[yellow]None of the files found could be parsed.[/]")
        render_skipped(skipped, console)
    else:
        console.print(f"[yellow]{escape(empty_scan_message(root, config))}[/]")

"""RefactorLens komut satırı arayüzü.

Bu modül **yalnızca arayüzdür**: argümanları okur, config'i yükler, iş
mantığını çağırır ve sonucu sunar. Tarama akışı `analysis.scanner`, çıktı
biçimlendirme `report` paketi içindedir. Sınır böyle çizildiği için metrikler
CLI'dan bağımsız test edilebilir.

Komut kümesi tamamdır: `scan` ölçer, `advise` önerir, `verify` önerinin
etkisini ve modelin tahmininin isabetini denetler.
"""

from __future__ import annotations

import functools
import io
import json
import os
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from rlens import __version__
from rlens.advise.advisor import AdviceDocument, request_advice, selection_record
from rlens.advise.context import build_context, context_budget
from rlens.advise.prompts import SYSTEM_INSTRUCTION, build_user_prompt
from rlens.advise.selector import select_targets
from rlens.analysis.architecture import analyse_project
from rlens.analysis.model import SCHEMA_VERSION
from rlens.analysis.scanner import scan_project, scan_project_with_sources
from rlens.apply.prompts import SYSTEM_INSTRUCTION as APPLY_SYSTEM_INSTRUCTION
from rlens.apply.runner import (
    advice_verdict,
    find_suggestion,
    preview_chartests,
    preview_prompt,
    run_apply,
    run_chartests_only,
)
from rlens.apply.worktree import ApplyError
from rlens.bench.report import load_results, report_markdown
from rlens.bench.runner import (
    MAX_RETRIES,
    TIMEOUT_SECONDS,
    estimate_calls,
    partial_result,
    plan,
    result_dir,
    run_bench,
    run_rotation,
)
from rlens.bench.suite import BenchError, ModelEntry, load_models, load_removed, load_suite
from rlens.chartests.generator import SYSTEM_INSTRUCTION as CHARTESTS_SYSTEM_INSTRUCTION
from rlens.config import Config, ConfigError, load_config
from rlens.diff.baseline import (
    BASELINE_FILE,
    CANDIDATE_NOTE,
    findings,
    is_gating,
    write_baseline,
)
from rlens.diff.compare import run_diff
from rlens.diff.git_refs import parse_range
from rlens.diff.pr_comment import pr_comment
from rlens.explain.explainer import request_explanation
from rlens.explain.prompts import SYSTEM_INSTRUCTION as EXPLAIN_SYSTEM_INSTRUCTION
from rlens.explain.prompts import build_user_prompt as build_explain_prompt
from rlens.explain.template import translate
from rlens.hotspots.churn import DEFAULT_WINDOW_DAYS, History, HotspotError, read_history
from rlens.hotspots.score import find_hotspots
from rlens.llm.budget import Budget, BudgetExceeded
from rlens.llm.cache import ResponseCache, prompt_hash
from rlens.loop.runner import preview_loop_prompt, run_loop
from rlens.providers import (
    PROVIDERS,
    ProviderError,
    check_ready,
    get_provider,
    load_env_file,
)
from rlens.providers.base import (
    ProviderBadResponse,
    ProviderConfigError,
    ProviderEmptyReply,
    ProviderRequestTooLarge,
    ProviderTimeout,
    ProviderTruncated,
)
from rlens.report.advice import render_advice
from rlens.report.apply import chartests_line, render_advice_verdict, render_apply
from rlens.report.architecture import render_architecture
from rlens.report.empty import render_empty_scan, render_unmeasured
from rlens.report.explain import render_explanation, render_template
from rlens.report.files import (
    ReportError,
    latest_report,
    read_report,
    verify_payload,
    write_advice,
    write_apply,
    write_arch,
    write_chartests,
    write_explain,
    write_explain_template,
    write_loop,
    write_report,
    write_verify,
)
from rlens.report.hotspots import history_warnings, render_hotspots, render_selection
from rlens.report.loop import render_loop
from rlens.report.terminal import render_report
from rlens.report.verify import render_verify, verify_markdown
from rlens.verify import goodhart as goodhart_module
from rlens.verify.calibration import collect_points
from rlens.verify.diff import NESTED_NOTE, REGRESSED, diff_reports
from rlens.verify.prediction import check_applied, check_predictions, parse_applied

app = typer.Typer(
    name="rlens",
    help="Metric-grounded AI code review for Python codebases.",
    no_args_is_help=True,
    add_completion=False,
)

console = Console()
err_console = Console(stderr=True)

# Çıkış kodu sözleşmesi:
#   0 = başarı
#   1 = kullanıcı/ortam hatası (geçersiz config, yazılamayan rapor, --fail-on-violation)
#   2 = click/typer'a ayrılmıştır: hatalı kullanım, eksik/geçersiz argüman
#   3 = komut henüz uygulanmadı
# 3 ayrı tutulur; 2 kullanılsaydı "böyle bir klasör yok" ile "komut hazır değil"
# birbirinden ayırt edilemezdi.
NOT_IMPLEMENTED_EXIT = 3


def _version_string() -> str:
    return f"rlens {__version__} (report schema v{SCHEMA_VERSION})"


def _version_callback(value: bool) -> None:
    if value:
        console.print(_version_string())
        raise typer.Exit()


@app.callback()
def main_callback(
    _version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Print the package version and report schema version, then exit.",
        ),
    ] = False,
) -> None:
    """RefactorLens: metric-grounded AI code review."""


#: `advise`'da yalnızca o hedefi düşüren hatalar; sıradaki hedef yine sorulur.
TARGET_ERRORS = (
    ProviderRequestTooLarge,
    ProviderTruncated,
    ProviderEmptyReply,
    ProviderBadResponse,
    ProviderTimeout,
)


def _schema_mismatch(baseline_path: Path, version: int) -> str:
    """`verify` için eski şemalı taban raporunun hata metni: ne oldu, ne yapılmalı."""
    return (
        f"The baseline report {baseline_path} uses scan schema {version}; this rlens "
        f"writes schema {SCHEMA_VERSION}. Metric rules changed between the two, so the "
        "deltas would not mean anything. Make a new baseline with this rlens from the "
        "code before your change, for example: `git stash`, then `rlens scan`, then "
        "`git stash pop` to bring your change back; then run verify again. Or pass "
        f"--before with a schema {SCHEMA_VERSION} report."
    )


def _print_about(name: str, heading: str, message: str) -> None:
    """Hedefin adını taşıyan satırı stderr'e yazar; ad olduğu gibi kalır.

    `emoji=False`: rich, `app:key:` içindeki `:key:`'i emojiye çevirir. `escape`:
    dosya adında köşeli parantez olabilir (`[id].py`), rich onu stil etiketi sanır.
    """
    err_console.print(f"{heading.format(escape(name))} {escape(message)}", emoji=False)


def _fail(message: str) -> typer.Exit:
    err_console.print(f"[bold red]Error:[/] {escape(message)}", emoji=False)
    return typer.Exit(code=1)


#: `--format` seçeneği. Yalnızca dosyaya zaten yazılan raporlar stdout'a
#: verilir; yeni bir hesaplama ya da yeni bir biçim yoktur (sertleştirme Blok 5).
FORMAT_HELP = "What to print on stdout: the tables, or the report itself."


def _check_format(
    value: str, allowed: tuple[str, ...], command: str, option: str = "--format"
) -> None:
    if value not in allowed:
        choices = ", ".join(allowed[:-1]) + f" or {allowed[-1]}"
        raise _fail(f"`rlens {command}` supports {option} {choices}; got {value!r}.")


def _status(output_format: str) -> Console:
    """Durum mesajları: tabloyla birlikte stdout'a, aksi halde stderr'e.

    JSON ya da markdown basılırken stdout yalnızca yükü taşımalı; `Report: ...`
    satırı araya girerse `rlens scan . --format json | jq` bozulur.
    """
    return console if output_format == "table" else err_console


def _emit(text: str) -> None:
    """Yükü stdout'a düz metin ve UTF-8 olarak yazar.

    rich kullanılmaz: köşeli parantezi biçim etiketi sanar ve satırı sarar.
    UTF-8 zorunlu: Windows'ta yönlendirilen stdout'un kodlaması `→` gibi
    karakterleri taşımaz.
    """
    data = text if text.endswith("\n") else text + "\n"
    sys.stdout.flush()
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:
        sys.stdout.write(data)
        return
    buffer.write(data.encode("utf-8"))
    buffer.flush()


def _echo_prompt(text: str) -> None:
    """`--dry-run`: modele gidecek metni olduğu gibi yazar.

    rich kullanılmaz: `markup=False` ile bile `:fire:`'ı emojiye çevirir, sekmeyi
    boşluğa açar, form feed'i atar ve satırı terminal genişliğinde böler.
    `color=True`: click'in koddaki renk kaçışlarını ayıklaması da istenmez.
    """
    typer.echo(text, color=True)


#: Çalışan komutun önbellekleri; `_warn_uncached` okur.
_open_caches: list[ResponseCache] = []


def _warn_uncached(command):
    """Önbelleğe yazılamayan yanıt varsa komutun en sonunda bir kez uyarır.

    Dekoratör, çünkü uyarı hatayla biten koşuda da çıkmalıdır (yarıda kalan koşu
    önbelleğe en çok ihtiyaç duyandır). stderr'e gider, çıkış kodunu değiştirmez.
    """

    @functools.wraps(command)
    def wrapper(*args, **kwargs):
        _open_caches.clear()
        try:
            return command(*args, **kwargs)
        finally:
            for cache in _open_caches:
                if warning := cache.warning():
                    err_console.print(f"[yellow]Warning:[/] {escape(warning)}")
            _open_caches.clear()

    return wrapper


def _unmeasured_gate(option: str, evidence: str, console: Console) -> None:
    """Kapı, karşılaştırılacak ölçüm kalmadığı için kırıldı: nedeni tek satır.

    `evidence`: projenin bir zamanlar ölçülebildiğini gösteren şey.
    """
    console.print(f"[red]Failing: {option}: nothing was measured now, but {escape(evidence)}.[/]")


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _config_note(cfg: Config, path: Path, output_format: str) -> None:
    """Config bulunamadıysa bilgi satırı; hata değil, çünkü config zorunlu değil."""
    if cfg.source_path is None:
        _status(output_format).print(
            f"[dim]No rlens.yaml found in {escape(str(path))} or above; "
            "using the built-in defaults.[/dim]"
        )


def _shell_path(path: Path) -> str:
    text = str(path)
    return f'"{text}"' if " " in text else text


def next_steps(path: Path, *, findings: int, wrote_report: bool) -> list[str]:
    """`scan` sonundaki "sıradaki adım" önerisi: kısa ve duruma göre."""
    where = _shell_path(path)
    lines = []
    if findings:
        lines.append(
            f"Next: `rlens explain {where} --no-llm` reads these findings in plain words "
            f"(no model needed); `rlens advise {where}` asks a model how to fix them."
        )
    if wrote_report:
        lines.append(f"After a change: `rlens verify {where}` measures it against this report.")
    return lines


def _quiet_count(render, *args) -> int:
    """Tablo basmadan ihlal sayısını alır; `--fail-on-violation` biçimden bağımsızdır."""
    return render(*args, Console(file=io.StringIO()))


@app.command()
def scan(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory to analyse.",
        ),
    ],
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            exists=True,
            dir_okay=False,
            help="Path to rlens.yaml. If omitted, searched upward from the target directory.",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[
        bool,
        typer.Option("--no-report", help="Skip the JSON report and only print the tables."),
    ] = False,
    no_arch: Annotated[
        bool,
        typer.Option(
            "--no-arch",
            help=(
                "Skip layer analysis and violations. Smell labels and the "
                "public interface are still computed."
            ),
        ),
    ] = False,
    fail_on_violation: Annotated[
        bool,
        typer.Option(
            "--fail-on-violation",
            help="Exit with code 1 if anything is over threshold (useful in CI).",
        ),
    ] = False,
    output_format: Annotated[
        str, typer.Option("--format", help=f"{FORMAT_HELP} table or json.")
    ] = "table",
) -> None:
    """Scan a project, print the metric tables and write a JSON report."""
    _check_format(output_format, ("table", "json"), "scan")
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc

    _config_note(cfg, path, output_format)
    report = scan_project(path, cfg, no_arch=no_arch)
    if output_format == "table":
        violations = render_report(report, cfg, console)
    else:
        violations = _quiet_count(lambda c: render_report(report, cfg, c))
        _emit(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        if not report.modules:
            render_empty_scan(report.root, report.skipped_files, cfg, err_console)

    wrote = False
    if not no_report and report.modules:
        target = Path(output_dir) if output_dir else path / cfg.scan.output_dir
        try:
            written = write_report(report, target)
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        _status(output_format).print(f"[dim]Report: {escape(str(written))}[/dim]")
        wrote = True

    # Yalnızca etkileşimli terminalde: boruya ya da dosyaya giden tablo çıktısı
    # ve `--format json` bu satırı hiç görmez.
    if output_format == "table" and console.is_terminal and report.modules:
        findings = violations + sum(1 for _ in report.iter_smells())
        for line in next_steps(path, findings=findings, wrote_report=wrote):
            console.print(f"[dim]{escape(line)}[/dim]")

    if fail_on_violation and violations:
        raise typer.Exit(code=1)


@app.command()
def arch(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory to analyse.",
        ),
    ],
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[
        bool,
        typer.Option("--no-report", help="Skip the JSON report and only print the tables."),
    ] = False,
    fail_on_violation: Annotated[
        bool,
        typer.Option(
            "--fail-on-violation",
            help="Exit with code 1 if there is a non-tentative violation (useful in CI).",
        ),
    ] = False,
    output_format: Annotated[
        str, typer.Option("--format", help=f"{FORMAT_HELP} table or json.")
    ] = "table",
) -> None:
    """Map layers, list architecture violations and module coupling."""
    _check_format(output_format, ("table", "json"), "arch")
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc

    _config_note(cfg, path, output_format)
    result = analyse_project(path, cfg)
    if output_format == "table":
        blocking = render_architecture(result, cfg, console)
    else:
        blocking = _quiet_count(lambda c: render_architecture(result, cfg, c))
        _emit(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        if not result.report.assignments:
            render_empty_scan(result.root, result.skipped_files, cfg, err_console)

    if not no_report and result.report.assignments:
        target = Path(output_dir) if output_dir else path / cfg.scan.output_dir
        try:
            written = write_arch(result, target)
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        _status(output_format).print(f"[dim]Report: {escape(str(written))}[/dim]")

    if fail_on_violation and blocking:
        raise typer.Exit(code=1)


def _advise_history(path: Path, by: str) -> History | None:
    """`--by hotspot` için git geçmişi; varsayılan seçim git'e hiç bakmaz."""
    _check_format(by, ("severity", "hotspot"), "advise", "--by")
    if by == "severity":
        return None
    try:
        return read_history(path.resolve(), DEFAULT_WINDOW_DAYS)
    except HotspotError as exc:
        raise _fail(f"{exc} `--by severity`, the default, does not need git.") from exc


@app.command()
@_warn_uncached
def advise(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory to analyse.",
        ),
    ],
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            exists=True,
            dir_okay=False,
            help="Path to rlens.yaml. If omitted, searched upward from the target directory.",
        ),
    ] = None,
    top_n: Annotated[
        int | None,
        typer.Option("--top-n", "-n", min=1, help="How many targets to ask about."),
    ] = None,
    by: Annotated[
        str,
        typer.Option(
            "--by",
            help="Which targets come first: severity (worst threshold violations) or hotspot "
            "(files with the most changes x complexity, one target per file first; needs git).",
        ),
    ] = "severity",
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Override the configured provider."),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option("--model", "-m", help="Override the configured model name."),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[
        bool,
        typer.Option("--no-report", help="Skip the report files and only print to the terminal."),
    ] = False,
    no_arch_context: Annotated[
        bool,
        typer.Option(
            "--no-arch-context",
            help="Drop the architectural context block from the prompt (A/B).",
        ),
    ] = False,
    metric_rules: Annotated[
        bool,
        typer.Option(
            "--metric-rules",
            help="Add the metric computation rules to the prompt (A/B).",
        ),
    ] = False,
    no_cache: Annotated[
        bool,
        typer.Option("--no-cache", help="Ignore the response cache and always call."),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Print the prompt that would be sent and stop. Needs no API key.",
        ),
    ] = False,
) -> None:
    """Ask an LLM for refactoring advice, grounded in the measured metrics."""
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc

    if provider is not None:
        if provider not in PROVIDERS:
            raise _fail(
                f"Unknown provider '{provider}'. Available: {', '.join(sorted(PROVIDERS))}."
            )
        cfg = replace(cfg, provider=replace(cfg.provider, name=provider))
    if model is not None:
        cfg = replace(cfg, provider=replace(cfg.provider, model=model))

    history = _advise_history(path, by)
    result = scan_project_with_sources(path, cfg)
    if not result.report.modules:
        # "Nothing over threshold" temiz sonuç demektir; burada ölçüm yok.
        render_empty_scan(result.report.root, result.report.skipped_files, cfg, console)
        return
    targets = select_targets(result.report, cfg, top_n, history)

    if not targets:
        console.print(
            "[green]Nothing over threshold.[/] "
            "There is nothing to ask about — run `rlens scan` to see the measurements."
        )
        return

    if history is not None:
        render_selection(targets, history, console)

    contexts = []
    for target in targets:
        try:
            contexts.append(
                build_context(target, result.modules, result.project_classes, context_budget(cfg))
            )
        except LookupError as exc:
            _print_about(target.qualified_name, "[yellow]Skipping {}:[/]", str(exc))

    if not contexts:
        raise _fail("None of the selected targets could be located in the source.")

    # Mimari bağlam yalnızca katmanlar biliniyorsa anlamlıdır; bilinmiyorsa
    # blok zaten üretilmez (bkz. prompts.format_architecture).
    scheme = None if no_arch_context or cfg.arch is None else cfg.arch.scheme
    # Prompt'u değiştiren seçenekler tek yerde: dry-run, önbellek tahmini ve gerçek
    # çağrı aynı sözlüğü alır. Yeni bir seçenek üçüne birden gider; ayrı ayrı
    # geçirilirken gerçek çağrıda unutulmuştu.
    prompt_options = {"scheme": scheme, "metric_rules": metric_rules}

    cache = _build_cache(cfg, path, disabled=no_cache)
    budget = Budget(cfg.budget)

    if dry_run:
        _render_dry_run_summary(contexts, cfg, cache, budget, prompt_options)
        for context in contexts:
            console.print(f"\n[bold cyan]{escape(context.target.qualified_name)}[/bold cyan]")
            console.print(f"[dim]~{context.estimated_tokens} tokens[/dim]\n")
            console.print("[dim]--- system ---[/dim]")
            _echo_prompt(SYSTEM_INSTRUCTION)
            console.print("[dim]--- user ---[/dim]")
            _echo_prompt(build_user_prompt(context, **prompt_options))
        return

    # `.env` yalnızca gerçekten çağrı yapılacaksa okunur; --dry-run anahtarsız çalışır.
    load_env_file(path)

    try:
        adapter = get_provider(cfg.provider)
        check_ready(adapter, cfg.provider)
    except ProviderError as exc:
        raise _fail(str(exc)) from exc

    document = AdviceDocument(
        root=str(Path(path).resolve()),
        generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
        rlens_version=__version__,
        provider=cfg.provider.name,
        model=cfg.provider.model,
        temperature=cfg.advise.temperature,
        selection=selection_record(targets, history),
    )

    stopped = False
    for context in contexts:
        name = context.target.qualified_name
        if not budget.fits(context.estimated_tokens):
            _print_about(
                name,
                "[yellow]Skipping {}:[/]",
                f"the prompt is about {context.estimated_tokens} tokens, over "
                f"`budget.max_tokens_per_call` ({cfg.budget.max_tokens_per_call}).",
            )
            budget.skipped.append(name)
            continue

        console.print(f"[dim]asking about {escape(name)}…[/dim]")
        rest = [c.target.qualified_name for c in contexts[contexts.index(context) + 1 :]]
        try:
            advice, warnings = request_advice(
                adapter, context, cfg, cache=cache, budget=budget, **prompt_options
            )
        except BudgetExceeded as exc:
            # Planlı duruş: kalan hedefler atlanır ve rapor kısmi olduğunu söyler.
            err_console.print(f"[yellow]{escape(str(exc))}[/]")
            budget.skipped.extend([name, *rest])
            break
        except TARGET_ERRORS as exc:
            # Bu hedefe özgü: istek fazla büyük, yanıt kesik, boş, okunamaz ya da
            # zaman aşımı. Hedef atlanır, diğerleri sorulur; rapor kısmi olur.
            _print_about(name, "[yellow]Skipping {}:[/]", str(exc))
            document.failed.append({"target": name, "reason": str(exc)})
            continue
        except ProviderConfigError as exc:
            raise _fail(str(exc)) from exc
        except ProviderError as exc:
            # Kota, sunucu ya da yetki: sıradakiler de aynı hatayı alır. Biten
            # hedefler kaybolmaz; rapor yazılır ve çıkış kodu 1 olur.
            _print_about(name, "[red]Stopped at {}:[/]", str(exc))
            document.failed.append({"target": name, "reason": str(exc)})
            document.failed.extend(
                {"target": other, "reason": "not asked: the run stopped at an earlier error"}
                for other in rest
            )
            stopped = True
            break
        advice.warnings = warnings
        document.advices.append(advice)

    document.budget = budget.summary()
    document.cache = cache.summary()
    document.partial = bool(budget.skipped or document.failed)

    console.print()
    render_advice(document, console)
    console.print(f"[dim]{budget.describe()} · {cache.describe()}[/dim]")
    readable = sum(1 for advice in document.advices if advice.is_structured)
    if document.partial:
        missing = len(budget.skipped) + len(document.failed)
        unreadable = len(document.advices) - readable
        console.print(
            f"[yellow]Partial report:[/] {missing} target(s) have no suggestions; "
            f"{readable} finished" + (f", {unreadable} unreadable." if unreadable else ".")
        )

    if not no_report:
        target_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir
        try:
            json_path, markdown_path = write_advice(document, target_dir)
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        console.print(f"[dim]Report: {escape(str(markdown_path))}[/dim]")
        console.print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")
    # Sorulan hiçbir hedef okunabilir yanıt vermediyse de başarı sayılmaz (hata
    # ya da `unstructured`); rapor yine yazılmıştır. Yalnızca bütçe yüzünden hiç
    # sorulmamış bir koşu planlı duruştur ve buraya girmez.
    if stopped or ((document.failed or document.advices) and not readable):
        raise typer.Exit(code=1)


@app.command()
@_warn_uncached
def explain(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory to read measurements from.",
        ),
    ],
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            exists=True,
            dir_okay=False,
            help="Path to rlens.yaml. If omitted, searched upward from the target directory.",
        ),
    ] = None,
    report: Annotated[
        Path | None,
        typer.Option(
            "--report",
            "-r",
            exists=True,
            dir_okay=False,
            help="Scan report to interpret. If omitted, the project is measured now.",
        ),
    ] = None,
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Override the configured provider."),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option("--model", "-m", help="Override the configured model name."),
    ] = None,
    max_classes: Annotated[
        int,
        typer.Option("--max-classes", min=1, help="How many classes to put in the prompt."),
    ] = 25,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[
        bool,
        typer.Option("--no-report", help="Skip the report files and only print to the terminal."),
    ] = False,
    no_cache: Annotated[
        bool,
        typer.Option("--no-cache", help="Ignore the response cache and always call."),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Print the prompt that would be sent and stop. Needs no API key.",
        ),
    ] = False,
    no_llm: Annotated[
        bool,
        typer.Option(
            "--no-llm",
            help="Translate the measurements with fixed templates. Calls no model.",
        ),
    ] = False,
) -> None:
    """Read the measurements back, with no advice. Experimental without --no-llm."""
    if no_llm and dry_run:
        raise _fail("--no-llm sends no prompt, so --dry-run has nothing to show. Use one.")

    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc

    if provider is not None:
        if provider not in PROVIDERS:
            raise _fail(
                f"Unknown provider '{provider}'. Available: {', '.join(sorted(PROVIDERS))}."
            )
        cfg = replace(cfg, provider=replace(cfg.provider, name=provider))
    if model is not None:
        cfg = replace(cfg, provider=replace(cfg.provider, model=model))

    if report is not None:
        try:
            payload = read_report(Path(report))
        except ReportError as exc:
            raise _fail(str(exc)) from exc
    else:
        scanned = scan_project_with_sources(path, cfg).report
        if not scanned.modules:
            render_empty_scan(scanned.root, scanned.skipped_files, cfg, console)
            return
        payload = scanned.to_dict()

    if no_llm:
        # Şablon katmanı: sağlayıcı, anahtar, önbellek ve bütçe yok. Çıktısı
        # hiçbir prompt'a girmez (`docs/v2.1-explain.md` Blok 2).
        reading = translate(payload, cfg)
        console.print()
        render_template(reading, console)
        if not no_report:
            target_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir
            try:
                json_path, markdown_path = write_explain_template(
                    reading,
                    target_dir,
                    root=str(Path(path).resolve()),
                    generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
                )
            except ReportError as exc:
                raise _fail(str(exc)) from exc
            console.print(f"[dim]Report: {escape(str(markdown_path))}[/dim]")
            console.print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")
        return

    if not any(module.get("classes") for module in payload.get("modules", [])):
        console.print(
            "[yellow]No classes were measured.[/] "
            "There is nothing to read back — check `scan.include` or run `rlens scan` first."
        )
        return

    if dry_run:
        console.print("[dim]--- system ---[/dim]")
        _echo_prompt(EXPLAIN_SYSTEM_INSTRUCTION)
        console.print("[dim]--- user ---[/dim]")
        _echo_prompt(build_explain_prompt(payload, max_classes=max_classes))
        return

    # `.env` yalnızca gerçekten çağrı yapılacaksa okunur; --dry-run anahtarsız çalışır.
    load_env_file(path)

    try:
        adapter = get_provider(cfg.provider)
        check_ready(adapter, cfg.provider)
    except ProviderError as exc:
        raise _fail(str(exc)) from exc

    cache = _build_cache(cfg, path, disabled=no_cache)
    budget = Budget(cfg.budget)

    try:
        explanation, warnings = request_explanation(
            adapter, payload, cfg, cache=cache, budget=budget, max_classes=max_classes
        )
    except BudgetExceeded as exc:
        raise _fail(str(exc)) from exc
    except ProviderError as exc:
        raise _fail(str(exc)) from exc

    console.print()
    render_explanation(explanation, console)
    for warning in warnings:
        err_console.print(f"[yellow]{escape(str(warning))}[/]")

    if not no_report:
        target_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir
        try:
            json_path, markdown_path = write_explain(
                explanation,
                target_dir,
                root=str(Path(path).resolve()),
                generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        console.print(f"[dim]Report: {escape(str(markdown_path))}[/dim]")
        console.print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")


@app.command()
def verify(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory to re-measure.",
        ),
    ],
    before: Annotated[
        Path | None,
        typer.Option(
            "--before",
            "-b",
            exists=True,
            dir_okay=False,
            help="Baseline scan report. Defaults to the most recent one.",
        ),
    ] = None,
    advice: Annotated[
        Path | None,
        typer.Option(
            "--advice",
            "-a",
            exists=True,
            dir_okay=False,
            help="Advice JSON. If given, the model's predictions are checked.",
        ),
    ] = None,
    applied: Annotated[
        list[str] | None,
        typer.Option(
            "--applied",
            help='Which suggestions you applied, e.g. "god:OrderManager=1". '
            "Repeatable. Without it, every suggestion is scored.",
        ),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[
        bool,
        typer.Option("--no-report", help="Skip the report files and only print to the terminal."),
    ] = False,
    fail_on_regression: Annotated[
        bool,
        typer.Option(
            "--fail-on-regression",
            help="Exit with code 1 if anything regressed (useful in CI).",
        ),
    ] = False,
    output_format: Annotated[
        str, typer.Option("--format", help=f"{FORMAT_HELP} table, json or markdown.")
    ] = "table",
) -> None:
    """Re-measure after a change and check whether the model's predictions held."""
    _check_format(output_format, ("table", "json", "markdown"), "verify")
    if applied and advice is None:
        raise _fail(
            "--applied needs --advice: it says which suggestions of an advice file you "
            "followed. Add --advice with the JSON report `rlens advise` wrote, or leave "
            "--applied out."
        )
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc

    report_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir

    baseline_path = before
    if baseline_path is None:
        baseline_path = latest_report(report_dir)
        if baseline_path is None:
            raise _fail(
                f"No baseline report found in {report_dir}. "
                f"Run `rlens scan {path}` before making changes, or pass --before."
            )
        _status(output_format).print(f"[dim]baseline: {escape(str(baseline_path))}[/dim]")

    try:
        baseline = read_report(baseline_path)
    except ReportError as exc:
        raise _fail(str(exc)) from exc
    # Eski şemalı taban reddedilir (K19 Karar 3): metrik kuralları değişti,
    # delta sayı olarak hesaplanır ama anlamı yoktur. Taramadan önce durulur.
    if baseline["schema_version"] != SCHEMA_VERSION:
        raise _fail(_schema_mismatch(baseline_path, baseline["schema_version"]))

    applied_map = None
    advice_document = None
    if advice is not None:
        try:
            advice_document = json.loads(Path(advice).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise _fail(f"Could not read the advice file: {exc}") from exc
        try:
            if applied:
                applied_map = parse_applied(applied)
                check_applied(advice_document, applied_map)
        except ValueError as exc:
            raise _fail(str(exc)) from exc

    measured = scan_project(path, cfg)
    if not measured.modules:
        # Aşağıdaki "removed" satırları silinen kodu değil ölçülemeyen projeyi
        # gösterir; nedeni karşılaştırmadan önce söylenir.
        render_empty_scan(measured.root, measured.skipped_files, cfg, _status(output_format))
    current = measured.to_dict()
    delta = diff_reports(baseline, current)

    suspicions = goodhart_module.detect(baseline, current, delta.entities)

    predictions = None
    calibration = None
    if advice_document is not None:
        predictions = check_predictions(advice_document, delta, applied_map)
        calibration = collect_points(predictions)

    if output_format == "table":
        render_verify(delta, console, predictions, suspicions, calibration)
    elif output_format == "json":
        payload = verify_payload(delta, predictions, suspicions, calibration)
        _emit(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        _emit(verify_markdown(delta, predictions, suspicions, calibration))

    if not no_report:
        try:
            json_path, markdown_path = write_verify(
                delta, predictions, report_dir, suspicions, calibration
            )
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        _status(output_format).print(f"[dim]Report: {escape(str(markdown_path))}[/dim]")
        _status(output_format).print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")

    # Karşılaştırma geçersizse regresyon kontrolü yapılmaz: anlamsız sayılara
    # dayanarak derlemeyi kırmak, sessizce yanlış delta üretmek kadar zararlı.
    regressed = any(entity.summarise() == REGRESSED for entity in delta.entities)

    # Şüpheli iyileşmenin CI'ı kırıp kırmayacağı bir politika sorusudur:
    # ölü kod silmek de arayüzü küçültür. Varsayılan sıkı, config gevşetebilir.
    treat_suspicious = cfg.verify is not None and cfg.verify.treat_suspicious_as_regression
    blocking = regressed or (treat_suspicious and suspicions.any_suspicious)

    # Ölçülemeyen proje kapıdan geçmez: hiçbir sınıfın kalmaması gerileme
    # sayılmaz, ama iyi olduğunu da göstermez. Taban da boşsa kaybolan bir şey yok.
    unmeasured = bool(baseline.get("modules")) and not measured.modules
    if fail_on_regression and delta.comparable and unmeasured:
        _unmeasured_gate(
            "--fail-on-regression",
            f"the baseline has {_count(len(baseline['modules']), 'module')}",
            _status(output_format),
        )
    if fail_on_regression and delta.comparable and (blocking or unmeasured):
        raise typer.Exit(code=1)


@app.command()
@_warn_uncached
def apply(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory, inside a git repository.",
        ),
    ],
    advice: Annotated[
        Path,
        typer.Option(
            "--advice", "-a", exists=True, dir_okay=False, help="Advice JSON from `rlens advise`."
        ),
    ],
    target: Annotated[
        str | None,
        typer.Option("--target", "-t", help="Which target in the advice file (module:Name)."),
    ] = None,
    suggestion: Annotated[
        int, typer.Option("--suggestion", "-s", min=1, help="Which suggestion of that target.")
    ] = 1,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    provider: Annotated[
        str | None, typer.Option("--provider", "-p", help="Override the configured provider.")
    ] = None,
    model: Annotated[
        str | None, typer.Option("--model", "-m", help="Override the configured model name.")
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[bool, typer.Option("--no-report", help="Skip the report files.")] = False,
    no_cache: Annotated[
        bool, typer.Option("--no-cache", help="Ignore the response cache and always call.")
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Print the patch request and stop. Needs no API key."),
    ] = False,
) -> None:
    """Apply one suggestion on a separate git branch, gated by your own tests."""
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc
    if provider is not None:
        if provider not in PROVIDERS:
            raise _fail(
                f"Unknown provider '{provider}'. Available: {', '.join(sorted(PROVIDERS))}."
            )
        cfg = replace(cfg, provider=replace(cfg.provider, name=provider))
    if model is not None:
        cfg = replace(cfg, provider=replace(cfg.provider, model=model))

    try:
        document = json.loads(Path(advice).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise _fail(f"Could not read the advice file: {exc}") from exc
    targets = [entry.get("target", "") for entry in document.get("advices", [])]
    if target is None:
        if len(targets) != 1:
            raise _fail(
                f"The advice file has {len(targets)} targets; "
                f"pick one with --target ({', '.join(targets)})."
            )
        target = targets[0]

    try:
        # İstekten önce ve stderr'e: `--dry-run`'ın stdout'u yalnız istemi taşır.
        status, notes = advice_verdict(find_suggestion(document, target, suggestion))
        render_advice_verdict(target, suggestion, status, notes, err_console)
        if dry_run:
            console.print("[dim]--- system ---[/dim]")
            _echo_prompt(APPLY_SYSTEM_INSTRUCTION)
            console.print("[dim]--- user ---[/dim]")
            _echo_prompt(preview_prompt(path, document, target, suggestion, cfg))
            return

        load_env_file(path)
        adapter = get_provider(cfg.provider)
        check_ready(adapter, cfg.provider)
        result = run_apply(
            path,
            document,
            target,
            suggestion,
            cfg,
            adapter,
            cache=_build_cache(cfg, path, disabled=no_cache),
            budget=Budget(cfg.budget),
        )
    except ApplyError as exc:
        raise _fail(str(exc)) from exc
    except (ProviderError, BudgetExceeded) as exc:
        raise _fail(str(exc)) from exc

    render_apply(result, console)
    if not no_report:
        target_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir
        try:
            json_path, markdown_path = write_apply(
                result,
                target_dir,
                root=str(Path(path).resolve()),
                generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        console.print(f"[dim]Report: {escape(str(markdown_path))}[/dim]")
        console.print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")


@app.command()
@_warn_uncached
def chartests(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory, inside a git repository.",
        ),
    ],
    target: Annotated[
        str, typer.Option("--target", "-t", help="Class to characterize (module:Name).")
    ],
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    provider: Annotated[
        str | None, typer.Option("--provider", "-p", help="Override the configured provider.")
    ] = None,
    model: Annotated[
        str | None, typer.Option("--model", "-m", help="Override the configured model name.")
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_cache: Annotated[
        bool, typer.Option("--no-cache", help="Ignore the response cache and always call.")
    ] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Print the request and stop. Needs no API key.")
    ] = False,
) -> None:
    """Write tests that pin down what a class does today, kept only if they pass."""
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc
    if provider is not None:
        if provider not in PROVIDERS:
            raise _fail(
                f"Unknown provider '{provider}'. Available: {', '.join(sorted(PROVIDERS))}."
            )
        cfg = replace(cfg, provider=replace(cfg.provider, name=provider))
    if model is not None:
        cfg = replace(cfg, provider=replace(cfg.provider, model=model))

    try:
        if dry_run:
            console.print("[dim]--- system ---[/dim]")
            _echo_prompt(CHARTESTS_SYSTEM_INSTRUCTION)
            console.print("[dim]--- user ---[/dim]")
            _echo_prompt(preview_chartests(path, target, cfg))
            return
        load_env_file(path)
        adapter = get_provider(cfg.provider)
        check_ready(adapter, cfg.provider)
        result = run_chartests_only(
            path,
            target,
            cfg,
            adapter,
            cache=_build_cache(cfg, path, disabled=no_cache),
            budget=Budget(cfg.budget),
        )
    except ApplyError as exc:
        raise _fail(str(exc)) from exc
    except (ProviderError, BudgetExceeded) as exc:
        raise _fail(str(exc)) from exc

    console.print(chartests_line(result.to_dict()))
    target_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir
    try:
        test_path, json_path = write_chartests(result, target, target_dir)
    except ReportError as exc:
        raise _fail(str(exc)) from exc
    if result.code:
        console.print(
            f"Tests: {escape(str(test_path))} — review them, then move them into your test suite."
        )
    console.print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")


@app.command()
@_warn_uncached
def loop(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory, inside a git repository.",
        ),
    ],
    target: Annotated[
        str, typer.Option("--target", "-t", help="Class or function to work on (module:Name).")
    ],
    max_iter: Annotated[
        int | None,
        typer.Option("--max-iter", min=1, help="Most iterations (overrides loop.max_iter)."),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    provider: Annotated[
        str | None, typer.Option("--provider", "-p", help="Override the configured provider.")
    ] = None,
    model: Annotated[
        str | None, typer.Option("--model", "-m", help="Override the configured model name.")
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-o", help="Report directory (overrides the config)."),
    ] = None,
    no_report: Annotated[bool, typer.Option("--no-report", help="Skip the report files.")] = False,
    no_cache: Annotated[
        bool, typer.Option("--no-cache", help="Ignore the response cache and always call.")
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Print the first advice request and stop. Needs no key."),
    ] = False,
) -> None:
    """Advise, apply and verify in a loop, feeding each result back to the model."""
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc
    if provider is not None:
        if provider not in PROVIDERS:
            raise _fail(
                f"Unknown provider '{provider}'. Available: {', '.join(sorted(PROVIDERS))}."
            )
        cfg = replace(cfg, provider=replace(cfg.provider, name=provider))
    if model is not None:
        cfg = replace(cfg, provider=replace(cfg.provider, model=model))

    try:
        if dry_run:
            console.print("[dim]--- system ---[/dim]")
            _echo_prompt(SYSTEM_INSTRUCTION)
            console.print("[dim]--- user ---[/dim]")
            _echo_prompt(preview_loop_prompt(path, target, cfg))
            return
        load_env_file(path)
        adapter = get_provider(cfg.provider)
        check_ready(adapter, cfg.provider)
        result = run_loop(
            path,
            target,
            cfg,
            adapter,
            max_iter=max_iter,
            cache=_build_cache(cfg, path, disabled=no_cache),
            budget=Budget(cfg.budget),
        )
    except ApplyError as exc:
        raise _fail(str(exc)) from exc
    except ProviderError as exc:
        raise _fail(str(exc)) from exc

    render_loop(result, console)
    if not no_report:
        target_dir = Path(output_dir) if output_dir else path / cfg.scan.output_dir
        try:
            json_path, markdown_path = write_loop(
                result,
                target_dir,
                root=str(Path(path).resolve()),
                generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
        except ReportError as exc:
            raise _fail(str(exc)) from exc
        console.print(f"[dim]Report: {escape(str(markdown_path))}[/dim]")
        console.print(f"[dim]Machine-readable: {escape(str(json_path))}[/dim]")


FAIL_ON = ("none", "regression", "new-violation")


@app.command("diff")
def diff_command(
    revisions: Annotated[
        str, typer.Argument(help="Range to compare, e.g. origin/main..HEAD (base..head).")
    ],
    path: Annotated[
        Path,
        typer.Option(
            "--path",
            exists=True,
            file_okay=False,
            dir_okay=True,
            help="Directory to scan on both sides, inside the repository.",
        ),
    ] = Path("."),
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    output_format: Annotated[
        str, typer.Option("--format", help="table, json or pr-comment (markdown for a PR).")
    ] = "table",
    fail_on: Annotated[
        str,
        typer.Option(
            "--fail-on",
            help="Exit 1 on: none, regression (a metric got worse), new-violation "
            "(a finding not in the baseline, or not in base; feature_envy_candidate "
            "is shown but never fails).",
        ),
    ] = "none",
    baseline: Annotated[
        Path | None,
        typer.Option(
            "--baseline",
            exists=True,
            dir_okay=False,
            help=f"Accepted findings. Defaults to {BASELINE_FILE} in --path if it exists.",
        ),
    ] = None,
) -> None:
    """Compare two git revisions: metrics, findings and refactorings. Calls no model."""
    _check_format(output_format, ("table", "json", "pr-comment"), "diff")
    if fail_on not in FAIL_ON:
        raise _fail(f"--fail-on must be one of {', '.join(FAIL_ON)}; got {fail_on!r}.")
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc
    if baseline is None and (Path(path) / BASELINE_FILE).is_file():
        baseline = Path(path) / BASELINE_FILE
    try:
        base, head = parse_range(revisions)
        result = run_diff(path, base, head, cfg, baseline=baseline)
    except ApplyError as exc:
        raise _fail(str(exc)) from exc

    if not result.head_modules:
        render_unmeasured(result.empty_message, result.skipped_files, _status(output_format))
    if output_format == "json":
        _emit(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    elif output_format == "pr-comment":
        _emit(pr_comment(result))
    else:
        render_verify(result.delta, console, None, result.goodhart, None)
        source = "the baseline" if result.accepted_from == "baseline" else base
        console.print(f"[bold]{len(result.new_findings)} new finding(s)[/bold] (not in {source})")
        for item in result.new_findings:
            note = "" if is_gating(item) else f" ({CANDIDATE_NOTE})"
            console.print(f"  [yellow]+[/] {escape(item)}{note}", highlight=False)
        for moved in result.relocated_findings:
            console.print(
                f"  [yellow]~[/] {escape(moved.source)} -> {escape(moved.target)} "
                "(the code was renamed or moved; not new)",
                highlight=False,
            )
        if result.relocated_findings and result.accepted_from == "baseline":
            console.print(
                "The baseline may still list the old names; run `rlens baseline update` "
                "in this change."
            )
        for item in result.fixed_findings:
            if item in result.moved_findings:
                console.print(f"  [yellow]~[/] {escape(item)} ({NESTED_NOTE})", highlight=False)
            else:
                console.print(f"  [green]-[/] {escape(item)}", highlight=False)
        for item in result.deferred_findings:
            console.print(
                f"  [yellow]~[/] {escape(item)} (deferred, not resolved)", highlight=False
            )
        for item in result.refactorings:
            console.print(
                f"  {item.kind} {item.source} -> {item.target} ({item.confidence:.2f})",
                markup=False,
                highlight=False,
            )

    treat_suspicious = cfg.verify is not None and cfg.verify.treat_suspicious_as_regression
    failed = (
        fail_on == "regression"
        and (result.regressed or (treat_suspicious and result.goodhart.any_suspicious))
    ) or (fail_on == "new-violation" and bool(result.gating_findings))
    evidence = ""
    if result.base_modules:
        evidence = f"{base} has {_count(result.base_modules, 'module')}"
    elif fail_on == "new-violation" and result.baseline_findings:
        # Bozuk durum bir kez birleşince base de boş olur; kabul edilmiş
        # bulgular projenin ölçülebildiğini hâlâ gösterir.
        evidence = f"{baseline} accepts {_count(result.baseline_findings, 'finding')}"
    unmeasured = fail_on != "none" and evidence and not result.head_modules
    if unmeasured and result.delta.comparable:
        _unmeasured_gate(f"--fail-on {fail_on}", evidence, _status(output_format))
        raise typer.Exit(code=1)
    if failed and result.delta.comparable:
        _status(output_format).print(f"[red]Failing: --fail-on {fail_on}.[/]")
        raise typer.Exit(code=1)


baseline_app = typer.Typer(help="Accepted findings for the `rlens diff` ratchet.")
app.add_typer(baseline_app, name="baseline")


@baseline_app.command("update")
def baseline_update(
    path: Annotated[
        Path,
        typer.Argument(exists=True, file_okay=False, dir_okay=True, help="Project directory."),
    ] = Path("."),
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
) -> None:
    """Accept every current finding, so `diff --fail-on new-violation` fails only on new ones."""
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc
    measured = scan_project(path, cfg)
    if not measured.modules:
        # Boş liste yazmak kabul edilmiş bulguları siler; tarama düzelince hepsi
        # yeni sayılırdı.
        render_empty_scan(measured.root, measured.skipped_files, cfg, err_console)
        target = Path(path) / BASELINE_FILE
        state = "was not changed" if target.is_file() else "was not written"
        raise _fail(
            f"Nothing was measured, so {target} {state}. Fix the cause above and run "
            "`rlens baseline update` again. If the project has no Python code any more, "
            "it needs no baseline file."
        )
    accepted = findings(measured.to_dict(), cfg)
    written = write_baseline(path, accepted)
    console.print(
        f"{len(accepted)} finding(s) accepted in {escape(str(written))}. Commit it with your code."
    )


@app.command()
def hotspots(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            help="Project directory to analyse, inside a git repository.",
        ),
    ],
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", exists=True, dir_okay=False, help="Path to rlens.yaml."),
    ] = None,
    top: Annotated[
        int,
        typer.Option(
            "--top", "-n", min=1, help="Rows in the table. The JSON always lists every file."
        ),
    ] = 10,
    days: Annotated[
        int,
        typer.Option(
            "--days", min=1, help="Length of the window, counted back from the last commit."
        ),
    ] = DEFAULT_WINDOW_DAYS,
    output_format: Annotated[
        str, typer.Option("--format", help=f"{FORMAT_HELP} table or json.")
    ] = "table",
) -> None:
    """Rank files by how often they change times how complex they are. Calls no model."""
    _check_format(output_format, ("table", "json"), "hotspots")
    try:
        cfg = load_config(config, search_from=path)
    except ConfigError as exc:
        raise _fail(str(exc)) from exc

    _config_note(cfg, path, output_format)
    try:
        result = find_hotspots(path, cfg, days=days)
    except HotspotError as exc:
        raise _fail(str(exc)) from exc

    if output_format == "json":
        _emit(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        for warning in history_warnings(result.history):
            err_console.print(f"[yellow]Warning:[/] {escape(warning)}")
    if not result.files_scanned:
        render_empty_scan(result.root, result.skipped_files, cfg, _status(output_format))
    elif output_format == "table":
        render_hotspots(result, top, console)


bench_app = typer.Typer(help="LensBench: measure prediction accuracy across models.")
app.add_typer(bench_app, name="bench")


@bench_app.command("run")
def bench_run(
    suite: Annotated[
        Path, typer.Option("--suite", exists=True, dir_okay=False, help="Suite file (YAML).")
    ],
    provider: Annotated[str | None, typer.Option("--provider", "-p", help="Provider.")] = None,
    model: Annotated[str | None, typer.Option("--model", "-m", help="Model name.")] = None,
    models: Annotated[
        Path | None,
        typer.Option(
            "--models", exists=True, dir_okay=False, help="Models file; runs every model in it."
        ),
    ] = None,
    root: Annotated[
        Path,
        typer.Option("--root", exists=True, file_okay=False, help="Base for the suite's projects."),
    ] = Path("."),
    out: Annotated[Path | None, typer.Option("--out", "-o", help="Results directory.")] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Print the plan and its call count, call nothing.")
    ] = False,
    wait_minutes: Annotated[
        int,
        typer.Option(
            "--wait-minutes",
            min=0,
            help="When every model is rate limited, wait this long and retry (0: stop).",
        ),
    ] = 0,
) -> None:
    """Run every target x condition x repeat of a suite as an `rlens loop`."""
    try:
        loaded = load_suite(suite)
    except BenchError as exc:
        raise _fail(str(exc)) from exc
    low, high = estimate_calls(loaded)
    runs = len(plan(loaded))
    if models is not None:
        try:
            entries = load_models(models)
        except BenchError as exc:
            raise _fail(str(exc)) from exc
    elif provider and model:
        entries = [ModelEntry(provider, model, True)]
    else:
        entries = []
    count = max(1, len(entries))
    console.print(
        f"{loaded.name}: {len(loaded.targets)} targets x {len(loaded.conditions)} conditions x "
        f"{loaded.repeats} repeats = {runs} runs per model; {count} model"
        f"{'s' if count > 1 else ''}, between {low * count} and {high * count} model calls"
        f"{' in total' if count > 1 else ''}. No response cache: repeats are independent samples."
    )
    if dry_run:
        for entry in entries:
            console.print(f"  {entry.label}{'' if entry.primary else ' (added later)'}")
        return
    if not entries:
        raise _fail("Give --models, or --provider and --model; a result is per model.")
    unknown = sorted({e.provider for e in entries} - set(PROVIDERS))
    if unknown:
        raise _fail(
            f"Unknown provider(s): {', '.join(unknown)}. Available: {', '.join(sorted(PROVIDERS))}."
        )
    from rlens.config import ProviderConfig

    load_env_file(Path(root))

    def run_one(entry):
        # Yalnızca adaptörü seçer; çağrı ayarları birim config'inden gelir
        # (`bench.runner.unit_config`).
        settings = ProviderConfig(
            name=entry.provider,
            model=entry.model,
            base_url=None,
            timeout_seconds=TIMEOUT_SECONDS,
            max_retries=MAX_RETRIES,
        )
        adapter = get_provider(settings)
        target_dir = result_dir(entry.label, root, out)
        console.print(f"[bold]{entry.label}[/bold]")

        def progress(done: int, total: int, unit: dict) -> None:
            console.print(
                f"[dim]{done}/{total} {unit['target']} {unit['condition']} #{unit['repeat']}[/dim]"
            )

        path = run_bench(
            loaded, root, entry.provider, entry.model, adapter, target_dir, progress=progress
        )
        console.print(f"Results: {escape(str(path))}")
        return path

    try:
        _, blocked = run_rotation(
            entries,
            run_one,
            wait_minutes=wait_minutes,
            log=lambda line: console.print(line, markup=False, highlight=False),
        )
    except (BenchError, ApplyError, ProviderError) as exc:
        raise _fail(f"{exc} Finished runs are kept; rerun the same command to resume.") from exc
    if blocked:
        raise _fail(
            f"Rate limited: {', '.join(e.label for e in blocked)}. Finished runs are kept; "
            "rerun later, or pass --wait-minutes to wait."
        )


@bench_app.command("report")
def bench_report(
    results: Annotated[
        list[Path], typer.Argument(exists=True, dir_okay=False, help="Result files.")
    ],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Markdown file.")] = None,
    models: Annotated[
        Path | None,
        typer.Option(
            "--models",
            exists=True,
            dir_okay=False,
            help="Models file; verdicts use its pre-registered (primary) models only.",
        ),
    ] = None,
    root: Annotated[
        Path,
        typer.Option(
            "--root",
            exists=True,
            file_okay=False,
            help="Base of bench/results/, where removed models' journals are read.",
        ),
    ] = Path("."),
) -> None:
    """Tables and the pre-registered verdicts for one or more result files."""
    try:
        primary = {m.label for m in load_models(models) if m.primary} if models else None
        loaded = load_results(results)
        # Birincil setten çıkarılan modeller (N8): bitmemiş, sonuç dosyaları yok;
        # kayıtları okunur, tablolarda ayrı işaretlenir, hükme girmez.
        removed = load_removed(models) if models else []
        given = {f"{r['provider']}/{r['model']}" for r in loaded}
        for entry in removed:
            if entry.label in given:
                continue
            partial = partial_result(
                loaded[0], entry.provider, entry.model, result_dir(entry.label, root)
            )
            if partial is not None:
                loaded.append(partial)
        text = report_markdown(loaded, primary, {m.label for m in removed})
    except BenchError as exc:
        raise _fail(str(exc)) from exc
    if output:
        output.write_text(text, encoding="utf-8")
        console.print(f"Report: {escape(str(output))}")
    else:
        _emit(text)


def _build_cache(cfg, path: Path, *, disabled: bool) -> ResponseCache:
    """Önbelleği kurar; göreli dizin taranan projeye göre çözülür.

    Mutlak yol verilmediyse `.rlens-cache/` kullanıcının çalışma dizinine değil
    **projenin** yanına yazılır; aynı projeyi farklı dizinlerden taramak
    önbelleği ıskalamamalıdır.
    """
    from dataclasses import replace as _replace

    cache_config = cfg.cache
    if disabled:
        cache_config = _replace(cache_config, enabled=False)
    directory = Path(cache_config.directory)
    if not directory.is_absolute():
        cache_config = _replace(cache_config, directory=str(path / directory))
    cache = ResponseCache(cache_config)
    _open_caches.append(cache)
    return cache


def _render_dry_run_summary(
    contexts, cfg, cache: ResponseCache, budget: Budget, prompt_options: dict
) -> None:
    """`--dry-run` özeti: kaç çağrı gerekecek, kaçı önbellekte hazır.

    Ağa çıkmadan maliyet tahmini verir — deney planlamanın en sık ihtiyacı.
    """
    cached = 0
    oversized = 0
    for context in contexts:
        key = prompt_hash(
            cfg.provider.name,
            cfg.provider.model,
            SYSTEM_INSTRUCTION + "\n" + build_user_prompt(context, **prompt_options),
        )
        if cache.get(key) is not None:
            cached += 1
        if not budget.fits(context.estimated_tokens):
            oversized += 1

    # Sayaçlar yalnızca tahmin içindi; gerçek koşunun istatistiğini kirletmesin.
    cache.hits = 0
    cache.misses = 0

    console.print(
        f"[bold]{len(contexts)} target(s)[/bold] · "
        f"budget {cfg.budget.max_calls_per_run} calls, "
        f"{cfg.budget.max_tokens_per_call} tokens/call · "
        f"{cache.describe() if not cfg.cache.enabled else 'cache enabled'}"
    )
    if cached:
        console.print(
            f"[green]{cached} of {len(contexts)} prompt(s) already cached[/] — "
            f"a real run would make {len(contexts) - cached} call(s)."
        )
    if oversized:
        console.print(
            f"[yellow]{oversized} prompt(s) exceed the per-call token ceiling[/] "
            f"and would be skipped."
        )


def _make_output_safe(stream, encoding_chosen: bool) -> None:
    """Yönlendirilmiş akışın kodlaması `→`, `↔`, `—` gibi karakterlerde çökmesin.

    Windows'ta boruya ya da dosyaya giden çıktı yerel kodlamayı (cp1254) alır ve
    tablolar `UnicodeEncodeError` ile yarıda kesilirdi. UTF-8 seçilir: `_emit`
    JSON'u zaten öyle yazıyor. Kullanıcı kodlamayı kendisi seçtiyse
    (`PYTHONIOENCODING`) seçimi korunur, taşıyamadığı karakter `?` olur.
    """
    encoding = (getattr(stream, "encoding", None) or "").lower().replace("_", "-")
    if encoding in ("", "utf-8", "utf8") or not hasattr(stream, "reconfigure"):
        return
    if encoding_chosen:
        stream.reconfigure(errors="replace")
    else:
        stream.reconfigure(encoding="utf-8")


def _reader_is_gone() -> bool:
    """Borunun okuyan ucu kapandı mı? Başarısız yazma tamponda kalır, yine patlar."""
    try:
        sys.stdout.flush()
    except OSError:
        return True
    return False


def main() -> None:
    """`rlens` konsol betiği giriş noktası."""
    for stream in (sys.stdout, sys.stderr):
        _make_output_safe(stream, bool(os.environ.get("PYTHONIOENCODING")))
    try:
        app()
    except OSError:
        # `rlens arch . | head`: Windows kapanan boruyu `BrokenPipeError` değil
        # EINVAL olarak bildirir, click ve rich tanımaz. Onların POSIX'te
        # yaptığı gibi: sessizce, 1 ile çık.
        if not _reader_is_gone():
            raise
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        raise SystemExit(1) from None


if __name__ == "__main__":  # pragma: no cover
    main()

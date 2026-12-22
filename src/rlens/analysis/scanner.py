"""Tarama akışının orkestrasyonu: kaynak dosyalardan `ProjectReport`'a.

**Neden iki geçiş?** DCC "proje-içi sınıf" sayar. Bir sınıfın projeye ait olup
olmadığını bilmek için önce projedeki tüm sınıf adlarının toplanması gerekir.
Tek geçişte ilerlenirse, henüz görülmemiş bir modüldeki sınıfa yapılan referans
kaçırılır ve DCC sistematik olarak düşük çıkar.

Bu modül metrik *hesaplamaz*; hesaplayan modülleri doğru sırayla çağırır ve
sonucu rapor nesnesine yerleştirir. Sınır böyle çizildiği için metrikler
CLI'dan bağımsız test edilebilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from rlens import __version__
from rlens.analysis.class_metrics import (
    class_aliases,
    collect_class_names,
    iter_module_classes,
    measure_class,
)
from rlens.analysis.func_metrics import (
    code_lines,
    iter_module_functions,
    measure_function,
    total_complexity,
)
from rlens.analysis.imports import (
    build_import_graph,
    project_module_predicate,
    root_package_name,
)
from rlens.analysis.interface import public_interface
from rlens.analysis.model import ModuleReport, ProjectReport
from rlens.analysis.parser import ParsedModule, parse_project
from rlens.analysis.smells import detect_class_smells, detect_function_smells
from rlens.config import Config


@dataclass(frozen=True)
class ScanResult:
    """Rapor + kaynak metinler.

    `scan` yalnızca rapora ihtiyaç duyar, ama `advise` prompt'a gerçek kodu
    koymak zorundadır ve `ProjectReport` kaynak metni taşımaz (taşısaydı JSON
    raporlar devasa olurdu). Bu yüzden iki tüketici için iki farklı giriş
    noktası vardır; ikisi de aynı hesabı yapar.
    """

    report: ProjectReport
    modules: list[ParsedModule]
    project_classes: frozenset[str]


def scan_project(root: Path, config: Config, *, no_arch: bool = False) -> ProjectReport:
    """Bir projeyi tarar ve metrik raporunu döndürür.

    `scan` komutunun kullandığı giriş noktası. Kaynak metinlere ihtiyaç duyan
    `advise` için `scan_project_with_sources` vardır.
    """
    return scan_project_with_sources(root, config, no_arch=no_arch).report


def scan_project_with_sources(root: Path, config: Config, *, no_arch: bool = False) -> ScanResult:
    """Raporu ve ayrıştırılmış kaynakları birlikte döndürür.

    **Neden iki geçiş?** DCC "proje-içi sınıf" sayar. Bir sınıfın projeye ait
    olup olmadığını bilmek için önce projedeki tüm sınıf adlarının toplanması
    gerekir. Tek geçişte ilerlenirse, henüz görülmemiş bir modüldeki sınıfa
    yapılan referans kaçırılır ve DCC sistematik olarak düşük çıkar.
    """
    root = root.resolve()

    # 1. geçiş — ayrıştır
    modules, skipped = parse_project(root, config.scan.include, config.scan.exclude)

    # 2. geçiş — DCC sözlüğünü kur
    project_classes = collect_class_names([module.tree for module in modules])
    is_project_module = project_module_predicate(
        (module.module for module in modules), root_package=root_package_name(root)
    )

    architecture = None
    if config.arch is not None and config.arch.enabled and not no_arch:
        architecture = _architecture_context(root, modules, config)

    module_reports: list[ModuleReport] = []
    for module in modules:
        layer = architecture.layer_of(module.module) if architecture else None
        metrics = architecture.metrics.get(module.module) if architecture else None
        module_assignment = architecture.assignments.get(module.module) if architecture else None

        classes = []
        aliases = class_aliases(module.tree, project_classes, is_project_module)
        lines = code_lines(module.source)
        for node in iter_module_classes(module.tree):
            measured = measure_class(
                node,
                module=module.module,
                project_classes=project_classes,
                aliases=aliases,
                code_lines=lines,
            )
            assignment = module_assignment
            if assignment is not None:
                measured.layer = layer
                measured.layer_source = assignment.source
                measured.layer_confidence = assignment.confidence

            # Arayüz ve katmandan bağımsız kokular **her zaman** hesaplanır.
            # `--no-arch` katman analizini kapatır; kullanıcının `god_class`
            # etiketini ya da `verify`'ın Goodhart korumasını kaybetmesi
            # istenmeyen bir yan etkidir — o kontrol arayüz kümesine bağlıdır
            # ve arayüz katmanla ilgisizdir.
            measured.public_interface = public_interface(node).to_dict()
            measured.smells = [
                smell.to_dict()
                for smell in detect_class_smells(
                    node,
                    measured,
                    config,
                    layer=layer,
                    layer_confidence=assignment.confidence if assignment else 0.0,
                    violating_modules=(architecture.violating_modules if architecture else set()),
                )
            ]
            classes.append(measured)

        functions = [
            measure_function(node, code_lines=lines, is_method=False)
            for node in iter_module_functions(module.tree)
        ]
        module_smells: list[dict] = [
            smell.to_dict()
            for function in functions
            for smell in detect_function_smells(function, module.module, config)
        ]

        module_reports.append(
            ModuleReport(
                path=module.relative_path,
                module=module.module,
                classes=classes,
                functions=functions,
                layer=layer,
                layer_source=module_assignment.source if module_assignment else None,
                layer_confidence=module_assignment.confidence if module_assignment else None,
                ca=metrics.ca if metrics else None,
                ce=metrics.ce if metrics else None,
                instability=metrics.instability if metrics else None,
                smells=module_smells,
                function_count=len(functions),
                class_count=len(classes),
                total_complexity=total_complexity(module.tree),
            )
        )

    report = ProjectReport(
        root=str(root),
        generated_at=datetime.now(UTC).isoformat(timespec="seconds"),
        rlens_version=__version__,
        modules=module_reports,
        skipped_files=[item.to_dict() for item in skipped],
        arch_enabled=architecture is not None,
        violations=architecture.violations if architecture else [],
        deferred_cycles=architecture.deferred_cycles if architecture else [],
        arch_notes=architecture.notes if architecture else [],
    )
    return ScanResult(report=report, modules=modules, project_classes=project_classes)


@dataclass(frozen=True)
class _ArchitectureContext:
    """Tarama sırasında kullanılan mimari bilgisi.

    `analyse_project` yeniden ayrıştırma yapardı; tarama zaten ayrıştırmış
    olduğu için burada aynı modüller yeniden kullanılır.
    """

    assignments: dict
    metrics: dict
    violations: list[dict]
    deferred_cycles: list[dict]
    notes: list[str]
    violating_modules: set[str]

    def layer_of(self, module: str) -> str | None:
        assignment = self.assignments.get(module)
        if assignment is None or not assignment.is_known:
            return None
        return assignment.layer


def _architecture_context(
    root: Path, modules: list[ParsedModule], config: Config
) -> _ArchitectureContext:
    from rlens.analysis.architecture import LV_CYCLE, analyse
    from rlens.analysis.graph import module_metrics
    from rlens.integrations.importlinter import apply_to_arch, read_import_linter

    graph = build_import_graph(modules, root_package=root_package_name(root))
    arch, notes = apply_to_arch(config.arch, read_import_linter(root))
    report = analyse(modules, graph, arch)

    # `layer_misfit` yalnızca kenar ihlallerine bakar: döngü modül düzeyi bir
    # olgudur ve sınıfın kuplajıyla ilgili bir şey söylemez.
    violating = {v.source for v in report.violations if v.code != LV_CYCLE}

    return _ArchitectureContext(
        assignments=report.assignments,
        metrics=module_metrics(graph),
        violations=[v.to_dict() for v in report.violations],
        deferred_cycles=[c.to_dict() for c in report.deferred_cycles],
        notes=notes + report.notes,
        violating_modules=violating,
    )


def count_classes(report: ProjectReport) -> int:
    return sum(len(module.classes) for module in report.modules)


def count_functions(report: ProjectReport) -> int:
    """Modül düzeyi fonksiyonlar + sınıf metotları."""
    total = 0
    for module in report.modules:
        total += len(module.functions)
        total += sum(len(cls.methods) for cls in module.classes)
    return total

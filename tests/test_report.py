"""Rapor çıktısı testleri: JSON dosyaları ve terminal biçimlendirme."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from rich.console import Console

from rlens.analysis.model import (
    SCHEMA_VERSION,
    ClassReport,
    FunctionReport,
    ModuleReport,
    ProjectReport,
)
from rlens.analysis.scanner import scan_project
from rlens.analysis.thresholds import class_violations, function_violations
from rlens.config import load_config
from rlens.report.files import (
    ReportError,
    latest_report,
    list_reports,
    read_report,
    report_filename,
    write_report,
)
from rlens.report.terminal import NULL_DISPLAY, build_class_table, render_report

MESSY_PROJECT = Path(__file__).resolve().parent.parent / "examples" / "messy_project"


@pytest.fixture
def config(tmp_path):
    return load_config(search_from=tmp_path)


@pytest.fixture
def report():
    return ProjectReport(
        root="/tmp/demo",
        generated_at="2026-08-29T12:00:00+00:00",
        rlens_version="0.1.0",
    )


# --------------------------------------------------------------------------- #
# Dosya çıktısı
# --------------------------------------------------------------------------- #


class TestReportFilename:
    def test_uses_timestamp(self):
        moment = datetime(2026, 8, 29, 14, 15, 30, tzinfo=UTC)
        assert report_filename(moment) == "scan-20260829-141530.json"

    def test_sorts_chronologically(self):
        """Ad sabit uzunlukta olduğu için alfabetik sıra = kronolojik sıra."""
        early = report_filename(datetime(2026, 1, 2, tzinfo=UTC))
        late = report_filename(datetime(2026, 11, 2, tzinfo=UTC))
        assert early < late


class TestWriteReport:
    def test_creates_missing_directory(self, report, tmp_path):
        target = tmp_path / "deep" / "reports"
        written = write_report(report, target)
        assert written.is_file()
        assert written.parent == target

    def test_written_json_has_schema_version_at_root(self, report, tmp_path):
        written = write_report(report, tmp_path)
        payload = json.loads(written.read_text(encoding="utf-8"))
        assert payload["schema_version"] == SCHEMA_VERSION
        assert payload["rlens_version"] == "0.1.0"

    def test_unicode_is_preserved(self, tmp_path):
        report = ProjectReport(
            root="/tmp/ölçüm",
            generated_at="2026-08-29T12:00:00+00:00",
            rlens_version="0.1.0",
        )
        written = write_report(report, tmp_path)
        assert "ölçüm" in written.read_text(encoding="utf-8")


class TestListAndLatest:
    def test_empty_directory(self, tmp_path):
        assert list_reports(tmp_path) == []
        assert latest_report(tmp_path) is None

    def test_missing_directory_is_not_an_error(self, tmp_path):
        assert list_reports(tmp_path / "yok") == []

    def test_latest_is_the_newest(self, tmp_path):
        for name in ("scan-20260101-000000.json", "scan-20260301-000000.json"):
            (tmp_path / name).write_text("{}", encoding="utf-8")
        assert latest_report(tmp_path).name == "scan-20260301-000000.json"

    def test_unrelated_files_are_ignored(self, tmp_path):
        (tmp_path / "notes.json").write_text("{}", encoding="utf-8")
        (tmp_path / "scan-20260101-000000.json").write_text("{}", encoding="utf-8")
        assert [p.name for p in list_reports(tmp_path)] == ["scan-20260101-000000.json"]


class TestReadReport:
    def test_round_trip(self, report, tmp_path):
        written = write_report(report, tmp_path)
        assert read_report(written)["root"] == "/tmp/demo"

    def test_missing_file(self, tmp_path):
        with pytest.raises(ReportError, match="Could not read report"):
            read_report(tmp_path / "yok.json")

    def test_invalid_json(self, tmp_path):
        broken = tmp_path / "broken.json"
        broken.write_text("{not json", encoding="utf-8")
        with pytest.raises(ReportError, match="Could not read report"):
            read_report(broken)

    def test_missing_schema_version_is_rejected(self, tmp_path):
        """Şema sürümü olmayan rapor sessizce kabul edilirse verify yanılır."""
        path = tmp_path / "old.json"
        path.write_text('{"root": "/tmp"}', encoding="utf-8")
        with pytest.raises(ReportError, match="schema_version"):
            read_report(path)

    def test_future_schema_version_is_rejected(self, tmp_path):
        path = tmp_path / "future.json"
        path.write_text(f'{{"schema_version": {SCHEMA_VERSION + 1}}}', encoding="utf-8")
        with pytest.raises(ReportError, match="schema version"):
            read_report(path)

    def test_non_object_payload_is_rejected(self, tmp_path):
        path = tmp_path / "list.json"
        path.write_text("[1, 2, 3]", encoding="utf-8")
        with pytest.raises(ReportError, match="not a JSON object"):
            read_report(path)


# --------------------------------------------------------------------------- #
# Eşik değerlendirmesi
# --------------------------------------------------------------------------- #


class TestViolations:
    def test_class_below_threshold_is_clean(self, config):
        cls = ClassReport(name="C", module="m", lineno=1, nom=2, wmc=3, lcom4=1, dcc=1)
        assert class_violations(cls, config) == {}

    def test_lcom4_warn_and_critical(self, config):
        warn = ClassReport(name="C", module="m", lineno=1, lcom4=5)
        critical = ClassReport(name="C", module="m", lineno=1, lcom4=10)
        assert class_violations(warn, config)["lcom4"] == "warn"
        assert class_violations(critical, config)["lcom4"] == "critical"

    def test_none_metric_never_violates(self, config):
        """Hesaplanamayan metrik ihlal üretmemeli."""
        cls = ClassReport(name="C", module="m", lineno=1, lcom4=None, dcc=None)
        assert class_violations(cls, config) == {}

    def test_function_complexity_violation(self, config):
        fn = FunctionReport(name="f", lineno=1, cyclomatic_complexity=15, param_count=2)
        assert function_violations(fn, config)["cyclomatic_complexity"] == "warn"

    def test_function_param_violation(self, config):
        fn = FunctionReport(name="f", lineno=1, cyclomatic_complexity=1, param_count=7)
        assert function_violations(fn, config)["param_count"] == "warn"

    def test_clean_function(self, config):
        fn = FunctionReport(
            name="f", lineno=1, cyclomatic_complexity=2, param_count=1, max_nesting=1
        )
        assert function_violations(fn, config) == {}


# --------------------------------------------------------------------------- #
# Terminal çıktısı
# --------------------------------------------------------------------------- #


def render_to_text(report, config) -> str:
    """Satır sarması düzlenir: başlık satırı proje yoluyla başlar ve yol uzunsa
    "1 class," ortasından kırılır."""
    console = Console(width=120, no_color=True, record=True)
    render_report(report, config, console)
    return " ".join(console.export_text().split())


@pytest.fixture(scope="module")
def messy():
    cfg = load_config(search_from=MESSY_PROJECT)
    return scan_project(MESSY_PROJECT, cfg), cfg


class TestTerminalOutput:
    def test_class_table_lists_every_class(self, messy):
        report, cfg = messy
        text = render_to_text(report, cfg)
        for name in ("OrderManager", "Customer", "ReportBuilder"):
            assert name in text

    def test_worst_class_is_listed_first(self, messy):
        report, cfg = messy
        text = render_to_text(report, cfg)
        assert text.index("OrderManager") < text.index("Invoice")

    def test_a_null_metric_is_not_shown_as_zero(self, config):
        """Metotsuz sınıfta LCOM4 `null`dır (K2)."""
        report = ProjectReport(root="r", generated_at="t", rlens_version="0")
        report.modules = [ModuleReport(path="m.py", module="m")]
        report.modules[0].classes = [ClassReport("A", "m", 1, nom=0, wmc=0, dcc=0)]
        table = build_class_table(report, config)
        (lcom4,) = next(c for c in table.columns if c.header == "LCOM4").cells
        assert lcom4 == NULL_DISPLAY

    def test_dam_and_cam_are_not_shown(self, messy):
        report, cfg = messy
        text = render_to_text(report, cfg)
        assert "DAM" not in text and "CAM" not in text

    def test_violating_functions_are_listed(self, messy):
        report, cfg = messy
        text = render_to_text(report, cfg)
        assert "classify_order" in text

    def test_clean_functions_are_not_listed(self, messy):
        """Tabloda yalnızca ihlaller olmalı; yüzlerce satır basılmamalı."""
        report, cfg = messy
        text = render_to_text(report, cfg)
        assert "is_premium" not in text

    def test_violation_count_is_reported(self, messy):
        report, cfg = messy
        assert "over threshold" in render_to_text(report, cfg)

    def test_empty_project_gives_guidance(self, tmp_path, config):
        report = scan_project(tmp_path, config)
        text = render_to_text(report, config)
        assert "No Python files found" in text

    def test_skipped_files_are_surfaced(self, tmp_path):
        (tmp_path / "bad.py").write_text("def f(\n", encoding="utf-8")
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        cfg = load_config(search_from=tmp_path)
        report = scan_project(tmp_path, cfg)
        text = render_to_text(report, cfg)
        assert "skipped" in text
        assert "bad.py" in text

    def test_partially_skipped_project_shows_both(self, tmp_path):
        (tmp_path / "good.py").write_text("class A:\n    pass\n", encoding="utf-8")
        (tmp_path / "bad.py").write_text("def f(\n", encoding="utf-8")
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        cfg = load_config(search_from=tmp_path)
        text = render_to_text(scan_project(tmp_path, cfg), cfg)
        assert "A" in text
        assert "bad.py" in text

    def test_clean_project_says_so(self, tmp_path):
        (tmp_path / "clean.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        cfg = load_config(search_from=tmp_path)
        report = scan_project(tmp_path, cfg)
        assert "Nothing over threshold" in render_to_text(report, cfg)


class TestPluralisation:
    """Yayınlanan bir araçta çoğul eki göze batar."""

    def test_singular_counts(self, tmp_path, config):
        (tmp_path / "one.py").write_text("x = 1\n", encoding="utf-8")
        text = render_to_text(scan_project(tmp_path, config), config)
        assert "1 module," in text
        assert "1 modules" not in text

    def test_plural_counts(self, tmp_path, config):
        for name in ("a.py", "b.py"):
            (tmp_path / name).write_text("x = 1\n", encoding="utf-8")
        assert "2 modules," in render_to_text(scan_project(tmp_path, config), config)

    def test_class_plural_is_not_classs(self, tmp_path, config):
        (tmp_path / "m.py").write_text("class A:\n    pass\n", encoding="utf-8")
        text = render_to_text(scan_project(tmp_path, config), config)
        assert "1 class," in text
        assert "classs" not in text


LAYERED = Path(__file__).resolve().parent.parent / "examples" / "layered_project"


@pytest.fixture(scope="module")
def layered():
    cfg = load_config(search_from=LAYERED)
    return scan_project(LAYERED, cfg), cfg


@pytest.fixture(scope="module")
def layered_no_arch():
    cfg = load_config(search_from=LAYERED)
    return scan_project(LAYERED, cfg, no_arch=True), cfg


def render_wide(report, config) -> str:
    console = Console(width=140, no_color=True, record=True)
    render_report(report, config, console)
    return console.export_text()


class TestArchitectureColumns:
    def test_layer_column_is_present(self, layered):
        text = render_wide(*layered)
        assert "Layer" in text
        assert "application" in text and "domain" in text

    def test_smell_labels_are_shown(self, layered):
        text = render_wide(*layered)
        assert "god" in text and "data" in text and "envy" in text

    def test_module_table_is_present(self, layered):
        text = render_wide(*layered)
        assert "Modules" in text
        assert "Ca" in text and "Ce" in text

    def test_violation_summary_line(self, layered):
        assert "6 architecture violation(s)" in render_wide(*layered)

    def test_unknown_layer_is_not_invented(self, layered):
        """`shared/` beyan dışı; katman uydurulmaz."""
        report, _ = layered
        registry = next(c for c in report.iter_classes() if c.name == "Registry")
        assert registry.layer is None

    def test_shared_prefix_is_trimmed(self, layered):
        text = render_wide(*layered)
        assert "under `src`" in text
        assert "src.services.order_service:OrderService" not in text
        assert "services.order_service:OrderService" in text


class TestDataClassFootnote:
    """Etiketin varlık sebebi LCOM4'ü bağlama oturtmak."""

    def test_customer_is_labelled(self, layered):
        report, _ = layered
        customer = next(c for c in report.iter_classes() if c.name == "Customer")
        assert [s["label"] for s in customer.smells] == ["data_class"]

    def test_its_lcom4_is_still_four(self, layered):
        """Sayı değişmez; yorumu değişir."""
        report, _ = layered
        assert next(c for c in report.iter_classes() if c.name == "Customer").lcom4 == 4

    def test_footnote_explains_the_reading(self, layered):
        text = render_wide(*layered)
        assert "data_class marks a data holder" in text
        assert "high LCOM4 there is expected" in text


class TestGodClassFootnote:
    """`god_class` kesin hüküm değil (yol haritası A8, A7 sonucu)."""

    def test_footnote_softens_the_label(self, layered):
        text = render_wide(*layered)
        assert "god_class marks a class that is large and possibly unfocused" in text
        assert "take a closer look" in text

    def test_no_footnote_without_the_smell(self, tmp_path):
        (tmp_path / "small.py").write_text("class A:\n    def f(self):\n        return 1\n")
        cfg = load_config(search_from=tmp_path)
        assert "god_class marks" not in render_wide(scan_project(tmp_path, cfg), cfg)


class TestLayerAwareThresholds:
    """Aynı DCC değeri farklı katmanda farklı işaretlenir."""

    def test_same_class_flagged_differently_by_layer(self, tmp_path):
        source = tmp_path / "src" / "domain"
        source.mkdir(parents=True)
        (source / "model.py").write_text(
            "from src.domain.other import A, B, C\n\n\n"
            "class Thing:\n    def use(self):\n        return (A(), B(), C())\n",
            encoding="utf-8",
        )
        (source / "other.py").write_text(
            "class A: pass\n\n\nclass B: pass\n\n\nclass C: pass\n", encoding="utf-8"
        )

        strict = tmp_path / "strict.yaml"
        strict.write_text(
            "scan:\n  include: ['src/']\n"
            "arch:\n  layers:\n    domain: ['src/domain/']\n"
            "thresholds:\n  by_layer:\n    domain: {dcc: {warn: 2}}\n",
            encoding="utf-8",
        )
        loose = tmp_path / "loose.yaml"
        loose.write_text(
            "scan:\n  include: ['src/']\n"
            "arch:\n  layers:\n    application: ['src/domain/']\n"
            "thresholds:\n  by_layer:\n    application: {dcc: {warn: 12}}\n",
            encoding="utf-8",
        )

        strict_report = scan_project(tmp_path, load_config(strict))
        loose_report = scan_project(tmp_path, load_config(loose))
        thing_strict = next(c for c in strict_report.iter_classes() if c.name == "Thing")
        thing_loose = next(c for c in loose_report.iter_classes() if c.name == "Thing")

        assert thing_strict.dcc == thing_loose.dcc == 3
        assert class_violations(thing_strict, load_config(strict)) != {}
        assert class_violations(thing_loose, load_config(loose)) == {}


class TestNoArchIsV1:
    """`--no-arch` v1 davranışını aynen korumalı."""

    def test_no_layer_column(self, layered_no_arch):
        assert "Layer" not in render_wide(*layered_no_arch)

    def test_no_smells_column(self, layered_no_arch):
        assert "Smells" not in render_wide(*layered_no_arch)

    def test_no_module_table(self, layered_no_arch):
        assert "Modules" not in render_wide(*layered_no_arch)

    def test_no_violation_summary(self, layered_no_arch):
        assert "architecture violation" not in render_wide(*layered_no_arch)

    def test_module_names_are_not_trimmed(self, layered_no_arch):
        """v1 kırpma yapmıyordu; biçim de korunur."""
        text = render_wide(*layered_no_arch)
        assert "src.services.order_service:OrderService" in text
        assert "under `src`" not in text

    def test_metric_values_are_identical(self, layered, layered_no_arch):
        """Asıl garanti: mimari analizi metrikleri değiştirmez."""
        with_arch, _ = layered
        without, _ = layered_no_arch
        a = {c.qualified_name: (c.nom, c.wmc, c.lcom4, c.dcc) for c in with_arch.iter_classes()}
        b = {c.qualified_name: (c.nom, c.wmc, c.lcom4, c.dcc) for c in without.iter_classes()}
        assert a == b

    def test_layer_information_is_absent(self, layered_no_arch):
        report, _ = layered_no_arch
        assert report.violations == []
        assert report.arch_enabled is False
        assert all(cls.layer is None for cls in report.iter_classes())

    def test_smells_are_still_computed(self, layered_no_arch):
        """`--no-arch` katman analizini kapatır, yorumlama katmanını değil.

        `god_class` ve `data_class` katmandan bağımsızdır; kullanıcının onları
        kaybetmesi için bir sebep yok.
        """
        report, _ = layered_no_arch
        labels = {s["label"] for s in report.iter_smells()}
        assert "god_class" in labels
        assert "data_class" in labels

    def test_layer_misfit_still_needs_layers(self, layered_no_arch):
        report, _ = layered_no_arch
        assert not any(s["label"] == "layer_misfit" for s in report.iter_smells())

    def test_public_interface_survives(self, layered_no_arch):
        """Goodhart koruması bu kümeye bağlı; `--no-arch` onu kaybettirmemeli."""
        report, _ = layered_no_arch
        assert all(cls.public_interface for cls in report.iter_classes())

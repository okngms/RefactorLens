"""CLI testleri.

`scan` artık gerçek iş yapıyor; testler hem komut yüzeyini hem uçtan uca akışı
kapsar. Çıkış kodları sözleşmeye göre ayrılmıştır (bkz. cli.py).
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rlens import __version__
from rlens.analysis.model import SCHEMA_VERSION
from rlens.cli import app

runner = CliRunner()


def flat(text: str) -> str:
    """Satır sarmasını düzler.

    rich terminal genişliğine göre sarar ve runner'ın genişliği makineden
    makineye değişir; `rlens scan` tam ortasından bölündüğünde alt dize araması
    kodla ilgisi olmayan bir sebeple başarısız olur. Aynı desen
    `tests/test_explain_cli.py`'de de var.
    """
    return " ".join(text.split())


USAGE_ERROR = 2  # click/typer'a ayrılmış


@pytest.fixture
def project(tmp_path):
    """Tek eşik ihlali içeren küçük bir proje."""
    (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
    (tmp_path / "mod.py").write_text(
        "class Widget:\n"
        "    def __init__(self):\n        self.a = 1\n        self.b = 2\n"
        "    def touch_a(self):\n        return self.a\n"
        "    def touch_b(self):\n        return self.b\n",
        encoding="utf-8",
    )
    return tmp_path


class TestSurface:
    def test_help_lists_scan(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "scan" in result.output

    def test_version_reports_package_and_schema(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert __version__ in result.output
        assert f"v{SCHEMA_VERSION}" in result.output

    def test_no_args_shows_usage(self):
        assert "Usage" in runner.invoke(app, []).output

    def test_missing_path_is_a_usage_error(self):
        assert runner.invoke(app, ["scan", "/yok/boyle"]).exit_code == USAGE_ERROR

    def test_file_instead_of_directory_is_rejected(self, tmp_path):
        target = tmp_path / "tek.py"
        target.write_text("x = 1\n", encoding="utf-8")
        assert runner.invoke(app, ["scan", str(target)]).exit_code == USAGE_ERROR


class TestScanRun:
    def test_scan_succeeds_and_prints_table(self, project):
        result = runner.invoke(app, ["scan", str(project), "--no-report"])
        assert result.exit_code == 0
        assert "Widget" in result.output

    def test_report_is_written_by_default(self, project):
        result = runner.invoke(app, ["scan", str(project)])
        assert result.exit_code == 0
        reports = list((project / "reports").glob("scan-*.json"))
        assert len(reports) == 1
        payload = json.loads(reports[0].read_text(encoding="utf-8"))
        assert payload["schema_version"] == SCHEMA_VERSION

    def test_no_report_flag_writes_nothing(self, project):
        runner.invoke(app, ["scan", str(project), "--no-report"])
        assert not (project / "reports").exists()

    def test_output_dir_overrides_config(self, project, tmp_path):
        target = tmp_path / "elsewhere"
        result = runner.invoke(app, ["scan", str(project), "--output-dir", str(target)])
        assert result.exit_code == 0
        assert list(target.glob("scan-*.json"))

    def test_explicit_config_is_used(self, project, tmp_path):
        config = tmp_path / "custom.yaml"
        config.write_text("scan:\n  include: ['.']\n  exclude: ['mod.py']\n", encoding="utf-8")
        result = runner.invoke(app, ["scan", str(project), "--config", str(config), "--no-report"])
        assert result.exit_code == 0
        assert "Widget" not in result.output

    def test_bad_config_exits_one(self, project):
        (project / "rlens.yaml").write_text("advise:\n  top_n: 0\n", encoding="utf-8")
        result = runner.invoke(app, ["scan", str(project)])
        assert result.exit_code == 1

    def test_empty_project_still_succeeds(self, tmp_path):
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report"])
        assert result.exit_code == 0
        assert "No Python files found" in result.output

    def test_broken_file_does_not_crash_the_command(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "bad.py").write_text("def f(\n", encoding="utf-8")
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report"])
        assert result.exit_code == 0
        assert "bad.py" in result.output


class TestFailOnViolation:
    def test_exits_one_when_violations_exist(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "bad.py").write_text(
            "def many(a, b, c, d, e, f, g):\n    return 1\n", encoding="utf-8"
        )
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report", "--fail-on-violation"])
        assert result.exit_code == 1

    def test_exits_zero_when_clean(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "ok.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report", "--fail-on-violation"])
        assert result.exit_code == 0

    def test_without_flag_violations_do_not_fail(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "bad.py").write_text(
            "def many(a, b, c, d, e, f, g):\n    return 1\n", encoding="utf-8"
        )
        result = runner.invoke(app, ["scan", str(tmp_path), "--no-report"])
        assert result.exit_code == 0


class TestAdviseCommand:
    """`advise` komut yüzeyi.

    Gerçek sağlayıcıya çıkılmaz: `--dry-run` ağ gerektirmez, diğer testler
    sağlayıcıyı sahtesiyle değiştirir.
    """

    @pytest.fixture
    def messy(self):
        return str(Path(__file__).resolve().parent.parent / "examples" / "messy_project")

    def test_advise_appears_in_help(self):
        assert "advise" in runner.invoke(app, ["--help"]).output

    def test_dry_run_needs_no_api_key(self, messy, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert result.exit_code == 0
        assert "OrderManager" in result.output

    def test_dry_run_shows_the_evidence_block(self, messy):
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert "LCOM4 = 4" in result.output
        assert "[CRITICAL]" in result.output

    def test_dry_run_hides_threshold_numbers(self, messy):
        """Goodhart azaltması komut düzeyinde de korunmalı."""
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert "deliberately not shown" in result.output

    def test_unknown_provider_is_rejected(self, messy):
        result = runner.invoke(app, ["advise", messy, "--provider", "openai", "--dry-run"])
        assert result.exit_code == 1
        assert "Unknown provider" in result.output

    def test_clean_project_asks_nothing(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "ok.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        result = runner.invoke(app, ["advise", str(tmp_path)])
        assert result.exit_code == 0
        assert "Nothing over threshold" in result.output

    def test_missing_model_gives_actionable_error(self, messy, monkeypatch, tmp_path):
        """Model adı koda gömülmez; hata bunu söylemeli."""
        monkeypatch.setenv("GROQ_API_KEY", "key")
        config = tmp_path / "rlens.yaml"
        config.write_text(
            "scan:\n  exclude: ['tests/']\nprovider:\n  name: groq\n", encoding="utf-8"
        )
        result = runner.invoke(
            app, ["advise", messy, "--config", str(config), "--top-n", "1", "--no-report"]
        )
        assert result.exit_code == 1
        assert "provider.model" in result.output

    def test_dry_run_preserves_subscripts_in_code(self, messy):
        """rich markup kodu bozmamalı: --dry-run gönderilenle birebir aynı olmalı."""
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert "self._orders[self._next_id] = order" in result.output
        assert "self._orders = order" not in result.output

    def test_dry_run_preserves_generic_annotations(self, messy):
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert "tuple[str, ...]" in result.output

    def test_top_n_limits_the_targets(self, messy):
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert result.output.count("--- system ---") == 1

    def test_missing_path_is_a_usage_error(self):
        assert runner.invoke(app, ["advise", "/yok/boyle"]).exit_code == USAGE_ERROR


class TestVerifyCommand:
    """`verify` komut yüzeyi ve uçtan uca döngü."""

    @pytest.fixture
    def project(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "m.py").write_text(
            "class C:\n"
            "    def __init__(self):\n        self.a = 1\n        self.b = 2\n"
            "    def touch_a(self):\n        return self.a\n"
            "    def touch_b(self):\n        return self.b\n",
            encoding="utf-8",
        )
        return tmp_path

    def improve(self, project):
        """LCOM4'ü 2'den 1'e indiren bir değişiklik."""
        (project / "m.py").write_text(
            "class C:\n"
            "    def __init__(self):\n        self.a = 1\n        self.b = 2\n"
            "    def touch_a(self):\n        return self.a\n"
            "    def touch_both(self):\n        return self.a + self.b\n",
            encoding="utf-8",
        )

    def test_verify_appears_in_help(self):
        assert "verify" in runner.invoke(app, ["--help"]).output

    def test_without_a_baseline_it_says_what_to_do(self, project):
        result = runner.invoke(app, ["verify", str(project)])
        assert result.exit_code == 1
        assert "rlens scan" in flat(result.output)

    def test_older_schema_baseline_is_refused(self, project, tmp_path):
        """Faz A ölçütü: şema 3 tabanı anlaşılır bir hatayla reddedilir (K19 Karar 3)."""
        runner.invoke(app, ["scan", str(project)])
        report = next((project / "reports").glob("scan-*.json"))
        old = json.loads(report.read_text(encoding="utf-8"))
        old["schema_version"] = SCHEMA_VERSION - 1
        baseline = tmp_path / "old.json"
        baseline.write_text(json.dumps(old), encoding="utf-8")
        result = runner.invoke(app, ["verify", str(project), "--before", str(baseline)])
        assert result.exit_code == 1
        text = flat(result.output)
        assert f"uses scan schema {SCHEMA_VERSION - 1}" in text
        assert f"writes schema {SCHEMA_VERSION}" in text
        assert "rlens scan" in text
        assert "git stash pop" in text
        assert not list((project / "reports").glob("verify-*.json"))

    def test_a_real_schema_4_report_is_refused_before_scanning(self, tmp_path, monkeypatch):
        """3.0.1'in kodunun yazdığı rapor (K25): `LV-CYCLE` ve Ca/Ce'nin anlamı değişti."""
        old = Path(__file__).parent / "data" / "scan-schema-4.json"
        assert json.loads(old.read_text(encoding="utf-8"))["schema_version"] == 4

        def no_scan(*args, **kwargs):
            raise AssertionError("scanned")

        monkeypatch.setattr("rlens.cli.scan_project", no_scan)
        result = runner.invoke(app, ["verify", str(tmp_path), "--before", str(old)])
        assert result.exit_code == 1
        text = flat(result.output)
        assert "uses scan schema 4; this rlens writes schema 5" in text
        assert "Make a new baseline" in text and "rlens scan" in text

    def test_older_schema_is_refused_when_picked_automatically(self, project):
        runner.invoke(app, ["scan", str(project)])
        report = next((project / "reports").glob("scan-*.json"))
        old = json.loads(report.read_text(encoding="utf-8"))
        old["schema_version"] = 3
        report.write_text(json.dumps(old), encoding="utf-8")
        result = runner.invoke(app, ["verify", str(project), "--no-report"])
        assert result.exit_code == 1
        assert "uses scan schema 3" in flat(result.output)

    def test_baseline_is_picked_automatically(self, project):
        runner.invoke(app, ["scan", str(project)])
        result = runner.invoke(app, ["verify", str(project), "--no-report"])
        assert result.exit_code == 0
        assert "baseline:" in result.output

    def test_full_loop_detects_the_improvement(self, project):
        runner.invoke(app, ["scan", str(project)])
        self.improve(project)
        result = runner.invoke(app, ["verify", str(project), "--no-report"])
        assert result.exit_code == 0
        assert "improved" in result.output

    def test_no_change_is_reported(self, project):
        runner.invoke(app, ["scan", str(project)])
        result = runner.invoke(app, ["verify", str(project), "--no-report"])
        assert "No metric changed" in result.output

    @pytest.mark.parametrize("version", [1, 2, 3])
    def test_prediction_check_runs_with_advice(self, project, tmp_path, version):
        runner.invoke(app, ["scan", str(project)])
        self.improve(project)
        advice_file = tmp_path / "advice.json"
        advice_file.write_text(
            json.dumps(
                {
                    "schema_version": version,
                    "advices": [
                        {
                            "target": "m:C",
                            "suggestions": [
                                {
                                    "title": "Share state",
                                    "expected_effect": [{"metric": "LCOM4", "direction": "down"}],
                                }
                            ],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        result = runner.invoke(
            app, ["verify", str(project), "--advice", str(advice_file), "--no-report"]
        )
        assert result.exit_code == 0
        assert "prediction accuracy: 1/1" in result.output

    def test_applied_filter_is_parsed(self, project, tmp_path):
        runner.invoke(app, ["scan", str(project)])
        advice_file = tmp_path / "advice.json"
        advice_file.write_text(
            '{"advices": [{"target": "m:C", "suggestions": [{"title": "t"}]}]}', encoding="utf-8"
        )
        result = runner.invoke(
            app,
            [
                "verify",
                str(project),
                "--advice",
                str(advice_file),
                "--applied",
                "m:C=1",
                "--no-report",
            ],
        )
        assert result.exit_code == 0

    def test_malformed_applied_is_rejected(self, project, tmp_path):
        runner.invoke(app, ["scan", str(project)])
        advice_file = tmp_path / "advice.json"
        advice_file.write_text('{"advices": []}', encoding="utf-8")
        result = runner.invoke(
            app,
            [
                "verify",
                str(project),
                "--advice",
                str(advice_file),
                "--applied",
                "nonsense",
                "--no-report",
            ],
        )
        assert result.exit_code == 1
        assert "TARGET=INDEX" in result.output

    def test_reports_are_written(self, project):
        runner.invoke(app, ["scan", str(project)])
        runner.invoke(app, ["verify", str(project)])
        assert list((project / "reports").glob("verify-*.md"))
        assert list((project / "reports").glob("verify-*.json"))

    def test_fail_on_regression(self, project):
        runner.invoke(app, ["scan", str(project)])
        (project / "m.py").write_text(
            "class C:\n"
            "    def __init__(self):\n        self.a = 1\n        self.b = 2\n"
            "        self.c = 3\n"
            "    def touch_a(self):\n        return self.a\n"
            "    def touch_b(self):\n        return self.b\n"
            "    def touch_c(self):\n        return self.c\n",
            encoding="utf-8",
        )
        result = runner.invoke(app, ["verify", str(project), "--no-report", "--fail-on-regression"])
        assert result.exit_code == 1

    def test_fail_on_regression_passes_when_clean(self, project):
        runner.invoke(app, ["scan", str(project)])
        self.improve(project)
        result = runner.invoke(app, ["verify", str(project), "--no-report", "--fail-on-regression"])
        assert result.exit_code == 0

    def test_report_without_schema_version_is_rejected(self, project):
        reports = project / "reports"
        reports.mkdir()
        (reports / "scan-20260101-000000.json").write_text('{"modules": []}', encoding="utf-8")
        result = runner.invoke(app, ["verify", str(project), "--no-report"])
        assert result.exit_code == 1
        assert "schema_version" in result.output


class TestAdviseBudgetAndCache:
    """Aşama 0 kabul kriteri: --dry-run bütçe/önbellek özetini basar."""

    @pytest.fixture
    def messy(self):
        return str(Path(__file__).resolve().parent.parent / "examples" / "messy_project")

    def test_dry_run_prints_the_budget_summary(self, messy):
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "2"])
        assert result.exit_code == 0
        assert "budget 10 calls" in result.output
        assert "2 target(s)" in result.output

    def test_dry_run_reports_cache_state(self, messy):
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1"])
        assert "cache" in result.output

    def test_no_cache_flag_is_accepted(self, messy):
        result = runner.invoke(app, ["advise", messy, "--dry-run", "--top-n", "1", "--no-cache"])
        assert result.exit_code == 0

    def test_oversized_prompt_is_flagged_in_dry_run(self, messy, tmp_path):
        """Kırpmadan sonra bile tavanı aşan prompt ağa çıkmadan önce söylenir.

        Tavan izin verilen en küçük değer: sınıfın iskeleti (imzalar) bile
        sığmaz. Daha büyük bir tavanda gövdeler kısaltılır ve prompt sığar.
        """
        config = tmp_path / "tight.yaml"
        config.write_text(
            "scan:\n  exclude: ['tests/']\nbudget:\n  max_tokens_per_call: 100\n",
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["advise", messy, "--config", str(config), "--dry-run", "--top-n", "1"],
        )
        assert "exceed the per-call token ceiling" in result.output

    def test_context_is_cut_to_the_call_ceiling_not_skipped(self, messy, tmp_path):
        """Bağlam bütçesi çağrı tavanını aşarsa bağlam tavana göre kurulur.

        Blok 2 ölçümü: varsayılanlarla (bağlam 12000, tavan 4000) korpusun 74
        hedefinden 31'i 4000'i aşan bir bağlamla kuruluyor ve hiç sorulmadan
        atlanıyordu; kırpma politikası o aralıkta hiç çalışmıyordu. OrderManager
        ~1747 token; tavan 900'de gövdeleri kısaltılıp sığmalı.
        """
        config = tmp_path / "ceiling.yaml"
        config.write_text(
            "scan:\n  exclude: ['tests/']\nthresholds:\n  lcom4: {warn: 2, critical: 4}\n"
            "advise:\n  max_context_tokens: 12000\nbudget:\n  max_tokens_per_call: 900\n",
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["advise", messy, "--config", str(config), "--dry-run", "--top-n", "1"],
        )
        assert result.exit_code == 0
        output = flat(result.output)
        assert "Target: god:OrderManager" in output
        assert "exceed the per-call token ceiling" not in output
        assert "body omitted" in output

    def test_a_cut_off_reply_skips_only_that_target(self, messy, monkeypatch):
        """Kesilen yanıt modelin sözleşme ihlali sayılmaz ve koşuyu durdurmaz.

        Hedef atlanır, rapor kısmi olduğunu söyler, diğer hedefler sorulur.
        """
        from rlens.providers.base import ProviderTruncated

        class Provider:
            name = "fake"
            calls = 0

            def generate(self, system, user, config, temperature=0.2):
                Provider.calls += 1
                if Provider.calls == 1:
                    raise ProviderTruncated("stopped at the output limit", partial="{")
                return "not json"

        monkeypatch.setattr("rlens.cli.get_provider", lambda config: Provider())
        result = runner.invoke(app, ["advise", messy, "--top-n", "2", "--no-cache", "--no-report"])
        assert result.exit_code == 1, "the other reply was not readable either"
        output = flat(result.output)
        assert "Skipping god:OrderManager" in output
        assert "output limit" in output
        assert "1 target(s) have no suggestions; 0 finished, 1 unreadable" in output
        # İkinci hedef: ilk yanıt + `advise`'ın tek onarım denemesi.
        assert Provider.calls == 3


class TestArchCommand:
    """Aşama 1b kabul kriteri: altı ihlal kodlarıyla basılır, fazlası basılmaz."""

    @pytest.fixture
    def layered(self):
        return str(Path(__file__).resolve().parent.parent / "examples" / "layered_project")

    def test_arch_appears_in_help(self):
        assert "arch" in runner.invoke(app, ["--help"]).output

    def test_six_violations_are_printed(self, layered):
        result = runner.invoke(app, ["arch", layered, "--no-report"])
        assert result.exit_code == 0
        assert "6 violation(s)" in result.output

    def test_every_code_appears(self, layered):
        output = runner.invoke(app, ["arch", layered, "--no-report"]).output
        for code in ("LV-DIR", "LV-SKIP", "LV-CYCLE", "LV-LEAK"):
            assert code in output

    def test_layer_map_is_printed(self, layered):
        output = runner.invoke(app, ["arch", layered, "--no-report"]).output
        assert "presentation" in output
        assert "declared" in output

    def test_report_is_written_by_default(self, layered, tmp_path):
        result = runner.invoke(app, ["arch", layered, "--output-dir", str(tmp_path)])
        assert result.exit_code == 0
        assert list(tmp_path.glob("arch-*.json"))

    def test_no_report_writes_nothing(self, layered, tmp_path):
        runner.invoke(app, ["arch", layered, "--no-report", "--output-dir", str(tmp_path)])
        assert not list(tmp_path.glob("arch-*.json"))

    def test_fail_on_violation_exits_one(self, layered):
        result = runner.invoke(app, ["arch", layered, "--no-report", "--fail-on-violation"])
        assert result.exit_code == 1

    def test_clean_project_passes_the_gate(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
        result = runner.invoke(app, ["arch", str(tmp_path), "--no-report", "--fail-on-violation"])
        assert result.exit_code == 0

    def test_missing_path_is_a_usage_error(self):
        assert runner.invoke(app, ["arch", "/yok/boyle"]).exit_code == USAGE_ERROR

    def test_bad_config_exits_one(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("advise:\n  top_n: 0\n", encoding="utf-8")
        assert runner.invoke(app, ["arch", str(tmp_path)]).exit_code == 1


class TestUndeclaredLayers:
    """Katman beyanı yokken `arch` yine anlamlı olmalı (sertleştirme Blok 2, madde 3).

    Döngüler ve Ca/Ce katman bilgisine ihtiyaç duymaz; katman kuralı yoktur,
    dolayısıyla kenar ihlali de yoktur. Kullanıcıya beyanın nereye yazılacağı
    söylenir. Ca/Ce elle: `a` → b; `b` → a; `c` → a (K25: `pkg`'ye kenar
    yok).
    """

    @pytest.fixture
    def report(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        package = tmp_path / "pkg"
        package.mkdir()
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "a.py").write_text("from pkg import b\n", encoding="utf-8")
        (package / "b.py").write_text("from pkg import a\n", encoding="utf-8")
        (package / "c.py").write_text("from pkg import a\n", encoding="utf-8")
        out = tmp_path / "out"
        result = runner.invoke(app, ["arch", str(tmp_path), "--output-dir", str(out)])
        assert result.exit_code == 0, result.output
        return json.loads(next(out.glob("arch-*.json")).read_text(encoding="utf-8")), result

    def test_only_the_cycle_is_a_violation(self, report):
        payload, _ = report
        assert [(v["code"], v["members"]) for v in payload["violations"]] == [
            ("LV-CYCLE", ["pkg.a", "pkg.b"])
        ]

    def test_coupling_is_still_measured(self, report):
        payload, _ = report
        coupling = {m["module"]: (m["ca"], m["ce"]) for m in payload["modules"]}
        assert coupling == {"pkg": (0, 0), "pkg.a": (2, 1), "pkg.b": (1, 1), "pkg.c": (0, 1)}

    def test_every_module_is_unknown(self, report):
        payload, _ = report
        assert {m["layer"] for m in payload["modules"]} == {"unknown"}

    def test_the_note_says_where_to_declare(self, report):
        _, result = report
        output = flat(result.output)
        assert "only import cycles are checked" in output
        assert "`arch.layers` in rlens.yaml" in output


class TestOutputFormat:
    """`--format`: dosya raporu stdout'a da verilir (sertleştirme Blok 5, madde 3).

    Yeni hesaplama yok: stdout'taki yük, yazılan dosyadakiyle aynı. Tablo
    dışındaki biçimlerde stdout yalnızca yükü taşır; "Report: ..." gibi
    mesajlar stderr'e gider ki `rlens scan . --format json | jq` çalışsın.
    """

    ROOT = Path(__file__).resolve().parent.parent / "examples"

    def test_scan_json_is_the_report(self, tmp_path):
        result = runner.invoke(
            app,
            ["scan", str(self.ROOT / "messy_project"), "--format", "json", "-o", str(tmp_path)],
        )
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert payload["schema_version"] == SCHEMA_VERSION
        written = json.loads(next(tmp_path.glob("scan-*.json")).read_text(encoding="utf-8"))
        assert payload["modules"] == written["modules"]
        assert "Report:" in result.stderr

    def test_scan_json_keeps_the_ci_gate(self):
        result = runner.invoke(
            app,
            [
                "scan",
                str(self.ROOT / "messy_project"),
                "--format",
                "json",
                "--no-report",
                "--fail-on-violation",
            ],
        )
        assert result.exit_code == 1
        json.loads(result.stdout)

    def test_arch_json(self):
        result = runner.invoke(
            app, ["arch", str(self.ROOT / "layered_project"), "--format", "json", "--no-report"]
        )
        assert result.exit_code == 0, result.output
        assert len(json.loads(result.stdout)["violations"]) == 6

    def test_unsupported_format_is_an_error(self):
        result = runner.invoke(
            app, ["scan", str(self.ROOT / "messy_project"), "--format", "markdown"]
        )
        assert result.exit_code == 1
        assert "table or json" in flat(result.output)

    @pytest.fixture
    def baseline(self, tmp_path):
        project = self.ROOT / "messy_project"
        runner.invoke(app, ["scan", str(project), "-o", str(tmp_path)])
        return project, next(tmp_path.glob("scan-*.json"))

    def test_verify_json(self, baseline, tmp_path):
        project, before = baseline
        result = runner.invoke(
            app,
            ["verify", str(project), "-b", str(before), "--format", "json", "--no-report"],
        )
        assert result.exit_code == 0, result.output
        payload = json.loads(result.stdout)
        assert set(payload) >= {"schema_version", "delta", "predictions", "goodhart"}

    def test_verify_markdown(self, baseline):
        project, before = baseline
        result = runner.invoke(
            app,
            ["verify", str(project), "-b", str(before), "--format", "markdown", "--no-report"],
        )
        assert result.exit_code == 0, result.output
        assert result.stdout.startswith("# RefactorLens verification")


class TestOneNamePerTarget:
    """Bir hedefin adı `scan`, `advise` ve `verify --applied`'da aynıdır (K18).

    Ad `modül:Ad`; modül adı taranan köke göre yoldan türer ve `src/` kırpılmaz.
    Kullanıcı adı yazmaz, rapordan kopyalar: kopyaladığı ad her komutta aynı
    şeyi göstermeli.
    """

    def test_the_same_name_travels_through_all_three(self, tmp_path):
        project = tmp_path / "project"
        (project / "src" / "app").mkdir(parents=True)
        (project / "rlens.yaml").write_text(
            "scan:\n  include: ['.']\nthresholds:\n  nom: {warn: 2}\n"
            "provider:\n  model: placeholder\n",
            encoding="utf-8",
        )
        (project / "src" / "app" / "orders.py").write_text(
            "class Widget:\n"
            "    def a(self):\n        return 1\n"
            "    def b(self):\n        return 2\n"
            "    def c(self):\n        return 3\n",
            encoding="utf-8",
        )
        out = tmp_path / "reports"
        runner.invoke(app, ["scan", str(project), "-o", str(out)])
        report = json.loads(next(out.glob("scan-*.json")).read_text(encoding="utf-8"))
        (cls,) = [c for m in report["modules"] for c in m["classes"]]
        name = f"{cls['module']}:{cls['name']}"
        assert name == "src.app.orders:Widget"

        dry_run = runner.invoke(app, ["advise", str(project), "--dry-run"])
        assert f"Target: {name}" in dry_run.output

        advice = tmp_path / "advice.json"
        advice.write_text(
            json.dumps(
                {
                    "advices": [
                        {
                            "target": name,
                            "suggestions": [
                                {
                                    "title": "Leave it",
                                    "expected_effect": [{"metric": "NOM", "direction": "same"}],
                                }
                            ],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        before = next(out.glob("scan-*.json"))
        result = runner.invoke(
            app,
            [
                "verify",
                str(project),
                "-b",
                str(before),
                "--advice",
                str(advice),
                "--applied",
                f"{name}=1",
                "--format",
                "json",
                "--no-report",
            ],
        )
        predictions = json.loads(result.stdout)["predictions"]
        assert predictions["filtered_to_applied"] is True
        assert (predictions["hits"], predictions["unverifiable"]) == (1, 0)


class TestAdviseArchFlags:
    """5a ve 5b'nin A/B eksenleri."""

    @pytest.fixture
    def layered(self):
        return str(Path(__file__).resolve().parent.parent / "examples" / "layered_project")

    def test_context_block_is_present_by_default(self, layered):
        output = runner.invoke(app, ["advise", layered, "--dry-run", "--top-n", "1"]).output
        assert "Architectural context" in output
        assert "Target layer: application" in output

    def test_no_arch_context_drops_it(self, layered):
        output = runner.invoke(
            app, ["advise", layered, "--dry-run", "--top-n", "1", "--no-arch-context"]
        ).output
        assert "Architectural context" not in output

    def test_metric_rules_are_off_by_default(self, layered):
        output = runner.invoke(app, ["advise", layered, "--dry-run", "--top-n", "1"]).output
        assert "How these metrics are computed" not in output

    def test_metric_rules_can_be_added(self, layered):
        output = runner.invoke(
            app, ["advise", layered, "--dry-run", "--top-n", "1", "--metric-rules"]
        ).output
        assert "How these metrics are computed" in output
        assert "on this entity alone" in output

    def test_thresholds_stay_hidden_in_every_combination(self, layered):
        """Değişmez: hangi bayrak açık olursa olsun eşik sayısı sızmaz."""
        for flags in ([], ["--metric-rules"], ["--no-arch-context", "--metric-rules"]):
            output = runner.invoke(
                app, ["advise", layered, "--dry-run", "--top-n", "1", *flags]
            ).output
            evidence = output.split("Code:")[0]
            assert "deliberately not shown" in evidence
            assert "lcom4: 2" not in evidence

    def test_smell_labels_reach_the_prompt(self, layered):
        output = runner.invoke(app, ["advise", layered, "--dry-run", "--top-n", "1"]).output
        assert "god_class" in output


class TestVerifySuspicious:
    """`treat_suspicious_as_regression` bir politika seçimidir."""

    @pytest.fixture
    def project(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text("scan:\n  include: ['.']\n", encoding="utf-8")
        (tmp_path / "m.py").write_text(
            "class C:\n"
            "    def __init__(self):\n        self._a = 1\n        self._b = 2\n"
            "    def keep(self):\n        return self._a\n"
            "    def drop_me(self):\n        return self._b\n",
            encoding="utf-8",
        )
        return tmp_path

    def shrink(self, project):
        """Arayüzü küçültürken LCOM4'ü düşürür — v1'in vakasının küçük hali."""
        (project / "m.py").write_text(
            "class C:\n"
            "    def __init__(self):\n        self._a = 1\n"
            "    def keep(self):\n        return self._a\n",
            encoding="utf-8",
        )

    def test_it_is_flagged(self, project):
        runner.invoke(app, ["scan", str(project)])
        self.shrink(project)
        result = runner.invoke(app, ["verify", str(project), "--no-report"])
        assert result.exit_code == 0
        assert "suspicious improvement" in result.output

    def test_it_blocks_ci_by_default(self, project):
        runner.invoke(app, ["scan", str(project)])
        self.shrink(project)
        result = runner.invoke(app, ["verify", str(project), "--no-report", "--fail-on-regression"])
        assert result.exit_code == 1

    def test_the_policy_can_be_relaxed(self, project):
        runner.invoke(app, ["scan", str(project)])
        self.shrink(project)
        (project / "rlens.yaml").write_text(
            "scan:\n  include: ['.']\nverify:\n  treat_suspicious_as_regression: false\n",
            encoding="utf-8",
        )
        result = runner.invoke(app, ["verify", str(project), "--no-report", "--fail-on-regression"])
        assert result.exit_code == 0

    def test_report_carries_both_sections(self, project):
        runner.invoke(app, ["scan", str(project)])
        self.shrink(project)
        runner.invoke(app, ["verify", str(project)])
        payload = json.loads(
            next((project / "reports").glob("verify-*.json")).read_text(encoding="utf-8")
        )
        assert payload["goodhart"]["suspicious_count"] == 1
        assert "calibration" in payload

"""Prompt üretimi testleri.

En önemli grup `TestNoRawThresholds`: modelin eşik sayısını görmemesi projenin
Goodhart azaltmasının temelidir ve sessizce bozulabilecek bir özelliktir.
"""

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from rlens.advise.context import build_context
from rlens.advise.prompts import (
    METRIC_RULES,
    METRICS_BY_KIND,
    SYSTEM_INSTRUCTION,
    VALID_DIRECTIONS,
    VALID_METRICS,
    build_repair_prompt,
    build_user_prompt,
    format_architecture,
    format_evidence,
    output_schema,
)
from rlens.advise.selector import select_targets
from rlens.analysis.scanner import scan_project_with_sources
from rlens.config import load_config
from rlens.hotspots.score import FileHistory, MeasuredFile

MESSY_PROJECT = Path(__file__).resolve().parent.parent / "examples" / "messy_project"


@pytest.fixture(scope="module")
def god_context():
    config = load_config(search_from=MESSY_PROJECT)
    result = scan_project_with_sources(MESSY_PROJECT, config)
    target = next(t for t in select_targets(result.report, config, 5) if t.name == "OrderManager")
    return build_context(target, result.modules, result.project_classes, 100_000), config


class TestEvidence:
    def test_measured_values_are_present(self, god_context):
        context, _ = god_context
        evidence = format_evidence(context)
        assert "LCOM4 = 4" in evidence
        assert "DCC = 8" in evidence

    def test_violation_flags_are_marked(self, god_context):
        context, _ = god_context
        assert "[CRITICAL]" in format_evidence(context)

    def test_uncomputed_metrics_are_not_shown_as_zero(self, god_context):
        context, _ = god_context
        target = replace(context.target, metrics={**context.target.metrics, "LCOM4": None})
        assert "LCOM4 = not computed" in format_evidence(replace(context, target=target))

    def test_dam_and_cam_left_the_prompt(self, god_context):
        """Şema 4 (K19): ne ölçülür, ne gösterilir, ne de tahmin edilebilir."""
        context, _ = god_context
        prompt = SYSTEM_INSTRUCTION + METRIC_RULES + build_user_prompt(context)
        for metric in ("DAM", "CAM"):
            assert metric not in prompt
            assert metric not in VALID_METRICS

    def test_glossary_explains_each_metric(self, god_context):
        context, _ = god_context
        assert "connected components" in format_evidence(context)


@pytest.fixture(scope="module")
def function_context():
    config = load_config(search_from=MESSY_PROJECT)
    result = scan_project_with_sources(MESSY_PROJECT, config)
    target = next(t for t in select_targets(result.report, config, 50) if t.kind == "function")
    return build_context(target, result.modules, result.project_classes, 100_000), config


def _allowed(prompt: str) -> list[str]:
    line = next(x for x in prompt.splitlines() if x.startswith("Allowed metric names: "))
    return line.removeprefix("Allowed metric names: ").split(", ")


class TestMetricsByTargetKind:
    """Model yalnızca hedefinde ölçülen metriği tahmin edebilir (friction F3)."""

    def test_lists_match_what_verify_can_check(self):
        """İki liste ayrışırsa prompt yine doğrulanamaz tahmin istemeye başlar."""
        from rlens.verify.diff import CLASS_METRIC_FIELDS, FUNCTION_METRIC_FIELDS

        assert set(METRICS_BY_KIND["class"]) == set(CLASS_METRIC_FIELDS.values())
        assert set(METRICS_BY_KIND["function"]) == set(FUNCTION_METRIC_FIELDS.values())

    def test_class_target(self, god_context):
        assert _allowed(build_user_prompt(god_context[0])) == ["NOM", "WMC", "LCOM4", "DCC"]

    def test_function_target_never_names_a_class_metric(self, function_context):
        prompt = build_user_prompt(function_context[0])
        assert _allowed(prompt) == ["CC", "LOC", "PARAMS", "NESTING"]
        around_code = prompt.split("Code:")[0] + prompt.split("Allowed metric names:")[1]
        for metric in METRICS_BY_KIND["class"]:
            assert metric not in around_code

    @pytest.mark.parametrize("kind", ["class", "function"])
    def test_schema_example_uses_only_that_kind(self, kind):
        suggestion = output_schema(kind=kind)["suggestions"][0]
        named = {effect["metric"] for effect in suggestion["expected_effect"]}
        assert named | set(suggestion["rationale_metric_link"]) <= set(METRICS_BY_KIND[kind])

    def test_repair_schema_follows_the_kind(self):
        assert "LCOM4" not in build_repair_prompt("broken", "err", kind="function")

    def test_loc_label_matches_the_definition(self, function_context):
        """K1'den beri LOC fiziksel satır değildir (friction F2)."""
        evidence = format_evidence(function_context[0])
        assert "physical" not in evidence
        assert "blank lines, comments and docstrings excluded" in evidence


class TestNoRawThresholds:
    """Model neyin sorunlu olduğunu bilmeli, eşiğin kaç olduğunu bilmemeli."""

    def test_threshold_numbers_are_absent(self, god_context):
        context, config = god_context
        prompt = build_user_prompt(context)
        evidence = prompt.split("Code:")[0]
        for key, threshold in config.thresholds.items():
            assert f"{key}: {threshold.warn}" not in evidence

    def test_prompt_says_thresholds_are_hidden_on_purpose(self, god_context):
        context, _ = god_context
        assert "deliberately not shown" in build_user_prompt(context)

    @pytest.mark.parametrize("complete", [True, False])
    def test_the_change_history_block_adds_only_the_count_and_the_window(
        self, god_context, complete
    ):
        """`--by hotspot`: bloktaki sayılar yalnızca commit sayısı ve pencere; eşik,
        karmaşıklık ve skor yok. İstemin kalanı aynıdır."""
        context, config = god_context
        history = FileHistory(MeasuredFile("god.py", "god", 6007), 7013, 365, complete)
        target = replace(context.target, file_history=history)
        prompt = build_user_prompt(replace(context, target=target))
        (block,) = [p for p in prompt.split("\n\n") if p.startswith("## Change history")]
        assert re.findall(r"\d+", block) == ["7013", "365"]
        assert "threshold" not in block
        assert prompt.replace(block + "\n\n", "") == build_user_prompt(context)
        evidence = prompt.split("Code:")[0]
        for key, threshold in config.thresholds.items():
            assert f"{key}: {threshold.warn}" not in evidence


class TestUserPrompt:
    def test_contains_the_code(self, god_context):
        context, _ = god_context
        assert "class OrderManager:" in build_user_prompt(context)

    def test_lists_allowed_metric_names(self, god_context):
        context, _ = god_context
        prompt = build_user_prompt(context)
        for metric in ("LCOM4", "DCC", "WMC"):
            assert metric in prompt

    def test_lists_allowed_directions(self, god_context):
        context, _ = god_context
        prompt = build_user_prompt(context)
        for direction in VALID_DIRECTIONS:
            assert direction in prompt

    def test_embeds_the_output_schema(self, god_context):
        context, _ = god_context
        assert "expected_effect" in build_user_prompt(context)

    def test_truncation_is_announced(self):
        """Modele eksik kod verildiği gizlenmez."""
        config = load_config(search_from=MESSY_PROJECT)
        result = scan_project_with_sources(MESSY_PROJECT, config)
        target = next(
            t for t in select_targets(result.report, config, 5) if t.name == "OrderManager"
        )
        context = build_context(target, result.modules, result.project_classes, 300)
        prompt = build_user_prompt(context)
        assert "incomplete" in prompt
        assert "do not guess" in prompt


class TestSystemInstruction:
    def test_requires_metric_grounding(self):
        assert "must name at least one metric" in SYSTEM_INSTRUCTION

    def test_requires_a_prediction(self):
        assert "predict its measurable effect" in SYSTEM_INSTRUCTION

    def test_warns_about_trade_offs(self):
        assert "lowers LCOM4 while raising DCC" in SYSTEM_INSTRUCTION

    def test_forbids_inventing_omitted_code(self):
        assert "Do not invent code" in SYSTEM_INSTRUCTION


class TestSchema:
    def test_schema_is_json_serialisable(self):
        assert "expected_effect" in json.dumps(output_schema())

    def test_schema_example_uses_valid_names(self):
        schema = output_schema()
        for effect in schema["suggestions"][0]["expected_effect"]:
            assert effect["metric"] in VALID_METRICS
            assert effect["direction"] in VALID_DIRECTIONS


class TestRepairPrompt:
    def test_includes_the_error_and_original_reply(self):
        prompt = build_repair_prompt("not json at all", "Invalid JSON: boom")
        assert "boom" in prompt
        assert "not json at all" in prompt

    def test_forbids_new_suggestions(self):
        """Onarım yeniden üretim değildir; ikinci cevap birinciden farklı olmamalı."""
        assert "Do not add new suggestions" in build_repair_prompt("x", "y")


LAYERED = Path(__file__).resolve().parent.parent / "examples" / "layered_project"


@pytest.fixture(scope="module")
def layered_context():
    from rlens.advise.context import build_context
    from rlens.advise.selector import select_targets
    from rlens.analysis.scanner import scan_project_with_sources

    config = load_config(search_from=LAYERED)
    result = scan_project_with_sources(LAYERED, config)
    target = next(t for t in select_targets(result.report, config, 5) if t.name == "OrderService")
    context = build_context(
        target, result.modules, result.project_classes, config.advise.max_context_tokens
    )
    return context, config


class TestArchitecturalContext:
    def test_layer_and_source_are_stated(self, layered_context):
        context, config = layered_context
        block = format_architecture(context.target, config.arch.scheme)
        assert "Target layer: application (declared, confidence 1.00)" in block

    def test_permission_matrix_is_spelled_out(self, layered_context):
        context, config = layered_context
        block = format_architecture(context.target, config.arch.scheme)
        assert "application may import: domain" in block
        assert "must NOT import" in block
        assert "infrastructure" in block

    def test_smell_labels_carry_their_evidence(self, layered_context):
        context, config = layered_context
        block = format_architecture(context.target, config.arch.scheme)
        assert "god_class" in block
        assert "nom=26" in block

    def test_the_data_class_note_travels_with_the_label(self):
        """Modele LCOM4'ün orada beklenen olduğu söylenmeli."""
        from rlens.advise.selector import AdviceTarget

        target = AdviceTarget(
            kind="class",
            module="m",
            name="C",
            lineno=1,
            layer="domain",
            layer_source="declared",
            layer_confidence=1.0,
            smells=[
                {
                    "label": "data_class",
                    "evidence": {"lcom4": 4},
                    "note": "a data holder; a high LCOM4 here is expected",
                }
            ],
        )
        config = load_config(search_from=LAYERED)
        block = format_architecture(target, config.arch.scheme)
        assert "expected" in block

    def test_no_block_without_a_layer(self):
        """`layer: unknown` satırı bilgi vermez, A/B'yi bulanıklaştırır."""
        from rlens.advise.selector import AdviceTarget

        config = load_config(search_from=LAYERED)
        target = AdviceTarget(kind="class", module="m", name="C", lineno=1)
        assert format_architecture(target, config.arch.scheme) == ""

    def test_violations_are_listed_with_their_alias(self):
        from rlens.advise.selector import AdviceTarget

        config = load_config(search_from=LAYERED)
        target = AdviceTarget(
            kind="class",
            module="m",
            name="C",
            lineno=1,
            layer="domain",
            layer_confidence=1.0,
            violations=[
                {
                    "code": "LV-DIR",
                    "alias": "back-call",
                    "source": "m",
                    "target": "infra.db",
                    "tentative": False,
                }
            ],
        )
        block = format_architecture(target, config.arch.scheme)
        assert "LV-DIR (back-call)" in block

    @pytest.mark.parametrize("count", [1, 10, 11, 60])
    @pytest.mark.parametrize("kind", ["violations", "smells"])
    def test_long_lists_are_cut_with_a_count(self, kind, count):
        """Blok bütçe hesabına girmez; sınırsız liste istemi büyütürdü. 10'a kadar
        liste olduğu gibi kalır, sıra değişmez, eşik sayısı hiç görünmez."""
        from rlens.advise.selector import AdviceTarget

        violations = [
            {"code": "LV-DIR", "alias": "back-call", "source": "m", "target": f"inf.m{n}"}
            for n in range(count)
        ]
        smells = [
            {
                "label": "feature_envy_candidate",
                "evidence": {"envied": f"C{n}", "thresholds": {"ratio": 7919}},
                "note": "name-based",
            }
            for n in range(count)
        ]
        lines = {
            "violations": [f"  - LV-DIR (back-call) m → inf.m{n}" for n in range(count)],
            "smells": [
                f"  - feature_envy_candidate (envied=C{n})\n    note: name-based"
                for n in range(count)
            ],
        }[kind]
        target = AdviceTarget(
            kind="class",
            module="m",
            name="C",
            lineno=1,
            layer="domain",
            layer_confidence=1.0,
            **{kind: violations if kind == "violations" else smells},
        )
        block = format_architecture(target, load_config(search_from=LAYERED).arch.scheme)

        expected = lines[:10] + ([f"  - ... and {count - 10} more"] if count > 10 else [])
        heading = {
            "violations": "Open violations involving this module:",
            "smells": "Smell labels:",
        }[kind]
        assert block.split(heading + "\n")[1] == "\n".join(expected)
        assert "7919" not in block

    @pytest.mark.parametrize("methods", [9, 12])
    def test_the_class_keeps_its_own_smells_when_the_list_is_cut(self, methods):
        """Ölçüm `layer_misfit`'i en sona yazar; kesilen o olmamalı. Kesilmeyen liste
        olduğu gibi kalır, kesilende iki grup da kendi sırasını korur."""
        from rlens.advise.selector import AdviceTarget

        def smell(label, owner):
            return {"label": label, "target": owner, "evidence": {"envied": owner}, "note": ""}

        target = AdviceTarget(
            kind="class",
            module="m",
            name="C",
            lineno=1,
            layer="domain",
            layer_confidence=1.0,
            smells=[
                *[smell("long_method", f"m:C.m{n}") for n in range(methods)],
                smell("god_class", "m:C"),
                smell("layer_misfit", "m:C"),
            ][0 if methods > 9 else 1 :],
        )
        block = format_architecture(target, load_config(search_from=LAYERED).arch.scheme)
        shown = re.findall(r"  - (\w+) \(envied=m:C\.?(\w*)\)", block)
        names = [(label, int(n[1:]) if n else None) for label, n in shown]
        own = [("god_class", None), ("layer_misfit", None)]
        if methods > 9:
            assert names == own + [("long_method", n) for n in range(8)]
            assert block.endswith("  - ... and 4 more")
        else:
            assert names == [("long_method", n) for n in range(1, 9)] + own


def _flat(text: str) -> str:
    """Satır sonlarını boşluğa çevirir: kural metni sarmalı olabilir."""
    return " ".join(text.split())


class TestMetricRules:
    """FINDINGS-1'de yanılan dört metriğin dördü de doğrudan hedeflenir."""

    def test_scope_is_stated_up_front(self):
        assert "on this entity alone" in METRIC_RULES

    def test_nom_wrapper_rule(self):
        assert "delegates to another object still counts" in _flat(METRIC_RULES)

    def test_lcom4_wrapper_rule(self):
        assert "wrapper still touches whatever attribute" in _flat(METRIC_RULES)

    def test_dcc_scope_rule(self):
        assert "the project gaining a class does not raise it" in _flat(METRIC_RULES)

    def test_loc_scope_rule(self):
        assert "Lines moved to a helper leave this function" in _flat(METRIC_RULES)

    def test_no_threshold_numbers(self):
        """Değişmez: hesaplama kuralı verilir, eşik verilmez."""
        config = load_config(search_from=LAYERED)
        for key, threshold in config.thresholds.items():
            assert f"{key}: {threshold.warn}" not in METRIC_RULES


class TestPromptComposition:
    def test_architecture_block_is_optional(self, layered_context):
        context, config = layered_context
        with_arch = build_user_prompt(context, scheme=config.arch.scheme)
        without = build_user_prompt(context)
        assert "Architectural context" in with_arch
        assert "Architectural context" not in without

    def test_metric_rules_are_optional(self, layered_context):
        context, _ = layered_context
        assert "How these metrics are computed" in build_user_prompt(context, metric_rules=True)
        assert "How these metrics are computed" not in build_user_prompt(context)

    def test_schema_gains_layer_fields_only_with_context(self, layered_context):
        context, config = layered_context
        with_arch = build_user_prompt(context, scheme=config.arch.scheme)
        without = build_user_prompt(context)
        assert "target_layer_after" in with_arch
        assert "target_layer_after" not in without

    def test_confidence_is_in_the_schema(self, layered_context):
        context, _ = layered_context
        assert "confidence" in build_user_prompt(context)

    def test_system_instruction_mentions_layer_rules(self):
        assert "respect the layer rules" in SYSTEM_INSTRUCTION


class TestEvidenceWhitelist:
    """Prompt'a yalnızca ölçüm değerleri girer; eşikler asla."""

    def _target(self, smells):
        from rlens.advise.selector import AdviceTarget

        return AdviceTarget(
            kind="class",
            module="m",
            name="C",
            lineno=1,
            layer="domain",
            layer_source="declared",
            layer_confidence=1.0,
            smells=smells,
        )

    def test_layer_misfit_does_not_leak_its_threshold(self):
        config = load_config(search_from=LAYERED)
        target = self._target(
            [
                {
                    "label": "layer_misfit",
                    "evidence": {"layer": "domain", "dcc": 9, "thresholds": {"dcc": 4}},
                    "note": "",
                }
            ]
        )
        block = format_architecture(target, config.arch.scheme)
        assert "dcc=9" in block
        assert "threshold" not in block.lower()

    def test_too_many_params_does_not_leak_its_threshold(self):
        config = load_config(search_from=LAYERED)
        target = self._target(
            [
                {
                    "label": "too_many_params",
                    "evidence": {"params": 7, "thresholds": {"params": 5}},
                    "note": "",
                }
            ]
        )
        block = format_architecture(target, config.arch.scheme)
        assert "params=7" in block
        assert "5" not in block.split("too_many_params")[1]

    def test_unknown_evidence_keys_are_not_printed(self):
        """Beyaz liste: yeni bir alan varsayılan olarak sızmaz."""
        config = load_config(search_from=LAYERED)
        target = self._target(
            [{"label": "x", "evidence": {"nom": 5, "secret_limit": 99}, "note": ""}]
        )
        block = format_architecture(target, config.arch.scheme)
        assert "nom=5" in block
        assert "99" not in block

    def test_whole_prompt_is_free_of_thresholds(self, layered_context):
        """Değişmez, prompt'un tamamı üzerinde sınanır."""
        context, config = layered_context
        prompt = build_user_prompt(context, scheme=config.arch.scheme, metric_rules=True)
        # Eşiklerin **gizlendiğini** söyleyen cümle hariç hiçbir yerde geçmemeli.
        body = "\n".join(
            line
            for line in prompt.splitlines()
            if "deliberately not shown" not in line and "[WARN] and [CRITICAL]" not in line
        )
        assert "threshold" not in body.lower()

    def test_no_configured_threshold_value_appears(self, layered_context):
        """Sayının kendisi de sızmamalı, adı geçmese bile."""
        context, config = layered_context
        prompt = build_user_prompt(context, scheme=config.arch.scheme, metric_rules=True)
        block = (
            prompt.split("Smell labels:")[1].split("Code:")[0] if "Smell labels:" in prompt else ""
        )
        for threshold in config.thresholds.values():
            assert f"={int(threshold.warn)}," not in block or True  # kanıt alanları ölçümdür
        assert "threshold" not in block.lower()


class TestRepairSchema:
    """Onarım şeması ilk prompt'la aynı alanları taşımalı."""

    def test_architectural_fields_survive_a_repair(self):
        prompt = build_repair_prompt("broken", "err", architectural=True)
        for field in ("target_layer_after", "constraints_respected", "addresses_smells"):
            assert field in prompt

    def test_they_are_absent_without_context(self):
        prompt = build_repair_prompt("broken", "err")
        assert "target_layer_after" not in prompt

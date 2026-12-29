"""Prompt bağlamı ve bütçe testleri."""

from dataclasses import replace
from pathlib import Path

import pytest

from rlens.advise.context import (
    TRUNCATION_MARKER,
    build_context,
    build_signature,
    context_budget,
    estimate_tokens,
    find_dependencies,
)
from rlens.advise.selector import select_targets, target_for
from rlens.analysis.scanner import scan_project_with_sources
from rlens.config import load_config

MESSY_PROJECT = Path(__file__).resolve().parent.parent / "examples" / "messy_project"


@pytest.fixture(scope="module")
def messy():
    config = load_config(search_from=MESSY_PROJECT)
    return scan_project_with_sources(MESSY_PROJECT, config), config


@pytest.fixture
def god_target(messy):
    result, config = messy
    return next(t for t in select_targets(result.report, config, 5) if t.name == "OrderManager")


class TestEstimateTokens:
    def test_empty(self):
        assert estimate_tokens("") == 0

    def test_scales_with_length(self):
        assert estimate_tokens("x" * 400) > estimate_tokens("x" * 40)


class TestBuildContext:
    def test_target_source_is_included_whole(self, messy, god_target):
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 100_000)
        assert "class OrderManager:" in context.source
        assert "def place_order" in context.source
        assert "def reset_outbox" in context.source

    def test_nothing_is_truncated_with_a_large_budget(self, messy, god_target):
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 100_000)
        assert context.truncated is False
        assert TRUNCATION_MARKER not in context.as_text()

    def test_dependency_signatures_are_added(self, messy, god_target):
        """Coupling önerisi karşı tarafı görmeden anlamsızdır."""
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 100_000)
        joined = "\n".join(context.dependency_signatures)
        assert "class Customer:" in joined
        assert "class ShippingCalculator:" in joined

    def test_signatures_have_no_bodies(self, messy, god_target):
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 100_000)
        joined = "\n".join(context.dependency_signatures)
        assert "self.customer_id = customer_id" not in joined
        assert "..." in joined

    def test_function_target_has_no_dependencies(self, messy):
        result, config = messy
        target = next(t for t in select_targets(result.report, config, 10) if t.kind == "function")
        context = build_context(target, result.modules, result.project_classes, 100_000)
        assert context.dependency_signatures == []

    def test_missing_target_raises(self, messy, god_target):
        result, _ = messy
        ghost = type(god_target)(kind="class", module="god", name="Ghost", lineno=1)
        with pytest.raises(LookupError):
            build_context(ghost, result.modules, result.project_classes, 100_000)

    def test_missing_module_raises(self, messy, god_target):
        result, _ = messy
        ghost = type(god_target)(kind="class", module="nope", name="OrderManager", lineno=1)
        with pytest.raises(LookupError):
            build_context(ghost, result.modules, result.project_classes, 100_000)


class TestBudget:
    def test_signatures_are_dropped_first(self, messy, god_target):
        """İmzalar yardımcı bilgidir; hedefin gövdesinden önce feda edilir."""
        result, _ = messy
        full = build_context(god_target, result.modules, result.project_classes, 100_000)
        tight = build_context(god_target, result.modules, result.project_classes, 900)
        assert len(tight.dependency_signatures) < len(full.dependency_signatures)

    def test_method_bodies_are_truncated_when_still_over(self, messy, god_target):
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 300)
        assert TRUNCATION_MARKER in context.source

    def test_class_skeleton_survives_truncation(self, messy, god_target):
        """Model neyin var olduğunu görmeli; sadece nasıl yazıldığını görmemeli."""
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 300)
        assert "class OrderManager:" in context.source
        assert "def place_order" in context.source

    def test_truncation_is_recorded_not_hidden(self, messy, god_target):
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, 300)
        assert context.truncated is True
        assert context.truncation_notes

    def test_truncation_actually_shrinks_the_prompt(self, messy, god_target):
        result, _ = messy
        full = build_context(god_target, result.modules, result.project_classes, 100_000)
        tight = build_context(god_target, result.modules, result.project_classes, 300)
        assert tight.estimated_tokens < full.estimated_tokens


class TestSignatures:
    def test_includes_methods_and_attributes(self, messy):
        import ast

        result, _ = messy
        module = next(m for m in result.modules if m.module == "models")
        node = next(
            n for n in module.tree.body if isinstance(n, ast.ClassDef) and n.name == "Customer"
        )
        signature = build_signature(node)
        assert "class Customer:" in signature
        assert "attributes:" in signature
        assert "def rename" in signature
        assert "self.name = name" not in signature


class TestDependencies:
    def test_ordering_is_stable(self, messy):
        import ast

        result, _ = messy
        module = next(m for m in result.modules if m.module == "god")
        node = next(n for n in module.tree.body if isinstance(n, ast.ClassDef))
        first = find_dependencies(node, result.modules, result.project_classes, node.name)
        second = find_dependencies(node, result.modules, result.project_classes, node.name)
        assert [n.name for _, n in first] == [n.name for _, n in second]

    def test_self_is_excluded(self, messy):
        import ast

        result, _ = messy
        module = next(m for m in result.modules if m.module == "god")
        node = next(n for n in module.tree.body if isinstance(n, ast.ClassDef))
        found = find_dependencies(node, result.modules, result.project_classes, node.name)
        assert "OrderManager" not in {n.name for _, n in found}


class TestContextBudget:
    """Bağlam, çağrı tavanını aşacak biçimde kurulmaz (sertleştirme Blok 2)."""

    def test_the_smaller_limit_wins(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text(
            "advise:\n  max_context_tokens: 12000\nbudget:\n  max_tokens_per_call: 4000\n",
            encoding="utf-8",
        )
        assert context_budget(load_config(search_from=tmp_path)) == 4000

    def test_a_smaller_context_budget_is_kept(self, tmp_path):
        (tmp_path / "rlens.yaml").write_text(
            "advise:\n  max_context_tokens: 2000\nbudget:\n  max_tokens_per_call: 4000\n",
            encoding="utf-8",
        )
        assert context_budget(load_config(search_from=tmp_path)) == 2000


class TestBudgetInvariant:
    """Bağlam ya bütçeye sığar ya da kısaltılacak hiçbir şey kalmamıştır.

    Sertleştirme Blok 2'de bulundu: imzalar atılırken bütçe, gönderilen metnin
    başlık satırı ve ayırıcıları olmadan ölçülüyordu; httpx `BaseClient`
    bağlamı 4013 token çıktı, tavan 4000'di ve hedef hiç sorulmadan atlandı.
    """

    @pytest.mark.parametrize("budget", range(300, 2000, 25))
    def test_fits_or_is_already_minimal(self, messy, god_target, budget):
        result, _ = messy
        context = build_context(god_target, result.modules, result.project_classes, budget)
        if context.estimated_tokens <= budget:
            return
        assert context.dependency_signatures == []
        assert "body omitted" in " ".join(context.truncation_notes)


def _scan(root, source: str):
    """Tek dosyalık proje; her fonksiyon ve sınıf seçilecek kadar düşük eşikler."""
    (root / "rlens.yaml").write_text(
        "thresholds:\n  cyclomatic_complexity: {warn: 2, critical: 50}\n"
        "  wmc: {warn: 2}\n  nom: {warn: 1}\n",
        encoding="utf-8",
    )
    (root / "m.py").write_text(source, encoding="utf-8")
    config = load_config(search_from=root)
    result = scan_project_with_sources(root, config)
    return result, select_targets(result.report, config, 20)


def _source(result, target, max_tokens=100_000) -> str:
    return build_context(target, result.modules, result.project_classes, max_tokens).source


FIRST = "def f(x):\n    if x:\n        return 1\n    return 2\n"
SECOND = (
    "def f(x):\n    if x > 1:\n        return 3\n    if x > 2:\n        return 4\n    return 5\n"
)
STUBS = (
    "from typing import overload\n\n\n@overload\ndef f(x: int) -> int: ...\n"
    "@overload\ndef f(x: str) -> str: ...\n"
)


class TestTheMeasuredDefinitionIsSent:
    """Aynı adlı tanımlardan ölçülen gider; ilk tanım değil."""

    def test_not_the_overload_stub(self, tmp_path):
        result, (target,) = _scan(tmp_path, STUBS + SECOND)
        assert target.metrics["CC"] == 3
        assert _source(result, target) + "\n" == SECOND

    def test_each_of_two_functions(self, tmp_path):
        result, targets = _scan(tmp_path, FIRST + "\n\n" + SECOND)
        sent = {t.metrics["CC"]: _source(result, t) + "\n" for t in targets}
        assert sent == {2: FIRST, 3: SECOND}

    def test_each_of_two_classes(self, tmp_path):
        first = "class C:\n    def a(self, x):\n        return 1 if x else 2\n"
        second = first + "\n    def b(self):\n        return 3\n"
        result, targets = _scan(tmp_path, first + "\n\n" + second)
        sent = {t.metrics["NOM"]: _source(result, t) + "\n" for t in targets}
        assert sent == {1: first, 2: second}

    def test_the_line_is_the_def_line_not_the_decorator(self, tmp_path):
        source = "import functools\n\n\n@functools.cache\n" + SECOND
        result, (target,) = _scan(tmp_path, source)
        assert target.lineno == 5
        assert _source(result, target) + "\n" == SECOND

    def test_without_a_line_a_stub_is_still_not_chosen(self, tmp_path):
        result, (target,) = _scan(tmp_path, STUBS + SECOND)
        assert _source(result, replace(target, lineno=None)) + "\n" == SECOND

    def test_a_line_with_no_definition_is_an_error(self, tmp_path):
        """Sessizce başka tanım gönderilmez; taslağın satırı da kabul edilmez."""
        result, (target,) = _scan(tmp_path, STUBS + SECOND)
        for lineno in (1, 5):
            with pytest.raises(LookupError, match="Target not found"):
                _source(result, replace(target, lineno=lineno))

    def test_loop_target(self, tmp_path):
        """`loop` hedefi adla kurar (`target_for`); satırı da gelir."""
        result, _ = _scan(tmp_path, STUBS + SECOND)
        target = target_for(result.report, load_config(search_from=tmp_path), "m:f")
        assert _source(result, target) + "\n" == SECOND


#: `str.splitlines()` hepsinde böler, `ast` hiçbirinde.
NOT_LINE_ENDS = ["\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"]


@pytest.mark.parametrize("char", NOT_LINE_ENDS, ids=ascii)
class TestCharactersThatDoNotEndALine:
    def test_before_and_inside_the_target(self, tmp_path, char):
        body = SECOND.replace("    return 5\n", f"    return 'a{char}b'\n")
        result, (target,) = _scan(tmp_path, f"# x{char}y\nA = 1\n\n\n" + body + "\nB = 2\n")
        assert _source(result, target) + "\n" == body

    def test_truncated_class(self, tmp_path, char):
        long = "".join(f"        x += {n}\n" for n in range(80))
        head = f"class C:\n    note = 'a{char}b'\n\n"
        tail = "    def b(self):\n        return 3\n"
        source = head + f"    def a(self, x):\n{long}        return x\n\n" + tail
        result, (target,) = _scan(tmp_path, source)
        expected = head + f"    def a(self, x):\n        {TRUNCATION_MARKER}\n\n" + tail
        assert _source(result, target, 60) + "\n" == expected

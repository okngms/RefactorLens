"""DAM ve CAM (`experiments/hardening/retired_metrics.py`, K19).

Üründen çıktılar ama K7, K11 ve K12'nin ölçümleri onlara dayanıyor; tanımları
kaymasın diye testleri de üründen buraya taşındı.
"""

import ast
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments" / "hardening"))

from retired_metrics import (  # noqa: E402
    CAM_INSUFFICIENT_ANNOTATIONS,
    CAM_NO_PARAMETERS,
    attach,
    cam,
    dam,
)

from rlens.analysis.scanner import scan_project_with_sources  # noqa: E402
from rlens.config import load_config  # noqa: E402

MESSY_PROJECT = REPO_ROOT / "examples" / "messy_project"


def parse_class(source: str) -> ast.ClassDef:
    return ast.parse(source.strip()).body[0]


class TestDam:
    def test_all_public(self):
        node = parse_class(
            "class C:\n    def __init__(self):\n        self.a = 1\n        self.b = 2"
        )
        assert dam(node) == (0.0, 0.0)

    def test_all_private(self):
        node = parse_class(
            "class C:\n    def __init__(self):\n        self._a = 1\n        self._b = 2"
        )
        assert dam(node) == (1.0, 0.0)

    def test_mixed(self):
        node = parse_class(
            "class C:\n    def __init__(self):\n        self.a = 1\n        self._b = 2"
        )
        assert dam(node) == (0.5, 0.0)

    def test_strict_counts_only_name_mangled(self):
        node = parse_class(
            "class C:\n    def __init__(self):\n        self.__a = 1\n        self._b = 2"
        )
        loose, strict = dam(node)
        assert loose == 1.0
        assert strict == 0.5

    def test_no_attributes_returns_none(self):
        """Bölme yapılamaz; sıfır da yanıltıcı olurdu."""
        assert dam(parse_class("class C:\n    def m(self):\n        return 1")) == (None, None)


class TestCam:
    def test_single_type_gives_one(self):
        node = parse_class(
            "class C:\n"
            "    def a(self, x: int) -> None:\n        pass\n"
            "    def b(self, y: int) -> None:\n        pass\n"
        )
        assert cam(node).value == 1.0

    def test_disjoint_types_give_half(self):
        node = parse_class(
            "class C:\n"
            "    def a(self, x: int) -> None:\n        pass\n"
            "    def b(self, y: str) -> None:\n        pass\n"
        )
        # Birleşim {int, str}; her metot 1/2 → ortalama 0.5
        assert cam(node).value == 0.5

    def test_parameterless_methods_are_skipped(self):
        node = parse_class(
            "class C:\n"
            "    def a(self, x: int) -> None:\n        pass\n"
            "    def b(self) -> int:\n        return 1\n"
        )
        assert cam(node).value == 1.0

    def test_generic_types_are_distinct(self):
        node = parse_class(
            "class C:\n"
            "    def a(self, x: list[str]) -> None:\n        pass\n"
            "    def b(self, y: list[int]) -> None:\n        pass\n"
        )
        assert cam(node).value == 0.5

    def test_no_annotations_returns_none(self):
        node = parse_class("class C:\n    def a(self, x):\n        return x")
        result = cam(node)
        assert result.value is None
        assert result.skipped_reason == CAM_NO_PARAMETERS

    def test_below_coverage_threshold_returns_none(self):
        node = parse_class(
            "class C:\n"
            "    def a(self, x: int) -> None:\n        pass\n"
            "    def b(self, y) -> None:\n        pass\n"
            "    def c(self, z) -> None:\n        pass\n"
        )
        result = cam(node)
        assert result.value is None
        assert result.skipped_reason == CAM_INSUFFICIENT_ANNOTATIONS
        assert result.annotation_coverage == 0.3333  # 4 haneye yuvarlanır

    def test_threshold_is_configurable(self):
        node = parse_class(
            "class C:\n"
            "    def a(self, x: int) -> None:\n        pass\n"
            "    def b(self, y) -> None:\n        pass\n"
        )
        assert cam(node, min_annotation_coverage=0.9).value is None
        assert cam(node, min_annotation_coverage=0.4).value is not None

    def test_class_without_parameters_returns_none(self):
        node = parse_class("class C:\n    def a(self) -> int:\n        return 1")
        assert cam(node).skipped_reason == CAM_NO_PARAMETERS

    def test_cam_at_exactly_the_coverage_threshold(self):
        """`coverage < min` → `<=`: 7/10 parametre annotation'lı, eşik 0.7."""
        params = ", ".join([f"a{i}: int" for i in range(7)] + [f"b{i}" for i in range(3)])
        source = f"class C:\n    def f(self, {params}):\n        return 1\n"
        result = cam(parse_class(source), 0.7)
        assert result.value is not None


@pytest.fixture(scope="module")
def classes():
    result = scan_project_with_sources(MESSY_PROJECT, load_config(search_from=MESSY_PROJECT))
    attach(result)
    return {cls.name: cls for cls in result.report.iter_classes()}


class TestGoldenMessyProject:
    """`examples/messy_project/SMELLS.md`'nin şema 3'teki DAM ve CAM sütunları."""

    def test_the_god_class_is_private_and_unannotated(self, classes):
        assert classes["OrderManager"].dam == 1.0
        assert classes["OrderManager"].cam is None

    @pytest.mark.parametrize("name", ["Customer", "Product", "OrderLine"])
    def test_annotated_classes_have_cam(self, classes, name):
        assert classes[name].cam is not None

    def test_partial_annotation_is_below_the_threshold(self, classes):
        assert classes["ReportBuilder"].cam is None

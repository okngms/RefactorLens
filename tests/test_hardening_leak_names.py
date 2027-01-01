"""`LV-LEAK` ad eşleşmesi ölçümü (`leak_names.py`): sınıflar, ters yön, kurallar, kayıt."""

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HARDENING = REPO_ROOT / "experiments" / "hardening"
sys.path.insert(0, str(HARDENING))

from leak_names import (  # noqa: E402
    CATEGORIES,
    CAUSES,
    FALSE,
    OPTIONS,
    PER_ROUND_FIELDS,
    agreement,
    analyse_names,
    check_population,
    measure_layers,
    measure_modules,
    pick,
)

from rlens.analysis.parser import parse_project  # noqa: E402
from rlens.config import load_config  # noqa: E402

#: `Repo`'nun tek üst düzey sınıfı `infra`'da; `api` onu imzasında kullanır.
INFRA = {"infra.py": "class Repo: ...\n"}


def names(root: Path, files: dict[str, str], package: str = "app"):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    modules = parse_project(root, (".",), ())[0]
    passes, missed = analyse_names(modules, package)
    check_population(modules, passes)
    return passes, missed


def method(annotation: str) -> str:
    return f"class Api:\n    def get(self) -> {annotation}: ...\n"


def category(root: Path, header: str, annotation: str = "Repo", **extra: str) -> list[str]:
    files = INFRA | {f"{name}.py": text for name, text in extra.items()}
    passes, _ = names(root, files | {"zapi.py": header + method(annotation)})
    return [row["category"] for row in passes if row["module"] == "zapi" and row["name"] == "Repo"]


@pytest.mark.parametrize(
    ("header", "annotation", "expected"),
    [
        ("from infra import Repo\n", "Repo", "correct"),
        ("from infra import Repo\n", "list[Repo | None]", "correct"),
        ("import infra\n", "infra.Repo", "correct"),
        ("import infra as i\n", "i.Repo", "correct"),
        ("from infra import *\n", "Repo", "correct"),
        ("from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from infra import Repo\n",)
        + ("Repo", "correct"),
        ("def f():\n    from infra import Repo\n", "Repo", "correct"),
        ("import infra\nRepo = infra.Repo\n", "Repo", "correct"),
        ("try:\n    from infra import Repo\nexcept ImportError:\n    Repo = None\n",)
        + ("Repo", "correct"),
        ("from requests import Repo\n", "Repo", "external"),
        ("import requests\n", "requests.Repo", "external"),
        ("from typing import TypeVar\nRepo = TypeVar('Repo')\n", "Repo", "not_a_class"),
        ("Repo = list[int]\n", "Repo", "not_a_class"),
        ("", "Repo", "not_a_class"),
        ("from requests import *\n", "Repo", "unresolved"),
        ("from infra import missing as Repo\n", "Repo", "unresolved"),
    ],
)
def test_what_the_name_is_bound_to(tmp_path, header, annotation, expected):
    assert category(tmp_path, header, annotation) == [expected]


def test_own_class_when_the_product_takes_a_later_module(tmp_path):
    """Şüphe (a): ürün aynı adda son okunan modülü seçer, kendi sınıfını değil."""
    files = {"api.py": "class Repo: ...\n" + method("Repo"), **INFRA}
    passes, missed = names(tmp_path, files)
    assert [(row["category"], row["target"]) for row in passes] == [("own", "infra:Repo")]
    assert missed == []


def test_a_same_named_class_hides_the_real_target(tmp_path):
    """Şüphe (a): hedef yanlış sınıf olur, doğru sınıf kaçar."""
    files = {
        "api.py": "from infra import Repo\n" + method("Repo"),
        **INFRA,
        "zoo.py": "class Repo: ...\n",
    }
    passes, missed = names(tmp_path, files)
    assert [(row["category"], row["target"]) for row in passes] == [("other_project", "zoo:Repo")]
    assert [(row["cause"], row["target"]) for row in missed] == [("wrong_class", "infra:Repo")]


@pytest.mark.parametrize(
    ("header", "text", "cause"),
    [
        # Şüphe (b): tırnaklı annotation.
        ("from infra import Repo\n", method('"Repo"'), "quoted"),
        ("from infra import Repo\n", method('list["Repo"]'), "quoted"),
        # Şüphe (c): takma ad.
        ("from infra import Repo as R\n", method("R"), "alias"),
        ("from infra import Repo\nR = Repo\n", method("R"), "alias"),
        (
            "from infra import Repo\n",
            "class Api:\n    def get(self, *repos: Repo): ...\n",
            "star_args",
        ),
        (
            "from cond import Maybe\n",
            method("Maybe"),
            "conditional_class",
        ),
    ],
)
def test_what_the_product_misses(tmp_path, header, text, cause):
    cond = {"cond.py": "if True:\n    class Maybe: ...\n"}
    passes, missed = names(tmp_path, INFRA | cond | {"zapi.py": header + text})
    assert passes == []
    assert [row["cause"] for row in missed] == [cause]


def test_a_module_alias_is_not_missed(tmp_path):
    """Şüphe (c)'nin tutmayan yarısı: `import infra as i` ile `i.Repo` görülür."""
    passes, missed = names(tmp_path, INFRA | {"zapi.py": "import infra as i\n" + method("i.Repo")})
    assert [row["category"] for row in passes] == ["correct"]
    assert missed == []


def test_literal_and_annotated_strings_are_not_types(tmp_path):
    header = "from infra import Repo\nfrom typing import Annotated, Literal\n"
    for annotation in ('Literal["Repo"]', 'Annotated[int, "Repo"]'):
        assert names(tmp_path, INFRA | {"zapi.py": header + method(annotation)}) == ([], [])
    _, missed = names(tmp_path, INFRA | {"zapi.py": header + method('Annotated["Repo", 1]')})
    assert [row["cause"] for row in missed] == ["quoted"]


def test_the_middle_of_a_dotted_name_is_matched_too(tmp_path):
    files = {"infra.py": "class requests: ...\n", "zapi.py": "import requests\n"}
    files["zapi.py"] += method("requests.models.Response")
    passes, _ = names(tmp_path, files)
    assert [(row["name"], row["category"]) for row in passes] == [("requests", "external")]


def test_re_export_relative_import_and_unscanned_package(tmp_path):
    files = {
        "__init__.py": "",
        "data/__init__.py": "from .infra import Repo\n",
        "data/infra.py": "class Repo: ...\n",
        "web/__init__.py": "",
        "web/a.py": "from ..data import Repo\n" + method("Repo"),
        "web/b.py": "from app.data import Repo\n" + method("Repo"),
        "web/c.py": "from app.hidden import Repo\n" + method("Repo"),
        "web/d.py": "from .... import Repo\n" + method("Repo"),
    }
    passes, _ = names(tmp_path, files)
    found = {row["module"]: row["category"] for row in passes}
    assert found == {
        "web.a": "correct",
        "web.b": "correct",
        "web.c": "unresolved",
        "web.d": "unresolved",
    }


def test_class_scope_wins_over_the_module(tmp_path):
    text = (
        "from infra import Repo\nclass Api:\n    class Repo: ...\n    def get(self) -> Repo: ...\n"
    )
    passes, missed = names(tmp_path, INFRA | {"zapi.py": text})
    assert [row["category"] for row in passes] == ["own"]
    assert missed == []


def test_the_population_check_fails_on_a_lost_pass(tmp_path):
    passes, _ = names(tmp_path, INFRA | {"zapi.py": "from infra import Repo\n" + method("Repo")})
    modules = parse_project(tmp_path, (".",), ())[0]
    with pytest.raises(RuntimeError, match="population"):
        check_population(modules, passes[1:])


def test_rule_options(tmp_path):
    files = {
        "a.py": "from infra import Repo\n" + method("Repo"),
        "b.py": "from requests import Repo\n" + method("Repo"),
        "c.py": "from infra import Repo\n" + method('"Repo"'),
        "d.py": "from infra import Repo as R\n" + method("R"),
        "e.py": "from requests import *\n" + method("Repo"),
        "f.py": "import infra\nfrom requests import Repo\n" + method("Repo"),
        **INFRA,
    }
    names(tmp_path, files)
    found = measure_modules(parse_project(tmp_path, (".",), ())[0], "app")["options"]
    assert {option: row["events"] for option, row in found.items()} == {
        "A": 4,
        "B_drop": 2,
        "B_keep": 3,
        "C_drop": 3,
        "D": 2,
    }
    assert found["D"] == {"events": 2, "correct": 1, "false": 1, "unresolved": 0, "added": 0}


def test_the_layered_fixture_has_one_correct_leak():
    root = REPO_ROOT / "examples" / "layered_project"
    found = measure_layers(root, load_config(search_from=root))
    assert found["violations"]["events"] == dict.fromkeys(CATEGORIES, 0) | {"all": 1, "correct": 1}


def rows(**strata: int) -> dict:
    return {
        f"{stratum}{i}": (stratum, dict.fromkeys(PER_ROUND_FIELDS, "") | {"project": f"p{i % 2}"})
        for stratum, size in strata.items()
        for i in range(size)
    }


def test_the_sample_is_stratified_repeatable_and_blind():
    pool = rows(correct=20, external=2)
    sample = pick(pool, 1, 4)
    assert sample == pick(pool, 1, 4)
    assert sorted(item["id"][:7] for item in sample) == ["correct"] * 4 + ["externa"] * 2
    assert sum(item["project"] == "p0" for item in sample if item["id"][0] == "c") == 2
    assert set(sample[0]) == {"id", *PER_ROUND_FIELDS}
    assert "external0" not in {item["id"] for item in pick(pool, 2, 9, {"external0"})}


def test_unresolved_is_not_counted_as_agreement():
    pool = rows(correct=2, unresolved=1, missed_quoted=1)
    sample = pick(pool, 1, 5)
    verdicts = {item["id"]: {"verdict": "correct"} for item in sample}
    verdicts["correct1"] = {"verdict": "external"}
    verdicts["missed_quoted0"] = {"verdict": "missed"}
    found = agreement(pool, sample, verdicts)
    assert (found["labelled"], found["decided"], found["agree"]) == (4, 3, 2)
    assert found["unresolved_labelled_as"] == {"correct": 1}
    assert found["differs"] == [["correct1", "correct", "external"]]


@pytest.fixture(scope="module")
def result():
    path = HARDENING / "results" / "leak-names.json"
    return json.loads(path.read_text(encoding="utf-8"))


class TestRecorded:
    """`results/leak-names.json` kendi içinde ve el etiketleriyle tutarlı mı."""

    def test_totals_are_sums(self, result):
        for unit in ("events", "unique"):
            total = result["total"]["passes"][unit]
            parts = [entry["passes"][unit] for entry in result["projects"].values()]
            assert total == {key: sum(part[key] for part in parts) for key in total}
        events = result["total"]["passes"]["events"]
        assert events["all"] == sum(events[name] for name in CATEGORIES)
        missed = result["total"]["missed"]["events"]
        assert missed["all"] == sum(missed[name] for name in CAUSES)
        assert len(result["projects"]) == 26

    def test_options_follow_from_the_classes(self, result):
        places = [result["total"], *result["layers"].values()]
        for place in places:
            passes = place.get("passes", place.get("violations"))["events"]
            missed, rule = place["missed"]["events"], place["options"]
            seen = missed["alias"] + missed["conditional_class"] + missed["wrong_class"]
            assert set(rule) == set(OPTIONS)
            assert rule["A"]["false"] == sum(passes[name] for name in FALSE)
            assert rule["B_drop"]["events"] == passes["correct"] + seen
            assert rule["B_keep"]["events"] == rule["B_drop"]["events"] + passes["unresolved"]
            assert rule["C_drop"]["events"] == rule["B_drop"]["events"] + missed["quoted"]

    def test_every_sampled_name_is_labelled_and_agrees(self, result):
        sample = json.loads((HARDENING / "leak-names-sample.json").read_text(encoding="utf-8"))
        verdicts = json.loads((HARDENING / "leak-names-verdicts.json").read_text(encoding="utf-8"))
        ids = [item["id"] for part in sample for item in part["items"]]
        assert sorted(ids) == sorted(verdicts)
        assert all(verdicts[name]["reason"] for name in ids)
        for part, recorded in zip(sample, result["hand_labels"], strict=True):
            assert recorded["labelled"] == len(part["items"]) >= 60
            assert recorded["agree"] == recorded["decided"]

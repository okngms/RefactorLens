"""`data_class` DAM'sız nasıl tanımlanır: eski kural ve üç aday (K19).

Y0, Y1 ve ret koşulu `docs/v2-tanim-kararlari.md` K19'da, **ölçümden önce**
yazıldı; Y2, Y1 reddedildikten sonra eklendi.
Ortak koşul: NOM <= 5, WMC <= NOM + 2, public metotların en az %70'i erişimci.

    old  ortak koşul ve DAM >= 0.5 (şema 3)
    Y0   yalnızca ortak koşul
    Y1   ortak koşul ve sınıfın en az bir kendi attribute'u var
    Y2   ortak koşul, ama erişimci yalnızca sınıfın kendi attribute'unu
         döndüren örnek (ya da sınıf) metodudur

Eski kural, şema 3'ün gevşek erişimci tanımı (`loose_accessors`) ve şema 3
envanterinin sayıları (`SCHEMA_3_COUNTS`) burada sabittir: ürün kodu değişti,
betik aynı sonucu üretmelidir. Y2 ürünün bugünkü kuralıdır ve envanterle
karşılaştırılır.

    python experiments/hardening/data_class_gate.py

Önce `corpus.py fetch`. Projeler paralel taranır. Çıktı:
`results/data-class-gate.json` (tekrar üretildiğinde birebir aynı) ve
`data-class-sample.json` (elle kontrol için yeni etiketlenen sınıflar).
"""

from __future__ import annotations

import ast
import json
import random
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from compare_radon import HERE
from corpus import INVENTORY_FILE, CorpusProject, load_corpus, project_config

from rlens.analysis.class_metrics import (
    assigned_attributes,
    class_methods,
    iter_module_classes,
    lcom4,
    nom,
    wmc,
)
from rlens.analysis.interface import public_interface

JSON_FILE = HERE / "results" / "data-class-gate.json"
SAMPLE_FILE = HERE / "data-class-sample.json"

MAX_NOM = 5
WMC_SLACK = 2
MIN_ACCESSOR_RATIO = 0.7
OLD_MIN_DAM = 0.5
SAMPLE_SIZE = 40
SEED = 20261219
WORKERS = 4
RULES = ("old", "Y0", "Y1", "Y2")

#: Şema 3 taramasının proje başına `data_class` sayısı (listede yoksa 0).
SCHEMA_3_COUNTS = {"pydantic": 1, "fastapi": 1, "click": 1, "black": 2, "httpie": 1, "awscli": 6}


@dataclass(frozen=True)
class Candidate:
    """Ortak koşulu sağlayan bir sınıf; yani `Y0`'ın ateşlediği her sınıf."""

    project: str
    type: str
    path: str
    name: str
    line: int
    nom: int
    wmc: int
    lcom4: int | None
    attributes: int
    private: int
    accessors: int
    own_accessors: int
    public_methods: int

    def fires(self, rule: str) -> bool:
        if rule == "Y0":
            return True
        if rule == "Y1":
            return self.attributes >= 1
        if rule == "Y2":
            return round(self.own_accessors / self.public_methods, 4) >= MIN_ACCESSOR_RATIO
        if rule == "old":
            return self.attributes >= 1 and round(self.private / self.attributes, 4) >= OLD_MIN_DAM
        raise ValueError(rule)


def loose_accessors(node: ast.ClassDef) -> set[str]:
    """Şema 3'ün erişimcisi: tek `return <ilk parametre>.<attr>` olan public metot.

    `@staticmethod`'un ilk parametresini de alıcı sayar ve döndürülen adın
    sınıfta tanımlı olmasını istemez; Y1'in reddedilme nedeni bu ikisidir.
    """
    found = set()
    for method in class_methods(node):
        body = [
            statement
            for statement in method.body
            if not (
                isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Constant)
                and isinstance(statement.value.value, str)
            )
        ]
        positional = method.args.posonlyargs + method.args.args
        if method.name.startswith("_") or len(body) != 1 or not positional:
            continue
        value = body[0].value if isinstance(body[0], ast.Return) else None
        if (
            isinstance(value, ast.Attribute)
            and isinstance(value.value, ast.Name)
            and value.value.id == positional[0].arg
        ):
            found.add(method.name)
    return found


def candidate(node: ast.ClassDef, *, project: str, kind: str, path: str) -> Candidate | None:
    methods, complexity = nom(node), wmc(node)
    if methods > MAX_NOM or complexity > methods + WMC_SLACK:
        return None
    interface = public_interface(node)
    loose = loose_accessors(node)
    if not interface.methods or round(len(loose) / len(interface.methods), 4) < MIN_ACCESSOR_RATIO:
        return None
    attributes = assigned_attributes(node)
    return Candidate(
        project=project,
        type=kind,
        path=path,
        name=node.name,
        line=node.lineno,
        nom=methods,
        wmc=complexity,
        lcom4=lcom4(node),
        attributes=len(attributes),
        private=sum(name.startswith("_") for name in attributes),
        accessors=len(loose),
        own_accessors=len(interface.accessors),
        public_methods=len(interface.methods),
    )


def measure(project: CorpusProject) -> tuple[str, int, list[Candidate]]:
    """(proje, sınıf sayısı, adaylar). Dosya kümesi `rlens scan`'inkiyle aynı."""
    from rlens.analysis.parser import parse_project

    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
    modules, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
    found, classes = [], 0
    for module in modules:
        path = Path(module.path).resolve().relative_to(project.checkout.resolve()).as_posix()
        for node in iter_module_classes(module.tree):
            classes += 1
            item = candidate(node, project=project.name, kind=project.type, path=path)
            if item:
                found.append(item)
    return project.name, classes, sorted(found, key=lambda c: (c.path, c.line))


def summary(candidates: list[Candidate]) -> dict:
    """Kural başına: kaç sınıf, kaçında LCOM4 >= 2 (etiketin düzelttiği durum)."""
    return {
        rule: {
            "classes": sum(c.fires(rule) for c in candidates),
            "lcom4_at_least_2": sum(c.fires(rule) and (c.lcom4 or 0) >= 2 for c in candidates),
        }
        for rule in RULES
    }


def main() -> int:
    corpus = load_corpus()
    missing = [p.name for p in corpus if not p.scan_root.is_dir()]
    if missing:
        print(f"not fetched: {', '.join(missing)} — run `corpus.py fetch` first")
        return 1
    # Büyük projeler önce: son işçi tek başına uzun bir projeyi beklemesin.
    inventory = json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))["projects"]
    order = sorted(corpus, key=lambda p: -inventory[p.name]["modules"])
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        measured = {name: (n, found) for name, n, found in pool.map(measure, order)}

    # Sağlama: aynı sınıflar sayıldı mı; eski kural şema 3'ün, Y2 ürünün sayısını veriyor mu.
    problems = []
    for project in corpus:
        classes, found = measured[project.name]
        entry = inventory[project.name]
        old, new = (sum(c.fires(rule) for c in found) for rule in ("old", "Y2"))
        expected = (
            entry["classes"],
            SCHEMA_3_COUNTS.get(project.name, 0),
            entry["smells"].get("data_class", 0),
        )
        if (classes, old, new) != expected:
            problems.append(f"{project.name}: got {(classes, old, new)}, expected {expected}")

    everything = [c for p in corpus for c in measured[p.name][1]]
    result = {
        "classes": sum(measured[p.name][0] for p in corpus),
        "inventory_mismatches": problems,
        "total": summary(everything),
        "by_type": {
            kind: summary([c for c in everything if c.type == kind])
            for kind in sorted({p.type for p in corpus})
        },
        "by_project": {p.name: summary(measured[p.name][1]) for p in corpus},
        "candidates": [asdict(c) for c in everything],
    }
    JSON_FILE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    new = [c for c in everything if c.fires("Y1") and not c.fires("old")]
    if len(new) > SAMPLE_SIZE:
        new = random.Random(SEED).sample(new, SAMPLE_SIZE)
    new.sort(key=lambda c: (c.project, c.path, c.line))
    SAMPLE_FILE.write_text(json.dumps([asdict(c) for c in new], indent=2) + "\n", encoding="utf-8")

    print(json.dumps({k: result[k] for k in ("classes", "inventory_mismatches", "total")}))
    for name, row in {**result["by_type"], **result["by_project"]}.items():
        print(f"{name:<17}" + "".join(f"{r}={row[r]['classes']:>4} " for r in RULES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

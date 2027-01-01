"""`LV-LEAK` adı yanlış sınıfa ne sıklıkta bağlıyor?

Ürün (`architecture.detect_interface_leaks`) public metot imzasındaki her adı,
projedeki üst düzey sınıflarla yalnız **ada** göre eşler; aynı adda son okunan modül
kazanır, import'a bakılmaz. Betik bunu ölçer, ürünü değiştirmez.

**Geçiş (ölçümden önce yazıldı).** Ürünün baktığı nüfusta (üst düzey sınıf, adı `_`
ile başlamayan metot, `*args`/`**kwargs` dışındaki parametre ve dönüş annotation'ı)
bir adın başka modüldeki bir sınıfa bağlanması. Ürün gibi annotation başına ad bir kez
sayılır; `a.b.C`'de `a`, `b` ve `C` ayrı adlardır. Katman haritası ne olursa olsun
ihlal yalnız geçişlerden doğar.

**Sınıflar (ölçümden önce yazıldı).** Ad, annotation'ın yazıldığı yerde neye bağlı:

    correct        eşleşen sınıfın kendisi: import, `as`, `mod.Sınıf`, göreli import,
                   `__init__`'ten ya da `import *` ile yeniden dışa verme,
                   `TYPE_CHECKING` ve fonksiyon içi import, `X = Sınıf` takma adı
    own            kendi modülündeki bir sınıf
    other_project  başka bir modüldeki başka bir sınıf (iç içe sınıf dahil)
    external       projenin dışı: üçüncü parti, stdlib, builtin
    not_a_class    sınıf olmayan bağlama (modül, TypeVar, bileşik takma tip,
                   fonksiyon) ya da hiç bağlama yok
    unresolved     çözülemedi: dışarıdan `import *`, modül `__getattr__`'ı, modülde
                   bulunmayan ad, belirsiz modül, projenin kendi paketinde olup
                   taranmayan modül. Sahte sayılmaz.

Son madde ilk el etiketlemesinden sonra eklendi: pandas'ta tarama kökü `pandas/core`'dur
ve `from pandas import Series`, taranmayan `pandas/__init__.py` üzerinden taranan sınıfa
çıkar. İlk sürüm bunu `external` sayıyordu. Düzeltmeden sonra yeni tohumla yeni örnek
çekildi.

Ortadaki dördü **sahte** geçiştir. Adın birden çok bağlaması varsa (`try`/`except`,
`if TYPE_CHECKING`) biri eşleşen sınıfa çıkıyorsa `correct`; değilse `unresolved`,
`own`, `other_project`, `external`, `not_a_class` sırasıyla ilk görülen.

**Ters yön (ölçümden önce yazıldı).** Başka modüldeki modül düzeyi bir proje sınıfına
çıkan ama ürünün o sınıfa bağlamadığı ad. Neden, ilk tutan: `star_args` (`*args` ya da
`**kwargs` annotation'ı, ürün bakmıyor), `quoted` (ad tırnak içinde), `alias` (yazılan
ad sınıfın adı değil), `conditional_class` (sınıf `if`/`try` altında), `wrong_class`
(ürün adı aynı adlı başka sınıfa bağladı). Ad aynı annotation'da iki biçimde
geçiyorsa listede sonra gelen neden yazılır.

**Kural seçenekleri (ölçümden önce yazıldı).**

    A         bugünkü: ada göre
    B_drop    adı import'la çöz, çözülemeyeni atla; `quoted` ve `star_args` yine görünmez
    B_keep    B_drop, çözülemeyende bugünkü ad eşleşmesi kalır
    C_drop    B_drop, tırnaklı adlar da okunur
    D         A, ama yalnız kaynak modülün hedef modüle import kenarı varsa

**Bölüm 2: varsayılan katmanlar (ölçümden önce, yalnız dizin adlarına bakılarak
yazıldı).** Korpusta katman beyanı yok. Aşağıdaki haritalar BİZİM varsayımımızdır,
projelerin beyanı değildir; şema ürünün varsayılanıdır. Haritalar sonuca göre
değiştirilmez.

    redash   Flask uygulaması: `handlers` HTTP, `models` çekirdek, `query_runner` ve
             `destinations` dış sistem bağdaştırıcısı
    mealie   FastAPI uygulaması: `routes` HTTP, `services` iş, `schema` tip, `repos`
             ve `db` veri erişimi
    saleor   Django uygulaması: `graphql` API, iş alanı uygulamaları çekirdek,
             `plugins` ve `webhook` dış sistem
    netbox   Django uygulamaları: her birinde `api`/`graphql`/`forms`/`tables`/`ui`/
             `views` sunum, `models` çekirdek

healthchecks alınmadı: `hc/api` modelleri ve görünümleri aynı dizinde tutuyor, dizin adı
katmanı belli etmiyor. `examples/layered_project` ve bu depo kendi beyanlarıyla ölçülür.

**Denetimler (tutmazsa betik durur).** Geçişler, her modüle ayrı katman verilip hiçbir
import'a izin verilmeyen şemada `detect_interface_leaks`'in çıktısıyla; Bölüm 2'nin
A'sı `analyse_project`'in ihlalleriyle birebir aynı olmalı. `layered_project`'in tek
sızıntısı `correct` çıkmalı. Sınıflandırıcı elle etiketlenmiş örnekle karşılaştırılır
(`leak-names-sample.json`, `leak-names-verdicts.json`).

    python experiments/hardening/leak_names.py            # ölçüm
    python experiments/hardening/leak_names.py sample     # sıradaki örneği çek

Proje sonuçları `.cache/_leak-names/`'e yazılır; kesilen koşu oradan sürer, betik ya da
ürün kodu değişince baştan ölçülür. Çıktı: `results/leak-names.json`.
"""

from __future__ import annotations

import ast
import builtins
import hashlib
import json
import random
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import yaml
from compare_radon import CACHE_DIR, HERE
from corpus import CorpusProject, load_corpus, project_config

from rlens.analysis import architecture, imports, parser
from rlens.analysis.architecture import (
    DECLARED,
    LayerAssignment,
    analyse_project,
    detect_interface_leaks,
)
from rlens.analysis.imports import (
    ROOT_MODULE,
    build_import_graph,
    relative_name,
    root_package_name,
)
from rlens.analysis.parser import ParsedModule, parse_project
from rlens.config import Config, SchemeConfig, load_config

RESULT_FILE = HERE / "results" / "leak-names.json"
SAMPLE_FILE = HERE / "leak-names-sample.json"
VERDICTS_FILE = HERE / "leak-names-verdicts.json"
PARTIAL_DIR = CACHE_DIR / "_leak-names"
REPO_ROOT = HERE.parent.parent
WORKERS = 4
#: Örnek turları: (tohum, tabaka başına en çok).
ROUNDS = ((20270101, 9), (20270102, 15))
#: Etiketleyenin gördüğü alanlar; sınıflandırıcının kararı yok.
PER_ROUND_FIELDS = ("project", "side", "file", "line", "source", "annotation", "name", "target")

CORRECT, UNRESOLVED = "correct", "unresolved"
FALSE = ("own", "other_project", "external", "not_a_class")
CATEGORIES = (CORRECT, *FALSE, UNRESOLVED)
CAUSES = ("star_args", "quoted", "alias", "conditional_class", "wrong_class")
OPTIONS = ("A", "B_drop", "B_keep", "C_drop", "D")

_NETBOX_APPS = (
    *("account", "circuits", "core", "dcim", "extras", "ipam", "netbox", "tenancy"),
    *("users", "utilities", "virtualization", "vpn", "wireless"),
)
_SALEOR_DOMAIN = (
    *("account", "app", "attribute", "channel", "checkout", "discount", "giftcard", "invoice"),
    *("menu", "order", "page", "payment", "product", "shipping", "tax", "warehouse"),
)
_NETBOX_VIEWS = ("api", "graphql", "forms", "tables", "ui", "views")
#: Proje → katman → yol önekleri. Gerekçe docstring'de.
LAYER_MAPS: dict[str, dict[str, list[str]]] = {
    "redash": {
        "presentation": ["handlers/", "cli/", "serializers/"],
        "application": ["tasks/"],
        "domain": ["models/"],
        "infrastructure": ["query_runner/", "destinations/"],
    },
    "mealie": {
        "presentation": ["routes/"],
        "application": ["services/"],
        "domain": ["schema/"],
        "infrastructure": ["repos/", "db/"],
    },
    "saleor": {
        "presentation": ["graphql/"],
        "domain": [f"{app}/" for app in _SALEOR_DOMAIN],
        "infrastructure": ["plugins/", "webhook/"],
    },
    "netbox": {
        "presentation": [
            f"{app}/{part}{end}"
            for app in _NETBOX_APPS
            for part in _NETBOX_VIEWS
            for end in ("/", ".py")
        ],
        "domain": [f"{app}/models{end}" for app in _NETBOX_APPS for end in ("/", ".py")],
    },
}

Scope = dict[str, list[ast.AST]]
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


# --------------------------------------------------------------------------- #
# Ad çözümü
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Entity:
    """Bir adın çıktığı yer.

    `kind`: `class` (`module`, `name`), `module`, `namespace` (`__init__`'siz paket),
    `external`, `other` (sınıf olmayan bağlama), `unbound` ya da `unresolved`.
    """

    kind: str
    module: str = ""
    name: str = ""


def _targets(node: ast.expr) -> Iterator[str]:
    """Atama hedefindeki çıplak adlar; `a.b = ...` ad bağlamaz."""
    if isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, (ast.Tuple, ast.List)):
        for item in node.elts:
            yield from _targets(item)
    elif isinstance(node, ast.Starred):
        yield from _targets(node.value)


def _bound_names(node: ast.stmt) -> Iterator[str]:
    if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
        yield node.name
    elif isinstance(node, ast.Import):
        for alias in node.names:
            yield alias.asname or alias.name.split(".")[0]
    elif isinstance(node, ast.ImportFrom):
        for alias in node.names:
            yield alias.asname or alias.name
    elif isinstance(node, ast.Assign):
        for target in node.targets:
            yield from _targets(target)
    elif isinstance(node, (ast.AnnAssign, ast.For, ast.AsyncFor)):
        yield from _targets(node.target)
    elif isinstance(node, (ast.With, ast.AsyncWith)):
        for item in node.items:
            if item.optional_vars is not None:
                yield from _targets(item.optional_vars)
    elif type(node).__name__ == "TypeAlias":
        yield node.name.id


def scope_of(body: list[ast.stmt]) -> Scope:
    """Gövdenin bağladığı adlar; `if`/`try`/`with`/döngü içine inilir, `def`'e inilmez."""
    found: Scope = defaultdict(list)
    stack: list[ast.AST] = list(reversed(body))
    while stack:
        node = stack.pop()
        if isinstance(node, ast.stmt):
            for name in _bound_names(node):
                found[name].append(node)
            if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
                continue
        stack.extend(
            child
            for child in reversed(list(ast.iter_child_nodes(node)))
            if not isinstance(child, ast.expr)
        )
    return dict(found)


def _literal_all(scope: Scope) -> set[str] | None:
    """Modülün tek ve düz yazılmış `__all__`'u; yoksa ya da hesaplanıyorsa `None`."""
    nodes = scope.get("__all__", [])
    if len(nodes) != 1 or not isinstance(nodes[0], ast.Assign):
        return None
    try:
        return set(ast.literal_eval(nodes[0].value))
    except (ValueError, TypeError):
        return None


class Names:
    """Projedeki adları Python'un bağlama kurallarıyla çözer (en iyi çaba)."""

    def __init__(self, modules: list[ParsedModule], root_package: str):
        self.modules = {module.module: module for module in modules}
        self.known = set(self.modules)
        self.rooted = ROOT_MODULE in self.known
        self.above = root_package if self.rooted else ""
        self.resolver = imports._Resolver(tuple(self.modules), root_package)
        self.scopes = {name: scope_of(m.tree.body) for name, m in self.modules.items()}
        self.exports = {name: _literal_all(scope) for name, scope in self.scopes.items()}
        self._classes: dict[int, Scope] = {}
        self._local: dict[str, Scope] = {}
        #: Taranan kodun mutlak adları ve bütün paket önekleri.
        self.packages: set[str] = set()
        for name in self.known:
            full = ".".join(filter(None, [self.above, "" if name == ROOT_MODULE else name]))
            parts = full.split(".")
            self.packages |= {".".join(parts[: i + 1]) for i in range(len(parts))}

    # -- modüller ---------------------------------------------------------- #

    def _dotted(self, name: str) -> Entity:
        """Mutlak noktalı ad: modül, `__init__`'siz paket, belirsiz ya da dışarısı."""
        target, reason = self.resolver.resolve(name)
        if target is not None:
            return Entity("module", target)
        if reason.startswith("ambiguous"):
            return Entity("unresolved", name=f"ambiguous module {name}")
        if name in self.packages:
            return Entity("namespace", name=name)
        if name.split(".")[0] in self.packages:
            return Entity("unresolved", name=f"not scanned: {name}")
        return Entity("external", name=name)

    def _from(self, module: str, node: ast.ImportFrom) -> Entity:
        """`from X import ...` ifadesindeki X."""
        if node.level == 0:
            return self._dotted(node.module or "")
        package = Path(self.modules[module].path).name == "__init__.py"
        base = relative_name(module, package, node.level, node.module, self.above)
        written = "." * node.level + (node.module or "")
        if base is None:
            return Entity("unresolved", name=f"not scanned: {written}")
        name = base or ROOT_MODULE
        if name in self.known:
            return Entity("module", name)
        full = ".".join(filter(None, [self.above, base]))
        if not base or full in self.packages:
            return Entity("namespace", name=full)
        return Entity("unresolved", name=f"not scanned: {written}")

    def _submodule(self, module: str, name: str) -> Entity | None:
        full = name if module == ROOT_MODULE else f"{module}.{name}"
        return Entity("module", full) if full in self.known else None

    # -- üyeler ------------------------------------------------------------ #

    def member(self, owner: Entity, name: str, seen: frozenset = frozenset()) -> list[Entity]:
        """`owner.name`."""
        if owner.kind == "module":
            found = self.in_module(owner.module, name, seen)
            if found:
                return found
            submodule = self._submodule(owner.module, name)
            if submodule:
                return [submodule]
            return [Entity("unresolved", name=f"{name} not found in {owner.module}")]
        if owner.kind == "namespace":
            return [self._dotted(f"{owner.name}.{name}" if owner.name else name)]
        if owner.kind == "external":
            return [Entity("external", name=f"{owner.name}.{name}")]
        if owner.kind == "class":
            node = self._class_node(owner)
            nodes = self.class_scope(node).get(name, []) if node else []
            found = [e for n in nodes for e in self._bind(owner.module, n, name, seen, owner.name)]
            return found or [Entity("unresolved", name=f"{name} not found in {owner.name}")]
        if owner.kind == "unresolved":
            return [owner]
        return [Entity("unresolved", name=f"attribute {name} of a value")]

    def class_scope(self, node: ast.ClassDef) -> Scope:
        if id(node) not in self._classes:
            self._classes[id(node)] = scope_of(node.body)
        return self._classes[id(node)]

    def _class_node(self, entity: Entity) -> ast.ClassDef | None:
        scope, node = self.scopes[entity.module], None
        for part in entity.name.split("."):
            node = next((n for n in scope.get(part, []) if isinstance(n, ast.ClassDef)), None)
            if node is None:
                return None
            scope = self.class_scope(node)
        return node

    def in_module(self, module: str, name: str, seen: frozenset = frozenset()) -> list[Entity]:
        """Modül düzeyindeki `name`; yoksa boş liste. Dışarıdan `import *` belirsizdir."""
        key = (module, name)
        if key in seen:
            return []
        seen |= {key}
        scope = self.scopes[module]
        found = [e for n in scope.get(name, []) for e in self._bind(module, n, name, seen)]
        if found:
            return found
        outside = False
        for node in scope.get("*", []):
            source = self._from(module, node)
            if source.kind != "module":
                outside = True
                continue
            listed = self.exports[source.module]
            if name.startswith("_") if listed is None else name not in listed:
                continue
            found += self.in_module(source.module, name, seen)
        firm = [entity for entity in found if entity.kind != "unresolved"]
        if firm or found:
            return firm or found
        if "__getattr__" in scope:
            return [Entity("unresolved", name=f"module __getattr__ of {module}")]
        if outside and not hasattr(builtins, name):
            return [Entity("unresolved", name=f"import * from outside in {module}")]
        return []

    def _bind(
        self, module: str, node: ast.AST, name: str, seen: frozenset, inside: str = ""
    ) -> list[Entity]:
        """`node` ifadesinin `name`'i bağladığı yer."""
        if isinstance(node, ast.ClassDef):
            return [Entity("class", module, f"{inside}.{name}" if inside else name)]
        if isinstance(node, ast.Import):
            found = []
            for alias in node.names:
                if (alias.asname or alias.name.split(".")[0]) == name:
                    found.append(self._dotted(alias.name if alias.asname else name))
            return found
        if isinstance(node, ast.ImportFrom):
            source = self._from(module, node)
            written = [a.name for a in node.names if (a.asname or a.name) == name]
            return [entity for item in written for entity in self.member(source, item, seen)]
        value = getattr(node, "value", None)
        single = isinstance(node, ast.AnnAssign) or (
            isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets)
        )
        if single and isinstance(value, (ast.Name, ast.Attribute)) and not inside:
            followed = self.expression(module, value, seen)
            if followed and all(e.kind in ("class", "external", "unresolved") for e in followed):
                return followed
        return [Entity("other", name=type(node).__name__)]

    def expression(self, module: str, node: ast.expr, seen: frozenset = frozenset()) -> list:
        """Modül düzeyindeki `X` ya da `a.b.X`."""
        if isinstance(node, ast.Name):
            found = self.in_module(module, node.id, seen)
            if not found and hasattr(builtins, node.id):
                return [Entity("external", name=f"builtins.{node.id}")]
            return found
        if isinstance(node, ast.Attribute):
            owners = self.expression(module, node.value, seen)
            return [e for owner in owners for e in self.member(owner, node.attr, seen)]
        return [Entity("unresolved", name="expression")]

    # -- annotation içindeki ad -------------------------------------------- #

    def _local_imports(self, module: str) -> Scope:
        """Fonksiyon gövdelerindeki import'lar."""
        if module not in self._local:
            found: Scope = defaultdict(list)
            for function in ast.walk(self.modules[module].tree):
                if isinstance(function, FUNCTIONS):
                    for node in ast.walk(function):
                        if isinstance(node, (ast.Import, ast.ImportFrom)):
                            for name in _bound_names(node):
                                found[name].append(node)
            self._local[module] = dict(found)
        return self._local[module]

    def name(self, place: Place, name: str, quoted: bool) -> list[Entity]:
        """Metot imzasındaki çıplak `name`: tip parametresi, sınıf gövdesi, modül, builtin."""
        for owner in (place.method, place.owner):
            if any(p.name == name for p in getattr(owner, "type_params", ())):
                return [Entity("other", name="type parameter")]
        deferred = quoted or place.deferred
        nodes = [
            node
            for node in self.class_scope(place.owner).get(name, [])
            if (not isinstance(node, FUNCTIONS) if deferred else node.lineno < place.method.lineno)
        ]
        if nodes:
            found = [
                e
                for node in nodes
                for e in self._bind(place.module, node, name, frozenset(), place.owner.name)
            ]
            if found:
                return found
        found = self.in_module(place.module, name)
        if found and any(entity.kind != "unresolved" for entity in found):
            return found
        if not found and hasattr(builtins, name):
            return [Entity("external", name=f"builtins.{name}")]
        local = self._local_imports(place.module).get(name, [])
        inner = [e for n in local for e in self._bind(place.module, n, name, frozenset())]
        return inner or found or [Entity("unbound", name=name)]

    def reference(self, place: Place, node: ast.expr, quoted: bool) -> list[Entity]:
        if isinstance(node, ast.Name):
            return self.name(place, node.id, quoted)
        if isinstance(node, ast.Attribute):
            owners = self.reference(place, node.value, quoted)
            return [entity for owner in owners for entity in self.member(owner, node.attr)]
        return [Entity("unresolved", name="expression")]


@dataclass(frozen=True)
class Place:
    """Annotation'ın yazıldığı yer."""

    module: str
    owner: ast.ClassDef
    method: ast.FunctionDef | ast.AsyncFunctionDef
    annotation: ast.expr
    star: bool
    deferred: bool

    @property
    def source(self) -> str:
        return f"{self.module}:{self.owner.name}.{self.method.name}"


# --------------------------------------------------------------------------- #
# Nüfus: ürünün baktığı annotation'lar
# --------------------------------------------------------------------------- #


def places(modules: list[ParsedModule]) -> Iterator[Place]:
    """Public metot imzalarındaki annotation'lar; `star` olanlara ürün bakmaz."""
    for module in modules:
        deferred = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "__future__"
            and any(alias.name == "annotations" for alias in node.names)
            for node in module.tree.body
        )
        for owner in module.tree.body:
            if not isinstance(owner, ast.ClassDef):
                continue
            for method in owner.body:
                if not isinstance(method, FUNCTIONS) or method.name.startswith("_"):
                    continue
                a = method.args
                seen = [p.annotation for p in (*a.posonlyargs, *a.args, *a.kwonlyargs)]
                stars = [p.annotation for p in (a.vararg, a.kwarg) if p is not None]
                for star, nodes in ((False, [*seen, method.returns]), (True, stars)):
                    for node in nodes:
                        if node is not None:
                            yield Place(module.module, owner, method, node, star, deferred)


def _typing_name(node: ast.expr) -> str:
    return node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", "")


def references(node: ast.AST, quoted: bool = False) -> Iterator[tuple[str, ast.expr, bool]]:
    """(yazılan ad, düğüm, tırnak içinde mi). `Literal["X"]` ve `Annotated`'in ekleri
    tip değildir; içlerindeki metin okunmaz, çıplak adları ise ürün gördüğü için okunur."""
    if isinstance(node, ast.Name):
        yield node.id, node, quoted
    elif isinstance(node, ast.Attribute):
        yield node.attr, node, quoted
        yield from references(node.value, quoted)
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        try:
            inner = ast.parse(node.value.strip(), mode="eval").body
        except (SyntaxError, ValueError):
            return
        yield from references(inner, True)
    elif isinstance(node, ast.Subscript) and _typing_name(node.value) in ("Literal", "Annotated"):
        yield from references(node.value, quoted)
        items = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
        plain = 1 if _typing_name(node.value) == "Annotated" else 0
        for item in items[:plain]:
            yield from references(item, quoted)
        for item in items[plain:]:
            for found in references(item, quoted):
                if found[2] == quoted:
                    yield found
    else:
        for child in ast.iter_child_nodes(node):
            yield from references(child, quoted)


def class_map(modules: list[ParsedModule]) -> dict[str, str]:
    """Ürünün eşlemesi: sınıf adı → modül, son okunan kazanır."""
    return {
        node.name: module.module
        for module in modules
        for node in module.tree.body
        if isinstance(node, ast.ClassDef)
    }


# --------------------------------------------------------------------------- #
# Sınıflandırma
# --------------------------------------------------------------------------- #


def classify(entities: list[Entity], source: str, target: tuple[str, str]) -> tuple[str, Entity]:
    """Geçişin sınıfı ve onu belirleyen bağlama."""
    groups: dict[str, Entity] = {}
    for entity in entities:
        if entity.kind == "class":
            if (entity.module, entity.name) == target:
                return CORRECT, entity
            group = "own" if entity.module == source else "other_project"
        elif entity.kind in ("external", "unresolved"):
            group = entity.kind
        else:
            group = "not_a_class"
        groups.setdefault(group, entity)
    for group in (UNRESOLVED, *FALSE):
        if group in groups:
            return group, groups[group]
    raise ValueError("no entity")


def _show(entity: Entity) -> str:
    return ":".join(filter(None, [entity.kind, entity.module, entity.name]))


def analyse_names(modules: list[ParsedModule], root_package: str) -> tuple[list, list]:
    """(geçişler, kaçanlar). Kendi modülüne bağlanan ad geçiş değildir."""
    names, owners = Names(modules, root_package), class_map(modules)
    paths = {module.module: module.relative_path for module in modules}
    top = {
        (module.module, node.name)
        for module in modules
        for node in module.tree.body
        if isinstance(node, ast.ClassDef)
    }
    passes, missed = [], []
    for place in places(modules):
        seen_by_product: dict[str, list[Entity]] = defaultdict(list)
        targets: dict[tuple[str, str], tuple[int, str, str]] = {}
        for name, node, quoted in references(place.annotation):
            entities = names.reference(place, node, quoted)
            if not quoted and not place.star and name in owners:
                seen_by_product[name] += entities
            for entity in entities:
                key = (entity.module, entity.name)
                if entity.kind != "class" or entity.module == place.module:
                    continue
                if "." in entity.name:
                    continue
                if place.star:
                    cause = "star_args"
                elif quoted:
                    cause = "quoted"
                elif name != entity.name:
                    cause = "alias"
                elif key not in top:
                    cause = "conditional_class"
                else:
                    cause = "wrong_class"
                rank = (-CAUSES.index(cause), cause, name)
                targets[key] = min(targets.get(key, rank), rank)
        row = {
            "source": place.source,
            "module": place.module,
            "file": paths[place.module],
            "line": place.method.lineno,
            "annotation": ast.unparse(place.annotation),
        }
        matched = set()
        for name, entities in sorted(seen_by_product.items()):
            target = (owners[name], name)
            matched.add(target)
            if target[0] == place.module:
                continue
            category, entity = classify(entities, place.module, target)
            passes.append(
                row
                | {
                    "name": name,
                    "target": ":".join(target),
                    "category": category,
                    "bound_to": _show(entity),
                }
            )
        for target, (_, cause, name) in sorted(targets.items()):
            if target not in matched:
                missed.append(row | {"name": name, "target": ":".join(target), "cause": cause})
    return passes, missed


def event(row: dict) -> tuple[str, str, int]:
    return row["source"], row["target"], row["line"]


def check_population(modules: list[ParsedModule], passes: list[dict]) -> None:
    """Geçişler, her modülün ayrı katman olduğu şemada ürünün ihlalleri mi?"""
    assignments = {
        m.module: LayerAssignment(m.module, f"layer:{m.module}", DECLARED, 1.0) for m in modules
    }
    closed = SchemeConfig(layers=(), allowed={}, allow_skip=False)
    found, _ = detect_interface_leaks(modules, assignments, closed)
    product = Counter((v.source, v.target, v.lineno) for v in found)
    ours = Counter(event(row) for row in passes)
    if product != ours:
        raise RuntimeError(
            f"population differs from the product: {list((product - ours).items())[:3]} "
            f"{list((ours - product).items())[:3]}"
        )


def options(passes: list[dict], missed: list[dict], edges: set) -> dict[str, list[dict]]:
    """Her kuralın ürettiği geçişler."""
    right = [row for row in passes if row["category"] == CORRECT]
    unresolved = [row for row in passes if row["category"] == UNRESOLVED]
    plain = [row for row in missed if row["cause"] not in ("star_args", "quoted")]
    quoted = [row for row in missed if row["cause"] == "quoted"]
    return {
        "A": passes,
        "B_drop": right + plain,
        "B_keep": right + plain + unresolved,
        "C_drop": right + plain + quoted,
        "D": [row for row in passes if (row["module"], row["target"].split(":")[0]) in edges],
    }


def unique(rows: list[dict]) -> int:
    return len({(row["module"], row["name"]) for row in rows})


def tally(rows: list[dict], key: str, values: tuple[str, ...]) -> dict:
    """Geçiş ve benzersiz (modül, ad) sayısı; sınıfların benzersizleri örtüşebilir."""
    groups = {value: [row for row in rows if row[key] == value] for value in values}
    return {
        "events": {"all": len(rows)} | {value: len(g) for value, g in groups.items()},
        "unique": {"all": unique(rows)} | {value: unique(g) for value, g in groups.items()},
    }


def option_counts(passes: list[dict], missed: list[dict], edges: set) -> dict:
    """Kural başına geçiş; A'daki sahtelerden ve doğrulardan kaçının kaldığı."""
    found = {}
    for option, rows in options(passes, missed, edges).items():
        kinds = Counter(row.get("category", "added") for row in rows)
        found[option] = {
            "events": len(rows),
            "correct": kinds[CORRECT],
            "false": sum(kinds[kind] for kind in FALSE),
            "unresolved": kinds[UNRESOLVED],
            "added": kinds["added"],
        }
    return found


def graph_edges(modules: list[ParsedModule], root_package: str) -> set[tuple[str, str]]:
    graph = build_import_graph(modules, root_package=root_package)
    return {(edge.source, edge.target) for edge in graph.edges}


def measure_modules(modules: list[ParsedModule], root_package: str) -> dict:
    passes, missed = analyse_names(modules, root_package)
    check_population(modules, passes)
    return {
        "modules": len(modules),
        "passes": passes,
        "missed": missed,
        "options": option_counts(passes, missed, graph_edges(modules, root_package)),
    }


# --------------------------------------------------------------------------- #
# Bölüm 2: katmanlı projeler
# --------------------------------------------------------------------------- #


def measure_layers(root: Path, config: Config) -> dict:
    """Ürünün `LV-LEAK`'leri, sınıfları ve her kuralla kalan ihlaller."""
    result = analyse_project(root, config)
    layer = {name: a for name, a in result.report.assignments.items() if a.is_known}
    modules, _ = parse_project(root.resolve(), config.scan.include, config.scan.exclude)
    package = root_package_name(root)
    passes, missed = analyse_names(modules, package)

    def violates(row: dict) -> bool:
        source, target = layer.get(row["module"]), layer.get(row["target"].split(":")[0])
        return bool(source and target) and not result.scheme.may_import(source.layer, target.layer)

    passes = [row for row in passes if violates(row)]
    missed = [row for row in missed if violates(row)]
    product = Counter((v.source, v.target, v.lineno) for v in result.report.with_code("LV-LEAK"))
    if product != Counter(event(row) for row in passes):
        raise RuntimeError(f"{root.name}: LV-LEAK differs from the product")
    return {
        "modules": len(modules),
        "modules_with_layer": len(layer),
        "violations": tally(passes, "category", CATEGORIES),
        "missed": tally(missed, "cause", CAUSES),
        "options": option_counts(passes, missed, graph_edges(modules, package)),
        "false": compact([row for row in passes if row["category"] in FALSE]),
        "unresolved": compact([row for row in passes if row["category"] == UNRESOLVED]),
        "correct": compact([row for row in passes if row["category"] == CORRECT]),
        "added": compact(missed),
    }


def compact(rows: list[dict]) -> list[list]:
    """Benzersiz (dosya, ad) başına ilk satır, sayı ve nereye bağlı olduğu."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        kind = row.get("category") or row["cause"]
        groups[row["file"], row["name"], row["target"], kind].append(row)
    return [
        [f"{file}:{min(r['line'] for r in g)}", name, target, kind, g[0].get("bound_to"), len(g)]
        for (file, name, target, kind), g in sorted(groups.items())
    ]


def layered_config(project: CorpusProject, workdir: Path) -> Config:
    """Projenin korpus config'i ve varsaydığımız katmanlar."""
    project_config(project, workdir)
    path = workdir / f"{project.name}.rlens.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw["arch"] = {"layers": LAYER_MAPS[project.name]}
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_config(path)


# --------------------------------------------------------------------------- #
# Koşu
# --------------------------------------------------------------------------- #


def measure(project: CorpusProject) -> dict:
    with tempfile.TemporaryDirectory() as workdir:
        config = project_config(project, Path(workdir))
        modules, _ = parse_project(project.scan_root, config.scan.include, config.scan.exclude)
        try:
            entry = measure_modules(modules, root_package_name(project.scan_root))
            if project.name in LAYER_MAPS:
                layered = layered_config(project, Path(workdir))
                entry["layers"] = measure_layers(project.scan_root, layered)
        except RuntimeError as exc:
            raise RuntimeError(f"{project.name}: {exc}") from exc
    return entry


def digest() -> str:
    """Ara sonucu geçersiz kılan kod."""
    found = hashlib.sha256()
    for path in (__file__, architecture.__file__, imports.__file__, parser.__file__):
        found.update(Path(path).read_bytes())
    found.update((HERE / "corpus.txt").read_bytes())
    return found.hexdigest()


def measure_corpus(corpus: list[CorpusProject]) -> dict[str, dict]:
    PARTIAL_DIR.mkdir(parents=True, exist_ok=True)
    current, measured = digest(), {}
    for project in corpus:
        path = PARTIAL_DIR / f"{project.name}.json"
        if path.is_file():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["digest"] == current:
                measured[project.name] = saved["result"]
    waiting = [p for p in corpus if p.name not in measured]
    print(f"{len(measured)} projects resumed, {len(waiting)} to measure", flush=True)
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        running = {pool.submit(measure, project): project.name for project in waiting}
        for future in as_completed(running):
            name = running[future]
            measured[name] = future.result()
            payload = {"digest": current, "result": measured[name]}
            (PARTIAL_DIR / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
    return {project.name: measured[project.name] for project in corpus}


def share(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def false_share(counts: dict) -> float | None:
    return share(sum(counts[kind] for kind in FALSE), counts["all"])


def add(rows: list[dict]) -> dict:
    return {key: sum(row[key] for row in rows) for key in rows[0]}


def sample_rows(projects: dict[str, dict]) -> dict[str, tuple[str, dict]]:
    """Kimlik → (tabaka, satır). Benzersiz (proje, modül, ad, tabaka) başına ilk geçiş."""
    found, seen = {}, set()
    for project, entry in projects.items():
        for row in (*entry["passes"], *entry["missed"]):
            stratum = row.get("category") or f"missed_{row['cause']}"
            key = (project, row["module"], row["name"], stratum)
            if key not in seen:
                seen.add(key)
                side = "missed" if "cause" in row else "pass"
                name = f"{project}:{row['source']}:{row['line']}:{row['name']}:{side}"
                found[name] = stratum, row | {"project": project, "side": side}
    return found


def pick(rows: dict[str, tuple[str, dict]], seed: int, per_stratum: int, skip=()) -> list[dict]:
    """Tabaka başına `per_stratum`, projeler sırayla. Tabaka örneğe yazılmaz (kör)."""
    rng, chosen = random.Random(seed), []
    for stratum in (*CATEGORIES, *(f"missed_{cause}" for cause in CAUSES)):
        queues: dict[str, list[str]] = defaultdict(list)
        for name, (group, row) in sorted(rows.items()):
            if group == stratum and name not in skip:
                queues[row["project"]].append(name)
        order = sorted(queues)
        rng.shuffle(order)
        for queue in queues.values():
            rng.shuffle(queue)
        taken: list[str] = []
        while len(taken) < per_stratum and any(queues.values()):
            for project in order:
                if queues[project] and len(taken) < per_stratum:
                    taken.append(queues[project].pop())
        chosen += taken
    rng.shuffle(chosen)
    return [{"id": name} | {k: rows[name][1][k] for k in PER_ROUND_FIELDS} for name in chosen]


def agreement(rows: dict[str, tuple[str, dict]], sample: list[dict], verdicts: dict) -> dict:
    """El etiketi ile sınıflandırıcı. `missed`'de etiket `missed` ya da `not_missed`.

    `unresolved` bir karar değildir: uyuma girmez, etiketleri ayrı sayılır.
    """
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    abstained: Counter = Counter()
    differs = []
    for item in sample:
        entry = rows.get(item["id"])
        stratum = entry[0] if entry else "gone"
        label = verdicts[item["id"]]["verdict"]
        ours = "missed" if stratum.startswith("missed_") else stratum
        if stratum == UNRESOLVED:
            abstained[label] += 1
            continue
        per[stratum][0] += label == ours
        per[stratum][1] += 1
        if label != ours:
            differs.append([item["id"], stratum, label])
    return {
        "labelled": len(sample),
        "decided": sum(value[1] for value in per.values()),
        "agree": sum(value[0] for value in per.values()),
        "unresolved_labelled_as": dict(sorted(abstained.items())),
        "per_stratum": {key: per[key] for key in sorted(per)},
        "differs": differs,
    }


def summarise(projects: dict[str, dict]) -> dict:
    rows = {}
    for name, entry in projects.items():
        rows[name] = {
            "modules": entry["modules"],
            "passes": tally(entry["passes"], "category", CATEGORIES),
            "missed": tally(entry["missed"], "cause", CAUSES),
            "options": entry["options"],
        }
        rows[name]["false_share"] = {
            unit: false_share(rows[name]["passes"][unit]) for unit in ("events", "unique")
        }
    total = {
        part: {
            unit: add([row[part][unit] for row in rows.values()]) for unit in ("events", "unique")
        }
        for part in ("passes", "missed")
    }
    shares = {
        unit: [r["false_share"][unit] for r in rows.values() if r["false_share"][unit] is not None]
        for unit in ("events", "unique")
    }
    large = [
        r["false_share"]["events"] for r in rows.values() if r["passes"]["events"]["all"] >= 50
    ]
    return {
        "total": total
        | {"false_share": {u: false_share(total["passes"][u]) for u in ("events", "unique")}}
        | {"options": {o: add([r["options"][o] for r in rows.values()]) for o in OPTIONS}},
        "median_false_share": {unit: round(median(values), 3) for unit, values in shares.items()},
        "projects_with_passes": len(shares["events"]),
        "median_false_share_50_or_more_passes": round(median(large), 3),
        "projects_with_50_or_more_passes": len(large),
        "projects": rows,
    }


def examples(projects: dict[str, dict]) -> dict:
    """Proje başına en sık üç sahte ad."""
    found = {}
    for name, entry in projects.items():
        rows = compact([row for row in entry["passes"] if row["category"] in FALSE])
        if rows:
            found[name] = sorted(rows, key=lambda row: (-row[-1], row[0], row[1]))[:3]
    return found


def unresolved_reasons(projects: dict[str, dict]) -> dict[str, int]:
    found: Counter = Counter()
    keys = ("import * from outside", "module __getattr__", "ambiguous module", "not scanned")
    for entry in projects.values():
        for row in entry["passes"]:
            if row["category"] == UNRESOLVED:
                text = row["bound_to"].removeprefix("unresolved:")
                found[next((k for k in keys if text.startswith(k)), "name not found")] += 1
    return dict(sorted(found.items()))


def main(arguments: list[str]) -> int:
    corpus = load_corpus()
    missing = [p.name for p in corpus if not p.scan_root.is_dir()]
    if missing:
        print(f"not fetched: {', '.join(missing)}")
        return 1
    projects = measure_corpus(corpus)
    rows = sample_rows(projects)
    if arguments == ["sample"]:
        drawn = json.loads(SAMPLE_FILE.read_text("utf-8")) if SAMPLE_FILE.exists() else []
        if len(drawn) == len(ROUNDS):
            print("every round is drawn")
            return 1
        seed, size = ROUNDS[len(drawn)]
        known = {item["id"] for part in drawn for item in part["items"]}
        drawn.append({"seed": seed, "items": pick(rows, seed, size, known)})
        text = json.dumps(drawn, indent=1, ensure_ascii=False) + "\n"
        SAMPLE_FILE.write_text(text, encoding="utf-8", newline="\n")
        print(len(drawn[-1]["items"]))
        return 0

    layers = {name: projects[name]["layers"] for name in LAYER_MAPS}
    for label, root in (
        ("examples/layered_project", REPO_ROOT / "examples" / "layered_project"),
        ("this repository", REPO_ROOT),
    ):
        layers[label] = measure_layers(root, load_config(search_from=root))
    fixture = layers["examples/layered_project"]["violations"]["events"]
    if (fixture["all"], fixture[CORRECT]) != (1, 1):
        raise RuntimeError(f"the fixture's only leak must be correct: {fixture}")

    result = summarise(projects) | {
        "unresolved_reasons": unresolved_reasons(projects),
        "layers": layers,
        "examples": examples(projects),
    }
    if SAMPLE_FILE.exists() and VERDICTS_FILE.exists():
        verdicts = json.loads(VERDICTS_FILE.read_text(encoding="utf-8"))
        result["hand_labels"] = [
            {"seed": part["seed"], "before_fix": part.get("before_fix")}
            | agreement(rows, part["items"], verdicts)
            for part in json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
        ]
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    RESULT_FILE.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k in ("total", "hand_labels")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

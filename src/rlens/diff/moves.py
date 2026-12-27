"""Adı değişen ya da taşınan kodun eski adı (`docs/v2-tanim-kararlari.md` K24).

Bulgunun kimliği adı içerir; ad değişince aynı bulgu hem "yeni" hem "çözüldü"
görünür. Burada `head`'in yeni adları `base`'in kaybolan adlarıyla eşlenir.

`analysis.refactoring_types.detect` bu işe yetmez: yeniden adlandırmayı yalnızca
aynı dosyada ve birebir aynı gövdeyle tanır, dosya taşınmasını görmez, adları
modülsüz taşır.

Eşleşme yalnızca **kesin** olduğunda kurulur; kapı sessizce gevşememelidir:

* eski adın tanımı `head`'de yok, yeni adınki `base`'de yoktu,
* satırların en az `STRONG` kadarı ortak,
* bire bir: iki yönde de bu kadar benzeyen ikinci bir aday yok.

Kabı (dosyası ya da sınıfı) eşlenmiş ve adı aynı kalmış birim, kabıyla birlikte
taşınmıştır; gövdesinin ne kadar değiştiğine bakılmaz. Taşınmamış kodda da
bakılmıyor: orada kimlik yalnızca addır.
"""

from __future__ import annotations

import ast
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from rlens.analysis.parser import ParsedModule, parse_file

#: Ortak satır payı: 2 × ortak / toplam. Ölçümü K24'te.
STRONG = 0.8

MODULE = "module"
CLASS = "class"
FUNCTION = "function"

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_DEFINITIONS = (*_FUNCTIONS, ast.ClassDef)


@dataclass
class _Unit:
    kind: str
    container: str
    """Birimin kabı: sınıf ve fonksiyonda modül, metotta sınıf, modülde boş."""

    member: str
    """Kabın içindeki adı, ayırıcısıyla: `:Ad` ya da `.metot`."""

    lines: Counter = field(default_factory=Counter)


@dataclass
class Side:
    """Bir tarafın değişen dosyalarındaki birimler."""

    units: dict[str, _Unit] = field(default_factory=dict)
    """Raporun gösterdiği adlar. Aynı adı taşıyan tanımlar (property ve setter'ı)
    tek birimdir: bulguları da ayrılamaz."""

    defined: set[str] = field(default_factory=set)
    """Tanımı olan bütün adlar; raporlanmayan `if`/`try` altındakiler de."""

    unreadable: set[str] = field(default_factory=set)
    """Ayrıştırılamayan modüller: içlerinde ne olduğu bilinmiyor."""

    def _add(self, subject: str, unit: _Unit, lines: Iterable[str]) -> None:
        self.defined.add(subject)
        self.units.setdefault(subject, unit).lines.update(lines)


def _definitions(node: ast.AST, direct: bool = True) -> Iterator[tuple[ast.AST, bool]]:
    """Gövdedeki tanımlar ve doğrudan gövdede mi oldukları; tanımların içine inmez."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _DEFINITIONS):
            yield child, direct
        else:
            yield from _definitions(child, False)


def _drop_docstrings(tree: ast.AST) -> None:
    for node in ast.walk(tree):
        if isinstance(node, (*_DEFINITIONS, ast.Module)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]


class _Text:
    """Biçimden bağımsız satırlar; girinti atılır, metot fonksiyona dönüşebilir.

    `ast.unparse` yavaştır: fonksiyon bir kez yazılır, sınıfı ve modülü onu paylaşır.
    """

    def __init__(self) -> None:
        self._written: dict[ast.AST, list[str]] = {}

    def of(self, nodes: Iterable[ast.AST]) -> list[str]:
        return [line for node in nodes for line in self._statement(node)]

    def _statement(self, node: ast.AST) -> list[str]:
        if isinstance(node, ast.ClassDef):
            return [f"class {node.name}", *self.of_class(node)]
        if node not in self._written:
            self._written[node] = [s for x in ast.unparse(node).splitlines() if (s := x.strip())]
        return self._written[node]

    def of_class(self, node: ast.ClassDef) -> list[str]:
        return self.of([*node.decorator_list, *node.bases, *node.keywords, *node.body])

    def of_function(self, node) -> list[str]:
        """Adı taşıyan `def` satırının yerine parametreleri, birer satır."""
        arguments = [n for n in ast.walk(node.args) if isinstance(n, ast.arg)]
        written = self._statement(node)
        header = next(i for i, x in enumerate(written) if x.startswith(("def ", "async def ")))
        return [*written[:header], *self.of(arguments), *written[header + 1 :]]


def read_side(root: Path, paths: Iterable[str]) -> Side:
    side = Side()
    for name in sorted(paths):
        parsed = parse_file(root / name, root)
        if not isinstance(parsed, ParsedModule):
            side.unreadable.add(_module_of(name))
            continue
        module, tree = parsed.module, parsed.tree
        _drop_docstrings(tree)
        text = _Text()
        side._add(module, _Unit(MODULE, "", module), text.of(tree.body))
        for node, direct in _definitions(tree):
            subject = f"{module}:{node.name}"
            if not direct:
                side.defined.add(subject)
            elif isinstance(node, _FUNCTIONS):
                side._add(subject, _Unit(FUNCTION, module, f":{node.name}"), text.of_function(node))
            else:
                side._add(subject, _Unit(CLASS, module, f":{node.name}"), text.of_class(node))
            if isinstance(node, ast.ClassDef):
                _add_methods(side, subject, node, direct, text)
    return side


def _add_methods(side: Side, owner: str, node: ast.ClassDef, reported: bool, text: _Text) -> None:
    for method, direct in _definitions(node):
        subject = f"{owner}.{method.name}"
        if reported and direct and isinstance(method, _FUNCTIONS):
            unit = _Unit(FUNCTION, owner, f".{method.name}")
            side._add(subject, unit, text.of_function(method))
        else:
            side.defined.add(subject)


def _module_of(name: str) -> str:
    parts = name.removesuffix(".py").split("/")
    if parts[-1] == "__init__" and len(parts) > 1:
        parts.pop()
    return ".".join(parts)


class _Index:
    """Satırdan birimlere: her çifti karşılaştırmadan benzer adayları bulmak için."""

    def __init__(self, units: dict[str, _Unit]) -> None:
        self.sizes = {subject: unit.lines.total() for subject, unit in units.items()}
        self.postings: dict[str, dict[str, int]] = defaultdict(dict)
        for subject, unit in units.items():
            for line, count in unit.lines.items():
                self.postings[line][subject] = count

    def strong(self, unit: _Unit) -> list[str]:
        shared: Counter = Counter()
        for line, count in unit.lines.items():
            for subject, other in self.postings.get(line, {}).items():
                shared[subject] += min(count, other)
        size = unit.lines.total()
        return [s for s, n in shared.items() if 2 * n >= STRONG * (size + self.sizes[s])]


def former_names(before: Side, after: Side) -> dict[str, str]:
    """`head`'deki yeni ad → `base`'deki eski adı."""
    gone = {
        subject: unit
        for subject, unit in before.units.items()
        if subject not in after.defined and subject.partition(":")[0] not in after.unreadable
    }
    added = {s: u for s, u in after.units.items() if s not in before.defined}
    found: dict[str, str] = {}
    # Önce kaplar: içindekiler adlarıyla onları izler.
    for kind in (MODULE, CLASS, FUNCTION):
        old = {s: u for s, u in gone.items() if u.kind == kind}
        new = {s: u for s, u in added.items() if u.kind == kind}
        for subject, unit in new.items():
            source = found.get(unit.container, "") + unit.member
            if unit.container in found and source in old:
                found[subject] = source
        claimed = set(found.values())
        old_index, new_index = _Index(old), _Index(new)
        for subject, unit in new.items():
            if subject in found:
                continue
            candidates = old_index.strong(unit)
            if len(candidates) != 1 or candidates[0] in claimed:
                continue
            if new_index.strong(old[candidates[0]]) == [subject]:
                found[subject] = candidates[0]
    return found


def former_finding(finding: str, names: dict[str, str]) -> str | None:
    """Aynı türden bulgunun eski adla kimliği; adı değişmediyse `None`."""
    kind, _, rest = finding.partition(" ")
    if kind == "threshold":
        subject, _, metric = rest.rpartition(" ")
        former = names.get(subject)
        return former and f"threshold {former} {metric}"
    if kind == "smell":
        label, _, subject = rest.partition(" @ ")
        former = names.get(subject)
        return former and f"smell {label} @ {former}"
    code, _, places = rest.partition(" ")
    separator = " ↔ " if " ↔ " in places else " → "
    modules = places.split(separator)
    former_modules = [names.get(module, module) for module in modules]
    if former_modules == modules:
        return None
    if separator == " ↔ ":
        former_modules.sort()  # döngünün üyeleri kimlikte sıralıdır
    return f"violation {code} {separator.join(former_modules)}"

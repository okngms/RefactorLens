"""Sınıfların public arayüz kümesi.

İki yerde kullanılır:

* **Koku kuralları.** `data_class` erişimci oranını sorar; erişimcinin ne
  olduğunu tanımlamak için arayüzü bilmek gerekir.
* **Goodhart koruması (Aşama 4).** v1'de bir model, sınıfın tüm public
  arayüzünü silerek dört metriği birden "iyileştirdi" ve 42 test kırıldı.
  `verify` bu kümenin küçülüp küçülmediğine bakacak.

**Public tanımı konvansiyoneldir.** Python'da erişim denetimi yoktur; `_`
öneki "dışarıdan kullanmayın" demenin yerleşik yoludur. Dunder'lar dilin
protokolüdür, arayüz değildir.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from rlens.analysis.class_metrics import (
    assigned_attributes,
    self_parameter,
    walk_receiver_scope,
)
from rlens.analysis.func_metrics import is_overload_stub


@dataclass(frozen=True)
class PublicInterface:
    """Bir sınıfın dışarıya açtığı isimler."""

    methods: tuple[str, ...] = ()
    attributes: tuple[str, ...] = ()
    accessors: tuple[str, ...] = ()
    """Sınıfın kendi attribute'unu tek satırda döndüren metotlar. `data_class` bunu kullanır."""

    @property
    def names(self) -> frozenset[str]:
        return frozenset(self.methods) | frozenset(self.attributes)

    @property
    def size(self) -> int:
        return len(self.names)

    @property
    def accessor_ratio(self) -> float | None:
        """Public metotların kaçta kaçı erişimci? Metot yoksa `None`.

        Sıfır yanıltıcı olurdu: metotsuz bir sınıf "hiç erişimcisi yok" değil,
        "sorulacak metodu yok" durumundadır.
        """
        if not self.methods:
            return None
        return round(len(self.accessors) / len(self.methods), 4)

    def to_dict(self) -> dict:
        return {
            "methods": list(self.methods),
            "attributes": list(self.attributes),
            "accessors": list(self.accessors),
            "size": self.size,
        }


@dataclass
class InterfaceDelta:
    """İki arayüz arasındaki fark. Aşama 4'teki Goodhart koruması bunu kullanır."""

    removed: tuple[str, ...] = ()
    added: tuple[str, ...] = ()
    kept: tuple[str, ...] = field(default_factory=tuple)

    @property
    def shrank(self) -> bool:
        return bool(self.removed)

    def to_dict(self) -> dict:
        return {
            "removed": list(self.removed),
            "added": list(self.added),
            "kept": len(self.kept),
        }


def is_public(name: str) -> bool:
    """Dunder ve `_` önekli adlar arayüzün parçası değildir."""
    return not name.startswith("_")


def _returned_attribute(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    """Gövdesi tek bir `return self.<attr>` ise `<attr>`, değilse `None`.

    Docstring'e izin verilir: belgelenmiş bir erişimci hâlâ erişimcidir.
    Hesaplama yapan, koşul içeren ya da başka nesneye dokunan metot değildir.
    `@staticmethod`'un alıcısı yoktur: `return root.x` başka nesnenin verisidir.
    """
    receiver = self_parameter(node)
    body = [
        statement
        for statement in node.body
        if not (
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Constant)
            and isinstance(statement.value.value, str)
        )
    ]
    if receiver is None or len(body) != 1 or not isinstance(body[0], ast.Return):
        return None
    value = body[0].value
    if (
        isinstance(value, ast.Attribute)
        and isinstance(value.value, ast.Name)
        and value.value.id == receiver
    ):
        return value.attr
    return None


def _collect_methods_and_accessors(node: ast.ClassDef) -> tuple[list[str], list[str]]:
    """Public metotlar ve erişimciler, ilk görülme sırasıyla ve tekrarsız.

    Erişimci, sınıfın **kendi tanımladığı** bir attribute'u döndürür (K19):
    `def scope(self): return self.scope` sınıfın tuttuğu bir değeri vermez.
    """
    methods: list[str] = []
    returned: dict[str, str] = {}
    for item in node.body:
        if (
            isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            and is_public(item.name)
            and not is_overload_stub(item)
        ):
            if item.name not in methods:
                methods.append(item.name)
            attribute = _returned_attribute(item)
            if attribute is not None:
                returned.setdefault(item.name, attribute)
    # Attribute kümesi sınıfı baştan gezer; yalnızca aday varsa hesaplanır.
    own = assigned_attributes(node) if returned else set()
    return methods, [name for name, attribute in returned.items() if attribute in own]


def _collect_class_attributes(node: ast.ClassDef) -> set[str]:
    """Public attribute'lar: sınıf düzeyi atamalar, `__slots__`, metotlarda `self.x = ...`."""
    attrs: set[str] = set()
    # 1. geçiş: sınıf düzeyi atamalar ve `__slots__`
    for item in node.body:
        if isinstance(item, ast.Assign):
            attrs.update(t.id for t in item.targets if isinstance(t, ast.Name) and is_public(t.id))
        elif (
            isinstance(item, ast.AnnAssign)
            and isinstance(item.target, ast.Name)
            and is_public(item.target.id)
        ):
            attrs.add(item.target.id)
        # `__slots__` adın kendisi dunder'dır ama **içeriği** attribute'lardır;
        # `class_metrics` de bu kaynağı sayar, arayüz de saymalı.
        if isinstance(item, (ast.Assign, ast.AnnAssign)):
            targets = item.targets if isinstance(item, ast.Assign) else [item.target]
            if any(isinstance(x, ast.Name) and x.id == "__slots__" for x in targets):
                for el in getattr(item.value, "elts", []):
                    if (
                        isinstance(el, ast.Constant)
                        and isinstance(el.value, str)
                        and is_public(el.value)
                    ):
                        attrs.add(el.value)
    # 2. geçiş: metotlardaki `self.x = ...` yazmaları
    for item in node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        receiver = self_parameter(item)
        if receiver is None:
            continue
        for child in walk_receiver_scope(item, receiver):
            if (
                isinstance(child, ast.Attribute)
                and isinstance(child.value, ast.Name)
                and child.value.id == receiver
                and isinstance(child.ctx, ast.Store)
                and is_public(child.attr)
            ):
                attrs.add(child.attr)
    return attrs


def public_interface(node: ast.ClassDef) -> PublicInterface:
    """Bir sınıfın public metot, attribute ve erişimci kümesi.

    Attribute kaynakları `class_metrics.assigned_attributes` ile aynıdır: sınıf
    düzeyi atamalar, herhangi bir metottaki `self.x = ...` ve `__slots__`.
    Burada yalnızca public olanlar tutulur.

    Her public ad bir kez listelenir. Property getter/setter çifti ve
    `@overload` taslakları aynı adı birden çok kez tanımlar; dışarıya açılan
    ad yine tektir. Tekrar, `accessor_ratio`'nun paydasını şişirirdi.
    İç içe sınıfların `self.x = ...` atamaları dıştaki sınıfın arayüzü
    değildir ve alınmaz.
    """
    methods, accessors = _collect_methods_and_accessors(node)
    attributes = _collect_class_attributes(node)

    return PublicInterface(
        methods=tuple(sorted(methods)),
        attributes=tuple(sorted(attributes)),
        accessors=tuple(sorted(accessors)),
    )


def diff_interfaces(before: PublicInterface, after: PublicInterface) -> InterfaceDelta:
    """İki arayüzü karşılaştırır."""
    old, new = before.names, after.names
    return InterfaceDelta(
        removed=tuple(sorted(old - new)),
        added=tuple(sorted(new - old)),
        kept=tuple(sorted(old & new)),
    )

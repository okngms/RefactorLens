"""Eski import kuralları, dondurulmuş halleriyle: K21'den ve K25'ten öncesi.

`_Resolver` ve `_absolute_name` K21'den, `k21_targets` ve `build_k21_graph` K25'ten
öncedir. K25 öncesinde `from paket import altmodül` pakete de kenar kuruyordu; K21'in
ölçümleri (`cycle_kinds.py`, `import_fix_effect.py`) ve `package_edges.py`'nin
"bugün" sütunu o grafiği ister. Kuralın geri kalanı K21'den beri değişmedi, o yüzden
ürününkidir.

Ürün K21 ile yeni kurala geçti (`rlens.analysis.imports`). Eski ölçümler eski
kuralla yapıldı ve onunla yeniden üretilebilmeli:

* `module_cohesion.py` (K16) bu çözücüyle ölçtü; yeni kuralın K16'nın sonucuna
  etkisi incelenmedi (`FUTURE.md`),
* `cycle_kinds.py` (K21) "bugün" sütununu bununla kurar.

Buradaki **bilinen hatalar bilerek durur**: `_absolute_name` `__init__.py`'de bir
seviye fazla yukarı çıkar, `_Resolver` paket içindeki modülü önekinsiz import'a
bağlar. Düzeltilmez; ürün bu dosyayı kullanmaz.
"""

from __future__ import annotations

import ast
from pathlib import Path
from unittest.mock import patch

from rlens.analysis import imports
from rlens.analysis.imports import ROOT_MODULE, ImportGraph, relative_name
from rlens.analysis.parser import ParsedModule


class _Resolver:
    """Import ifadesindeki adı proje modülüne eşler.

    Eşleme sırayla denenir ve ilk kesin sonuçta durur:

    1. **Tam eşleşme.** `domain.entities` diye bir modül var mı?
    2. **Kök paket kırpma.** Tarama kökü paketin kendisiyse (`rlens arch
       src/rlens`) modül adları paket önekini taşımaz (`verify.diff`) ama kod
       taşır (`rlens.verify.diff`). Bilinen kök paket adı kırpılıp yeniden
       denenir. Yalnızca **bilinen** kök adı kırpılır; rastgele önek atmak
       `os.path` gibi importları proje modülüne eşleyebilirdi. Kök bir alt
       paketse (`pandas/core`) bilinen ad noktalı zincirdir (`pandas.core`,
       bkz. `root_package_name`); önce tam zincir, sonra — eski davranış —
       yalnızca son bileşen kırpılır.
    3. **Sonek eşleşmesi.** `src.domain.entities` gibi tek bir modül bu adla
       bitiyor mu? Birden fazla aday varsa belirsizdir ve kenar kurulmaz.
    4. **Üst paket.** `from domain import entities` biçiminde `domain.entities`
       bir modül olabilir.
    """

    def __init__(self, modules: tuple[str, ...], root_package: str | None = None):
        self._modules = set(modules)
        self._root_package = root_package
        self._by_suffix: dict[str, list[str]] = {}
        for module in modules:
            parts = module.split(".")
            for index in range(len(parts)):
                self._by_suffix.setdefault(".".join(parts[index:]), []).append(module)

    def _root_prefixes(self) -> list[str]:
        """Kırpılabilecek bilinen önekler: tam zincir, sonra son bileşen."""
        if not self._root_package:
            return []
        last = self._root_package.rsplit(".", 1)[-1]
        return [self._root_package] if last == self._root_package else [self._root_package, last]

    def resolve(self, name: str) -> tuple[str | None, str]:
        """Returns: (modül adı ya da None, neden)."""
        if not name:
            return None, "empty import target"
        if name in self._modules:
            return name, ""
        for prefix in self._root_prefixes():
            if name.startswith(prefix + "."):
                stripped = name[len(prefix) + 1 :]
                if stripped in self._modules:
                    return stripped, ""
        candidates = self._by_suffix.get(name, [])
        if len(candidates) == 1:
            return candidates[0], ""
        if len(candidates) > 1:
            return None, f"ambiguous: matches {', '.join(sorted(candidates))}"
        return None, "not a project module"


def _absolute_name(module: ParsedModule, node: ast.ImportFrom) -> str | None:
    """Göreli importu mutlak modül adına çevirir.

    `from .entities import X` → paket + `entities`.
    `from ..core import Y`    → bir üst paket + `core`.
    """
    if node.level == 0:
        return node.module
    parts = module.module.split(".")
    # `__init__` zaten paket adına indirgenmiştir; bir seviye çıkmak yeterlidir.
    base = parts[: len(parts) - node.level]
    if node.module:
        base = base + node.module.split(".")
    return ".".join(base) if base else None


def k21_targets(
    module: ParsedModule,
    node: ast.Import | ast.ImportFrom,
    resolver: imports._Resolver,
    known: set[str],
    root: str,
) -> tuple[list[str], list[str]]:
    """K21'in kuralı: paket kenarı her zaman kurulur. Ürünün `_targets`'ıydı."""
    if isinstance(node, ast.ImportFrom) and node.level > 0:
        # Göreli import'ta belirsizlik yoktur: ad tamdır, yalnızca tam eşleşir.
        is_package = Path(module.path).name == "__init__.py"
        base = relative_name(module.module, is_package, node.level, node.module, root)
        if base is None:
            return [], []
        prefix = f"{base}." if base else ""
        names = [base or ROOT_MODULE, *(prefix + alias.name for alias in node.names)]
        return [name for name in names if name in known], []
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    else:
        # `from pkg import mod` biçiminde `mod` bir alt modül olabilir.
        names = [node.module or "", *(f"{node.module}.{alias.name}" for alias in node.names)]
    found: list[str] = []
    reasons: list[str] = []
    for name in names:
        target, reason = resolver.resolve(name)
        if target is not None:
            found.append(target)
        elif reason != "not a project module":
            reasons.append(f"{name}: {reason}")
    return found, reasons


def build_k21_graph(modules: list[ParsedModule], root_package: str | None = None) -> ImportGraph:
    """K25'ten önceki `build_import_graph`."""
    with patch.object(imports, "_targets", k21_targets):
        return imports.build_import_graph(modules, root_package)

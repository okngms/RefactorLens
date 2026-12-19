"""DAM ve CAM: şema 4'te üründen çıkan iki metrik (K19).

K7, K11 ve K12'nin ölçümleri bu iki tanıma dayanır. O betikler aynı sayıları
üretmeye devam etsin diye fonksiyonlar üründen silinirken **değiştirilmeden**
buraya taşındı. Ürün kodu bu modülü kullanmaz.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

from rlens.analysis.class_metrics import assigned_attributes, class_methods, self_parameter

CAM_INSUFFICIENT_ANNOTATIONS = "insufficient_annotations"
CAM_NO_PARAMETERS = "no_annotated_parameters"


def _is_private(name: str) -> bool:
    """`_x` ve `__x` private sayılır; dunder'lar zaten kümede yoktur."""
    return name.startswith("_")


def _is_strictly_private(name: str) -> bool:
    """Yalnızca `__x` — Python'un ad değiştirme (name mangling) mekanizması."""
    return name.startswith("__")


def dam(node: ast.ClassDef) -> tuple[float | None, float | None]:
    """Private attribute oranı.

    İki değer döner:

    * `dam` — `_x` ve `__x` birlikte. Python konvansiyonunda `_` öneki
      "dışarıdan kullanmayın" demektir ve fiilen private sayılır.
    * `dam_strict` — yalnızca `__x`. Dilin gerçekten koruma sağladığı hal.

    İkisi birlikte verilir çünkü "konvansiyon mu, gerçek koruma mu" sorusu
    tartışmalıdır ve okuyucunun kendi kararını verebilmesi gerekir.

    Attribute yoksa ikisi de `None` — bölme yapılamaz, sıfır da anlamsız olur.
    """
    attributes = assigned_attributes(node)
    if not attributes:
        return None, None

    total = len(attributes)
    loose = sum(1 for name in attributes if _is_private(name)) / total
    strict = sum(1 for name in attributes if _is_strictly_private(name)) / total
    return round(loose, 4), round(strict, 4)


@dataclass(frozen=True)
class CamResult:
    value: float | None
    skipped_reason: str | None
    annotation_coverage: float


def _annotation_key(annotation: ast.expr) -> str:
    """Annotation'ı karşılaştırılabilir bir metne çevirir.

    `list[str]` ile `list[int]` farklı tiplerdir; `ast.unparse` bu ayrımı
    korur. Takma adlar (`Vector = list[float]`) çözülmez — en-iyi-çaba.
    """
    return ast.unparse(annotation)


def cam(node: ast.ClassDef, min_annotation_coverage: float = 0.7) -> CamResult:
    """Metotların parametre tiplerinin sınıf geneline oranlarının ortalaması.

    Klasik tanım **parametre tipleri** üzerinedir. Parametre *isimleri* bambaşka
    bir şey ölçer ve sonucu literatürle karşılaştırılamaz hale getirir; bu yüzden
    isim benzerliğine asla düşülmez.

    Python kod tabanlarının büyük kısmı annotation'sızdır. Böyle bir projede
    CAM'i yine de bir sayıya zorlamak, LLM'e kanıt diye gürültü vermek olurdu —
    bu da aracın ana tezini içeriden çürütürdü. Bu nedenle annotation kapsamı
    eşiğin altındaysa `None` döner ve nedeni raporlanır.

    Parametresiz metotlar ortalamaya katılmaz; tip çeşitliliği hakkında bilgi
    taşımazlar.
    """
    methods = class_methods(node)

    annotated = 0
    total_params = 0
    per_method_types: list[set[str]] = []

    for method in methods:
        receiver = self_parameter(method)
        arguments = method.args.posonlyargs + method.args.args + method.args.kwonlyargs
        if receiver in ("self", "cls") and arguments:
            arguments = arguments[1:]
        for extra in (method.args.vararg, method.args.kwarg):
            if extra is not None:
                arguments.append(extra)

        if not arguments:
            continue

        types = set()
        for argument in arguments:
            total_params += 1
            if argument.annotation is not None:
                annotated += 1
                types.add(_annotation_key(argument.annotation))
        per_method_types.append(types)

    if total_params == 0:
        return CamResult(None, CAM_NO_PARAMETERS, 0.0)

    coverage = annotated / total_params
    if annotated == 0:
        return CamResult(None, CAM_NO_PARAMETERS, 0.0)
    if coverage < min_annotation_coverage:
        return CamResult(None, CAM_INSUFFICIENT_ANNOTATIONS, round(coverage, 4))

    union: set[str] = set()
    for types in per_method_types:
        union |= types
    if not union:  # pragma: no cover - annotated > 0 ise union boş olamaz
        return CamResult(None, CAM_NO_PARAMETERS, round(coverage, 4))

    ratios = [len(types) / len(union) for types in per_method_types if types]
    return CamResult(round(sum(ratios) / len(ratios), 4), None, round(coverage, 4))


def attach(result) -> None:
    """Tarama sonucundaki her sınıf raporuna `dam` ve `cam` değerlerini ekler.

    Dağılım ve kapsama betikleri metriği `getattr(cls, ad)` ile okur; şema 4
    raporunda bu iki alan yoktur.
    """
    from rlens.analysis.class_metrics import iter_module_classes

    nodes = {
        (module.module, node.name, node.lineno): node
        for module in result.modules
        for node in iter_module_classes(module.tree)
    }
    for cls in result.report.iter_classes():
        node = nodes[(cls.module, cls.name, cls.lineno)]
        cls.dam = dam(node)[0]
        cls.cam = cam(node).value

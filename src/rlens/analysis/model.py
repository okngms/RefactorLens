"""Rapor veri sınıfları ve rapor şema sürümü.

`SCHEMA_VERSION` neden burada ve neden kritik (bkz. doküman Bölüm 3):
`verify`, iki JSON raporu karşılaştırarak metrik deltası üretir. Metrik
hesaplama kuralları Aşama 1–5 boyunca değişecektir. Şema sürümü olmasaydı,
farklı kurallarla üretilmiş iki rapor karşılaştırıldığında araç **sessizce
yanlış delta** üretirdi. Bu yüzden her rapor kendi şema sürümünü taşır ve
`verify` uyumsuzlukta uyarıp deltayı "karşılaştırılamaz" işaretler.

Sürüm artırma kuralı: bir metriğin *hesaplama kuralı* değiştiğinde veya rapor
alan yapısı bozucu şekilde değiştiğinde `SCHEMA_VERSION` artırılır.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

#: Tarama raporu formatı sürümü. Paket sürümünden bağımsızdır.
#:
#: v2: sınıflara `layer`, `smells`, `public_interface`; modüllere `ca`/`ce`/
#: `instability`; rapora `violations`. `verify` v1 ve v2 raporlarını
#: karşılaştırmayı reddeder — metrik kuralları aynı kalsa bile eşikler artık
#: katmana bağlı olabilir ve deltanın anlamı değişir.
#:
#: v3 (`docs/v2-tanim-kararlari.md`): alan yapısı aynı, üç alanın **anlamı**
#: değişti. `loc` boş/yorum/docstring satırlarını saymaz (K1); metotsuz sınıfta
#: `lcom4` `null`'dır, `0` değil (K2); `dcc` sınıfın kendi iç içe sınıflarını
#: saymaz (K3). Aynı kod iki şemada farklı sayı verir, bu yüzden `verify` 2 ile
#: 3'ü karşılaştırmaz.
#:
#: v4 (K19): sınıflardan `dam`, `dam_strict`, `cam`, `cam_skipped_reason` çıktı.
#: `public_interface.accessors` ve `data_class` yalnızca sınıfın kendi
#: attribute'unu döndüren metotları sayar; `data_class` DAM istemez. `loc`
#: imzadaki `Doc("...")` belgesini saymaz (K20). Modül fonksiyonunun koku hedefi
#: `modül:fonk` (K18; v3'te `modül.fonk`). `LV-CYCLE` yalnızca modül başı
#: import'larla oluşan döngü, kalanı `deferred_cycles`'ta; import çözümü
#: Python'un kuralıyla, Ca/Ce ve DCC'nin takma adları değişir (K21).
#:
#: v5 (K25): alan yapısı aynı. `from paket import altmodül` artık pakete kenar
#: kurmaz; `ca`, `ce`, `instability`, `LV-CYCLE` ve `deferred_cycles` değişir,
#: pakete giden `LV-DIR`/`LV-SKIP` kalkar. Aynı kodun döngüsü başka modüllerle
#: göründüğü için 4 ile karşılaştırma yanıltırdı.
SCHEMA_VERSION = 5

#: Mimari raporu formatı sürümü. Tarama ve öneri şemalarından **ayrıdır**:
#: ihlal tespiti değişmeden metrik kuralları değişebilir, ya da tersi. Tek sayaç
#: kullanılsaydı birinin değişmesi diğerinin geçmiş raporlarını gereksiz yere
#: geçersiz kılardı.
#:
#: v2 (K21): `LV-CYCLE` yalnızca modül başı import'larla oluşan döngü;
#: `deferred_cycles` alanı eklendi; modül adları Python'un import kuralıyla
#: çözülür, kenarlar ve Ca/Ce değişir.
#:
#: v3 (K25): `from paket import altmodül` pakete kenar kurmaz; kenarlar, döngüler,
#: Ca/Ce, `depth` ve `in_cycle` değişir.
ARCH_SCHEMA_VERSION = 3

#: Öneri raporu formatı sürümü. Taramadan **ayrıdır**: metrik kuralları
#: değişmeden öneri formatı değişebilir, ya da tersi. Tek bir sayı kullanılsaydı
#: birinin değişmesi diğerinin geçmiş raporlarını gereksiz yere geçersiz kılardı.
#:
#: v2: önerilere `target_layer`, `addresses_smells`, tahminlere `confidence`,
#: `status`a `rejected`. Salt alan eklemek `04 §1`'e göre sürüm artırmaz; burada
#: artıran şey **tüketim tarafı**: `verify` kalibrasyonu (Brier/ECE) `confidence`
#: alanına dayanır ve v1 öneri raporlarında bu alan hiç yoktur. Sürüm olmasaydı
#: kalibrasyon, "modelin güveni yok" ile "rapor eski format" arasındaki farkı
#: göremez, sessizce boş bir Brier skoru üretirdi.
#:
#: `experiments/v2/` altındaki ham advise raporları 1 taşır: veri, sürüm
#: artırılmadan önce toplandı. Format v2'nin formatıdır; etiket geçmişe dönük
#: düzeltilmez, çünkü ham deney verisi yeniden yazılmaz.
#:
#: v3 (K27): alan yapısı aynı, `status: rejected`'ın anlamı daraldı. Hedefin modülü
#: yasak yönde zaten import ediyorsa oraya taşıma reddedilmez, nota düşer. Eski dosyalar
#: okunur; `rejected` oranı 2 ile 3 arasında karşılaştırılmaz.
ADVICE_SCHEMA_VERSION = 3

#: Yorum (`explain`) raporu formatı sürümü.
#:
#: Öneri şemasından **ayrı** sürümlenir: `explain` teşhis üretir, `advise` öneri
#: üretir ve ikisi farklı hızda değişecek. Ortak sayı kullanılsaydı öneri
#: şemasındaki her değişiklik, ilgisiz yorum raporlarını da eskitirdi.
EXPLAIN_SCHEMA_VERSION = 1


@dataclass
class FunctionReport:
    """Bir fonksiyon/metot için ölçülen değerler (Aşama 1'de doldurulur)."""

    name: str
    lineno: int
    cyclomatic_complexity: int | None = None
    loc: int | None = None
    param_count: int | None = None
    max_nesting: int | None = None
    entry_point: str | None = None
    """Framework giriş noktası türü (`cli`, `web_route`, `signal_handler`,
    `fixture`), değilse `None`. Parametreleri dış arayüz ya da framework
    tarafından dikte edilmiştir: `too_many_params` üretilmez, `advise`
    parametre eşiğini hedef gerekçesi saymaz. Metrik değişmez.
    Bkz. `analysis.entry_points`. Alan eklemek şema sürümü artırmaz (`04` §1)."""

    annotation_coverage: float | None = None
    """Annotation'lı parametre yuvası payı (yuvalar `param_count` ile aynı);
    yuva yoksa `None`. Betimseldir, yönü yoktur (`v2-tanim-kararlari.md` K11)."""

    returns_annotated: bool | None = None
    """Dönüş annotation'ı yazılmış mı."""

    dynamic_sites: int = 0
    """Statik analizin hedefini göremediği nokta sayısı: sabit olmayan adlı
    `getattr`/`setattr`/`delattr`/`hasattr`, `eval`/`exec`, dinamik import,
    kendi `**kwargs`'ının aktarılması. Betimseldir, eşiği yok
    (`v2-tanim-kararlari.md` K13)."""

    duck_coupling: int | None = None
    """Parametreler üzerinden erişilen farklı `(parametre, attribute)` çifti:
    fonksiyonun argümanlarından beklediği arayüzün genişliği. Parametre yoksa
    `None`. Betimseldir, eşiği yok (`v2-tanim-kararlari.md` K14)."""

    cyclomatic_complexity_with_nested: int | None = None
    """CC, iç fonksiyonların karar noktalarıyla birlikte; iç fonksiyon yoksa
    CC'ye eşit. Betimseldir: eşiği ve kokusu yok, terminalde gösterilmez (K22)."""


@dataclass
class ClassReport:
    """Bir sınıf için ölçülen metrikler (Aşama 1'de doldurulur).

    `None` değerler "hesaplanamadı" demektir, "sıfır" değil.
    """

    name: str
    module: str
    lineno: int
    nom: int | None = None
    wmc: int | None = None
    lcom4: int | None = None
    dcc: int | None = None
    annotation_coverage: float | None = None
    """Raporlanan metotların bütün parametre yuvaları üzerinden annotation payı;
    yuva yoksa `None` (K11)."""
    dynamic_attribute_hooks: bool = False
    """Sınıf gövdesinde `__getattr__`, `__getattribute__` ya da `__setattr__`
    tanımlı mı: attribute erişimi statik olarak izlenemez (K13)."""
    stub_methods: int = 0
    """Gövdesi taslak olan metot adı sayısı (`pass`, `...`, `return None`,
    `raise NotImplementedError`). Adların en az yarısı taslaksa sınıf bir
    arayüzdür ve `god_class` verilmez (`docs/v2-tanim-kararlari.md` K10).
    Alan eklemek şema sürümü artırmaz (`04` §1)."""
    methods: list[FunctionReport] = field(default_factory=list)

    layer: str | None = None
    """Sınıfın modülünün katmanı. `--no-arch` ile ya da çıkarılamazsa `None`."""

    layer_source: str | None = None
    layer_confidence: float | None = None
    smells: list[dict] = field(default_factory=list)
    public_interface: dict | None = None

    @property
    def qualified_name(self) -> str:
        """`verify` deltalarında sınıfları eşleştirmek için kullanılan kimlik."""
        return f"{self.module}:{self.name}"


@dataclass
class ModuleReport:
    path: str
    module: str
    classes: list[ClassReport] = field(default_factory=list)
    functions: list[FunctionReport] = field(default_factory=list)

    layer: str | None = None
    layer_source: str | None = None
    layer_confidence: float | None = None
    ca: int | None = None
    ce: int | None = None
    instability: float | None = None
    smells: list[dict] = field(default_factory=list)
    """Modül düzeyi fonksiyonların kokuları."""

    function_count: int = 0
    """`functions` uzunluğu. Metotlar sayılmaz (K23)."""

    class_count: int = 0
    """`classes` uzunluğu (K23)."""

    total_complexity: int = 1
    """Dosyadaki bütün karar noktaları + 1; CC'lerin toplamı değildir (K23).

    Eşiksiz ve yalnızca JSON'da. `verify` karşılaştırmaz: kodu başka dosyaya
    taşımak burada düşüş, orada artış gösterir."""


@dataclass
class ProjectReport:
    """Bir `scan` çalışmasının tam çıktısı."""

    root: str
    generated_at: str
    rlens_version: str
    schema_version: int = SCHEMA_VERSION
    modules: list[ModuleReport] = field(default_factory=list)
    skipped_files: list[dict[str, str]] = field(default_factory=list)

    violations: list[dict] = field(default_factory=list)
    """Mimari ihlaller. `--no-arch` ile boş kalır."""

    deferred_cycles: list[dict] = field(default_factory=list)
    """Ertelenmiş import'la kapanan döngüler; ihlal değildir (K21)."""

    arch_notes: list[str] = field(default_factory=list)
    arch_enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        """JSON'a yazılabilir sözlük. `schema_version` kökte ve ilk sıradadır."""
        return asdict(self)

    def iter_classes(self):
        for module in self.modules:
            yield from module.classes

    def iter_smells(self):
        """Sınıf ve modül düzeyi tüm koku etiketleri."""
        for module in self.modules:
            yield from module.smells
            for cls in module.classes:
                yield from cls.smells

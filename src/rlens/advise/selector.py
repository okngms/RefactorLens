"""En sorunlu N hedefin seçimi.

`advise` her sınıfa bakmaz: bir LLM çağrısı hem yavaş hem maliyetlidir ve
sorunsuz koda öneri istemek gürültü üretir. Bu modül eşik ihlallerine göre bir
sıralama kurar ve yalnızca ilk N hedefi seçer.

**Kritik tasarım kararı: ham eşik sayıları buradan çıkmaz.** Hedefler yalnızca
ihlal *seviyesini* (`warn` / `critical`) taşır. Modelin "LCOM4'ü 2'nin altına
indir" gibi bir sayıyı bilmesi, tasarımı düzeltmek yerine sayıyı tatmin etmeyi
öğrenmesine yol açar — projenin uyardığı Goodhart tuzağı tam olarak budur.
Model neyin sorunlu olduğunu bilir, eşiğin kaç olduğunu bilmez.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace

from rlens.analysis.model import ClassReport, FunctionReport, ModuleReport, ProjectReport
from rlens.analysis.thresholds import class_violations, function_violations
from rlens.config import Config
from rlens.hotspots.churn import History
from rlens.hotspots.score import FileHistory, MeasuredFile, file_histories

#: İhlal seviyelerinin puan ağırlıkları.
#: `critical` üç kat sayılır: bir metriği ciddi biçimde aşan sınıf, üç metriği
#: kıl payı aşandan daha acildir.
_LEVEL_WEIGHTS = {"warn": 1, "critical": 3}


@dataclass(frozen=True)
class AdviceTarget:
    """`advise` için seçilmiş tek bir hedef (sınıf veya modül düzeyi fonksiyon)."""

    kind: str
    """`"class"` veya `"function"`."""

    module: str
    name: str
    lineno: int

    threshold_flags: dict[str, str] = field(default_factory=dict)
    """Metrik adı → `"warn"` / `"critical"`. Eşik **sayıları** burada yoktur."""

    metrics: dict[str, float | int | None] = field(default_factory=dict)
    """Ölçülen değerler. `None` "hesaplanamadı" demektir."""

    score: int = 0

    layer: str | None = None
    layer_source: str | None = None
    layer_confidence: float | None = None
    smells: list[dict] = field(default_factory=list)
    """Bu hedefin koku etiketleri. Modele sayı yerine durum vermek için."""

    violations: list[dict] = field(default_factory=list)
    """Hedefin modülünü ilgilendiren mimari ihlaller."""

    path: str | None = None
    """Dosya, tarama köküne göre. `collect_targets` doldurur."""

    file_history: FileHistory | None = None
    """Yalnızca `--by hotspot` ile dolar; prompt bloğu da buradan yazılır."""

    @property
    def smell_labels(self) -> list[str]:
        return [smell["label"] for smell in self.smells]

    @property
    def qualified_name(self) -> str:
        return f"{self.module}:{self.name}"

    @property
    def severity(self) -> str:
        """Hedefin en ağır eşik ihlali seviyesi."""
        return "critical" if "critical" in self.threshold_flags.values() else "warn"


def score_violations(violations: dict[str, str]) -> int:
    """İhlal sözlüğünü tek bir aciliyet puanına indirger."""
    return sum(_LEVEL_WEIGHTS.get(level, 0) for level in violations.values())


def _class_metrics(report: ClassReport) -> dict[str, float | int | None]:
    return {
        "NOM": report.nom,
        "WMC": report.wmc,
        "LCOM4": report.lcom4,
        "DCC": report.dcc,
    }


def _function_metrics(report: FunctionReport) -> dict[str, float | int | None]:
    return {
        "CC": report.cyclomatic_complexity,
        "LOC": report.loc,
        "PARAMS": report.param_count,
        "NESTING": report.max_nesting,
    }


def _complexity_of(target: AdviceTarget) -> int:
    """Eşit puanlı hedefler arasında sıralama ölçütü."""
    value = target.metrics.get("WMC") if target.kind == "class" else target.metrics.get("CC")
    return int(value or 0)


def _advice_violations(report: FunctionReport, config: Config) -> dict[str, str]:
    """Öneri için eşik gerekçeleri: giriş noktasında parametre sayısı hariç.

    Terminal metriği olduğu gibi gösterir (`function_violations`). Ama bir CLI
    komutunun parametreleri kullanıcıya açılan seçeneklerdir; modele "parametre
    sayısını azalt" dedirtmek arayüzü değiştirmeyi önermek olur. Diğer eşikler
    (CC, iç içelik) giriş noktası için de geçerlidir.
    """
    violations = function_violations(report, config)
    if report.entry_point is not None:
        violations.pop("param_count", None)
    return violations


def _function_smells(module: ModuleReport, function: FunctionReport) -> list[dict]:
    """Modül fonksiyonunun kokuları; hedef adı `modül:fonk` ile tam eşleşir."""
    name = f"{module.module}:{function.name}"
    return [smell for smell in module.smells if smell["target"] == name]


def collect_targets(report: ProjectReport, config: Config) -> list[AdviceTarget]:
    """En az bir eşiği aşan tüm hedefler, puanlarıyla birlikte.

    Sınıflar ve modül düzeyi fonksiyonlar birlikte değerlendirilir. Metotlar
    ayrı hedef sayılmaz: bir metot sorunluysa, bağlamı sınıfıdır ve öneri sınıf
    üzerinden verilmelidir.
    """
    targets: list[AdviceTarget] = []

    module_violations: dict[str, list[dict]] = {}
    for violation in report.violations:
        source = violation.get("source", "")
        # `LV-LEAK` kaynağı `modül:Sınıf.metot` biçimindedir.
        module_key = source.split(":")[0]
        module_violations.setdefault(module_key, []).append(violation)

    for module in report.modules:
        related = module_violations.get(module.module, [])
        for cls in module.classes:
            violations = class_violations(cls, config)
            if violations:
                targets.append(
                    AdviceTarget(
                        kind="class",
                        module=module.module,
                        name=cls.name,
                        lineno=cls.lineno,
                        threshold_flags=violations,
                        metrics=_class_metrics(cls),
                        score=score_violations(violations),
                        layer=cls.layer,
                        layer_source=cls.layer_source,
                        layer_confidence=cls.layer_confidence,
                        smells=list(cls.smells),
                        violations=list(related),
                        path=module.path,
                    )
                )

        for fn in module.functions:
            violations = _advice_violations(fn, config)
            if violations:
                targets.append(
                    AdviceTarget(
                        kind="function",
                        module=module.module,
                        name=fn.name,
                        lineno=fn.lineno,
                        threshold_flags=violations,
                        metrics=_function_metrics(fn),
                        score=score_violations(violations),
                        layer=module.layer,
                        layer_source=module.layer_source,
                        layer_confidence=module.layer_confidence,
                        smells=_function_smells(module, fn),
                        violations=list(related),
                        path=module.path,
                    )
                )

    return targets


def rank_targets(targets: list[AdviceTarget]) -> list[AdviceTarget]:
    """Hedefleri aciliyete göre sıralar.

    Sıra: puan (azalan) → karmaşıklık (azalan) → nitelikli ad (artan).

    Son ölçüt kararlılık içindir: aynı proje iki kez taranınca aynı hedefler
    aynı sırada seçilmelidir, yoksa iki `advise` çalıştırmasını karşılaştırmak
    imkânsızlaşır.
    """
    return sorted(
        targets,
        key=lambda t: (-t.score, -_complexity_of(t), t.qualified_name),
    )


def rank_by_hotspot(
    targets: list[AdviceTarget], report: ProjectReport, history: History
) -> list[AdviceTarget]:
    """Turlu sıra (K26): skor sırasıyla her dosyanın ilk hedefi, sonra ikinciler...

    Düz skor sırası ilk hedeflerin hepsini tek dosyadan seçiyordu: skor dosyanındır.
    Dosya içinde ve eşit skorda `rank_targets` sırası geçerlidir. Hiçbir hedef elenmez:
    skoru 0 olanlar (değişmemiş ya da HEAD'de olmayan dosya) bütün turlardan sonradır.
    """
    measured = [MeasuredFile(m.path, m.module, m.total_complexity) for m in report.modules]
    files = file_histories(measured, history)
    seen: Counter[str] = Counter()
    keyed = []
    for target in rank_targets(targets):
        found = files[target.path]
        turn = seen[target.path] if found.score else len(targets)
        seen[target.path] += 1
        keyed.append(((turn, -found.score), replace(target, file_history=found)))
    return [target for _, target in sorted(keyed, key=lambda pair: pair[0])]


def select_targets(
    report: ProjectReport,
    config: Config,
    top_n: int | None = None,
    history: History | None = None,
) -> list[AdviceTarget]:
    """En sorunlu ilk N hedefi döndürür.

    Args:
        report: Tamamlanmış tarama raporu.
        config: Eşikler ve `advise.top_n` buradan okunur.
        top_n: Config'i geçersiz kılan sınır (CLI bayrağı için).
        history: Verilirse adaylar aynı kalır, sıra `rank_by_hotspot`'tur.
    """
    limit = top_n if top_n is not None else config.advise.top_n
    targets = collect_targets(report, config)
    if history is not None:
        return rank_by_hotspot(targets, report, history)[:limit]
    return rank_targets(targets)[:limit]


def target_for(report: ProjectReport, config: Config, qualified_name: str) -> AdviceTarget | None:
    """Adı verilen sınıf veya fonksiyon için hedef kurar.

    `collect_targets` yalnızca eşik aşan öğeleri döndürür — `advise` için doğru
    davranış budur, sorunsuz koda öneri istemek gürültü üretir.

    Deney farklı bir şey ister: hedefler **önceden sabitlenmiş** olmalıdır.
    Seçiciye bırakılırsa hedef kümesi eşiklere, eşikler config'e bağlı kalır;
    biri bir eşiği değiştirdiğinde deneyin hedefleri sessizce değişir ve
    toplanan veri karşılaştırılamaz hale gelir.

    Bu yüzden eşik aşmayan bir öğe de hedef olabilir. `threshold_flags` yine
    doldurulur; boş olması bir sorun değil, bir bilgidir.
    """
    module_violations: dict[str, list[dict]] = {}
    for violation in report.violations:
        key = violation.get("source", "").split(":")[0]
        module_violations.setdefault(key, []).append(violation)

    for module in report.modules:
        related = module_violations.get(module.module, [])

        for cls in module.classes:
            if f"{module.module}:{cls.name}" != qualified_name:
                continue
            flags = class_violations(cls, config)
            return AdviceTarget(
                kind="class",
                module=module.module,
                name=cls.name,
                lineno=cls.lineno,
                threshold_flags=flags,
                metrics=_class_metrics(cls),
                score=score_violations(flags),
                layer=cls.layer,
                layer_source=cls.layer_source,
                layer_confidence=cls.layer_confidence,
                smells=list(cls.smells),
                violations=list(related),
            )

        for function in module.functions:
            if f"{module.module}:{function.name}" != qualified_name:
                continue
            flags = _advice_violations(function, config)
            return AdviceTarget(
                kind="function",
                module=module.module,
                name=function.name,
                lineno=function.lineno,
                threshold_flags=flags,
                metrics=_function_metrics(function),
                score=score_violations(flags),
                layer=module.layer,
                layer_source=module.layer_source,
                layer_confidence=module.layer_confidence,
                smells=_function_smells(module, function),
                violations=list(related),
            )
    return None


def available_targets(report: ProjectReport) -> list[str]:
    """Projede hedef olabilecek tüm nitelikli adlar. Hata mesajları için."""
    names = []
    for module in report.modules:
        names += [f"{module.module}:{cls.name}" for cls in module.classes]
        names += [f"{module.module}:{fn.name}" for fn in module.functions]
    return sorted(names)

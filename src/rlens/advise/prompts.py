"""Prompt şablonları ve çıktı şeması.

**Projenin ana tezi buradadır.** Modele ham kod tek başına verilmez: önce
ölçülmüş metrikler kanıt olarak sunulur, sonra her önerinin bir metriğe
bağlanması ve **ölçülebilir bir tahmin** içermesi zorunlu tutulur.

İki kural özellikle dikkatle korunmalıdır:

* **Ham eşik sayıları prompt'a girmez.** Model yalnızca `warn` / `critical`
  işaretini görür. "LCOM4'ü 2'nin altına indir" bilgisi verilseydi, model
  tasarımı düzeltmek yerine sayıyı tatmin etmeyi öğrenebilirdi.
* **`expected_effect` serbest metin değildir.** Yalnızca tanımlı metrik adları
  ve `up` / `down` / `same` yönleri kabul edilir. Serbest metin bırakılsaydı
  Faz 4'te tahminin tutup tutmadığı makine tarafından karşılaştırılamazdı.
"""

from __future__ import annotations

import json

from rlens.advise.context import PromptContext

#: Hedef türü → o hedefte ölçülen metrikler.
#:
#: `verify` bir tahmini ancak hedefin türünde ölçülen metrikle denetleyebilir.
#: Fonksiyon hedefinde LCOM4 tahmini istemek, doğrulanamayacak bir iddia
#: istemektir (`experiments/hardening/friction.md` F3).
METRICS_BY_KIND = {
    "class": ("NOM", "WMC", "LCOM4", "DCC"),
    "function": ("CC", "LOC", "PARAMS", "NESTING"),
}

#: Aracın bütün metrik adları, hedef türünden bağımsız.
VALID_METRICS = METRICS_BY_KIND["class"] + METRICS_BY_KIND["function"]

#: `expected_effect.direction` alanında kabul edilen değerler.
VALID_DIRECTIONS = ("up", "down", "same")

SYSTEM_INSTRUCTION = """\
You are a Python refactoring reviewer. You are given a code unit together with \
object-oriented design metrics measured from it by static analysis.

Rules you must follow:

1. Ground every suggestion in the measurements. Each suggestion must name at \
least one metric it addresses. Do not offer advice that the metrics do not support.
2. For every suggestion, predict its measurable effect. State, for each metric \
you expect to change, whether it will go up, down, or stay the same. Be honest \
about trade-offs: splitting a class often lowers LCOM4 while raising DCC.
3. Do not invent code that is not shown to you. Where a body has been omitted, \
say so rather than guessing what it contained.
4. Prefer a small number of substantial suggestions over many superficial ones.
5. When architectural context is given, respect the layer rules. If a \
responsibility moves, name the destination layer.
6. Reply with a single JSON object and nothing else. No prose before or after, \
no markdown fences.
"""

_METRIC_GLOSSARY = {
    "NOM": "number of methods (dunders excluded)",
    "WMC": "sum of cyclomatic complexity over those methods",
    "LCOM4": "connected components in the method-attribute graph; 1 is cohesive",
    "DCC": "number of distinct project-internal classes referenced",
    "CC": "cyclomatic complexity",
    "LOC": "lines of code; blank lines, comments and docstrings excluded",
    "PARAMS": "parameter count",
    "NESTING": "deepest nesting level",
}


#: Şemadaki örnek: (gerekçe metrikleri, tahminler). Örnek yalnızca o türde
#: ölçülen metrikleri kullanır; model şemadaki değerleri kopyalayabiliyor.
_SCHEMA_EXAMPLE = {
    "class": (["LCOM4", "DCC"], [("LCOM4", "down", 0.8), ("DCC", "up", 0.5)]),
    "function": (["CC", "NESTING"], [("CC", "down", 0.8), ("PARAMS", "same", 0.5)]),
}


def output_schema(*, kind: str = "class", architectural: bool = False) -> dict:
    """Modelden istenen JSON yapısı, hedef türüne uygun örnek değerlerle.

    `confidence` **opsiyoneldir** ve yokluğu öneriyi düşürmez: kalibrasyon
    ölçümü değerlidir ama zorunlu tutmak, veremeyeceği bir sayıyı uyduran
    modellerle sonucu kirletir.
    """
    links, effects = _SCHEMA_EXAMPLE[kind]
    suggestion = {
        "title": "Short imperative title",
        "rationale_metric_link": list(links),
        "expected_effect": [
            {"metric": metric, "direction": direction, "confidence": confidence}
            for metric, direction, confidence in effects
        ],
        "sketch": "How to carry out the change, in prose or brief code.",
    }
    if architectural:
        suggestion["addresses_smells"] = ["god_class"]
        suggestion["target_layer_after"] = "application"
        suggestion["constraints_respected"] = True

    return {
        "target": "module:Name",
        "diagnosis": "One paragraph on what the measurements indicate.",
        "suggestions": [suggestion],
        "risk_notes": "What could break, or why this might not be worth doing.",
    }


#: Koku kanıtından prompt'a basılabilecek anahtarlar.
#:
#: **Beyaz liste, kara liste değil.** Yeni bir koku eklendiğinde varsayılan
#: davranış *sızdırmamak* olmalıdır; kara liste, listelenmemiş her yeni alanı
#: sessizce geçirir ve `dcc_threshold` gibi bir ad tam olarak böyle sızmıştı.
EVIDENCE_KEYS = frozenset(
    {
        "nom",
        "wmc",
        "lcom4",
        "dcc",
        "cc",
        "loc",
        "params",
        "nesting",
        "layer",
        "envied",
        "accesses_to_other",
        "accesses_to_self",
        "ratio",
        "accessor_ratio",
        "module_has_violation",
    }
)


def format_evidence_fields(evidence: dict) -> str:
    """Koku kanıtını prompt için biçimlendirir.

    Yalnızca beyaz listedeki ölçüm anahtarları basılır. Eşikler
    `evidence["thresholds"]` altında yaşar ve **hiçbir koşulda** basılmaz.
    """
    parts = [
        f"{key}={value}"
        for key, value in evidence.items()
        if key in EVIDENCE_KEYS and not isinstance(value, (dict, list))
    ]
    return ", ".join(parts)


#: Mimari blokta gösterilen en çok ihlal ve en çok koku. Blok
#: `budget.max_tokens_per_call` hesabına girmez; sınırsız liste istemi büyütürdü.
MAX_LISTED = 10


def _capped(items: list[dict]) -> tuple[list[dict], list[str]]:
    """(gösterilecekler, kalanların sayısını söyleyen satır); sıra değişmez."""
    hidden = len(items) - MAX_LISTED
    return items[:MAX_LISTED], [f"  - ... and {hidden} more"] if hidden > 0 else []


def _own_first(target) -> list[dict]:
    """Kesilecek koku listesinde hedefin kendi kokuları metotlarınkinden önce gelir.

    `layer_misfit` ölçümde en son eklenir; sıra korunsaydı çok metotlu sınıfta
    düşen o olurdu. Kesilmeyen listenin sırası değişmez.
    """
    if len(target.smells) <= MAX_LISTED:
        return target.smells
    own = target.qualified_name
    return sorted(target.smells, key=lambda smell: smell.get("target", own) != own)


def format_architecture(target, scheme) -> str:
    """Mimari bağlam bloğu.

    Katmanı bilinmeyen hedef için blok **üretilmez**: "layer: unknown" satırı
    modele bilgi vermez, yalnızca gürültü ekler ve A/B karşılaştırmasını
    bulanıklaştırır.
    """
    if not target.layer:
        return ""

    confidence = target.layer_confidence or 0.0
    source = target.layer_source or "unknown"
    allowed = scheme.allowed.get(target.layer, ())
    forbidden = [layer for layer in scheme.layers if layer != target.layer and layer not in allowed]

    lines = [
        "## Architectural context",
        f"Target layer: {target.layer} ({source}, confidence {confidence:.2f})",
        f"{target.layer} may import: {', '.join(allowed) or 'nothing'}",
        f"{target.layer} must NOT import: {', '.join(forbidden) or 'nothing'}",
    ]

    if target.violations:
        lines.append("Open violations involving this module:")
        shown, rest = _capped(target.violations)
        for violation in shown:
            alias = violation.get("alias", "")
            tentative = " (tentative)" if violation.get("tentative") else ""
            lines.append(
                f"  - {violation['code']} ({alias}) "
                f"{violation['source']} → {violation['target']}{tentative}"
            )
        lines += rest

    if target.smells:
        lines.append("Smell labels:")
        shown, rest = _capped(_own_first(target))
        for smell in shown:
            evidence = format_evidence_fields(smell.get("evidence", {}))
            lines.append(f"  - {smell['label']} ({evidence})")
            if smell.get("note"):
                lines.append(f"    note: {smell['note']}")
        lines += rest

    return "\n".join(lines)


def format_file_history(target) -> str:
    """Dosyanın değişiklik sayısı; yalnızca `--by hotspot` ile ve sayı biliniyorsa.

    Skor, sıra ve "hotspot" sözü yazılmaz: modele olgu verilir, yargı değil. Geçmiş
    eksikse sayı yanlış olabilir, alt sınır bile değildir ("at least" yazılmaz): bulunan
    sayı ve gerçeğin farklı olabileceği söylenir. O durumda 0 bilgi taşımaz, yazılmaz.
    """
    found = target.file_history
    if found is None or found.changes is None:
        return ""
    if not found.counts_complete and not found.changes:
        return ""
    commits = f"{found.changes} {'commit' if found.changes == 1 else 'commits'}"
    file = f"file that contains this {target.kind}"
    if found.counts_complete:
        fact, doubt = f"The {file} was changed by {commits}", ""
    else:
        fact = f"{commits} {'was' if found.changes == 1 else 'were'} found that changed the {file}"
        doubt = (
            "Part of the git history is not available, or some file renames could not be "
            "followed, so the real number may differ. "
        )
    return (
        "## Change history\n"
        f"{fact} in the {found.days} days up to the repository's last commit, merges not "
        f"counted. {doubt}The number is for the whole file, not for this {target.kind} alone."
    )


#: Metrik hesaplama kurallarının kısa biçimi (`--metric-rules`).
#:
#: FINDINGS-1'de modeller yapısal metriklerde 0/7 yanıldı ve her ıskalama
#: **kapsam hatasıydı**: kod tabanı hakkında düşünüp varlık hakkında konuştular.
#: Bu blok o boşluğu doğrudan hedefler. **Eşik sayıları yine yoktur.**
METRIC_RULES = """\
## How these metrics are computed

Every metric below is measured **on this entity alone**, not across the project.

- NOM: methods defined on this class, dunders excluded. A method that delegates
  to another object still counts.
- WMC: sum of cyclomatic complexity over those same methods.
- LCOM4: connected components in the method-attribute graph. Two methods are
  connected if they touch a common `self.<attr>` or call one another. A method
  left behind as a wrapper still touches whatever attribute it delegates through.
- DCC: distinct project-internal classes referenced **by this class**. Moving a
  collaborator out lowers it; the project gaining a class does not raise it.
- CC / LOC / PARAMS / NESTING: measured on the function itself. Lines moved to a
  helper leave this function.
"""


def format_evidence(context: PromptContext) -> str:
    """Metrik kanıt bloğu.

    Ölçülen değerler ve ihlal işaretleri yer alır; **eşik sayıları yer almaz.**
    Hesaplanamayan metrikler `not computed` olarak geçer, sıfır olarak değil.
    """
    target = context.target
    lines = [f"Target: {target.qualified_name}  ({target.kind})", "", "Measurements:"]

    for metric, value in target.metrics.items():
        shown = "not computed" if value is None else value
        flag = target.threshold_flags.get(metric.lower())
        if flag is None:
            flag = target.threshold_flags.get(_violation_key(metric), None)
        marker = f"  [{flag.upper()}]" if flag else ""
        glossary = _METRIC_GLOSSARY.get(metric, "")
        lines.append(f"  {metric} = {shown}{marker}    # {glossary}")

    lines += [
        "",
        "[WARN] and [CRITICAL] mark values flagged by the project's thresholds.",
        "The threshold values themselves are deliberately not shown: aim at the "
        "design problem, not at a number.",
    ]

    if context.truncated:
        lines += [
            "",
            "NOTE: the code below is incomplete. The following were omitted to fit "
            "the context budget:",
        ]
        lines += [f"  - {note}" for note in context.truncation_notes]
        lines.append("Take this into account and do not guess at omitted code.")

    return "\n".join(lines)


def _violation_key(metric: str) -> str:
    """Metrik adı → config'teki eşik anahtarı."""
    return {
        "CC": "cyclomatic_complexity",
        "PARAMS": "max_params",
        "NESTING": "max_nesting",
    }.get(metric, metric.lower())


def build_user_prompt(
    context: PromptContext,
    *,
    scheme=None,
    metric_rules: bool = False,
) -> str:
    """Modele gönderilecek kullanıcı mesajı.

    Args:
        context: Hedef ve kodu.
        scheme: Katman şeması. Verilirse mimari bağlam bloğu eklenir;
            `--no-arch-context` bunu düşürür (5a'nın A/B ekseni).
        metric_rules: Hesaplama kuralları bloğu eklensin mi (5b'nin A/B ekseni).
    """
    kind = context.target.kind
    architecture = format_architecture(context.target, scheme) if scheme else ""

    parts = [format_evidence(context)]
    if architecture:
        parts.append(architecture)
    # Bilgi hedeften gelir, ayrı seçenek değildir: dry-run, önbellek tahmini ve
    # gerçek çağrı aynı hedefi alır, blok birinde unutulamaz.
    if history := format_file_history(context.target):
        parts.append(history)
    if metric_rules:
        parts.append(METRIC_RULES)
    parts += [
        "Code:\n```python\n" + context.as_text() + "\n```",
        "Allowed metric names: " + ", ".join(METRICS_BY_KIND[kind]),
        "Allowed directions: " + ", ".join(VALID_DIRECTIONS),
        "Reply with exactly this JSON structure:\n"
        + json.dumps(output_schema(kind=kind, architectural=bool(architecture)), indent=2),
    ]
    return "\n\n".join(parts)


def build_repair_prompt(
    raw_reply: str, error: str, *, kind: str = "class", architectural: bool = False
) -> str:
    """Bozuk JSON için tek seferlik onarım isteği.

    Yeni bir öneri istenmez — yalnızca var olan cevabın geçerli JSON'a
    çevrilmesi istenir. Yeniden üretim istenseydi, ikinci cevap birincisinden
    farklı olur ve hangisinin değerlendirildiği belirsizleşirdi.
    """
    return (
        "Your previous reply could not be parsed as the required JSON.\n"
        f"Error: {error}\n\n"
        "Return the same content as a single valid JSON object matching the "
        "structure below. Do not add new suggestions, do not change the meaning, "
        "do not wrap it in markdown fences.\n\n"
        "Required structure:\n"
        + json.dumps(output_schema(kind=kind, architectural=architectural), indent=2)
        + "\n\n"
        f"Your previous reply:\n{raw_reply}"
    )

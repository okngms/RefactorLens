"""PR yorumunda bulgu satırları: aynı hedefin aynı nedenli bulguları tek satır.

`too_many_params` ile PARAMS aşımı, `long_method` ile CC aşımı aynı şeyi iki kez
söyler. Satır ikisinin de adını ve ölçülen değeri taşır; eşik değeri yazılmaz.
JSON ve terminal bulguları tek tek vermeye devam eder.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from rlens.analysis.smells import GOD_CLASS, LAYER_MISFIT, LONG_METHOD, TOO_MANY_PARAMS

#: Koku → tanımındaki ölçüler. Bu ölçülerin eşik aşımı kokuyla aynı satırdadır
#: (LOC'un eşik bulgusu yoktur, yalnızca değeri gösterilir).
_CAUSES = {
    TOO_MANY_PARAMS: ("PARAMS",),
    LONG_METHOD: ("CC", "LOC"),
    GOD_CLASS: ("NOM", "WMC", "LCOM4"),
    LAYER_MISFIT: ("DCC",),
}


def split(finding: str) -> tuple[str, str, str]:
    """`(tür, hedef, ad)`: ad koku etiketi ya da metriktir; ihlalde hedef bütün kimlik."""
    kind, _, rest = finding.partition(" ")
    if kind == "threshold":
        subject, _, metric = rest.rpartition(" ")
        return kind, subject, metric
    if kind == "smell":
        label, _, subject = rest.partition(" @ ")
        return kind, subject, label
    return kind, finding, ""


def group(items: Iterable[str]) -> list[list[str]]:
    """Aynı hedefin aynı nedenli bulguları bir arada, koku önde."""
    by_subject: dict[str, list[str]] = defaultdict(list)
    for item in sorted(items):
        by_subject[split(item)[1]].append(item)
    groups = []
    for found in by_subject.values():
        rest = list(found)
        for item in found:
            kind, _, label = split(item)
            if kind != "smell":
                continue
            causes = _CAUSES.get(label, ())
            same = [f for f in rest if split(f)[0] == "threshold" and split(f)[2] in causes]
            groups.append([item, *same])
            rest = [f for f in rest if f != item and f not in same]
        groups += [[item] for item in rest]
    return groups


def _shown(value) -> str:
    return "—" if value is None else str(value)


def _values(names: list[tuple[str, str]], before: dict | None, after: dict | None) -> str:
    metrics: dict[str, None] = {}
    for kind, name in names:
        metrics.update(dict.fromkeys((name,) if kind == "threshold" else _CAUSES.get(name, ())))
    parts = []
    for metric in metrics:
        old, new = (side and side.get(metric) for side in (before, after))
        if before is None and after is None:
            continue
        if before is None or (after is not None and old == new):
            parts.append(f"{metric} {_shown(new)}")
        elif after is None:
            parts.append(f"{metric} was {_shown(old)}")
        else:
            parts.append(f"{metric} {_shown(old)}→{_shown(new)}")
    return f" ({', '.join(parts)})" if parts else ""


def line(
    found: list[str], before: dict | None, after: dict | None, *, former: str | None = None
) -> str:
    """Bir grubun satırı. `former`: hedefin eski adı, taşındığı söylenecekse."""
    subject = split(found[0])[1]
    names = [(kind, name) for kind, _, name in map(split, found)]
    where = f"`{former}` → `{subject}`" if former else f"`{subject}`"
    if names[0][0] == "violation":
        return f"- {where}"
    said = ", ".join(f"{kind} `{name}`" for kind, name in names)
    return f"- {where}: {said}{_values(names, before, after)}"


def heading(title: str, findings: int, lines: int) -> str:
    """Sayı başlığın adını, yani bulguyu sayar; satır sayısı farklıysa ayrıca söylenir."""
    count = str(findings)
    if lines != findings:
        count += f" in {lines} line{'' if lines == 1 else 's'}"
    return f"### {title} ({count})"

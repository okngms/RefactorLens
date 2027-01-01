"""Hedef adı hatalarının ortak metni: biçim ve "did you mean".

Komutlar hedefi `modül:Ad` diye ister; `scan`'in fonksiyon tablosu ise `modül.ad`
basar ve ortak paket önekini kırpar. Kullanıcı gördüğünü kopyaladığında ad bulunmaz.
Ad kendiliğinden düzeltilmez, yalnız önerilir: yanlış hedefe model çağrısı harcanmasın.
"""

from __future__ import annotations

from collections.abc import Iterable

#: Hata metninde en çok bu kadar ad sayılır.
MAX_NAMES = 5


def similar_targets(target: str, known: Iterable[str]) -> list[str]:
    """Noktası iki nokta yerine yazılmış ya da öneki eksik bırakılmış gerçek adlar."""
    wanted = target.replace(":", ".")
    dotted = {name: name.replace(":", ".") for name in sorted(set(known))}
    exact = [name for name, text in dotted.items() if text == wanted]
    return exact or [name for name, text in dotted.items() if text.endswith("." + wanted)]


def name_hint(target: str, known: Iterable[str]) -> str:
    """Biçimi ve varsa benzer adı söyleyen cümleler."""
    hint = "Targets are written module:Name, where Name is a class or a module-level function."
    similar = similar_targets(target, known)
    if similar:
        hint += f" Did you mean {' or '.join(f'`{name}`' for name in similar[:MAX_NAMES])}?"
    return hint

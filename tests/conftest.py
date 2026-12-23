"""Testler koştukları ortamın renk ayarından bağımsızdır.

typer, `GITHUB_ACTIONS`, `FORCE_COLOR` ya da `PY_COLORS` tanımlıysa `--help`
çıktısını renkli yazar (`typer/rich_utils.py`, `FORCE_TERMINAL`); rich de
`FORCE_COLOR` ve `TTY_COMPATIBLE`'a bakar. Renk kodları seçenek adlarının içine
girer ve düz metin araması tutmaz. CI bu yüzden 2026-10-03'ten 2026-12-23'e
kadar kırmızıydı, yerelde ise her şey yeşildi.

typer değişkenleri içe aktarılırken okur: bu dosya test modüllerinden önce
yüklendiği için ayar burada, fikstür dışında yapılır. Alt süreçler de aynı
ortamı devralır.
"""

import os

for _name in ("GITHUB_ACTIONS", "FORCE_COLOR", "PY_COLORS", "TTY_COMPATIBLE"):
    os.environ.pop(_name, None)

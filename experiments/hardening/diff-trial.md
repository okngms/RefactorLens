# `diff` kapısının dış projelerde denemesi (Faz C)

Tarih: 2026-12-25. Betik: `diff_trial.py`. Kayıt: `diff-trial-labels.json`
(commit'ler, 3.0.1'in sonucu, etiketler), `results/diff-trial.json` (bugünkü
kod). Yerel denemedir; GitHub'daki Action koşuları `docs/action-denemeleri.md`'de.
Düzeltmelerin kararı: `docs/v2-tanim-kararlari.md` K24 ve K25. "Bugünkü kod"
2026-12-27'de, K25'ten sonra yeniden koşuldu.

## Yöntem

- click (433aba8), pipx (0804e40), healthchecks (54c16e92). Her birinin
  first-parent geçmişinden, `tests`, `migrations`, `docs`, `examples` dışında en
  az bir `.py` dosyasına dokunan son 60 commit; toplam 180.
- Her commit'te PyPI'daki 3.0.1 ile, varsayılan ayarla:
  `rlens diff C^1..C --fail-on new-violation`.
- Kırmızılar elle etiketlendi. Ölçüt koşudan önce yazıldı: **gerçek**; **sınırda**
  (doğru ölçüm, küçük aşım); **yanlış alarm** (sorun önceden vardı ya da ölçüm
  hatalı).

## 3.0.1'in sonucu

| Proje | Dönem | Commit | Kırmızı | Gerçek | Sınırda | Yanlış alarm |
|---|---|---:|---:|---:|---:|---:|
| click | 2026-04-30 – 2026-12-09 | 60 | 16 | 7 | 6 | 3 |
| pipx | 2026-12-04 – 2026-12-18 | 60 | 12 | 9 | 3 | 0 |
| healthchecks | 2026-10-02 – 2026-12-20 | 60 | 5 | 0 | 3 | 2 |
| Toplam | | 180 | 33 | 16 | 12 | 5 |

Çökme yok. Yanlış alarmlar:

| Commit | Neden | Düzeltme |
|---|---|---|
| click 3cbaa76b | envy adayı, `t` = `typing` | K24 Karar 1 |
| healthchecks 49c9797e | envy adayı, `signal` modülü | K24 Karar 1 |
| healthchecks 7b6f2c5a | dosya taşındı; envy adayı, `settings` | K24 Karar 1 ve 2 |
| click 333c28d7 | yalnızca ad değişti | K24 Karar 2 |
| click fe3ad76e | `from . import x` ile oluşan döngü | K25 |

## Düzeltmelerden sonra

Aynı 180 commit, bugünkü kod: 26 kırmızı, 0 çökme (yalnızca K24 ile 27).

| Etiket | 3.0.1 | Şimdi |
|---|---:|---:|
| Gerçek | 16 | 16 |
| Sınırda | 12 | 10 |
| Yanlış alarm | 5 | 0 |
| Yeşil olanlardan kırmızıya dönen | | 0 |

Sonucu değişen yedi commit'in yedisi de kırmızıdan yeşile döndü:

- Yanlış alarm: click 3cbaa76b, 333c28d7 ve fe3ad76e, healthchecks 7b6f2c5a ve
  49c9797e.
- Sınırda: click 7df2f823 ve healthchecks ca8b9c03. İkisinde de tek bulgu envy
  adayıydı; bulgu hâlâ listeleniyor.

Kırmızı kalan yanlış alarm yok; bu sıfır, düzeltmelerin çıktığı commit'lerdedir (bkz.
Sınırlar). Taşınma eşiğinin ölçümü (`results/diff-trial-similarity.json`) K24'te.

## Bağımsız deneme

Düzeltilmiş kod (bc68a5c), aynı üç projenin daha önce bakılmamış, bir önceki
60'ar commit'inde de denendi; toplam 180.

| Proje | Commit | Kırmızı |
|---|---:|---:|
| click | 60 | 8 |
| pipx | 60 | 24 |
| healthchecks | 60 | 0 |
| Toplam | 180 | 32 |

Çökme yok. 3.0.1 ile 36 olurdu; bu sayı hesapla bulundu, koşulmadı.

- Sonucu kullanıcı aktardı; çıktısı ve commit listesi depoda yok, buradan yeniden
  üretilemez.
- Ölçülen değerlere bakıldı, belirgin yanlış alarm görülmedi. Kodlar tek tek
  okunmadı ve kırmızılar etiketlenmedi: yanlış alarm oranı bu denemeden çıkmaz.
- Tablo K25'ten önceki kodladır. K25'ten sonra (d3dc5ad) yalnızca pipx yeniden
  koşuldu: yine 24 kırmızı, çökme yok. click ve healthchecks koşulmadı.

### pipx'in 24 kırmızısı ve gevşek eşik (2026-12-27)

d3dc5ad'in koduyla, yerelde. Ölçümü yönetici aktardı; çıktısı depoda değil, buradan
yeniden üretilemez. "Önceki 60" yukarıdaki pipx satırıdır (2026-12-03 – 2026-12-05),
"etiketli 60" ilk denemenin pipx commit'leri.

- 24 kırmızının hepsi eşik (CC, NESTING, PARAMS) ya da `long_method` /
  `too_many_params`; döngü ya da katman ihlali yok.
- 7'sinde bütün bulgular tam uyarı sınırında (CC 10 ya da NESTING 4), koku yok.

pipx'in kendi ruff ayarı `max-complexity = 15`. ruff 15'i aşanı, biz `warn` ve
üstünü bildiririz; karşılığı `cyclomatic_complexity: {warn: 16, critical: 20}`:

| Kırmızı commit | Varsayılan | `warn: 16` |
|---|---:|---:|
| Önceki 60 | 24 | 16 |
| Etiketli 60 | 12 | 8 |
| – "gerçek" 9 commit'ten | 9 | 5 |
| – "sınırda" 3 commit'ten | 3 | 2 |
| – yeşil 48 commit'ten | 0 | 1 |

- Önceki 60'ta 11 commit yeşile, 3 commit kırmızıya döndü. Kırmızıya dönmenin nedeni:
  10–15 arasındaki değer varsayılan eşikte önceden de bulguydu; `warn: 16` ile
  ancak 16'ya varınca, yani yeni bulgu olarak görünür.
- Gevşek eşik gerçek sorunları da kaçırır: etiketli "gerçek" 9 commit'in 4'ü yeşil.
- Önceki 60 etiketlenmedi ve kırmızıların kodu tek tek okunmadı: 16'nın kaçının
  haklı olduğu bilinmiyor.
- Tek proje, tek eşik; başka projeye genellenmez.

**Karar (kullanıcı, 2026-12-27):** varsayılan eşikler ve kapının kuralı aynı kalır.
Ekip için kademeli başlama yolu yazıldı: `docs/commands.md`, "Starting with a team".

## Sınırlar

- Etiketleyen tek kişi; ikinci bir okuma yok.
- Yeşil commit'lerde kaçan sorun aranmadı: bu deneme yanlış alarmı ölçer,
  duyarlılığı ölçmez.
- healthchecks PR yerine doğrudan commit kullanıyor; orada bir commit bir PR'dan
  küçüktür.
- Düzeltmeler ilk 180 commit'ten çıktı; oradaki iyileşme bağımsız bir sınama
  değildir. Bağımsız deneme başka commit'lerde ama aynı üç projede yapıldı; yeni
  projelerdeki oran bilinmiyor.
- Projeler Action'ı GitHub'da koşmadı; Faz C'nin "en az üç dış projede Action
  çalışıyor" ölçütünü bu deneme karşılamaz. **Not (2026-12-28):** bu commit'lerin üçü
  (fe3ad76e, f05f89e3, c51c7125) sonradan projelerin kopyalarında, GitHub'da Action
  3.1.0 ile koşuldu: [`docs/action-denemeleri.md`](../../docs/action-denemeleri.md).

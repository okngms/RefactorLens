# Action denemeleri (Faz C)

GitHub Action ve ratchet'ın gerçek PR'lardaki kaydı (`docs/urun-yol-haritasi.md`,
Faz C). Yalnız GitHub'da gerçekten koşulmuş denemeler yazılır; yerel denemeler
ve plan bu tabloya girmez. Sonuç beklenenden farklıysa satır düzeltilmez, fark
olduğu gibi yazılır.

- **Beklenen:** PR açılmadan önce yazılır (iş yeşil/kırmızı, yorumda ne var).
- **Yanlış alarm:** kapıyı düşüren ama PR'ın eklemediği ya da düzeltmeye
  değmeyen bulgu. Yoksa "yok".
- **Takılma noktası:** kurulumda, izinlerde ya da çıktıyı okurken durduran şey.

Tablodaki bütün PR'lar bilerek hazırlanmış denemelerdir, gerçek geliştirme PR'ı
değildir; yanlış alarm oranı için kanıt sayılmazlar. `okngms/RefactorLens` bu depodur,
`okngms/rlens-trial-*` üç dış projenin geçici kopyalarıdır.

| Tarih | Depo | PR | Beklenen | Görülen | Yanlış alarm | Takılma noktası |
|---|---|---|---|---|---|---|
| 2026-12-24 | okngms/RefactorLens | [#1](https://github.com/okngms/RefactorLens/pull/1), `action-trial-clean` (8ac6227) | İş yeşil, yorumda "No metric changed." | Aynısı. İş 14 sn (koşu 51655031909); testler Python 3.11-3.14'te yeşil | yok | yok |
| 2026-12-24 | okngms/RefactorLens | [#2](https://github.com/okngms/RefactorLens/pull/2), `action-trial-finding` (998f1b9) | İş kırmızı, yorumda iki yeni bulgu, testler yeşil | Aynısı. İş 16 sn (koşu 51655442335), "Process completed with exit code 1"; "New findings (2)": `smell too_many_params` ve `threshold ... PARAMS`, ikisi de `src.rlens.llm.action_trial:trial_label`; testler Python 3.11-3.14'te yeşil | yok | yok |
| 2026-12-25 | okngms/RefactorLens | [#3](https://github.com/okngms/RefactorLens/pull/3), `action-trial-301` (dfab06f, bilerek eklenen bulgu) | `own-comment` kırmızı, yorumda iki yeni bulgu; `read-only-gate` kırmızı, `read-only-none` yeşil, ikisinde de yorum yerine uyarı; `tool-error` kırmızı, neden yorumda | Aynısı (koşu 51825746336). `own-comment`: "New findings (2)", "The gate failed: fail-on is new-violation.". Salt okunur işlerde uyarı: "gh: Resource not accessible by integration". `tool-error`: çıkış 2, yorumda "dir 'no-such-directory' does not exist" | yok | yok |
| 2026-12-25 | okngms/RefactorLens | [#3](https://github.com/okngms/RefactorLens/pull/3), `action-trial-301` (bd61639, bulgu kaldırıldı) | `own-comment`, `read-only-gate` ve `read-only-none` yeşil; `tool-error` kırmızı; Action'ın iki yorumu yerinde güncellenir, yabancı yorumlar değişmez | Aynısı (koşu 51826103895). Yorum 8072903853 güncellendi ("No metric changed."); ilk yabancı yorum (8072900754) ve daha yeni olan (8072954449) değişmedi. `tool-error` kendi yorumunu (8072902620) güncelledi | yok | yok |
| 2026-12-28 | okngms/rlens-trial-click | [1](https://github.com/okngms/rlens-trial-click/pull/1), `trial-2-base` ← `trial-2` (896a3d5b; asıl commit fe3ad76e, 3.0.1'de sahte döngü yüzünden kırmızıydı, K25) | İş yeşil, yeni bulgu yok | Aynısı. İş 18 sn (koşu 52354301128); "No new findings" | yok | Koşu başta hiç başlamadı (aşağıda) |
| 2026-12-28 | okngms/rlens-trial-click | [1](https://github.com/okngms/rlens-trial-click/pull/1), aynı PR; taban PR açıkken ilerledi (f166b0e9, bilerek eklenen bulgu), sonra dala bulgusuz commit (5e3dc977) | İş yeşil; tabanın bulgusu PR'a yazılmaz; yorum yerinde güncellenir | Aynısı. İş 16 sn (koşu 52356439833); taban f166b0e9 alındı, bulgu yazılmadı. Tek yorum (8159566297): 18:06:29'da oluştu, 18:18:32'de güncellendi (UTC) | yok | yok |
| 2026-12-28 | okngms/rlens-trial-pipx | [1](https://github.com/okngms/rlens-trial-pipx/pull/1), `trial-1-base` ← `trial-1` (32b3b5a1; asıl commit f05f89e3) | İş kırmızı, 105 yeni bulgu, 1 taşınan | Aynısı. İş 36 sn (koşu 52356074997); "The gate failed: fail-on is new-violation."; "New findings (105 in 78 lines)", "Findings moved with the code (1)". Yorum (8159846525) 5763 karakter, sınır 65 536 | yok | Koşu başta hiç başlamadı (aşağıda) |
| 2026-12-28 | okngms/rlens-trial-healthchecks | [1](https://github.com/okngms/rlens-trial-healthchecks/pull/1), `trial-3-base` ← `trial-3` (5d5d3959; asıl commit c51c7125), `fail-on: none` | İş yeşil, yorumda 1 bulgu | Aynısı. İş 16 sn (koşu 52356148528); "New findings (1)": `hc.accounts.models:Profile` `god_class` (yorum 8159845447) | yok | Koşu başta hiç başlamadı (aşağıda) |

#3, yayımlanmamış Action'ın denemesidir: Action 326df93 commit'inden, paket
PyPI'daki 3.0.0'dan. Dört iş: `own-comment` (yazma izni, `fail-on: new-violation`,
önce başka bir iş akışı gibi yorum yazar), `read-only-gate` ve `read-only-none`
(`pull-requests: read`; `new-violation` ve `none`), `tool-error` (var olmayan
`path`, `none`). Bu denemenin göstermedikleri:

- Fork, salt okunur izinle taklit edildi; gerçek bir fork'tan PR denenmedi.
- main'in PR açıkken ilerlediği durum GitHub'da denenmedi, yalnız yerel
  testlerde var.
- `--format pr-comment`'in yeni metinleri (kısa SHA, "No new findings") 3.0.0
  paketi kurulduğu için görülmedi.

## Üç dış projenin kopyalarında 3.1.0 (2026-12-28)

click, pipx ve healthchecks'in kullanıcının hesabındaki bağımsız kopyalarında (fork
değil) üç PR, dört koşu. Kopyalar geçici: silinecek ya da gizliye çevrilecek, bu
yüzden **yukarıdaki `rlens-trial-*` bağlantıları açılmayabilir**. Yorumların tam metni
depoda: `experiments/hardening/results/action-trial/`.

- **Kurulum:** `pull_request`, `okngms/RefactorLens/action@v3.1.0`,
  `version: "3.1.0"`, `ubuntu-latest`; `fail-on` yalnız healthchecks'te `none`.
- **PR'lar:** her biri gerçek bir commit'in önceki ve sonraki dosya ağacıdır. Geçmiş
  taşınmadı, asıl projelere hiçbir şey gönderilmedi.
- **Yorumlar:** üç son yorum, HEAD'in kısa SHA'sı dışında yerel provanın yorumuyla
  satır satır aynı. click'in ilk koşusunun yorumu üzerine yazıldı; yalnız son hali var.
- **#3'te eksik kalan iki şey artık denendi:** taban PR açıkken ilerledi ve
  `--format pr-comment`'in yeni metinleri (kısa SHA, "No new findings") GitHub'da görüldü.
- **Yanlış alarm:** yok. healthchecks'in bulgusu önceden "sınırda" etiketliydi
  (`experiments/hardening/diff-trial-labels.json`).

**Takılma noktası.** PR'lar 17:48'de (UTC) açıldı, hiçbir koşu başlamadı. click PR'ını
17:56'da kapatıp açmak da başlatmadı; Actions ayarı açıktı. İş akışı dosyası yalnız PR
dallarında ve tabanlarındaydı, `main`'de yoktu. Dosya `main`'e eklenip PR'lar kapatılıp
açılınca üçünde de koşu başladı. Olası neden `main`'deki eksik dosyadır; GitHub
belgesinden doğrulanmadı. Denemenin kurulumundan doğdu, Action'dan değil.

Bu denemenin göstermedikleri:

- Üç PR seçilmiş commit'lerdir: bağımsız bir yanlış alarm oranı vermez.
- Gerçek geliştirme PR'ı değiller; projelerin kendi ekipleri Action'ı kullanmadı.
- Gerçek bir fork'tan PR yine denenmedi.
- Hazırlanan sekiz denemeden üçü GitHub'da koştu; kalan beşi yalnız yerel provada.

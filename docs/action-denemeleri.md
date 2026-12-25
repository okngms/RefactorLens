# Action denemeleri (Faz C)

GitHub Action ve ratchet'ın gerçek PR'lardaki kaydı (`docs/urun-yol-haritasi.md`,
Faz C). Yalnız GitHub'da gerçekten koşulmuş denemeler yazılır; yerel denemeler
ve plan bu tabloya girmez. Sonuç beklenenden farklıysa satır düzeltilmez, fark
olduğu gibi yazılır.

- **Beklenen:** PR açılmadan önce yazılır (iş yeşil/kırmızı, yorumda ne var).
- **Yanlış alarm:** kapıyı düşüren ama PR'ın eklemediği ya da düzeltmeye
  değmeyen bulgu. Yoksa "yok".
- **Takılma noktası:** kurulumda, izinlerde ya da çıktıyı okurken durduran şey.

Bu deponun #1, #2 ve #3 numaralı PR'ları bilerek hazırlanmış denemelerdir, gerçek
geliştirme PR'ı değildir; yanlış alarm oranı için kanıt sayılmazlar.

| Tarih | Depo | PR | Beklenen | Görülen | Yanlış alarm | Takılma noktası |
|---|---|---|---|---|---|---|
| 2026-12-24 | okngms/RefactorLens | [#1](https://github.com/okngms/RefactorLens/pull/1), `action-trial-clean` (8ac6227) | İş yeşil, yorumda "No metric changed." | Aynısı. İş 14 sn (koşu 51655031909); testler Python 3.11-3.14'te yeşil | yok | yok |
| 2026-12-24 | okngms/RefactorLens | [#2](https://github.com/okngms/RefactorLens/pull/2), `action-trial-finding` (998f1b9) | İş kırmızı, yorumda iki yeni bulgu, testler yeşil | Aynısı. İş 16 sn (koşu 51655442335), "Process completed with exit code 1"; "New findings (2)": `smell too_many_params` ve `threshold ... PARAMS`, ikisi de `src.rlens.llm.action_trial:trial_label`; testler Python 3.11-3.14'te yeşil | yok | yok |
| 2026-12-25 | okngms/RefactorLens | [#3](https://github.com/okngms/RefactorLens/pull/3), `action-trial-301` (dfab06f, bilerek eklenen bulgu) | `own-comment` kırmızı, yorumda iki yeni bulgu; `read-only-gate` kırmızı, `read-only-none` yeşil, ikisinde de yorum yerine uyarı; `tool-error` kırmızı, neden yorumda | Aynısı (koşu 51825746336). `own-comment`: "New findings (2)", "The gate failed: fail-on is new-violation.". Salt okunur işlerde uyarı: "gh: Resource not accessible by integration". `tool-error`: çıkış 2, yorumda "dir 'no-such-directory' does not exist" | yok | yok |
| 2026-12-25 | okngms/RefactorLens | [#3](https://github.com/okngms/RefactorLens/pull/3), `action-trial-301` (bd61639, bulgu kaldırıldı) | `own-comment`, `read-only-gate` ve `read-only-none` yeşil; `tool-error` kırmızı; Action'ın iki yorumu yerinde güncellenir, yabancı yorumlar değişmez | Aynısı (koşu 51826103895). Yorum 8072903853 güncellendi ("No metric changed."); ilk yabancı yorum (8072900754) ve daha yeni olan (8072954449) değişmedi. `tool-error` kendi yorumunu (8072902620) güncelledi | yok | yok |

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

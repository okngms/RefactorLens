# Action denemeleri (Faz C)

GitHub Action ve ratchet'ın gerçek PR'lardaki kaydı (`docs/urun-yol-haritasi.md`,
Faz C). Yalnız GitHub'da gerçekten koşulmuş denemeler yazılır; yerel denemeler
ve plan bu tabloya girmez. Sonuç beklenenden farklıysa satır düzeltilmez, fark
olduğu gibi yazılır.

- **Beklenen:** PR açılmadan önce yazılır (iş yeşil/kırmızı, yorumda ne var).
- **Yanlış alarm:** kapıyı düşüren ama PR'ın eklemediği ya da düzeltmeye
  değmeyen bulgu. Yoksa "yok".
- **Takılma noktası:** kurulumda, izinlerde ya da çıktıyı okurken durduran şey.

Bu deponun #1 ve #2 numaralı PR'ları bilerek hazırlanmış denemelerdir, gerçek
geliştirme PR'ı değildir; yanlış alarm oranı için kanıt sayılmazlar.

| Tarih | Depo | PR | Beklenen | Görülen | Yanlış alarm | Takılma noktası |
|---|---|---|---|---|---|---|
| 2026-12-24 | okngms/RefactorLens | [#1](https://github.com/okngms/RefactorLens/pull/1), `action-trial-clean` (8ac6227) | İş yeşil, yorumda "No metric changed." | Aynısı. İş 14 sn (koşu 51655031909); testler Python 3.11-3.14'te yeşil | yok | yok |
| 2026-12-24 | okngms/RefactorLens | [#2](https://github.com/okngms/RefactorLens/pull/2), `action-trial-finding` (998f1b9) | İş kırmızı, yorumda iki yeni bulgu, testler yeşil | Aynısı. İş 16 sn (koşu 51655442335), "Process completed with exit code 1"; "New findings (2)": `smell too_many_params` ve `threshold ... PARAMS`, ikisi de `src.rlens.llm.action_trial:trial_label`; testler Python 3.11-3.14'te yeşil | yok | yok |

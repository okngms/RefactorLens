# `hotspots` korpusta (üretilmiş)

`hotspots_corpus.py` çıktısı; açıklama `hotspots-corpus.md`'de. Süreler ortama bağlı.

## 1. Sağlamlık

| Proje | Geçmiş (gün) | Dosya | Commit (365) | Çıkış | Sorun | Python uyarısı | Atlanan | rlens uyarısı | Git sn | Toplam sn |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| requests | 749 | 21 | 91 | 0 | 0 | 0 | 0 | — | 0.34 | 1.3 |
| httpx | 749 | 23 | 108 | 0 | 0 | 0 | 0 | — | 0.32 | 1.3 |
| rich | 759 | 124 | 169 | 0 | 0 | 0 | 0 | shallow (730) | 0.43 | 1.8 |
| pydantic | 758 | 108 | 642 | 0 | 0 | 0 | 0 | — | 0.47 | 2.0 |
| fastapi | 753 | 747 | 1799 | 0 | 0 | 0 | 0 | — | 0.55 | 2.8 |
| attrs | 754 | 22 | 201 | 0 | 0 | 0 | 0 | — | 0.3 | 1.3 |
| click | 752 | 41 | 48 | 0 | 0 | 0 | 0 | — | 0.3 | 1.3 |
| flask | 756 | 35 | 109 | 0 | 0 | 0 | 0 | — | 0.32 | 1.3 |
| sqlalchemy | 759 | 688 | 332 | 0 | 0 | 0 | 0 | — | 0.47 | 9.0 |
| pandas | 759 | 385 | 881 | 0 | 0 | 0 | 0 | — | 0.61 | 4.6 |
| black | 759 | 60 | 152 | 0 | 0 | 0 | 0 | — | 0.38 | 2.4 |
| mypy | 757 | 393 | 580 | 0 | 0 | 0 | 0 | — | 0.61 | 4.3 |
| httpie | 667 | 89 | 21 | 0 | 0 | 5 | 0 | shallow (730) | 0.32 | 1.4 |
| yt-dlp | 757 | 1128 | 554 | 0 | 0 | 0 | 0 | — | 0.81 | 6.5 |
| awscli | 757 | 449 | 929 | 0 | 0 | 0 | 0 | — | 0.96 | 4.0 |
| pipx | 757 | 72 | 307 | 0 | 0 | 0 | 0 | — | 0.34 | 1.5 |
| healthchecks | 753 | 227 | 518 | 0 | 0 | 0 | 0 | — | 0.39 | 1.8 |
| netbox | 757 | 785 | 1425 | 0 | 0 | 0 | 0 | shallow (730) | 0.54 | 5.8 |
| saleor | 756 | 1166 | 433 | 0 | 0 | 0 | 0 | — | 0.48 | 5.4 |
| redash | 758 | 170 | 97 | 0 | 0 | 0 | 0 | — | 0.44 | 1.9 |
| mealie | 758 | 463 | 1388 | 0 | 0 | 0 | 0 | — | 0.44 | 2.5 |
| nanogpt | 669 | 15 | 2 | 0 | 0 | 0 | 0 | shallow (730) | 0.27 | 1.2 |
| yolov5 | 759 | 53 | 845 | 0 | 0 | 0 | 0 | — | 0.34 | 1.6 |
| detectron2 | 746 | 368 | 532 | 0 | 0 | 0 | 0 | — | 0.4 | 2.6 |
| whisper | 727 | 14 | 28 | 0 | 0 | 0 | 0 | shallow (730) | 0.3 | 1.3 |
| segment-anything | 532 | 18 | 3 | 0 | 0 | 0 | 0 | — | 0.35 | 1.3 |

## 2. Sayım: `git log --follow` ile farkı olan dosyalar

| Proje | Karşılaştırılan | Farklı | İlk 10'da | `--follow` ile ilk 10'da ortak | copy | split_rename | other_source | non_python_source | name_reused | parallel_branch | unexplained |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| requests | 21 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| httpx | 23 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| rich | 124 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| pydantic | 108 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| fastapi | 747 | 17 | 0 | 10 / 10 | 17 | 0 | 0 | 0 | 0 | 0 | 0 |
| attrs | 22 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| click | 41 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| flask | 35 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| sqlalchemy | 688 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| pandas | 385 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| black | 60 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| mypy | 393 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| httpie | 89 | 0 | 0 | 4 / 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| yt-dlp | 1128 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| awscli | 449 | 4 | 0 | 10 / 10 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| pipx | 72 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| healthchecks | 227 | 5 | 0 | 10 / 10 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| netbox | 785 | 1 | 0 | 10 / 10 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| saleor | 1166 | 4 | 0 | 10 / 10 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| redash | 170 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| mealie | 463 | 0 | 0 | 10 / 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| nanogpt | 15 | 0 | 0 | 1 / 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| yolov5 | 53 | 4 | 0 | 8 / 10 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| detectron2 | 368 | 21 | 0 | 10 / 10 | 21 | 0 | 0 | 0 | 0 | 0 | 0 |
| whisper | 14 | 0 | 0 | 9 / 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| segment-anything | 18 | 0 | 0 | 0 / 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Toplam** | 7664 | 56 | 0 | — | 55 | 0 | 1 | 0 | 0 | 0 | 0 |

## 3-4. İlk 10: öteki sıralamalarla ve pencerelerle ortak dosya

`*`: geçmiş o pencereye yetmiyor (sığ klonun sınırı içeride ya da proje daha genç).

| Proje | İlk 10 | Karmaşıklıkla | Değişiklikle | Dormant | Test | 180 | 730 | İlk sıra |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| requests | 10 | 9-10 | 6-8 | 0 | 0 | 6 | 9 | `src/requests/utils.py` 8 × 151 |
| httpx | 10 | 8-9 | 7 | 0 | 0 | 10 | 9 | `httpx/_models.py` 10 × 201 |
| rich | 10 | 9 | 8-9 | 54 | 0 | 10 | 9* | `rich/console.py` 9 × 269 |
| pydantic | 10 | 5 | 7 | 5 | 0 | 10 | 9 | `pydantic/_internal/_generate_schema.py` 93 × 387 |
| fastapi | 10 | 8 | 6-8 | 179 | 0 | 7 | 7 | `fastapi/dependencies/utils.py` 23 × 164 |
| attrs | 10 | 8 | 7-8 | 1 | 0 | 9 | 9 | `src/attr/_make.py` 38 × 387 |
| click | 10 | 9 | 8 | 13 | 0 | 8 | 9 | `src/click/core.py` 8 × 389 |
| flask | 10 | 6 | 8-9 | 4 | 0 | 9 | 8 | `src/flask/app.py` 13 × 114 |
| sqlalchemy | 10 | 5 | 5-7 | 183 | 2 | 8 | 8 | `lib/sqlalchemy/sql/compiler.py` 11 × 970 |
| pandas | 10 | 5 | 7 | 107 | 0 | 4 | 7 | `pandas/core/generic.py` 51 × 849 |
| black | 10 | 8 | 7-8 | 7 | 0 | 9 | 9 | `src/black/linegen.py` 21 × 388 |
| mypy | 10 | 9 | 8 | 98 | 0 | 8 | 8 | `mypy/checker.py` 68 × 1930 |
| httpie | 4 | 0 | 4 | 63 | 0 | 3 | 2* | `httpie/ssl_.py` 3 × 8 |
| yt-dlp | 10 | 6 | 5-6 | 665 | 0 | 8 | 7 | `yt_dlp/extractor/youtube/_video.py` 62 × 721 |
| awscli | 10 | 6 | 5-6 | 191 | 0 | 7 | 7 | `awscli/botocore/utils.py` 11 × 457 |
| pipx | 10 | 9 | 7-8 | 2 | 0 | 10 | 10 | `src/pipx/main.py` 68 × 117 |
| healthchecks | 10 | 6 | 7 | 10 | 0 | 8 | 9 | `hc/front/views.py` 64 × 170 |
| netbox | 10 | 8 | 4-5 | 34 | 0 | 9 | 9* | `netbox/netbox/views/generic/bulk_views.py` 41 × 235 |
| saleor | 10 | 8 | 5-6 | 358 | 0 | 9 | 9 | `saleor/plugins/webhook/plugin.py` 14 × 306 |
| redash | 10 | 4 | 6-8 | 131 | 0 | 5 | 6 | `redash/models/__init__.py` 5 × 102 |
| mealie | 10 | 7 | 8-9 | 110 | 0 | 8 | 8 | `mealie/services/recipe/recipe_service.py` 17 × 89 |
| nanogpt | 1 | 1 | 1 | 7 | 0 | 0 | 1* | `train.py` 1 × 56 |
| yolov5 | 10 | 8 | 9 | 2 | 0 | 9 | 9 | `utils/general.py` 122 × 215 |
| detectron2 | 10 | 7 | 4-5 | 0 | 0 | 9 | 9 | `detectron2/utils/visualizer.py` 16 × 179 |
| whisper | 9 | 7 | 9 | 3 | 0 | 6 | 8* | `whisper/transcribe.py` 3 × 114 |
| segment-anything | 0 | 0 | 0 | 12 | 0 | 0 | 0* | — |

## 5. Toplu commit'ler çıkarılınca

Hücre: çıkarılan commit / ilk 10'da ortak dosya. `!`: ilk sıra değişti.

| Proje | Dosya | İlk 10 | >%10 | >%25 | >%50 |
|---|---:|---:|---:|---:|---:|
| requests | 21 | 10 | 3 / 6 | 1 / 9 | 1 / 9 |
| httpx | 23 | 10 | 9 / 8 | 4 / 9 | 3 / 9 |
| rich | 124 | 10 | 1 / 10 | 0 / 10 | 0 / 10 |
| pydantic | 108 | 10 | 11 / 10 | 1 / 10 | 0 / 10 |
| fastapi | 747 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| attrs | 22 | 10 | 11 / 8 | 3 / 9 | 0 / 10 |
| click | 41 | 10 | 1 / 8 | 1 / 8 | 0 / 10 |
| flask | 35 | 10 | 6 / 9 | 2 / 10 | 1 / 10 |
| sqlalchemy | 688 | 10 | 2 / 8 | 1 / 10 | 0 / 10 |
| pandas | 385 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| black | 60 | 10 | 4 / 8 | 2 / 9 | 0 / 10 |
| mypy | 393 | 10 | 2 / 9 | 0 / 10 | 0 / 10 |
| httpie | 89 | 4 | 0 / 4 | 0 / 4 | 0 / 4 |
| yt-dlp | 1128 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| awscli | 449 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| pipx | 72 | 10 | 14 / 9 | 4 / 10 | 1 / 10 |
| healthchecks | 227 | 10 | 2 / 10 | 2 / 10 | 0 / 10 |
| netbox | 785 | 10 | 3 / 10 | 1 / 10 | 0 / 10 |
| saleor | 1166 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| redash | 170 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| mealie | 463 | 10 | 0 / 10 | 0 / 10 | 0 / 10 |
| nanogpt | 15 | 1 | 0 / 1 | 0 / 1 | 0 / 1 |
| yolov5 | 53 | 10 | 21 / 10 | 4 / 10 | 0 / 10 |
| detectron2 | 368 | 10 | 2 / 9 | 1 / 9 | 1 / 9 |
| whisper | 14 | 9 | 3 / 6 | 0 / 9 | 0 / 9 |
| segment-anything | 18 | 0 | 0 / 0 | 0 / 0 | 0 / 0 |

## Özet: ilk 10'u dolu projelerde ortak dosya sayısı

| Karşılaştırma | Proje | Ortanca | En az | En çok | 10'da 10 |
|---|---:|---:|---:|---:|---:|
| Karmaşıklıkla (en az) | 22 | 8 | 4 | 9 | 0 |
| Karmaşıklıkla (en çok) | 22 | 8 | 4 | 10 | 1 |
| Değişiklikle (en az) | 22 | 7 | 4 | 9 | 0 |
| Değişiklikle (en çok) | 22 | 8 | 5 | 9 | 0 |
| 180 gün (geçmişi yeten) | 22 | 8.5 | 4 | 10 | 4 |
| 730 gün (geçmişi yeten) | 20 | 9 | 6 | 10 | 1 |
| Toplu >%10 çıkınca | 22 | 10 | 6 | 10 | 12 |
| Toplu >%25 çıkınca | 22 | 10 | 8 | 10 | 16 |
| Toplu >%50 çıkınca | 22 | 10 | 9 | 10 | 19 |
| Toplu >%10 çıkınca, en az 100 dosya | 14 | 10 | 8 | 10 | 11 |
| Toplu >%25 çıkınca, en az 100 dosya | 14 | 10 | 9 | 10 | 13 |
| Toplu >%50 çıkınca, en az 100 dosya | 14 | 10 | 9 | 10 | 13 |

İlk 10'lardaki test dosyası: 2 / 220.

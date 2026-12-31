# RefactorLens v4 — Zaman Ekseni ve Platform

> **Sürüm adlandırması (2026-09-29).** Bu planın içeriği değişmedi; yalnızca
> sürüm adları v2 hattına alındı: **v3 → v2.4**, **v4 → v2.5**. Aşağıda
> geçen "v3" v2.4'ü, "v4" v2.5'i; "v3.0.0" 2.4.0'ı, FINDINGS-3/4 aynı
> adlarıyla kalır.

> **Kapsam ve sıra (2026-12-19):** `docs/urun-yol-haritasi.md` geçerlidir. Bu belgenin Aşama 1-3'ü yol haritasının Faz D'si, Aşama 0 ve 4'ü Faz F'sidir; aşağıdaki önkoşullar o belgeyle değişti.
> **Önkoşul:** v3.0.0 yayında; GitHub Action'ın gerçek kullanıcıları var. `00` ve `04` okunmuş.
> **Önkoşul değişikliği (2026-11-11, kullanıcı kararı).** "LensBench ve FINDINGS-3 tamamlanmış" önkoşulu kaldırıldı. LensBench v1, birincil set iki kez değiştikten sonra da tamamlanamadı (Gemini'nin ücretsiz kotası, N8; yerine geçen modelin uzun girdide boş yanıt vermesi, N9) ve pilot olarak kapatıldı (`docs/lensbench-v1-onkayit.md` N9, §10). Kullanıcının gerekçesi: deney ürünün ara bir haliyle değil, belirlenen kilometre taşındaki son haliyle yapılmalı; bu yüzden v4 deneyi beklemez. Yeni ön kayıtlı deney (LensBench v2) 2.5.0 yayımlandığında yapılır (`FUTURE.md`); FINDINGS-3 o deneyle yazılır.
> **Tez:** v1-v3 kodun *anlık* fotoğrafını ölçer. Mimari borç ise zaman içinde birikir ve her sınıf eşit önemde değildir: sürekli değişen ve kötüleşen sınıf, hiç dokunulmayan kötü sınıftan daha önemlidir. v4 zaman eksenini ekler, çekirdeği dilden bağımsızlaştırır ve ekip kullanımına uygun raporlama/politika katmanı getirir.
> **Uyarı:** v4'ün üçüncü bloğu (ekip katmanı) yalnızca v3'ün kullanıcı verisi "talep var" diyorsa yapılır. Talep yoksa v4 = zaman ekseni + eklenti protokolü.

---

## 1. Kapsam (kilitli)

### 1.1 Yeni komutlar
| Komut | Ne yapar |
|---|---|
| `rlens history <path> --since <ref>` | Git geçmişinde seçilen commit/tag'lerde `scan`+`arch` koşar; metrik, ihlal ve koku zaman serisi üretir (`reports/history-*.json`) |
| `rlens hotspots <path>` | Değişim sıklığı (churn) × karmaşıklık/koku ile öncelik listesi; `advise` hedef seçimi bu listeyi kullanabilir (`--by hotspot`) |
| `rlens report <path>` | Tek dosya HTML özet raporu (zaman serisi grafikleri, katman haritası, hotspot tablosu); LLM gerektirmez |
| `rlens policy check` | `rlens-policy.yaml`'daki kuralları (örn. "domain'de yeni LV-DIR yasak", "hotspot'ta WMC artamaz") CI'da denetler |

### 1.2 Değişen komutlar
| Komut | v4 eklemesi |
|---|---|
| `scan/arch/advise/verify/diff` | Dil eklenti protokolü üzerinden çalışır; Python analizörü ilk eklenti (`rlens-lang-python`, çekirdekle birlikte gelir) |
| `advise` | Hedef seçiminde zaman bağlamı: "bu sınıf son 6 ayda 23 kez değişti, WMC 31→49" |
| `bench` | Çok dilli suite desteği (ikinci dil eklendiğinde) |

### 1.3 Yeni yatay özellikler
- **Dil eklenti protokolü:** analizörler `04 §7`'deki JSON şemasını üreten ayrı süreçler/paketler; çekirdek dil bilmez.
- **İkinci dil (ayrı proje):** C# analizörü (`refactorlens-dotnet`, Roslyn tabanlı, NuGet `dotnet tool`), aynı şemayı üretir. Bu dokümanda yalnızca **protokol** tanımlanır; C# implementasyonu ayrı doküman ister.
- **Politika-as-code:** ekip kurallarının sürümlenebilir tanımı.

### 1.4 Kapsam dışı
Barındırılan (hosted) servis, kullanıcı hesabı, gerçek zamanlı IDE entegrasyonu, Java. FUTURE.

---

## 2. Zaman ekseni

### 2.1 `history`
- Örnekleme: `--every N` commit ya da `--tags` ya da `--monthly`. Her nokta için worktree'de checkout → `scan`/`arch` (LLM yok).
- Çıktı: nokta başına proje özeti (toplam WMC, ihlal sayısı, koku sayısı, katman başına instability ortalaması) ve sınıf bazlı seriler (sınıf yeniden adlandırmaları `git log --follow` + imza benzerliğiyle en-iyi-çaba eşlenir; eşlenemeyen `lineage: unknown`).
- **Erozyon göstergeleri:** ihlal sayısı eğimi, `god_class` sayısı eğimi, domain katmanı Ce eğimi.

### 2.2 `hotspots`
> **Yerine geçen tanım §2.2.1'de (onaylandı, 2026-12-28).** Aşağıdaki dört madde
> eski taslaktır, uygulanmaz; karşılaştırma için duruyor. §1.1'deki "koku" çarpanı
> ile §6'daki `hotspots` ayarları da bu taslağa aittir.

- Churn: seçilen pencerede dosya/sınıf değişiklik sayısı ve değiştiren geliştirici sayısı (git log).
- Skor (varsayılan): `hotspot = norm(churn) × norm(total_complexity) × (1 + 0.5·smell_count)`; config ile ağırlıklar değişir. Karmaşıklık ekseni 2026-12-20'de WMC'den modülün `total_complexity`'sine çevrildi (K23, yol haritası Faz D): dosya düzeyinde, sınıfsız dosyada da tanımlı.
- Çıktı: sıralı liste + gerekçe; "yüksek karmaşıklık, düşük churn" olanlar ayrı "dormant debt" listesinde (öncelik düşük).
- Literatür bağı: churn × complexity (Tornhill); README'de atıf.

#### 2.2.1 Geçerli tanım ve plan

**Durum: tanım onaylandı, parça 1 uygulandı (2026-12-28, yayımlanmadı); kararın
ayrıntısı ve ölçümü K26'da** (`docs/v2-tanim-kararlari.md`). Parça 2 de uygulandı
(2026-12-29, yayımlanmadı); parça 3, korpusta sınama, bitti (2026-12-31).

**Tanım**
- **Skor = değişiklik sayısı × `modules[].total_complexity`** (K23). Ham çarpım:
  normalizasyon sıralamayı değiştirmez. Eşik, uyarı, koku ve kapı yok; yalnızca
  sıralama.
- **Değişiklik sayısı:** son 365 günde dosyayı değiştiren, birleştirme (merge)
  olmayan commit sayısı. Pencere bugünden değil HEAD'in commit tarihinden geriye
  sayılır; böylece aynı commit her gün aynı sonucu verir. `--days` ile değişir.
- **"Dormant debt":** pencerede hiç değişmemiş dosyalar, `total_complexity`
  sırasıyla; ayrı ve kısa bir liste.

**Gerekçe.** A7'de ölçülen tam bu çarpımdır: 12 aylık pencere, boyut kontrollü
`C` 0,612 [0,576; 0,648], 8 proje (`experiments/hardening/defect-history.md`).
Bu bir **keşif** sonucudur, doğrulayıcı değil: 18 metrik tek tek denendi, birinin
tesadüfen geçmesi beklenir.

**Ölçümden fark.** A7 önceki değişiklikleri sayarken yeniden adlandırmayı
izlemedi; dosya `T0`'daki adıyla sayıldı. Üründe izlenir (`git log -M`), yoksa
adı yeni değişen dosya az değişmiş görünür. Aşağıdaki dört projede ilk 10'un ortak
dosya sayılarında ve ilk sırada fark görülmedi; genel etki ölçülmedi.

**Eski taslaktan farklar**

| Taslak | Geçerli tanım | Neden |
|---|---|---|
| `(1 + 0.5·smell_count)` çarpanı ve ağırlık ayarları | yok | 0,5 hiç ölçülmedi. Karmaşıklığı kısmen ikinci kez sayar: `god_class` WMC'ye, `long_method` CC'ye bakar |
| 180 günlük pencere | 365 gün | A7'de ölçülen bu |
| Değiştiren geliştirici sayısı | yok | Kişisel veri çağrıştırır; işe yaradığına dair kanıtımız yok |

**Yerel deneme (2026-12-28).** RefactorLens ile click, pipx ve healthchecks'in
güncel klonları. Geçici betikle yapıldı; betik depoda değil ve ürün kodu değildir,
bu yüzden sonuç depodan yeniden üretilemez. Yöneticinin betiği yeniden adlandırmayı
izledi; izlemeyen ikinci bir hesap aynı ortak sayıları ve ilk sıraları verdi. "Kaba
koku çarpanı" yalnızca `modules[].smells`'i sayar, sınıf ve fonksiyon kokularını değil.

| Proje | İlk 10'da ortak: 12 ay ile 6 ay | İlk 10'da ortak: kaba koku çarpanıyla | İlk sıra (değişiklik × karmaşıklık) |
|---|---:|---:|---|
| RefactorLens | 10 | 9 | `src/rlens/cli.py` (33 × 234) |
| click | 10 | 10 | `src/click/core.py` (63 × 562) |
| pipx | 10 | 8 | `src/pipx/package_specifier.py` (71 × 562) |
| healthchecks | 9 | 9 | `hc/front/views.py` (30 × 176) |

Dört projede pencere ve koku çarpanı ilk 10'u az değiştirdi. Git geçmişini okumak
her projede 0,4 sn'nin altında sürdü.

**Parçalar** (her biri ayrı commit)
1. **`rlens hotspots <path>`** (bitti)**:** tablo ve `--format json` (kendi `schema_version`'ı,
   1'den başlar), `--top`, `--days`. K26, küçük kurulmuş bir git deposunda elle
   hesaplanmış altın değer, belgeler. Ağ ve model çağrısı yok. Testle kapsanacak uç
   durumlar: git deposu değil; commit yok; sığ klon (sayı eksik olur, "dormant debt"
   listesi de yanıltır: geçmişi eksik dosya hiç değişmemiş görünür; çıktıda açıkça
   söylenir); alt dizin taraması; monorepo; yeniden adlandırma; silinen dosya; ASCII
   dışı yol; commit edilmemiş değişiklik.
2. **`advise --by hotspot`** (bitti; karşılaştırma K26'da)**:** hedefler hotspot sırasıyla
   ve turlu seçilir (önce her dosyanın ilk hedefi), prompt'a zaman bağlamı girer ("bu
   dosya son 12 ayda N kez değişti"). Ham eşiğin sızmadığını sınayan test yeni bloğu da
   kapsar. Varsayılan seçim değişmez.
3. **Korpusta sınama ve kayıt** (bitti; `experiments/hardening/hotspots-corpus.md`, özeti
   K26'da). Sonra sürüm; kullanıcıya sorulur.

`history`, birlikte değişen dosyalar ve HTML rapor bu plana girmez.

### 2.3 `report` (HTML)
Tek dosya, bağımlılıksız (inline SVG/CSS); bölümler: özet kartları, zaman serileri, katman haritası (modül grafiği), ihlal listesi, hotspot tablosu, son `verify` sonuçları. LLM gerektirmez; ekip paylaşımı için tasarlanır.

## 3. Dil eklenti protokolü
- Çekirdek (`rlens`) → eklenti keşfi: Python entry point `rlens.languages`; her eklenti `LanguageAnalyzer` arayüzünü uygular: `discover(path) → files`, `analyze(files, config) → Report(schema_version=<o günkü scan sayacı>)`, `capabilities() → {metrics: [...], arch: bool, interface: bool}`.
- **Süreç dışı eklentiler:** Python olmayan analizörler (C#) ayrı yürütülebilir olarak çalışır ve stdout'a aynı JSON'u yazar; çekirdek `languages.external: [{name, command}]` ile bağlar.
- Metrik tanımları ve uyarlama notları dil başına `capabilities.adaptations` alanında raporlanır (Python'da CAM koşullu; C#'ta koşulsuz gibi).
- Çekirdek `advise/verify/diff/bench` dilden bağımsız çalışır; prompt şablonları dil adını ve uyarlama notlarını içerir.

## 4. Politika-as-code
```yaml
# rlens-policy.yaml
version: 1
rules:
  - id: no-new-lv-dir-in-domain
    when: {layer: domain}
    forbid: {violation: LV-DIR, new: true}
  - id: hotspot-wmc-ratchet
    when: {hotspot_rank: {lte: 10}}
    forbid: {metric: wmc, delta: {gt: 0}}
  - id: god-class-budget
    max: {smell: god_class, count: 3}
```
`rlens policy check --base origin/main` → ihlaller ve exit kodu; GitHub Action girdisi olarak kullanılabilir.

## 5. Ekip katmanı (koşullu)
Yalnızca v3 kullanıcı verisi talep gösteriyorsa: birden çok repo için `report` birleştirme (`rlens report --multi`), takım bazlı özetler, politika şablon kütüphanesi. Barındırılan servis **bu sürümde yok**; yapılacaksa ayrı ürün dokümanı ve ayrı karar.

---

## 6. Config eklemeleri
```yaml
history:
  sample: {every: 25}        # veya {tags: true} / {monthly: true}
  since: "v1.0.0"
hotspots:
  window_days: 180
  weights: {churn: 1.0, wmc: 1.0, smell: 0.5}
languages:
  external: []               # [{name: csharp, command: "refactorlens-dotnet analyze"}]
```

## 7. Depo değişiklikleri
```
src/rlens/
├── core/plugin.py            # LanguageAnalyzer arayüzü, keşif
├── languages/python/         # v1-v3 analiz kodu buraya taşınır
├── history/{sampler.py, lineage.py, series.py}
├── hotspots/{churn.py, score.py}
├── report/html.py
└── policy/{schema.py, engine.py}
```

---

## 8. Aşama planı ve kabul kriterleri

### Aşama 0 — Çekirdek/eklenti ayrımı (davranış değişmez)
Python analizörünü `languages/python`'a taşı; `LanguageAnalyzer` arayüzü; tüm v3 testleri geçmeli (refactoring'in refactoring'i — kendi aracıyla `diff` çalıştırılıp raporlanır).
**Bitti ⇔** v3 test seti değişmeden geçer; `rlens diff` çekirdek ayrımı öncesi/sonrası "no regression" der; süreç dışı sahte eklenti (JSON basan script) çekirdekle çalışır.

### Aşama 1 — `history`
**Bitti ⇔** repo'nun kendi geçmişinde (RefactorLens v0.1→v3) seri üretiliyor; yeniden adlandırılan sınıf eşleniyor (test); erozyon göstergeleri hesaplanıyor.

### Aşama 2 — `hotspots` ve `advise --by hotspot`
**Bitti ⇔** fikstürde bilinen churn ile altın sıralama; `advise` zaman bağlamını prompt'a koyuyor (`--dry-run`).

### Aşama 3 — `report` ve `policy`
**Bitti ⇔** HTML rapor tek dosya, çevrimdışı açılıyor; politika örnekleri CI'da doğru kırıyor/geçiriyor (test).

### Aşama 4 — Protokolün ikinci dille doğrulanması
C# analizörü **ayrı repo**da geliştirilir (ayrı doküman). Bu aşamanın kriteri protokoldür:
**Bitti ⇔** dış analizörün ürettiği JSON çekirdekte `scan/arch/advise/verify` ile çalışıyor; uyarlama notları raporda; LensBench suite çok dilli koşabiliyor.

### Aşama 5 — FINDINGS-4
**H1:** Hotspot sıralaması, `advise` hedef seçimini metrik-sıralamaya göre daha "kabul edilen" önerilere yönlendirir (kullanıcı kabulü ya da davranış kapısı+iyileşme oranı ile ölçülür).
**H2:** Mimari erozyon göstergeleri, örnek açık kaynak projelerde bilinen "büyük refactoring" olaylarıyla örtüşür (vaka çalışması).
**H3 (iki dil varsa):** Modellerin yapısal tahmin doğruluğu statik tipli dilde (C#) Python'dan farklı mı?
**Bitti ⇔** `FINDINGS-4.md`; ham veri `experiments/v4/`; **v4.0.0** PyPI'da.

---

## 9. Riskler
| Risk | Savunma |
|---|---|
| Geçmiş taramada performans | örnekleme, dosya-hash önbelleği, paralel parse |
| Sınıf soy eşlemesinde hata | `lineage: unknown` dürüstlüğü; eşleme güveni raporda |
| Protokolün ikinci dil olmadan doğrulanamaması | sahte eklenti + JSON şema testleri Aşama 0'da |
| Ekip katmanının erken yapılması | koşul: v3 kullanıcı talebi; aksi halde yapılmaz |
| İki proje (Python + C#) paralel yükü | C# ayrı repo, ayrı doküman, ayrı zaman; protokol donduktan sonra başlar |

## 10. Devam talimatı
Sıra: çekirdek/eklenti ayrımı (davranış sabit) → history → hotspots → report/policy → protokol doğrulaması → FINDINGS-4. etkilenen raporların `schema_version` sayacı artar (ürün sürümü değildir, `04` §1); `04` güncellenir.

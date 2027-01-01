# RefactorLens — Ortak Spesifikasyon (SPEC)

> **Amaç:** Sürümler ve (ileride) diller arasında sabit kalan sözleşmeler. Bir analizör bu şemayı üretiyorsa çekirdek onu kullanabilir; bir FINDINGS bu tanımlara dayanıyorsa başka bir FINDINGS ile karşılaştırılabilir.
> **Kural:** Bu dosya değişirse `schema_version` artar ve eski sürüm raporları okunmaya devam eder (okuyucu tarafı geriye uyumlu).

---

## 1. Sürümleme
- `schema_version` her raporun kökünde bulunur. **Rapor türü başına bağımsız bir sayaçtır, ürün sürümü değildir**: v2.0.0'da scan 2, arch 1, advice 2 olarak yayınlandı; scan v2 sertleştirmesinde 3 oldu. Planlama dokümanlarındaki "v3 = şema 3" eşleştirmesi geçersizdir.
- Yeni alan eklemek sürüm artırmaz; alan anlamı değiştirmek ya da alan kaldırmak artırır.
- Rapor okuyucu, bilmediği alanları yok sayar; eksik alanları `null` kabul eder.

**v2.0.0'da yayınlanan sürümler:**

| Rapor | Sabit | Sürüm | v2'de değişen |
|---|---|---|---|
| scan | `SCHEMA_VERSION` | 2 | sınıfa `layer`/`smells`/`public_interface`, modüle `ca`/`ce`/`instability`, rapora `violations` |
| arch | `ARCH_SCHEMA_VERSION` | 1 | v2'de doğdu |
| advice | `ADVICE_SCHEMA_VERSION` | 2 | `target_layer`, `addresses_smells`, `confidence`, `status: rejected` |
| verify | `SCHEMA_VERSION` (scan ile ortak) | 2 | gövdesi scan deltalarından oluşur; ayrı sayaç yok |

**Sonraki artışlar:**

| Rapor | Sürüm | Tarih | Değişen | Kaynak |
|---|---|---|---|---|
| scan | 3 | 2026-09-16 (yayın: 2.1.0) | alan yapısı aynı; `loc` boş/yorum/docstring saymaz, metotsuz sınıfta `lcom4` `null`, `dcc` kendi iç içe sınıflarını saymaz | `docs/v2-tanim-kararlari.md` K1-K3 |
| scan | 4 | 2026-12-19 (yayın: 3.0.0) | `dam`, `dam_strict`, `cam`, `cam_skipped_reason` çıktı; `data_class` DAM istemez; `public_interface.accessors` yalnızca sınıfın kendi attribute'unu döndüren metotları sayar. Yol haritası Faz A'nın sonraki değişiklikleri de bu sürüme girdi | K19-K23 |
| arch | 2 | 2026-12-19 (yayın: 3.0.0) | `LV-CYCLE` yalnızca modül başı import'larla; `deferred_cycles` eklendi; import çözümü Python'un kuralıyla | K21 |
| scan | 5 | 2026-12-27 (yayın: 3.1.0) | alan yapısı aynı; `from paket import altmodül` pakete bağımlılık sayılmaz: `ca`, `ce`, `instability`, `LV-CYCLE`, `deferred_cycles` değişir; pakete giden `LV-DIR`/`LV-SKIP` kalkar | K25 |
| arch | 3 | 2026-12-27 (yayın: 3.1.0) | aynı kural; kenarlar, `depth` ve `in_cycle` de değişir | K25 |
| hotspots | 1 | 2026-12-28 (yayın: 3.2.0) | yeni rapor, yalnızca stdout'ta (`HOTSPOTS_SCHEMA_VERSION`); `hotspots` ve `dormant` listeleri `--top`'tan bağımsız olarak tamdır | K26 |
| advice | 3 | 2027-01-01 (yayımlanmadı) | alan yapısı aynı; `status: rejected` daraldı: hedefin modülünde o yasak yönde zaten `LV-DIR` ya da `LV-SKIP` varsa oraya taşıma reddedilmez, `notes`'a yazılır ve `constraint_agreement` `null` olur. Sürüm 1 ve 2 dosyaları okunmaya devam eder | K27 |

**advice'a eklenen alan (sürüm 2'de kaldı; 2026-12-29, yayın: 3.2.0, K26):** `selection`.
`by` (`severity` | `hotspot`), `window` (`days`, `head_commit`, `history_complete`,
`exact_renames_only`, `rename_limit_exceeded`; `severity`'de `null`) ve `targets[]`
(`target`, `path`, `changes`, `total_complexity`). Son ikisi dosyanındır, hedefin değil; `severity`'de `null`'dır, HEAD'de
olmayan dosyada yalnız `changes` `null`'dır. Yanıt alınamayan hedefler de listededir. Eski
raporlarda alan yoktur.

advice sürümünün artması salt alan eklemekten değil, **tüketim tarafından**
gelir: kalibrasyon `confidence` alanına dayanır, v1 raporlarında bu alan yoktur
ve sürüm etiketi olmadan "güven verilmemiş" ile "eski format" ayırt edilemez.
`experiments/v2/` altındaki ham advise raporları, sürüm artırılmadan önce
toplandıkları için 1 taşır; format v2'nindir, etiket geçmişe dönük düzeltilmez.

## 2. Metrik tanımları

### 2.1 Ortak kural: hangi metotlar sayılır
Sınıf gövdesinde doğrudan tanımlı metotlar; dunder'lar hariç; `@property/@staticmethod/@classmethod` dahil; iç içe fonksiyon/sınıflar hariç; `__init__` hariç (LCOM4 için kritik: kurucu her attribute'a dokunur).

### 2.2 Sınıf düzeyi
| Metrik | Tanım | Değer aralığı | Python uyarlaması | Hesaplanamama koşulu |
|---|---|---|---|---|
| NOM | Sayılan metot adedi | ≥0 | — | — |
| WMC | Sayılan metotların CC toplamı | ≥0 | — | — |
| LCOM4 | Metot–attribute paylaşım grafiğinde bağlı bileşen sayısı | ≥1 (metot yoksa null) | attribute kümesi: sınıf düzeyi atama/annotation, herhangi metotta `self.x = …`, `__slots__` | metot yok |
| DCC | Referans verilen farklı proje-içi sınıf sayısı | ≥0 | isim tabanlı (`resolution: inferred`); tip çıkarımıyla `typed`; string annotation ve proje-içi import takma adları çözülür; sınıfın kendisi ve kendi iç içe sınıfları sayılmaz (şema 3) | — |
| PUBLIC_IF | Public arayüz kümesi (v2+) | küme | dunder hariç, `_` öneksiz metot ve attribute'lar | — |
| ANN (`annotation_coverage`) | Raporlanan metotların parametre yuvalarında annotation'lı payı; betimsel, eşiksiz (K11) | 0-1 | yuvalar `param_count` ile aynı; string annotation ve `Any` sayılır; `.pyi` okunmaz | parametre yuvası yok |
| HOOK (`dynamic_attribute_hooks`) | Sınıf gövdesinde `__getattr__`/`__getattribute__`/`__setattr__` tanımlı mı (K13) | evet/hayır | — | — |

### 2.3 Fonksiyon düzeyi
| Metrik | Tanım |
|---|---|
| CC | 1 + `if/elif`, döngüler, `except`, ternary, ek `and/or` operandı, comprehension koşulu, `match` case. `else/with/try` eklemez. İç içe fonksiyon girilmez. |
| CC+ (`cyclomatic_complexity_with_nested`) | CC, gövdedeki bütün iç fonksiyonların karar noktalarıyla birlikte; iç fonksiyonun `+1`'i eklenmez, iç fonksiyon yoksa CC'ye eşit. Betimsel, eşiksiz, yalnızca JSON'da (K22) |
| LOC | `def` satırından son satıra kadar en az bir kod token'ı içeren satır sayısı; boş satır, yalnız yorum satırı ve docstring (iç içe tanımlarınkiler dahil) hariç, imzadaki `Annotated[T, Doc("...")]` belgesi hariç (şema 4, K20), dekoratör hariç (şema 3; şema 2 fiziksel satır sayıyordu) |
| PARAMS | Parametre sayısı (`self/cls` hariç) |
| NESTING | Maksimum blok derinliği; `elif` zinciri düz |
| ANN (`annotation_coverage`) | Annotation'lı parametre yuvası payı; yuvalar PARAMS ile aynı; yuva yoksa `null`. Betimsel, eşiksiz (K11) |
| RET (`returns_annotated`) | Dönüş annotation'ı yazılmış mı |
| DUCK (`duck_coupling`) | Parametreler üzerinden erişilen farklı `(parametre, attribute)` çifti; yuvalar PARAMS ile aynı; yeniden bağlanan parametre sayılmaz; parametre yoksa `null`. Betimsel, eşiksiz (K14) |
| DYN (`dynamic_sites`) | Statik analizin hedefini göremediği nokta sayısı: sabit olmayan adlı `getattr`/`setattr`/`delattr`/`hasattr`, `eval`/`exec`, sabit olmayan `__import__`/`importlib.import_module`, kendi `**kwargs`'ının aktarılması; iç içe tanımlara girilmez. Betimsel, eşiksiz (K13) |

### 2.4 Modül düzeyi (v2+)
| Metrik | Tanım |
|---|---|
| Ca | Bu modülü import eden proje-içi modül sayısı. `from paket import x`, `x` taranan bir alt modülse yalnızca `x`'i import etmek sayılır, paketi değil (şema 5, K25) |
| Ce | Bu modülün import ettiği proje-içi modül sayısı |
| I | instability = Ce / (Ca + Ce); Ca+Ce=0 → null |
| `function_count`, `class_count` | Raporun o modül için listelediği fonksiyon ve sınıf sayısı; metot sayılmaz (K23) |
| `total_complexity` | 1 + dosyadaki bütün karar noktaları (CC ile aynı düğümler; modül gövdesi, dunder, iç içe ve koşullu tanımlar, varsayılan değer ve dekoratör dahil). CC'lerin toplamı değildir. Betimsel, eşiksiz, `scan`'de yalnızca JSON'da; `verify` ve `diff` karşılaştırmaz (K23). `hotspots` sıralamasının karmaşıklık ekseni (K26) |

### 2.5 Metrik sınıfları (deney analizinde kullanılır)
- **Aritmetik:** CC, WMC, PARAMS, LOC, NOM — ölçülen varlık üzerinde sayma/toplama.
- **Yapısal:** LCOM4, DCC, Ca/Ce (ve şema 3'e kadar CAM, DAM) — varlıklar arası ilişki gerektirir.
v1 bulgusu bu ayrıma dayanır; tüm FINDINGS'ler tahmin doğruluğunu bu iki sınıf için ayrı raporlar.

## 3. Eşikler (varsayılan)
`cyclomatic_complexity {warn:10, critical:20}`, `max_params {warn:5}`, `max_nesting {warn:4}`, `lcom4 {warn:5, critical:10}`, `dcc {warn:7}`, `wmc {warn:50}`, `nom {warn:20}`. v2+: `by_layer` geçersiz kılma.

**Persentil kaynağı** (sertleştirme Blok 1b; 26 projelik korpus, scan şeması 3). Pay: eşiği karşılayan birim payı (`değer >= eşik`), proje başına hesaplanıp projelerin medyanı alınır. Persentil ≈ 100 − pay.

| Eşik | Pay | ≈ Persentil |
|---|---:|---:|
| CC warn 10 | %6.9 | p93 |
| CC critical 20 | %1.2 | p99 |
| PARAMS warn 5 | %5.1 | p95 |
| NESTING warn 4 | %2.6 | p97 |
| LCOM4 warn 5 | %5.5 | p94.5 |
| LCOM4 critical 10 | %1.1 | p99 |
| DCC warn 7 | %4.8 | p95 |
| WMC warn 50 | %2.7 | p97 |
| NOM warn 20 | %1.3 | p99 |
| `long_method` LOC 40 | %6.5 | p93.5 |

Kural: uyarı eşiği payı ≤ %6.9, kritik ≤ %1.2 olan en küçük tamsayıdır; kural gürültüye üst sınırdır, daha tutucu eşikler düşürülmez. LCOM4 v2.0.0'da 2/4 idi (%32.1 / %7.5). Gerekçe ve ölçüm: `docs/v2-tanim-kararlari.md` K8, `experiments/hardening/thresholds.md`, `experiments/hardening/metric-distribution.md`. Eşik değişikliği yalnızca bir kokuya girdiğinde `verify` koku deltasının anlamını değiştirir; LCOM4 eşiği hiçbir kokuya girmez, şema sürümü artmadı.

## 4. Koku kuralları (v2+, varsayılan)
`god_class`: NOM≥20 ∧ WMC≥50 ∧ LCOM4≥3 ∧ sınıf taslak arayüz değil (metot adlarının yarısından azının gövdesi taslak: `pass`, `...`, `return None`, `raise NotImplementedError`; alan `stub_methods`, gerekçe `v2-tanim-kararlari.md` K10). Kanıt alanları değişmez. `data_class`: NOM≤5 ∧ WMC≤NOM+2 ∧ erişimci oranı≥0.7 (erişimci: alıcısı olan ve gövdesi, sınıfın kendi tanımladığı bir attribute'u döndüren tek bir `return` olan metot; K19). `feature_envy_candidate` (metot): dış tek sınıfa erişim / kendi erişimi ≥ 2. `long_method`: CC≥warn ∧ LOC≥40. `too_many_params`: PARAMS≥warn ∧ fonksiyon framework giriş noktası değil (`entry_point` alanı `null`; tanıma kuralları `analysis/entry_points.py`, gerekçe `v2-tanim-kararlari.md` K6). Giriş noktasında metrik ve eşik rengi değişmez, yalnızca koku verilmez ve `advise` parametre eşiğini hedef gerekçesi saymaz. `layer_misfit`: katman güveni ≥0.7 ve katman-koku uyumsuzluğu. Her etiket `evidence` ile.

## 5. Katman konvansiyonları (v2+, varsayılan)
| Katman | Dizin adları | Sınıf sonekleri |
|---|---|---|
| presentation | api, controllers, handlers, views, routers, endpoints | Controller, Handler, View, Router |
| application | services, application, usecases, use_cases, workflows | Service, UseCase, Workflow, Orchestrator |
| domain | domain, models, entities, core, business | Entity, ValueObject, Aggregate, Policy |
| infrastructure | infra, infrastructure, repositories, adapters, db, clients, persistence, gateways | Repository, Client, Gateway, Adapter, Dao |
Varsayılan izin: presentation→{application, domain}; application→{domain}; infrastructure→{domain}; domain→{}.

## 6. Öneri (advice) şeması
```json
{
  "schema_version": 3,
  "target": "orders:OrderManager",
  "target_layer": {"name": "application", "source": "inferred", "confidence": 0.82},
  "diagnosis": "…",
  "suggestions": [{
    "id": 1,
    "title": "Extract repository access into OrderRepository",
    "rationale_metric_link": ["DCC", "LCOM4"],
    "addresses_smells": ["god_class"],
    "expected_refactoring_type": "extract_class",
    "predictions": [
      {"metric": "LCOM4", "direction": "down", "confidence": 0.7},
      {"metric": "DCC", "direction": "same", "confidence": 0.5}
    ],
    "target_layer_after": "application",
    "constraints_respected": true,
    "sketch": "…",
    "status": "linked"
  }],
  "risk_notes": "…"
}
```
- `direction ∈ {up, down, same}`; `confidence` v3+ zorunlu (v2'de opsiyonel).
- `status ∈ {linked, unlinked, rejected}`; hiçbir öneri silinmez, oranlar raporlanır.
- `rejected` dar bir kuraldır (D3): hedef katman adı şemada yok, hedef katmandan
  oraya taşıma izin matrisine aykırı (sürüm 3'ten beri: hedefin modülünde o
  yönde açık `LV-DIR` ya da `LV-SKIP` yoksa, K27), ya da model kuralı çiğnediğini kendisi beyan ediyor. Import düzeyinde uyum v2'de ölçülmez; v3'te `apply` diff'inden
  ölçülür. Gerekçe: `docs/docs-v2-duzeltme-asama5.md`.

## 7. Rapor şemaları (özet)

**Hedef adı (K18).** Sınıf ve modül fonksiyonu `modül:Ad`, metot
`modül:Sınıf.metot`; modül adı taranan köke göre yoldan türer, `src/`
kırpılmaz. `scan`, `advise`, `verify --applied` ve koku hedefleri aynı adı
kullanır (modül fonksiyonunun koku hedefi şema 3'te `modül.fonk` idi).

**`--format`.** `scan` ve `arch` için `table|json`, `verify` için
`table|json|markdown`. Yük, yazılan rapor dosyasıyla aynıdır; yeni alan yok.
- **scan:** `{schema_version, project, generated_at, classes: [{qualname, module, layer?, layer_confidence?, metrics{…}, smells[]?, public_interface[]?, violations[]?}], functions: […], modules: [{path, layer?, layer_source?, layer_confidence?, ca, ce, instability, function_count, class_count, total_complexity}]?, summary{…}}`
- **arch (v2+):** `{schema_version, scheme, modules[], classes[], graph{edges:[[from,to,weak]]}, violations:[{code, from, to, layers, confidence, tentative}], deferred_cycles:[{members[], closing_imports:[{source, target, path, lineno, kind}]}]}`. Şema 2 (K21): `LV-CYCLE` ve `in_cycle` yalnızca modül başı import'larla; `kind` = `function|type_checking|script|conditional`. Şema 3 (K25): `from paket import altmodül` pakete kenar kurmaz. `deferred_cycles` scan şeması 4'ten beri orada da aynı biçimde vardır.
- **verify:** `{schema_version, before_ref, after_ref, classes:[{qualname, deltas{metric:{before,after,dir}}, outcome}], predictions:[{metric, predicted, actual, correct|unverifiable}], accuracy{arithmetic, structural, overall}, calibration{brier, buckets[]}?, behavior_gate{level, passed}?, interface_delta?, violation_deltas?, smell_deltas?, deferred_not_resolved[]?, refactoring_type?}`. Öğe farkı `moved_to_nested[]` taşır: CC'si düşen ama CC+'sı düşmeyen fonksiyonlar (K22)
- **diff (v2.4+):** `{schema_version, base, head, base_commit, head_commit, delta{…verify farkı}, goodhart{…}, refactorings[], accepted_from: baseline|base, new_findings[], non_gating_findings[], fixed_findings[], moved_findings[], relocated_findings:[{from, to}], deferred_findings[]}`. Şema 2 (K24): adı değişen ya da taşınan kodun önceden de olan bulgusu `new_findings` ve `fixed_findings`'te değil `relocated_findings`'tedir. `non_gating_findings`, `new_findings`'in kapıyı düşürmeyen alt kümesidir; `moved_findings` K22'deki anlamındadır
- **history (v4):** `{schema_version, points:[{ref, date, summary{…}, classes{…}}], lineage:{…}}`
- Dil eklentileri (v4) `scan` ve `arch` şemasını üretir; `capabilities{metrics[], arch, interface, adaptations{metric: note}}` ekler.

## 8. Prompt sözleşmesi
- Sistem talimatı sabit ve sürümlü (`prompts/advise_vN.txt`), hash'i raporda (`prompt_hash`).
- Kullanıcı bloğu sırası: hedef kod → bağımlı sınıf imzaları → metrik tablosu → eşik ihlalleri → (v2) mimari bağlam + kokular → (v2, opsiyonel) metrik kuralları → (v3, loop) geri besleme → çıktı şeması talimatı.
- Model adı config'ten; koda gömülmez. `--dry-run` tam prompt'u basar.

## 9. Deney kayıt standardı
Her deney koşusu: `experiments/vN/<run-id>/` altında `config.yaml`, `models.json` (ad, sürüm, sağlayıcı, tarih, sıcaklık), `prompt_hash`, ham advise/verify raporları, `analysis.ipynb|.py`, `summary.md`. FINDINGS-N bu dizinlere atıf verir. Bulgular literatür referanslarıyla bağlanır (`00 §3`).

## 10. Sözlük
- **Tahmin (prediction):** Modelin bir metriğin yönü hakkındaki beyanı.
- **Doğrulanabilir tahmin:** Öncesi ve sonrası hesaplanabilen metrik için yapılan tahmin; aksi `unverifiable`, orandan dışlanır.
- **Goodhart / suspicious:** Metrikler iyileşirken public arayüzün gerekçesiz küçülmesi.
- **Davranış kapısı:** Testlerin geçmesi şartı; geçmeden hiçbir delta `improved` olamaz.
- **Tentative:** Düşük güvenli katman atamasından türeyen, CI'ı kırmayan ihlal.

# RefactorLens v3 — Kapalı Döngü ve LensBench

> **Sürüm adlandırması (2026-09-29).** Bu planın içeriği değişmedi; yalnızca
> sürüm adları v2 hattına alındı: **v3 → v2.4**, **v4 → v2.5**. Aşağıda
> geçen "v3" v2.4'ü, "v4" v2.5'i; "v3.0.0" 2.4.0'ı, FINDINGS-3/4 aynı
> adlarıyla kalır.

> **Önkoşul:** v2.0.0 yayında; FINDINGS-2 tamamlanmış. `00` ve `04` okunmuş.
> **Tez:** v1-v2'de döngü elle kapanıyordu; bu, deney ölçeğini sınırlıyor ve aracın günlük kullanımını engelliyor. v3 döngüyü güvenli biçimde otomatik kapatır (`apply`), modele kendi hatasını geri besler ve ortaya çıkan veriyi tekrarlanabilir bir benchmark'a (**LensBench**) dönüştürür. Sonuç: RefactorLens "analizör"den "denetimli refactoring ajanı + ölçüm standardı"na geçer.

---

## 1. Kapsam (kilitli)

### 1.1 Yeni komutlar
| Komut | Ne yapar |
|---|---|
| `rlens apply <path>` | Seçili öneri için modelden **patch** ister, izole git worktree'de uygular, davranış kapısını koşar, geçerse `verify` eder; sonuç branch olarak bırakılır. Çalışma ağacına dokunmaz. |
| `rlens loop <path>` | `advise → apply → verify → geri besleme → advise` döngüsünü `--max-iter` (vars. 3) kadar koşar; her iterasyon kaydedilir. |
| `rlens diff <base>..<head>` | İki git ref'i arasında metrik/ihlal/koku deltası; PR yorumu için markdown çıktı; ratchet modu. |
| `rlens bench run/report` | LensBench prosedürünü koşar ve sonuç tablosunu üretir. |
| `rlens chartests <path>` | Testsiz hedefler için **karakterizasyon testi** üretir (LLM), mevcut davranışı sabitler; davranış kapısı için önkoşul. |

### 1.2 Değişen komutlar
| Komut | v3 eklemesi |
|---|---|
| `advise` | Öneri şemasına `confidence` (0-1) ve `expected_refactoring_type` alanları; ensemble modu (`--providers a,b,c` → uyuşma raporu); tip çıkarımı opsiyonel (`[typed]` extra) |
| `verify` | Refactoring türü tespiti (AST diff), kalibrasyon puanı, davranış kapısı sonucu |

> **2.4.0'a girmeyenler (2026-11-11, kullanıcı kararı).** `advise`'ın
> `expected_refactoring_type` alanı ve ensemble modu (`--providers a,b,c` →
> uyuşma raporu) yapılmadı; `FUTURE.md`'ye taşındı. `expected_refactoring_type`
> öneri istemini değiştirir (`prompt_hash`); LensBench v2'nin ön kaydından önce
> karara bağlanır. Tip çıkarımı ayrıca atlandı (Aşama 4). `docs/06`'daki
> Structural Opacity ve Gameability Index de benchmark sonucu istediği için
> LensBench v2'ye kaldı.

### 1.3 Yeni yatay özellikler
- **Davranış kapısı 2.0:** kullanıcı test komutu + karakterizasyon testleri + opsiyonel property-based eşdeğerlik kontrolü.
- **Refactoring türü tespiti:** Extract Method, Move Method, Extract Class, Inline, Rename (AST/imza diff ile).
- **Kalibrasyon:** model güven beyanı vs gerçekleşen doğruluk; Brier skoru ve güvenilirlik diyagramı verisi.
- **Tip çıkarımı (opsiyonel):** `pip install refactorlens[typed]` → jedi/pyright ile DCC/CAM kesinleşir; rapor `resolution: inferred|typed` belirtir.
- **GitHub Action:** `rlens diff` + PR yorumu + ratchet.

### 1.4 Kapsam dışı
Otomatik merge, insansız uygulama, IDE, web UI, git geçmişi trendi, hotspot, ek dil → `03` / FUTURE.

---

## 2. `apply` — güvenlik invariant'ları (ihlal edilemez)
1. **Yalnızca git repo'da çalışır;** temiz olmayan çalışma ağacında reddeder (`--allow-dirty` yok).
2. Her uygulama **ayrı worktree** (`.rlens-work/<run-id>/`) ve **ayrı branch** (`rlens/<run-id>/<target>`). Kullanıcının branch'ine/çalışma ağacına asla yazmaz.
3. Patch **unified diff** olarak istenir; şemaya uymayan/çakışan patch reddedilir, model tek kez onarım şansı alır.
4. Patch yalnızca hedef sınıfın dosyası + `--allow-files` ile açıkça izin verilen dosyalara dokunabilir; başka dosya değişikliği reddedilir.
5. Davranış kapısı geçmezse worktree silinir, branch bırakılmaz (`--keep-failed` ile inceleme için tutulabilir).
6. Testler kullanıcının komutuyla (`tests.command`) ve **zaman/kaynak limitiyle** (`tests.timeout`) subprocess'te koşar; RefactorLens hedef kodu kendisi çalıştırmaz, kullanıcının test komutunu çalıştırır. README'de açık uyarı: bu, v1-v2'nin "kod çalıştırmaz" garantisinden bilinçli bir sapmadır ve yalnızca `apply/loop/chartests` için geçerlidir.
7. Sonuç raporu: patch, test çıktısı özeti, verify sonucu, Goodhart durumu, maliyet. Kullanıcı branch'i inceler ve merge eder — **araç asla merge etmez.**

## 3. Davranış kapısı 2.0
- **Seviye 1:** `tests.command` (örn. `pytest -q`) — zorunlu.
- **Seviye 2:** `chartests` — hedef sınıfın public metotları için LLM'e karakterizasyon testleri yazdırılır (girdi → gözlenen çıktı). Testler **refactoring'den önce** üretilir ve mevcut kodda geçmek zorundadır; geçmeyenler atılır. Testsiz projelerde `apply` bu seviyeyi zorunlu tutar. Bu, EMSE 2026'da raporlanan yüksek davranışsal tutarsızlık oranına karşı savunmadır.
- **Seviye 3 (opsiyonel):** `hypothesis` ile öncesi/sonrası fonksiyon eşdeğerlik testi (`[equiv]` extra); yalnızca saf fonksiyonlar için.
- Kapı sonucu rapora `behavior_gate: {level, passed, details}` olarak yazılır; kapı geçmeden hiçbir delta `improved` olamaz.

## 4. Geri besleme döngüsü (`loop`)
Her iterasyonda modele verilen ek blok:
```
## Feedback from previous attempt
Prediction LCOM4: down — actual: same (✗). Prediction DCC: up — actual: down (✗).
Behavior gate: passed. Public interface: unchanged.
Explain why the structural predictions missed, then propose a revised change.
```
Ölçülen: iterasyon başına tahmin doğruluğu, kapı geçme oranı, `suspicious` oranı, maliyet. Durma koşulları: tüm tahminler doğru **ve** kapı geçti; ya da `--max-iter`; ya da bütçe.

## 5. Refactoring türü tespiti
AST ve imza diff'inden kural tabanlı sınıflandırma (RefactoringMiner'ın Python için hafif karşılığı):
| Tür | Sinyal |
|---|---|
| Extract Method | yeni fonksiyon/metot + kaynak metotta çağrı + kaynak LOC düşüşü |
| Move Method | metot bir sınıftan kayboldu, başka sınıfta benzer gövdeyle belirdi |
| Extract Class | yeni sınıf + attribute/metot alt kümesinin taşınması |
| Inline | fonksiyon kayboldu, gövdesi çağrı yerine yerleşti |
| Rename | aynı gövde, farklı ad |
| Unknown | eşleşme yok |
Her tespit `confidence` ile; deney ve benchmark raporları **tür bazında** kırılım verir (SWE-Refactor/TOSEM ile karşılaştırılabilirlik).

## 6. Kalibrasyon
- Öneri şemasında her tahmin için `confidence ∈ [0,1]` zorunlu.
- `verify`: doğrulanabilir tahminler için Brier = mean((confidence − outcome)²); güvenilirlik kovaları (0-0.2, …, 0.8-1) ve kova başına gerçek doğruluk.
- Rapor: model başına Brier, aşırı/yetersiz güven yönü. Bu, "self-prediction" açısını benchmark boyutuna çevirir.

## 7. LensBench
**Ne ölçer (refactoring başarısı değil):**
1. Metrik tahmin doğruluğu (aritmetik / yapısal ayrı).
2. Kalibrasyon (Brier).
3. Kısıt uyumu (`rejected` oranı) — katman bağlamlı koşulda.
4. Metrik oyunlama oranı (`suspicious`) ve davranış kapısı geçme oranı.
5. Tür bazında kırılım.

**Prosedür:** sabit hedef seti (`layered_project` + `messy_project` + seçilmiş açık kaynak Python projelerinin dondurulmuş commit'leri; katman beyanları paketle gelir), sabit prompt sürümü (hash'li), sabit koşullar (arch-context on/off, metric-rules on/off, loop 1/3 iter), her hedef için ≥3 tekrar (sıcaklık/tohum belgeli). `rlens bench run --suite lensbench-v1 --provider ...` → `bench/results/<model>/<date>.json`; `rlens bench report` → markdown tablo.

**Yayın:** `bench/` dizini repo'da; sonuç tablosu README'de; katkı kılavuzu (yeni model sonucu PR ile eklenir; prompt/hedef seti sürümü eşleşmeli). İsim **LensBench** (RefactorBench adı mevcut bir benchmark'a ait).

## 8. GitHub Action ve ratchet
- `rlens diff origin/main..HEAD --format=pr-comment` → sınıf bazlı delta, yeni/kapanan ihlaller, koku deltaları, `suspicious` uyarısı.
- **Ratchet:** baseline dosyası (`.rlens-baseline.json`) mevcut ihlalleri kabul eder; yalnızca **yeni** ihlal/regresyon CI'ı kırar. `rlens baseline update` ile güncellenir.
- Action girdileri: `path`, `fail-on: regression|new-violation|none`, `comment: true|false`. LLM gerektirmez (`diff` lokal).

## 9. Config eklemeleri
```yaml
tests:
  command: "pytest -q"
  timeout: 300
apply:
  allow_files: []            # hedef dosya dışında izin verilenler
  keep_failed: false
loop:
  max_iter: 3
chartests:
  enabled_when_no_tests: true
  per_method_cases: 3
bench:
  suite: lensbench-v1
  repeats: 3
```

## 10. Depo değişiklikleri
```
src/rlens/
├── apply/{worktree.py, patch.py, gate.py, runner.py}
├── loop/feedback.py
├── chartests/generator.py
├── analysis/{refactoring_types.py, typed_resolution.py}
├── verify/calibration.py
├── diff/{git_refs.py, pr_comment.py, baseline.py}
└── bench/{suite.py, runner.py, report.py}
bench/                        # hedef seti, prompt sürümleri, sonuçlar
action/                       # GitHub Action (action.yml, entrypoint)
```

---

## 11. Aşama planı ve kabul kriterleri

### Aşama 0 — Davranış kapısı ve worktree altyapısı

> **Durum (2026-09-29): yapıldı.** `src/rlens/apply/{worktree,patch,gate}.py`;
> config `tests` ve `apply` bölümleri. Testler (`tests/test_apply_worktree.py`,
> 19; gerçek git depolarıyla) dört ölçütü sabitler. Uygulama kararları:
> izlenmeyen dosya da kirli sayılır; `.rlens-work/` kullanıcının
> `.gitignore`'una değil deponun yerel `info/exclude`'una yazılır; test
> komutu kabukta koşar (bileşik komutlar için; Windows'ta zaman aşımında
> kabuğun alt süreçleri hayatta kalabilir). `runner.py` Aşama 1'de.
Kapı seviye 1, worktree/branch yönetimi, patch doğrulama (dosya kısıtı, çakışma), invariant testleri.
**Bitti ⇔** sahte bir patch worktree'de uygulanıp test koşuluyor; kirli ağaç reddediliyor; izinsiz dosya değişikliği reddediliyor; hiçbir testte kullanıcı branch'i değişmiyor (invariant testleri).

### Aşama 1 — `apply`

> **Durum (2026-10-02): yapıldı.** `rlens apply`; `src/rlens/apply/{prompts,runner}.py`,
> `report/apply.py`. Kabul: `layered_project`'in git kopyasında gerçek Groq
> koşusu (`openai/gpt-oss-120b`): patch ilk denemede kabul, 71 test geçti,
> `improved` (WMC 56→26, LCOM4 5→4), tahmin 2/4 (NOM ve DCC `same`: sınıfta
> delege eden sarmalayıcılar kaldı — FINDINGS'teki kalıntı gözlemi). Kapı
> geçmeyen vaka testlerde temizleniyor. Plandan sapmalar ve kararlar:
> - **Patch istemi tahmini taşımaz** (`expected_effect` yok): patch tahmini
>   tutturacak biçimde yazılırsa ölçülen doğruluk şişer.
> - **Uygulama `git apply` değil, birebir içerik eşleşmesi.** Model iki
>   denemede de numarasız hunk (`@@`) yazdı; Windows'ta CRLF de uymazdı.
>   Sözleşme hâlâ unified diff; eşleşme yoksa ya da belirsizse ret, atomik.
> - **Commit yalnızca patch'in dokunduğu dosyaları taşır** (`git add -A`
>   değil): ilk koşuda 15 `.pyc` branch'e girmişti.
> - **Kesilen yanıt tanınır** (`ProviderTruncated`): Groq yanıtı 3072 tokende
>   `finish_reason: length` ile kesiyordu, araç görmüyordu. `apply` için
>   `apply.max_output_tokens` (16384); `advise` kesilen hedefi atlar.
> - **Onarım istemi uzun patch'i tekrarlamaz** (Groq ücretsiz katmanında
>   dakikalık token sınırı aşılmıştı); onarım çağrısı başarısızsa ilk
>   denemenin kaydı korunur.
> - Rapor ve önbellek dizinleri temiz ağaç denetiminde sayılmaz (aracın kendi
>   çıktısı).
Patch prompt şeması, onarım denemesi, kapı entegrasyonu, verify çağrısı, rapor.
**Bitti ⇔** `layered_project`'te bir öneri uçtan uca uygulanıp `improved|regressed|mixed|suspicious` sonucu alınıyor; kapı geçmeyen vaka temizleniyor.

### Aşama 2 — `chartests` ve kapı 2.0

> **Durum (2026-10-03): yapıldı (seviye 3 hariç).** `src/rlens/chartests/generator.py`,
> `rlens chartests`, config `chartests` (`python` anahtarı eklendi: testler
> projenin yorumlayıcısıyla koşar, pipx'teki rlens'inkiyle değil). Fikstür
> `examples/untested_project` (WMC 18, elle hesaplandı). Kabul: fikstürün git
> kopyasında gerçek Groq koşusu — 15 testin 15'i mevcut kodda geçti, patch
> kapı 2'den geçti (`mixed`: WMC 18→15, LCOM4 1→2, DCC 0→1; tahmin 2/2).
> İkinci öneri (kavrayışlar WMC'yi düşürür) kapıyı geçti ama WMC 18→19,
> `regressed`, tahmin 0/1 (tek koşu). `rlens chartests` aynı sınıfta 17
> testten 16'sını tuttu. Kararlar:
> - Seviye 2 yalnızca `tests.command` yokken devreye girer; ikisi birlikte
>   (`tests.command` + chartests) henüz yok.
> - Ön doğrulama iki koşu: geçmeyen atılır, kalanlar ikinci koşuda da geçmeli
>   (kararsız test kapı olamaz); üçüncü koşu da yeşil değilse kapı yok.
> - Hiç test geçmezse patch istenmez (`no_gate`), çağrı harcanmaz.
> - Testler worktree'de `.rlens-chartests/`'te: tarayıcı atlar, patch
>   dokunamaz, commit'e girmez.
> - **Seviye 3 (hypothesis eşdeğerlik) yapılmadı**; plan onu opsiyonel
>   sayıyor. Açık iş.
Karakterizasyon üretimi, ön-doğrulama (mevcut kodda geçmeli), seviye 3 opsiyonu.
**Bitti ⇔** testsiz bir fikstürde (`examples/untested_project`) `apply` kapı 2 ile çalışıyor; üretilen testlerin mevcut kodda geçme oranı raporlanıyor.

### Aşama 3 — `loop` ve kalibrasyon

> **Durum (2026-10-03): yapıldı.** `src/rlens/loop/{feedback,runner}.py`,
> `rlens loop`, config `loop.max_iter`. `request_advice`'a isteğe bağlı
> `feedback` parametresi (verilmezse istem birebir aynı; `advise/prompts.py`
> donmuş kaldı). Kabul: layered_project'in git kopyasında gerçek Groq koşusu,
> 3 iterasyon kaydedildi; iterasyon başına doğruluk 2/4, 2/4, — (3. iterasyon
> kurucu imzasını değiştirdi, 43 test hata, kapı reddetti); Brier 0.301 →
> 0.279. Geri besleme "NOM down / DCC up" tahminini değiştirmedi: ikisi de
> iki iterasyonda `same` (delege eden sarmalayıcılar kaldı). Tek koşu, bulgu
> değil; H1'in sorusu LensBench'te (Aşama 6). Brier altın değerle test
> ediliyor (`test_loop.py`). Kararlar:
> - Her iterasyon HEAD'den bağımsız; değişiklikler üst üste binmez.
> - Her iterasyonda 1. öneri uygulanır (Faz 5 "öneri 1 her zaman" kuralı).
> - Geri besleme yalnızca yön taşır, ölçülen değer ve eşik taşımaz;
>   doğrulanamayan tahmin "yanlış" diye değil "ölçülemedi" diye söylenir.
> - Kalibrasyon için şemada `confidence` v2'deki gibi opsiyonel kaldı
>   (AGENTS kilitli kararı; plan "zorunlu" diyordu).
Geri besleme bloğu, durma koşulları, `confidence` alanı, Brier hesabı.
**Bitti ⇔** 3 iterasyonluk koşu kaydediliyor; iterasyon başına metrikler raporda; Brier altın değerle test ediliyor.

### Aşama 4 — Refactoring türü tespiti ve tip çıkarımı

> **Durum (2026-10-03): tür tespiti yapıldı; tip çıkarımı kullanıcı kararını
> bekliyor.** `src/rlens/analysis/refactoring_types.py`; `apply` raporunda
> `refactorings`, `loop` iterasyonunda tür. Beş tür elle yazılmış önce/sonra
> çiftleriyle doğru sınıflandırılıyor (`test_refactoring_types.py`). Plana ek:
> taşınan üyenin yerinde kalan **delege eden sarmalayıcı** listelenir
> (`delegating_wrappers`). Gerçek veri: Aşama 3'ün `loop` koşusunun iki
> branch'i — dört Extract Class, 26 sarmalayıcı; NOM'un geri beslemeye
> rağmen yerinde kalmasının nedeni. Gerçek veride bulunup düzeltilen iki
> kural boşluğu: yeniden yazılan gövdeli taşınmış üye (`rewritten`) ve
> kurucunun çıkarılan sınıfları örneklemesi. Tek satırlık gövde çıkarımı
> çağıranı küçültmez; Extract Method/Inline kuralı kaybedilen/kazanılan
> deyimlere de bakar.
>
> **Tip çıkarımı atlandı** (kullanıcı kararı, 2026-10-03): kilitli "yalnızca
> `ast`" kararıyla çelişir; FUTURE.md'de. `verify` tür tespiti yapmaz: yalnızca rapor karşılaştırır, kaynak
> görmez (git ref'ten okuma Aşama 5 `diff` ile gelir).
`refactoring_types.py` (fikstürde bilinen refactoring'lerle altın test); `[typed]` extra ile DCC/CAM `typed` çözümleme, `inferred` ile karşılaştırma raporu.
**Bitti ⇔** 5 tür fikstürde doğru sınıflandırılıyor; typed modda CAM `null` oranı düşüyor (ölçülüp belgeleniyor).

### Aşama 5 — `diff`, baseline, GitHub Action

> **Durum (2026-10-03): yapıldı; Marketplace yayını kullanıcının.**
> `src/rlens/diff/{git_refs,baseline,compare,pr_comment}.py`, `rlens diff`,
> `rlens baseline update`, `action/action.yml` (+ README, gerçek örnek yorum).
> Ref'ler deponun dışında geçici, ayrık worktree'lerde açılır. Bulgu = ihlal,
> koku ya da eşik aşımı; kimlikler `verify` ile aynı. Ratchet testle sabit:
> baseline mevcut bulguları geçirir, yeni bulguda çıkış 1. Action'ın
> karşılaştırma betiği girdileri yalnızca env'den alır ve yerelde gerçek bir
> depoda koşularak test edilir. Örnek PR yorumu gerçek veriden
> (`action/example-comment.md`). Kararlar:
> - İki taraf **bugünkü** config ile taranır (aynı kural, iki kod).
> - Değişen dosyalarda refactoring türü de raporlanır (Aşama 4'ün `verify`'da
>   yapamadığı kısım).
> - Plan `--format=pr-comment` diyordu; `table` ve `json` da var.
> - **Marketplace'te listelenmez** (kullanıcı kararı, 2026-10-03); action
>   `action/` altında, `uses: okngms/RefactorLens/action@<tag>` ile kullanılır.
**Bitti ⇔** örnek PR'da yorum üretiliyor; ratchet mevcut ihlalleri geçirip yeni ihlali kırıyor (test); Action marketplace'te yayınlandı.

### Aşama 6 — LensBench ve FINDINGS-3

> **Durum (2026-10-03): altyapı ve ön kayıt taslağı hazır; koşu yok.**
> `src/rlens/bench/`, `rlens bench run|report`, suite `bench/lensbench-v1`
> (4 hedef × 4 koşul × 3 tekrar = 48 birim; model başına 108-306 çağrı).
> Ön kayıt: `docs/lensbench-v1-onkayit.md` (H1, H3, H4, yeni H5 kalıntı;
> H2 ertelendi — iki kapıyı aynı patch'e uygulamayı ister). Karar kuralları
> `bench/report.py`'de kodlu. Modeller (kullanıcı kararı): üç ücretsiz Groq
> modeli birincil set, `bench/lensbench-v1/models.yaml`; sonradan eklenenler
> hükmü değiştirmez. Ön kayıt 2026-10-03'te dondu. Yayın (2.4.0) LensBench
> sonuçlarıyla. Plandan sapma: açık kaynak hedefler v1'de
> yok (testleri bağımlılık kurulumu ister).
Hedef seti dondurma, prosedür, `bench run/report`, en az 4 model (≥3 ücretsiz/lokal + 1 pahalı kontrol), tüm koşullar.
**H1:** Geri besleme yapısal tahmin doğruluğunu iterasyonlar boyunca artırır.
**H2:** Karakterizasyon testleri davranış tutarsızlığı yakalama oranını artırır (kapı 1 vs kapı 2).
**H3:** Modeller aşırı güvenlidir (Brier ve kova analizi); büyüklükle kalibrasyon değişir mi?
**H4:** Tür bazında tahmin doğruluğu farklıdır (Extract Method vs Move Method).
**Bitti ⇔** `FINDINGS-3.md` + benchmark tablosu README'de; ham veri `experiments/v3/`; **v3.0.0** PyPI'da; literatür bağı (SWE-Refactor, EMSE 2026, SpecBench) kurulmuş.

> **Bitiş ölçütü değişikliği (2026-11-11, kullanıcı kararı).** LensBench v1
> pilot olarak kapandı (`docs/lensbench-v1-onkayit.md` N9, §10): birincil set
> iki kez değişti ve üçüncü model tamamlanamadı. Aşama 6 için yeni ölçüt:
> `bench run/report` altyapısı, ön kayıt ve pilot kapanış notu; **2.4.0**
> benchmark sonucu olmadan yayımlanır. `FINDINGS-3.md`, README'deki benchmark
> tablosu ve ham veri yeni ön kayıtlı deneye (LensBench v2, 2.5.0
> yayımlandığında; `FUTURE.md`) taşındı.

---

## 12. Riskler
| Risk | Savunma |
|---|---|
| `apply` kullanıcı kodunu bozar | invariant'lar §2; worktree/branch izolasyonu; asla merge yok |
| Kod çalıştırma güvenliği | yalnızca kullanıcının kendi test komutu, timeout; README'de açık uyarı |
| Maliyet (loop × bench) | önbellek, bütçe, ücretsiz/lokal varsayılan, pahalı model küçük kontrol |
| Karakterizasyon testlerinin yanlış davranışı sabitlemesi | testler mevcut davranışı belgeler, doğruluk iddia etmez; README'de belirtilir |
| Benchmark'ın çabuk eskimesi | hedef seti ve prompt sürümlü; sonuçlar sürümle etiketli |
| Kapsam şişmesi | `03` yazılmadan v4 özelliği eklenmez |

## 13. Devam talimatı
Sıra: kapı + worktree invariant'ları → `apply` → `chartests` → `loop`/kalibrasyon → tür tespiti/typed → `diff`/Action → LensBench/FINDINGS-3. Şema değişiklikleri `04`'e işlenir; etkilenen raporların `schema_version` sayacı bir artar (scan v2 sertleştirmesinde zaten 3 oldu; sayaç ürün sürümü değildir, `04` §1).

# FUTURE — kapsam dışı fikirlerin park alanı

Proje kapsamı teknik dokümanda kilitlidir. Buraya yazılan hiçbir şey projeye
eklenmez; amaç fikri kaybetmemek ama kapsamı şişirmemektir.

## Dil desteği
> **2026-12-19:** sıra ve kapsam artık `docs/urun-yol-haritasi.md`'de. Bu
> dosyadaki maddelerden yol haritasına alınanlar yanında belirtildi.

- **C# desteği** (→ yol haritası Faz F, Python tarafı bittikten sonra). OO metrikleri C#'ta Python'dakinden
  daha doğal hesaplanır — `null` dönen metrik sayısı düşer.
- Java desteği.

## Otomasyon
- **Auto-fix / patch uygulama.** Faz 3'te araç bilerek yalnızca öneri sunar.
  Otomatik uygulama, davranış testi zorunluluğunu ve "en dar yorum" kuralını
  yeniden düşünmeyi gerektirir.
- GitHub Action paketi.
- Git pre-commit hook entegrasyonu (Faz 3'te README notu yeterli).

## Raporlama
- **Tam `rlens history`** (çok noktalı trend özeti). Faz 3'te yerini
  `scan --compare-last` aldı. Tam sürüm için gereken tasarım kararları:
  proje kimliği, rapor isimlendirme şeması, `reports/` dizininin paylaşılabilir
  hale getirilmesi.
- **`verify`'da `rlens_version` uyarısı.** İki rapor aynı `schema_version`'ı
  taşıyıp farklı `rlens_version`'dan geliyorsa, uygulama düzeltmeleri (bkz.
  sertleştirme Blok 1: `@overload`, string annotation, `@staticmethod`) kod
  değişmeden delta üretebilir. Reddetmek değil, uyarmak. Kapsam dışı: Blok 1
  yeni özellik eklemez.
- **`verify`'da eşik aşan yeni birim.** Eklenen fonksiyon/sınıf bugün
  yalnızca "added" satırı; metrikleri görünmüyor. Dogfooding'de
  (`experiments/hardening/friction.md` F5) hedef CC 33→1 "improved" oldu,
  karmaşıklık CC 27'lik yeni bir yardımcıya taşındı ve hiçbir satırda
  görünmedi. Önerilen: eklenen birim bir eşiği aşıyorsa ayrı satırda
  söylensin. Çıktı sözleşmesi değişikliği; tek örnekten tasarlanmaz.
- **PR yorumundaki "Refactorings detected" listesi gözden geçirene az bilgi
  verebiliyor.** `unknown X → X (0.50)` satırı, aynı adlı birimin değiştiğini ama hiçbir
  türe uymadığını söylüyor. Üç kopya denemesinde (2026-12-28,
  `experiments/hardening/results/action-trial/`): healthchecks'te 11 satırın 10'u,
  click'te tek satırın kendisi böyle; pipx'te görünen 15 satırın hiçbiri değil (209 satır
  daha gizli, bakılmadı). Fikir: bu satırları yorumdan çıkarmak ya da tek sayıya
  indirmek. Uygulanmadı.
- HTML rapor çıktısı, web arayüzü, veritabanı.
- IDE eklentisi.

## Analiz
- Tip çıkarımı (inference) ile DCC/CAM doğruluğunu artırmak — muhtemelen
  üçüncü parti bir araca bağımlılık gerektirir; M1'in "yalnızca `ast`" kararına
  aykırıdır.
- Kalıtım hiyerarşisi metrikleri (DIT, NOC).
- **Framework'ün dikte ettiği resolver sınıfları ve `god_class`.** graphene
  gibi kütüphanelerde tipin alanları `@staticmethod` resolver'lardır; alan
  sayısı arayüzün kendisidir, K6'daki CLI parametreleri gibi. Ön kayıtlı R2
  kuralı reddedildi (`experiments/hardening/stateless-gate.md`); kör
  etiketler bu sınıfların god class olmadığını gösterirse framework'e özgü,
  dar bir kural (K6 deseni) yeniden tartılır.
- **Annotation'la çözülen fiili açıklık (EXP-typed).** K12'de EXP, ad
  projede tek sınıfa ait olmadıkça erişimi çözemediği için reddedildi
  (medyan çözülebilirlik %44.7). Annotation'lı projelerde (`annotation_coverage`,
  K11) alıcının türü imzadan okunabilir: `def f(order: Order): order.total`.
  Kendi ön kaydıyla ölçülmeli; `ast`-yalnız kararını zorlamaz, çözüm yine
  best-effort kalır.
- **Betik tarzı kod için "modül gövdesi" birimi.** Modül düzeyi deyimlerin
  CC'si ve LOC'u. Korpusta tipik projede mantığın %2.6'sı hiçbir birime ait
  değil; nanoGPT %54, httpie %17, rich %12 (`docs/v2.2-sinifsiz-kod.md` §2).
  Yararlanacak proje az olduğu için v2.2 kapsamında değil.
- **Modül düzeyi kohezyon, ikinci deneme.** K16'da iki değişken, modülü
  kullananların bileşenleri rastgeleden az kullanmadığı için reddedildi.
  Tasarım zaafı: tamamen dağınık modülde R tanım gereği 1. Yeni bir deneme
  sinyali bileşeni en az iki birimli modüllerle sınırlamalı ya da dağınıklığı
  ayrı bir koşula bağlamalı — ön kayıtta, sonuçlardan önce.
- **PARAMS'ta yalnızca-anahtar parametreler.** `*` sonrası parametreleri ayrı
  saymak `too_many_params`'ın %24.9'unu kaldırırdı (K8,
  `experiments/hardening/thresholds.md`). Tanım değişikliği, şema artışı;
  v2.2'nin dokuz maddesinden geçmeli: kaybolan kokuların gerçekten yanlış
  pozitif olduğu gösterilmeden uygulanmaz.
- Python'a özgü çok düzeyli kalite modeli: metrikleri ve kokuları tek tek
  raporlamak yerine, Python'un kendi tasarım deyimlerine (duck typing,
  `@property`, dataclass, modül düzeyi fonksiyon) göre ağırlıklandırılmış bir
  kalite modeli tanımlamak ve doğrulamak. Java için kalibre edilmiş eşiklerin
  Python'a taşınması v1/v2'nin bilinen sınırlılığı; bunu düzeltmek ayrı bir
  araştırma sorusu ve v3 çerçevesine aittir.

- **K16'yı düzeltilmiş import çözümüyle yeniden ölç.** Reddedilen modül
  kohezyonu adaylarının betiği (`experiments/hardening/module_cohesion.py`)
  göreli import'ları eski `_absolute_name` ile çeviriyor (dondurulmuş hali
  `retired_imports.py`'de); o fonksiyon
  `__init__.py`'de bir seviye fazla yukarı çıkıyor (K21 Karar 5). Hatanın K16'nın
  ret sonucunu etkileyip etkilemediği incelenmedi.

- **Takma ad beyanı.** Bazı projeler içindeki bir paketi önekinsiz adla sunar
  (awscli: `botocore` aslında `awscli.botocore`). K21'den beri bu import'lar
  kenar kurmaz; awscli'de 468 modül çifti kayboluyor. Aday: `rlens.yaml`'da
  `import_aliases` (ör. `botocore: awscli.botocore`). **Beyan tahminden önce
  gelir**; araç takma adı kendisi tahmin etmez (`sys.modules` ve `sys.path`
  oynamaları `ast`'ten güvenle okunamaz). Beyan edilen hedef taranan modüllerde
  yoksa config hatası olmalı; DCC'nin takma ad çözümü de aynı beyanı
  kullanmalı.

- **Paralel ölçüm.** Sınıf/fonksiyon ölçümü proje-geneli sözlükler (sınıf
  adları, modül kümesi) kurulduktan sonra modül başına bağımsız; süreç
  havuzuyla paralel çalışabilir. Bugün gerekmiyor: en büyük korpus projesinde
  (yt-dlp, 2323 sınıf) `scan` 23–30 sn, hedef < 30 sn. Zamanın çoğu
  `measure_class`'ta AST'nin metrik başına yeniden gezilmesinde
  (`experiments/hardening/robustness.md` §2). Korpus büyür ya da hedef bir kez
  aşılırsa ilk iş bu. Dosya başına tarama önbelleği **değil**: DCC ve Ca/Ce
  proje-geneli girdilere bağlı, dosya hash'i yetmez.

- **Şema 4 paketinden kalan** (→ yol haritası Faz A9; kullanıcının `before`
  raporunu yeniden üretmesini gerektirir):
  - İstenirse `root_package`: içe aktarma adı `pyproject.toml`'dan okunur ve
    yalnızca orada yazıyorsa önek kırpılır (K18, dosya sisteminden tahmin
    edilmez).

- **Tip çıkarımı (`[typed]` extra, jedi/pyright).** `docs/02` Aşama 4'ün bir
  parçasıydı: DCC/CAM'i `typed` çözümlemeyle kesinleştirmek. Kullanıcı kararıyla
  atlandı (2026-10-03): kilitli "yalnızca `ast`, üçüncü taraf ayrıştırıcı yok"
  kararıyla çelişir. Yeniden açılırsa çekirdek `ast`'de kalmalı, extra yalnızca
  isteyene kurulmalı ve `inferred` ile karşılaştırma raporu ölçülmeli.
- **Action'ın Marketplace listelemesi.** Kullanıcı kararıyla yok (2026-10-03):
  action `action/` altında, `uses: okngms/RefactorLens/action@<tag>` ile
  kullanılır. Listeleme `action.yml`'i bir depo kökünde ister.

## Deneyler
- **LensBench v2.** Tetikleyici: yol haritasının **Faz E kararı** ("Python
  tarafı tamam"; 2026-12-19'da 2.5.0'dan değişti, sürüm planı değiştiği için). Ürünün son haliyle, yeni bir ön kayıtla, sıfırdan koşulan deney;
  v1'in kayıtları birleştirilmez. LensBench v1 pilot olarak kapandı
  (kullanıcı kararı, 2026-11-11; `docs/lensbench-v1-onkayit.md` N9). Ön kayıt
  v1'in pilot derslerini (aynı belge §10) madde olarak içerir: uzun girdi
  seçim testi, ücretsiz kota süreleri ve bütçe planı, her birincil model için
  önceden yazılmış yedek, bench'in dondurulmuş ayrı kopyadan koşulması.
  FINDINGS-3 bu deneyle yazılır.
  - **`bench.suite.prompt_hash` yalnızca sabit talimatları özetler**; metrik
    açıklamaları, izinli metrik listesi ve şema örneği özete girmez. Faz A1 ve
    A2 prompt'u değiştirdi, özet bunu göstermez. v2 başlamadan önce özete
    kullanıcı mesajı şablonu da girmeli.
  - **Meta-metrikler** (`docs/06` §3.1): Structural Opacity (metrik × model
    başına 1 − doğruluk) ve Gameability Index (metrik başına iyileşmelerin
    `suspicious` ya da kapı hatası olan payı). Yalnız benchmark raporunda,
    doğrulama bölümüyle; v2'nin ön kaydında tanımlanır.
  - **`expected_refactoring_type`** (`docs/02` §1.2): öneri şemasında modelin
    beklediği tür; tür tespitiyle (`refactoring_types`) karşılaştırılır.
    Öneri istemini değiştirir (`prompt_hash`), bu yüzden v2'nin ön kaydından
    önce eklenir ya da reddedilir; koşu başladıktan sonra eklenmez.
- **`advise` ensemble modu** (`--providers a,b,c` → uyuşma raporu; `docs/02`
  §1.2, `docs/00` "Kabul (küçük)"). 2.4.0'a girmedi (2026-11-11). Bağımsız bir
  özellik: aynı hedef için birden çok sağlayıcının önerileri ve tahminleri
  arasındaki uyuşma oranı. Tetikleyici: v2.5 kapsamı planlanırken.

## Kapsam dışı (kullanıcı kararı, 2026-11-16)
- **Jupyter defterleri (`.ipynb`).** Defter kodunun kalite sorunları (hücre
  sırası, hücreler arası global durum, yeniden üretilebilirlik) mevcut
  metriklerle ölçülmez; `apply` defterde çalışmaz. Yeniden açılırsa sıra:
  betik ağırlıklı korpusta ihtiyaç ölçümü, modül gövdesi ölçüsü, asgari
  destek.
- **Ölü kod, kod tekrarı, tek bir 0–100 kalite puanı.** Benzer araçlar
  (pyscn, skylos) bu alanda çok ileride; puan ise tutturulacak sayıya dönüşür.

## Sağlayıcılar
- Çekirdek Groq + Ollama'dır. Gemini ve Anthropic adapter'ları opsiyoneldir
  (Faz 4). Diğer sağlayıcılar `providers/base.py` sözleşmesini uygulayan
  ~30 satırlık dosyalardır.

## Takım özellikleri
- **Kısmen çözülen döngü kapıyı düşürmesin.** Döngünün kimliği modül listesidir: 3
  modüllük döngüyü 2'ye indiren commit, kalan döngü "yeni bulgu" olduğu için
  `--fail-on new-violation`'ı düşürüyor. Aynı nedenle sürüm yükseltince küçülen döngü
  eski baseline'da tanınmıyor (K25). Fikir: kabul edilmiş ya da base'de olan bir
  döngünün alt kümesini yeni saymamak. Kapının kuralını değiştirir; kullanıcı
  2026-12-27'de şimdilik istemedi.
- Çoklu kullanıcı, paylaşılan rapor deposu, kalite kapıları (quality gates).

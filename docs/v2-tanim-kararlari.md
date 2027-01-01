# Tanım kararları — scan şeması 3

> **Durum:** karara bağlandı (2026-09-16). Uygulama: aynı tarihli commit.
> Kaynak veri: `experiments/hardening/metric-accuracy.md` §2, §3, §4, §6 ve
> `experiments/hardening/corpus.md`.

Sertleştirme Blok 1 ölçümleri, uygulama hatası olmayan ama tanımın
cevaplamadığı beş soru bıraktı (K1-K5). K6, Blok 1b madde 4'ün koku kuralı
kararıdır; alan eklediği için şema sürümü değiştirmez (`04` §1). K7, madde 3'ün
(kapsama) kararıdır; hiçbir şey değiştirmez. K8 eşik kararıdır; eşik metrik
değildir, şema sürümü değişmez. K9 v2.2'nin ilk ölçümüdür; bir adayı
reddeder, hiçbir şey değiştirmez. K10 bir koku kuralıdır (K6 deseni); alan
ekler, şema sürümü değişmez. K11 v2.2'nin ilk yeni ölçüsüdür; alan ekler.
K12 bir adayı reddeder; hiçbir şey değiştirmez.
K13 v2.2'nin ikinci yeni ölçüsüdür; alan ekler.
K14 üçüncüsüdür; alan ekler. K15 K5'i ölçümle kapatır;
hiçbir şey değiştirmez. K16 §3'ün dördüncü ölçüsünü reddeder.
K17 kör etiketlerle R4'ü değerlendirir; hiçbir şey değiştirmez.
K19 şema 4'ü başlatır: DAM ve CAM çıkar, `data_class` yeniden tanımlanır. Blok 1b'nin dağılım tablosu metrik değerlerini
ölçeceği için bu sorular **tablodan önce** kapanmalıydı; yoksa tablo iki kez
üretilirdi. Beşi burada birlikte karara bağlandı ve metrik anlamını değiştiren
üçü tek bir `schema_version` artışıyla (2 → 3) uygulandı.

Değerlendirmede üç kural esas alındı:

1. **AGENTS.md invariant'ları tartışılmaz.** Bir karar invariant'ı ihlal eden
   davranışı sürdürüyorsa karar değil düzeltmedir.
2. **FINDINGS yeniden üretilebilir kalır.** Deney tamamlandı; sonuçlar o günkü
   kokuların kanıt alanlarıyla üretildi. `smells.py`'nin kanıt alanları bu
   yüzden değişmez.
3. **Yeni ölçü uydurulmaz.** Yeni bir ölçü `docs/v2.2-python-metrikleri.md`
   §3'ün dokuz maddesinden ve korpus kalibrasyonundan geçer. Bu belge mevcut
   ölçüleri netleştirir, yenisini eklemez.

---

## K1 — LOC: yorum, boş satır ve docstring sayılmaz

**Karar.** LOC, fonksiyonun `def` satırından son satırına kadar olan aralıkta
**en az bir kod token'ı içeren** satırların sayısıdır. Sayılmayanlar: boş
satırlar, yalnızca yorum içeren satırlar, fonksiyonun ve içindeki iç içe
fonksiyon/sınıfların docstring'leri (Goodhart gerekçesi onlar için de aynıdır).
Dekoratörler eskisi gibi hariç. İmza satırları (çok satırlı imza dahil) koddur
ve sayılır.

**Önceki durum.** `docs/04` "gövde satır sayısı (boş/yorum hariç)" diyordu;
uygulama fiziksel satır sayıyordu (boş ve yorum dahil) ve docstring'inde bunu
bilinçli tercih olarak gerekçelendiriyordu: "basit ve öngörülebilir". İki tarafın
da gerekçesi vardı.

**Gerekçe — Goodhart.** RefactorLens refactoring önerir ve `verify` metrik
iyileşmesini raporlar. Fiziksel satır sayımında bir fonksiyonun yorumlarını ve
docstring'ini silmek LOC'u "iyileştirir"; davranış testleri geçer, arayüz
değişmez, Goodhart kontrolü hiçbir şey görmez. Araç, belgelenmiş kodu
cezalandıran ve belgeyi silen öneriyi ödüllendiren bir sayı üretmemeli. Bu,
"basit" tanımın avantajından ağır basar.

Öngörülebilirlik korunur: kural token düzeyinde kesindir (bkz. uygulama) ve
AST tahmini değildir. Satır içi yorum taşıyan kod satırı (`x = 1  # not`)
koddur ve sayılır.

**Maliyet.**
- `long_method` eşiği (LOC ≥ 40) aynı fonksiyon için artık daha küçük bir
  sayıyla karşılaştırılır. Eşik Blok 1b'de korpustan yeniden kalibre
  edileceği için geçici bir durumdur.
- FINDINGS-1/2'nin LOC verileri şema 2'nin tanımıyla toplandı. Geçmişe dönük
  düzeltilmez; şema etiketi hangisi olduğunu söyler.

**Uygulama.** `func_metrics.code_lines(source)` modülü bir kez `tokenize`
ile tarar ve kod token'ı taşıyan satırların kümesini döndürür (çok satırlı
string'lerin tüm satırları dahil). `function_loc(node, code_lines)` bu kümeyi
fonksiyonun aralığıyla keser ve docstring satırlarını çıkarır. Kaynak metin
zorunlu parametredir: kaynaksız bir yedek tanım, iki farklı LOC'u sessizce aynı
alana yazardı.

## K2 — Metotsuz sınıfta LCOM4 `null`

**Karar.** Sınıfın metodu yoksa (dunder'lar hariç, `docs/04 §2.1`) LCOM4
`null`'dır.

**Gerekçe.** Bu bir karar değil düzeltmedir. AGENTS.md invariant'ı:
"hesaplanamayan metrik `null` döner, asla sıfır değil". `docs/04` de "metot
yoksa null" diyordu. Uygulama `0` döndürüyor ve bunu "veri sınıfları meşrudur,
eksiklik değil" diye gerekçelendiriyordu; bu `null`'ı "eksik" sanmaktır.
`null` "bu sınıf için kohezyon sorusu sorulamaz" demektir — tam olarak metotsuz
sınıfın durumu. `0` ise LCOM4'ün tanım aralığında (≥ 1) bile değildir.

**Etki.** Koku kuralları `None`'ı zaten "eşiği karşılamaz" sayar
(`smells._meets`). `data_class` kanıtındaki `lcom4` alanı adıyla kalır; metotsuz
sınıfta değeri `0` yerine `null` olur.

## K3 — DCC: sınıfın kendi iç içe sınıfları sayılmaz

**Karar.** Ölçülen sınıfın gövdesinde, herhangi bir derinlikte (metot içi dahil)
tanımlanan sınıfların adları DCC'den çıkarılır — sınıfın kendi adının çıkarıldığı
gibi.

**Gerekçe.** DCC başka birimlere bağımlılığı ölçer. İç içe sınıf aynı kaynak
biriminin parçasıdır; ondan bağımsız değiştirilemez ve taşınamaz. Elle sayımda
(metric-accuracy §4) 154 referansın 2'si bu yüzden yanlış pozitifti:
`SubqueryLoader._SubqCollections` ve `ValidatedFunction` metodu içinde tanımlı
`DecoratorBaseModel`.

**Sınır.** İç içe sınıf, projede başka bir yerde tanımlı bir sınıfla aynı adı
taşıyorsa o ad da çıkar. Sınıf içinde ad zaten iç içe olana çözülür; doğru olan
budur.

## K4 — `god_class` kapısı bu şemada değişmez

**Karar.** `god_class` = NOM ≥ 20 ∧ WMC ≥ 50 ∧ LCOM4 ≥ 3 aynen kalır. LCOM4'ün
çağrı kenarlarını bağ sayan tanımı (Hitz ve Montazeri) değişmez. Kapının yeniden
tasarımı `docs/v2.2-python-metrikleri.md`'ye taşınır.

**Sorun.** Ortak bir yardımcı metot sınıfı tek bileşene bağlar. Korpusta boyut
koşulunu geçen 107 sınıfın 34'ü yalnızca bu yüzden kokudan kaçıyor
(`mypy.TypeChecker`, NOM 217, LCOM4 1).

**Neden şimdi değiştirilmiyor.**
- **Kanıt alanları sabit.** Kapıyı başka bir ölçüye bağlamak `god_class`
  kanıtının alanlarını değiştirir; FINDINGS bu alanlarla üretildi.
- **Yerine konacak ölçü henüz yok.** Çağrısız bileşen sayısı ya da TCC gibi bir
  yoğunluk ölçüsü yeni bir metriktir. Dokuz maddesi (özellikle eşik ve çürütme
  koşulu) korpus olmadan yazılamaz. Bugün bir sayı seçmek, bu projenin Java
  eşiklerini kopyalayarak yaptığı hatayı tekrarlamak olur.
- **LCOM4'ü değiştirmek yanlış yer.** LCOM4 literatürdeki tanımıyla doğru
  ölçüyor; sorun ölçü değil, onun `god_class` için kapı olarak kullanılması.

**Bu arada.** Yanlış negatif `docs/metrics.md`'de sınırlılık olarak yazılı. Blok 1b'nin
dağılım tablosu "boyut koşulunu geçen ama LCOM4'te elenen" sınıf sayısını ayrı
satır olarak raporlar. v2.2'deki "modül düzeyi kohezyon" çalışmasına sınıf içi
yoğunluk ölçüsü de aday olarak eklenir.

**Ek (2026-12-22, A7 ve A8).** Hata geçmişiyle doğrulama
(`experiments/hardening/defect-history.md`, ön kayıtlı, 11 proje) kapı için
**belirsiz** çıktı: boyut eşleştirmesinden sonra `god_class`'lı dosyaların
sonraki hata düzeltme oranı eşleşiğinden farklı değil (G1: 51 çift, 7 proje,
RF +0,008 [−0,065; 0,182]; G2, durumsuz metotsuz kapı: 40 çift, 8 proje,
−0,015 [−0,161; 0,256]). LCOM4 de belirsiz (5 proje, C 0,522 [0,495; 0,549]).
Kullanıcı kararı (yol haritası A8): kapı değişmez; kullanıcıya görünen
metinler kesin hüküm vermez, "büyük ve belki odaksız, yakından bakın" der
(terminal notu, `explain --no-llm`, README). Tanım **Faz C'den sonra**, gerçek
projelerdeki kullanım kaydıyla yeniden ele alınır. Metrik, alan, şema
değişmez.

## K5 — `if`/`try` altındaki tanımlar bu şemada raporlanmaz

**Karar.** Modülün en üst düzeyinde değil de `if`/`try` bloğu altında
tanımlanan sınıf ve fonksiyonlar rapora girmez (mevcut davranış). Kapsama
genişletmesi v2.2'ye taşınır.

**Sorun.** Blok 1 referans setinde 135 fonksiyon; korpusta pydantic'in
ölçülmeyen kodunun %37'si (`if TYPE_CHECKING:` altındaki tanımlar).

**Neden şimdi değiştirilmiyor.** En yaygın deyim aynı adı iki kez üretir:
`if TYPE_CHECKING: class X: ...` / `else: X = ...`. `verify` sınıfları
`modül:ad` kimliğiyle eşleştirir (`ClassReport.qualified_name`); aynı modülde
iki `X` bu kimliği bozar ve deltaları sessizce yanlış eşleştirir. Önce kimlik
tasarımı gerekir (hangi dal raporlanır, kimlik neyi içerir). Bu, v2.2'nin
"modül düzeyi kod için birim" sorusuyla aynı sorudur ve orada birlikte
çözülmelidir.

---

## K6 — Framework giriş noktalarında `too_many_params` verilmez

> Karara bağlandı 2026-09-18. Şema 3 içinde: yalnızca alan ekler
> (`FunctionReport.entry_point`), alan anlamı değiştirmez.

**Karar.** Bir fonksiyon framework giriş noktasıysa (`cli`, `web_route`,
`signal_handler`, `fixture`) `too_many_params` kokusu verilmez ve `advise`
parametre eşiğini hedef gerekçesi saymaz. `param_count` ve terminaldeki eşik
rengi **değişmez**; terminal satıra türü yazar (`cli.scan [cli]`).

**Gerekçe.** Parametre listesi iki durumda yazarın tasarımı değildir: framework
imzayı dikte eder (Django sinyal alıcısı, pytest fixture'ı) ya da parametreler
framework'e bildirilen dış arayüzdür (CLI seçenekleri, HTTP parametreleri).
İkincisinde "parametre nesnesi çıkar" önerisi arayüzü değiştirmeyi önermektir.
İlke: **metrik gerçeği söyler, koku yorumlar.**

**Tanıma dar.** Yanlış pozitif gerçek bir kokuyu gizler. Planın "dekoratörle
tanımlanan fonksiyonlar ayrı ele alınır" ifadesi ölçümle daraltıldı: korpusta
5+ parametreli 2 238 fonksiyonun 542'si dekoratörlü ama yalnızca 17'si giriş
noktası; gerisi `@classmethod`, `@doc`, `@final` gibi. "Dekoratör varsa muaf"
kuralı pandas'ın API metotlarını gizlerdi. Celery görevi (`@app.task`) giriş
noktası sayılmaz: parametreleri yazarın seçtiği mesaj içeriğidir.

**Etki** (`experiments/hardening/entry-points.md`). Korpusta `too_many_params`
2 238 → 2 221 (%0.8). RefactorLens'in kendi kodunda 20 → 15: typer
komutlarının beşi. Dogfooding notu "vakaların büyük kısmı typer komutu"
diyordu; ölçüm çeyreği olduğunu gösterdi. Kural doğru ve yanlış tavsiyeyi
önlüyor, ama `too_many_params` gürültüsünün asıl kaynağı değil — o dekoratörsüz
API yüzeyinden geliyor ve eşik kararının konusu.

**Kanıt alanları** (`params`, `thresholds`) değişmez.

## K7 — CAM ve DAM tutulur; ayrım sorunu belgelenir

> **Şema 4'te K19 ile değişti: DAM ve CAM çıktı.** Aşağıdaki ölçüm geçerlidir.
>
> Karara bağlandı 2026-09-21. Metrik, alan ve eşik değişmez; şema 3 aynen.
> Ölçüm: `experiments/hardening/coverage.md`.

**Soru.** Blok 1b planı: "ayrım yapmayan metrik düşürülür ya da gerekçesiyle
tutulur". Dağılım tablosu iki aday göstermişti: CAM (p75'ten itibaren 1.0) ve
DAM (p75 0).

**Ölçüm.** Kapsama tablosu birimleri `null` / tanım gereği belli / bilgi taşıyan
diye ayırdı (proje medyanları):

- **CAM** sınıfların %15.9'unda bilgi taşıyor; kapsam projenin annotation
  kültürüne bağlı (yt-dlp, awscli, netbox, redash < %0.5). Ama hesaplandığı her
  uygun projede (8/8) ayırıyor: p10 medyanı 0.14, p90 medyanı 0.84. Dağılım
  tablosundaki tavan, parametreli tek metodu olan sınıfların tanım gereği 1.0
  değerinden geliyordu. **Sorun ayrım değil kapsama.**
- **DAM** sınıfların %59.9'unda bilgi taşıyor ama tipik projede bu değerlerin
  %86.5'i tek değerde (19 projenin 17'sinde 0);
  19 uygun projenin 7'sinde (web_app'in 5'inden 4'ü) proje içinde hiç yayılım
  yok. Kütüphanelerde 7'nin 6'sında var. **Sorun ayrım ve türe bağlı.**

**Karar.** İkisi de tutulur. CAM için ek bir şey gerekmez: hesaplanamadığında
zaten `null` ve sebebi raporda. DAM'ın web uygulamalarında sınıfları
ayırmadığı README'ye sınırlılık olarak yazılır; yeniden tanımı v2.2'nin konusu.

**Gerekçe.**

1. **Düşürmenin bedeli ölçülen kazançtan büyük.** Alan kaldırmak alan anlamını
   değiştirir → şema artışı (`04` §1) ve `verify` eski raporları reddeder.
   DAM `data_class` kokusunun koşulu ve kanıt alanı; CAM ve DAM `advise`
   prompt'unun metrik listesinde. `smells.py` kanıt alanları ve `prompts.py`
   deney protokolü başladıktan sonra değişmez (CLAUDE.md; bu belgenin 2. kuralı).
   Düşürmek FINDINGS-1/2'nin girdisini yeniden üretilemez yapardı.
2. **CAM'i düşürmek yanlış metriği cezalandırırdı.** Ölçüm CAM'in hesaplandığı
   yerde ayırdığını gösterdi. Kapsamı artırmanın yolu annotation kapsamını ayrı
   bir ölçü yapmak; v2.2 §3 bunu zaten planlıyor.
3. **DAM'ın yerine konacak ölçü henüz yok.** Yeni ölçü uydurulmaz (bu belgenin
   3. kuralı); v2.2'nin dokuz maddesinden ve korpustan geçer. O zamana kadar
   DAM kütüphanelerde sınıfları ayıran bir sayı üretiyor; web
   uygulamalarında neredeyse her sınıfta 0 ve bu README'de yazılı.

**Maliyet.** Web uygulamalarında DAM prompt'a ve rapora bilgi taşımayan bir 0
olarak girmeye devam eder. `data_class`'ın web_app'te hiç ateşlememesinin
(koku oranı 0) DAM koşulundan mı geldiği sınıf sınıf incelenmedi.

**Çürütme koşulu.** v2.2 korpus koşusunda DAM, tanım gereği belli olmayan
sınıflarda da kütüphanelerin çoğunda yayılım göstermezse (bugün 7'de 6),
"kütüphanelerde anlamlı" iddiası düşer ve DAM v2.2'de kaldırılır ya da
yeniden tanımlanır.

## K8 — Varsayılan eşikler persentilden; LCOM4 5/10

> Karara bağlandı 2026-09-21. Şema 3 aynen. Ölçüm:
> `experiments/hardening/thresholds.md`; persentil kaynakları `docs/04` §3.

**Karar.** `thresholds.lcom4` `{warn: 2, critical: 4}` → `{warn: 5, critical: 10}`.
Diğer bütün eşikler aynı kalır; DCC için varsayılan `by_layer` eklenmez;
PARAMS tanımı (yalnızca-anahtar parametreler) değişmez. Deney fikstürleri
(`examples/messy_project`, `examples/layered_project`) `rlens.yaml`'larında
v2.0.0 LCOM4 eşiklerini sabitler.

**Kural.** Uyarı: proje medyanında birimlerin en fazla %6.9'unu işaretleyen en
küçük tamsayı. Kritik: en fazla %1.2. İki sayı da yeni seçilmedi; korunan
eşiklerden geliyor: %6.9 en gevşek korunan uyarının (CC ≥ 10), %1.2 tek
kritik referansın (CC ≥ 20) payı. Kural gürültüye üst sınır koyar: korunan
eşiklerden daha tutucu olanlar (NOM %1.3, NESTING %2.6, WMC %2.7) düşürülmez,
çünkü düşürmek yeni uyarı üretir ve işaretlenen birimlerin sorunlu olduğunu
gösteren doğruluk verisi yok.

**Ölçüm.** LCOM4 ≥ 4 %7.5 (üst sınırın üstünde), ≥ 5 %5.5; ≥ 9 %1.5, ≥ 10 %1.1.
Dağılım tablosunda p95 = 4.65, p99 = 9.35: yeni eşikler ≈ p95 ve ≈ p99. Tipik
projede en az bir eşiği aşan sınıf payı %21.7 → %11.0; yalnızca LCOM4 yüzünden
işaretlenen pay %11.0 → %1.1.

**Neden şema sürümü artmıyor.** v2 şema notu eşik değişimini sürüm gerekçesi
saymıştı, çünkü `verify`'ın koku deltası eşiğe bağlı kokulardan
(`too_many_params`, `long_method`, `layer_misfit`) oluşur. LCOM4 eşiği hiçbir
kokuya girmez: `god_class` kendi `smells.god_class.lcom4` kuralını (3) taşır,
K4 gereği değişmedi. LCOM4 eşiğini yalnızca `class_violations` okur (terminal
rengi, "over threshold" sayımı, `--fail-on-violation`, `advise` hedef seçimi ve
prompt'taki `[WARN]`/`[CRITICAL]`). Scan raporu eşik değişince birebir aynı
kalır; `tests/test_hardening_thresholds.py` bunu sınar.

**Deney fikstürleri neden sabitlendi.** `messy_project`'te `OrderManager`'ın
LCOM4'ü 4: yeni varsayılanla işaretlenmez ve hedefin önem derecesi
`critical`'dan `warn`'a iner (`test_selector.py::test_severity_property` bunu
yakaladı). Deney yeniden koşulduğunda model farklı bir prompt görürdü.
`prompts.py` donmuş olsa da girdisi değişirdi; FINDINGS-1/2'nin yeniden
üretilebilirliği bu yüzden fikstür config'inde korunur.

**Maliyet.**
- `god_class` LCOM4 ≥ 3 ile ateşleyebilirken aynı sınıfın LCOM4 hücresi
  renklenmeyebilir. Koku bir birleşimdir, tek koşulu uyarı eşiği değildir;
  ama okuyucuya tutarsız görünebilir.
- Kütüphanelerde pay hâlâ %10.9 (cli %2.9); tür farkı kapanmadı.
- Payda seçimi sonucu bir tamsayı oynatıyor: tek adlı metotlu sınıflar
  çıkarılsaydı kural 6'yı verirdi. Diğer metriklerle tutarlılık için
  hesaplanmış bütün değerler seçildi.
- `explain` talimatı ve terminal notu "eşikler başka bir dil için kalibre
  edildi" diyor; K8'den sonra bu cümle tam doğru değil. `explain`'in sıfat
  yasağını kaldırıp kaldırmamak explain Blok 2'nin kararı; metin değiştirilmedi.

**Değişmeyenler ve neden.**
- **DCC 7** proje medyanında %4.8 (≈ p95), kuralın içinde. Tür farkı gerçek
  (web_app p90 = 7, cli 3) ama araç projenin türünü bilmez; `by_layer` katmana
  göredir, türe göre değil. Varsayılan boş kalır.
- **PARAMS 5** %5.1. Yalnızca-anahtar parametreleri saymamak kokuların
  %24.9'unu kaldırırdı; bu tanım değişikliği (şema artışı) ve v2.2'nin girdisi.
- CC, NESTING, NOM, WMC, `long_method` LOC: kuralın içinde.

**Çürütme koşulu.** v2.2'nin genişleyen korpusunda LCOM4 ≥ 5 payı proje
medyanında %6.9'u aşarsa ya da K4'ün yeni yoğunluk ölçüsü LCOM4'ün yerini
alırsa eşik yeniden hesaplanır.

## K9 — `god_class` kapısının iki yoğunluk adayı reddedildi; kapı değişmez

> Karara bağlandı 2026-09-22. Kod, metrik, eşik ve şema değişmez. Ölçüm:
> `experiments/hardening/density-gate.md`. v2.2 §5b'nin ilk sorusu.

**Soru.** K4, LCOM4 kapısının çağrı kenarları yüzünden büyük sınıfların
üçte birini kaçırdığını kaydetmiş ve yerine konacak yoğunluk ölçüsünü v2.2'ye
bırakmıştı. İki literatür adayı dokuz maddeyle yazılıp korpusta ölçüldü:
LCOM3-HM (Hitz ve Montazeri: çağrı kenarsız bileşen sayısı) ve doğrudan TCC
(Lanza ve Marinescu'nun God Class stratejisindeki yoğunluk).

**Karar.** İkisi de kabul edilmedi; `god_class` = NOM ≥ 20 ∧ WMC ≥ 50 ∧
LCOM4 ≥ 3 aynen kalır.

**Gerekçe.**
- **LCOM3-HM kapıyı boyuta indiriyor:** `lcom3 >= 3` boyut koşulunu geçen 159
  sınıfın 157'sinde ateşliyor. `lcom3 >= 10` bile 115'inde ateşliyor ve bugünkü
  kapının 16 sınıfını kaybediyor.
- **TCC'nin persentil eşiği yok:** tipik projede sınıfların en az dörtte
  birinin TCC'si 0 (p25 = 0, medyan 0.059); 1/3 sınıfların %73.8'ini işaretliyor.
- **Sorun çağrı kenarı değil durumsuz metot.** Büyük sınıfların %41'inde
  metotların çoğu hiçbir `self.<attr>`'a dokunmuyor; en kalabalık tür kardeşine
  devreden metot (2 481). Durum paylaşımına bakan hiçbir ölçü "tek
  sorumluluğun uzun kataloğu" ile "ilgisiz sorumluluklar"ı ayıramaz; bu ayrım
  için etiketli veri gerekiyor.

**Kanıtın gücü.** Çürütme koşullarından biri (yeni ateşlenenlerin çoğunun
durumsuz olması) ölçümden önce yazılmıştı ve **karşılanmadı** (61'in 21'i).
Reddi taşıyan iki koşul (kapının ayırmaması, TCC'nin sabit bölgesi) sonuçlar
görüldükten sonra formüle edildi. Ret bu yüzden "kanıtlandı" değil "kabul için
yeterli gerekçe yok" diye okunmalı: kapı değiştirmek FINDINGS'in kanıt
alanlarına dokunan yeni bir koku sürümü demek ve bu gerekçe ona yetmiyor.

**Bulunan ek sorun.** Bugünkü kapı ateşlediği 96 sınıfın 44'ünde durumsuz sınıf
yakalıyor; sekizi açıkça şüpheli: metotlarının çoğu taslak olan soyut arayüzler
(`mypy.NodeVisitor`, 83 metodun 83'ü `pass`) ve metotlarının çoğu
`@staticmethod` olan graphene tipleri (saleor, beş sınıf). README'ye sınırlılık
olarak yazıldı.

**Maliyet.** K4'ün yanlış negatifi (61 sınıf) açık kalıyor; şimdi yanında
ölçülmüş bir yanlış pozitif ailesi de var.

**Sıradaki soru.** Durumsuz metotlar: taslakları düğüm kümesinden çıkarmak
(tanım değişikliği, şema artışı), kapıyı yalnızca durumlu metotlar üzerinde
kurmak ya da `god_class`'ı etiketli veriyle doğrulamak. PySmell'in etiketli
veri setinin Large Class için kullanılabilirliği incelenmedi; ilk bakılacak
kaynak o.

## K10 — Taslak arayüzlerde `god_class` verilmez

> Karara bağlandı 2026-09-22. Şema 3 içinde: `ClassReport.stub_methods` alanı
> eklendi (`04` §1: alan eklemek sürüm artırmaz). Ön kayıt ve ölçüm:
> `experiments/hardening/stateless-gate.md`.

**Karar.** Metot adlarının en az yarısının gövdesi taslaksa (`pass`, `...`,
`return` / `return None`, `raise NotImplementedError`; docstring hariç) sınıf
bir arayüzdür ve `god_class` verilmez. NOM, WMC, LCOM4 ve `god_class`'ın
kanıt alanları değişmez; eşik 0.5 config'te değil (K6 gibi tanım sınırı).

**Gerekçe.** Davranışı olmayan bir sınıf sorumluluk taşımaz; "bölünebilir
sınıf" iddiası ona uygulanamaz. LCOM4 her taslağı ayrı bileşen saydığı için
`mypy.NodeVisitor` (83 metodun 83'ü `pass`) LCOM4 = 83 ile god class
sayılıyordu. Bu bir etiket gerektirmeyen, tanım gereği yanlış pozitif.

**Ön kayıt.** Kural ve çürütme koşulları ölçümden önce yazıldı; R1 hiçbirini
tetiklemedi. K9'da reddi taşıyan koşullar sonradan formüle edilmişti; bu kez
değil.

**Etki.** Korpusta `god_class` 96 → 93 (`mypy.NodeVisitor`, `mypy._Hasher`,
`pandas.BaseStringArrayMethods`). Deney fikstürlerinde taslak metot yok;
`messy_project` ve `layered_project`'in kokuları aynı (ölçüldü). Kapının
metrik koşulunu sayan `god_class_gate` taslak arayüzleri ayrı sütunda sayar;
"ateşlendi − taslak arayüz = koku sayısı" dağılım tablosunda denetlenir.

**Maliyet.** Bir sınıf taslak payı sınırın hemen altındaysa koku alır, hemen
üstündeyse almaz; 0.5 bir tanım seçimi, kalibre edilmiş bir eşik değil.
Kısmen soyut bir sınıfın gerçek metotları bir god class oluşturuyorsa (taslak
payı ≥ 0.5 iken) kaçırılır; korpusta böyle bir durum incelenmedi.

**Aynı ölçümün diğer sonuçları.**
- **Etiketli veri:** PySmell'in elle incelenen 300 Large Class etiketi tek bir
  `CLOC >= 37` eşiğiyle 1 hatayla ayrılıyor; PeerJ 2023 veri seti aynı
  etiketleri kullanıyor; MLCQ Java. Kohezyon kapısını doğrulayacak Python
  etiketi yok.
- **R2** (alıcısız metotlu sınıflar) ön kayıtlı (b) ile reddedildi; **R3**
  (durumlu LCOM4) (c) ile. **R4** (durumlu LCOM3-HM) çürütmeleri geçti ama
  etiket olmadan kodlanmaz; kör etiketli örneklem hazırlandı
  (`god_class_sample.py`, 32 sınıf), etiketlenmedi.

## K11 — Anotasyon kapsamı rapora eklendi (betimsel, eşiksiz)

> Karara bağlandı 2026-09-22. Şema 3 içinde: üç alan eklendi (`04` §1). Ön
> kayıt ve ölçüm: `experiments/hardening/annotation-coverage.md`. v2.2 §3'ün
> ilk ölçüsü.

**Karar.** `functions[].annotation_coverage`, `functions[].returns_annotated`
ve `classes[].annotation_coverage` rapora girer. Yuvalar `param_count` ile
aynı (tek yardımcı: `func_metrics.parameter_slots`); sınıf değeri CAM'in iç
kapsamının aynısı ama yuva yoksa `null`. **Eşik yok, koku yok, yön yok.**
`advise` prompt'u donmuş olduğu için alanlar prompt'a girmez.

**Gerekçe.** K7, CAM'in sorununun kapsama olduğunu gösterdi; kapsamın kendisi
görünmüyordu. Ön kayıtlı bağımsız sınama geçti: `py.typed` taşıyan projelerin
medyanı %100, taşımayanların %59.6; py.typed projelerinin 9'unun 8'i genel
medyanın üstünde; sınıf değeri CAM ile her sınıfta aynı.

**Neden eşiksiz.** Ölçü "imzalarda ne kadar tip bilgisi yazılı" sorusuna
cevaptır; "düşük kapsam kötüdür" iddiası taşımıyor. Eşik bu iddiayı gizlice
sokardı. Dokuz maddenin 8'i bu yüzden "tanımlanmaz" diye doldu.

**Maliyet.** Ayrı `.pyi` dosyalarıyla tiplenen paketler annotation'sız görünür
(attrs %11.4); `Any` kapsamı artırır ama bilgi taşımaz; `# type:` yorumları
sayılmaz. Üçü ön kayıtta yazılıydı.

**Yan etki.** `param_count` artık `parameter_slots`'un uzunluğu; davranış
aynı (bütün testler, uç durum testleri dahil, değişmeden geçti).

## K12 — DAM kalır; fiili açıklık (EXP) adayı reddedildi

> **Şema 4'te K19 ile değişti: DAM çıktı.** EXP'nin reddi geçerlidir.
>
> Karara bağlandı 2026-09-22. Kod, metrik, alan ve şema değişmez. Ön kayıt ve
> ölçüm: `experiments/hardening/exposure.md`.

**Soru.** K7 DAM'ı tuttu ama iki şey bıraktı: bir çürütme koşulu ve yapılmamış
bir varyans ayrıştırması. v2.2 "DAM'ın yeniden tanımı"nı listeledi; DAM
donmuş iki dosyada (kanıt alanı, prompt) geçtiği için "yeniden tanım" DAM'ın
yanına yeni bir ölçü demekti.

**Karar.** DAM aynen kalır. Aday EXP (sınıfın attribute'larından kaçına
sınıf dışından `X.a` ile erişildiği; ad projede tek sınıfa aitse çözülür)
ön kayıtlı (a) koşuluyla reddedildi ve araca eklenmedi.

**Ölçüm.**
- K7'nin çürütme koşulu tetiklenmedi (kütüphanelerin 7'sinde 6 yayılım,
  `coverage.md`).
- DAM η²: 0.74 (sınıf ağırlıklı), 0.50 (proje başına en fazla 200 sınıf) —
  ön kayıtlı okumayla **kararsız**.
- EXP: çözülebilir pay medyanı %44.7 (< %50, ret); DAM'ın sessiz olduğu 7
  projenin 7'sinde yayılım, adlandırmayla tutarsız proje 2/15, elle kesinlik
  25/30 (%83) — diğer üç koşul geçti.

**Gerekçe.** Ön kayıt her koşulu eşit ağırlıkta yazdı ve biri tetiklendi.
Bir ölçünün attribute'ların yarısından fazlasında tanımsız olması, en çok
ihtiyaç duyulan projelerde (netbox %11.5, saleor %23.6) daha da kötü olması,
raporda bir alan olarak taşınmasını haklı çıkarmaz.

**Maliyet.** DAM'ın web uygulamalarında sınıfları ayırmaması (K7) açık
kalıyor. EXP'nin çözülebildiği yerde işe yaradığı görüldü; darboğaz isim
çözümü. Annotation'lı projelerde alıcının türünü imzadan okumak bu darboğazı
gevşetebilir (FUTURE.md); `ast`-yalnız kararını zorlamaz.

## K13 — Dinamik opaklık rapora eklendi (betimsel, eşiksiz)

> Karara bağlandı 2026-09-22. Şema 3 içinde: iki alan eklendi (`04` §1). Ön
> kayıt ve ölçüm: `experiments/hardening/dynamic-opacity.md`. v2.2 §3'ün
> ikinci ölçüsü.

**Karar.** `functions[].dynamic_sites` (statik analizin hedefini göremediği
nokta sayısı) ve `classes[].dynamic_attribute_hooks` (`__getattr__` /
`__getattribute__` / `__setattr__` tanımlı mı) rapora girer. Sayılanlar:
sabit olmayan adlı `getattr`/`setattr`/`delattr`/`hasattr`, `eval`/`exec`,
sabit olmayan dinamik import, fonksiyonun kendi `**kwargs`'ının aktarılması.
Eşik, koku, yön yok; prompt'a girmez.

**Gerekçe.** Ön kayıtlı üç koşul geçti: elle kesinlik 27/30 (%90), üç
metaprogramlama kütüphanesinin üçü korpus medyanının üstünde, uygulama
tutarlılığı tam. v2.2'nin kendi çürütme koşulunun ikinci yarısı (bakımlı ve
ihmal edilmiş projelerin ayrımı) bu korpusta ölçülemediği için yeniden yazıldı;
bu, ön kayıtta açıkça belirtildi.

**Neden eşiksiz.** İddia "burada statik analiz kör"; "burası kötü" değil.
`**kwargs` aktarımı çoğu yerde doğru tasarımdır (sarmalayıcı, `super()`
çağrısı). Eşik ikinci iddiayı gizlice sokardı.

**Maliyet.** Aynı fonksiyonda sabit bir liste üzerinde dönen ad opak sayılıyor
(örneklemde 3/30). `obj.__dict__[name]`, `vars()`, `attrgetter`, `type()` ile
üretim sayılmıyor. (b) koşulunun kütüphane listesi bir önsel yargıydı.

## K14 — Duck typing yapısal kuplajı rapora eklendi (betimsel, eşiksiz)

> Karara bağlandı 2026-09-23. Şema 3 içinde: bir alan eklendi (`04` §1). Ön
> kayıt ve ölçüm: `experiments/hardening/duck-coupling.md`. v2.2 §3'ün
> üçüncü ölçüsü.

**Karar.** `functions[].duck_coupling`: fonksiyonun parametreleri üzerinden
eriştiği farklı `(parametre, attribute)` çifti sayısı; parametre yoksa `null`.
Yeniden bağlanan parametre (atama, `for`/`with`, `except as`, `import as`,
`match` yakalaması) sayılmaz. Eşik, koku, yön yok; prompt'a girmez.

**Plandan sapma.** v2.2 "farklı attribute adı" diyordu; çift sayılıyor, çünkü
iki parametrenin `.name`'i iki ayrı işbirlikçiye iki bağımlılıktır. Ön kayıtta
yazılıydı.

**Gerekçe.** Ön kayıtlı üç koşul geçti. Asıl kanıt (b): annotation'lı
parametrelerde erişilen adların %90'ı (16 projenin medyanı) annotation'daki
sınıfın kalıtım hariç üyesi. (a) 30/30 zayıf bir kanıt, çünkü büyük ölçüde
uygulamayı sınıyor; öyle kaydedildi.

**Maliyet.** Modül ya da sınıf nesnesi parametre olarak geçirilirse sayılır;
`dict`/`list` protokolü (`d.get`, `xs.append`) işbirlikçi bağımlılığı gibi
sayılır; yerel bir ada kopyalanan parametre (`o = p; o.a`) görülmez; kavrama
içinde parametreyi gölgeleyen ad üzerinden erişim yanlışlıkla sayılır.

## K15 — Koşullu tanımlar raporlanmaz; K5 ölçümle kapandı

> Karara bağlandı 2026-09-23. Kod, alan, şema değişmez. Kapsam ve ölçüm:
> `docs/v2.2-sinifsiz-kod.md`, `experiments/hardening/unreported.py`.

**Soru.** K5, `if`/`try` altındaki tanımları raporlamayı "önce kimlik
tasarımı gerekir" diyerek v2.2'ye bırakmıştı.

**Ölçüm.** Korpusta 223 koşullu tanım (163 fonksiyon, 60 sınıf; fonksiyonların
%0.4'ü). Tipik projede ölçülmeyen mantık %2.9, bunun %3'ü koşullu tanımlardan.
Koşulların çoğu `TYPE_CHECKING` (63) ya da uyumluluk dalı (sürüm/platform 38,
`PYDANTIC_V2` 44, `PY3` 22). Rapora alınsalardı aynı modülde aynı adla birden
fazla birim görünen ad sayısı 1'den 48'e çıkardı.

**Karar.** Koşullu tanımlar raporlanmaz (bugünkü davranış). Tek dal raporlama
seçeneği (C) kimlik çakışmasını çözerdi ama uyumluluk dallarında hangi dalın
"gerçek" olduğu seçimi keyfi ve kazanç mantığın yaklaşık 0.1 puanı.

**Çürütme koşulu.** Genişleyen korpusta koşullu tanımların ölçülmeyen koddaki
payı projelerin medyanında %20'yi geçerse ya da tipik bir projede önemli bir
sınıfın görünmediği gösterilirse (C) yeniden tartılır.

**Yan bulgu.** Bugünkü raporda bir kimlik çakışması var (awscli `plugin.py`,
iki `_`); açık sorun.

## K16 — Modül düzeyi kohezyonun iki değişkeni reddedildi

> Karara bağlandı 2026-09-23. Kod, alan, şema değişmez. Ön kayıt ve ölçüm:
> `experiments/hardening/module-cohesion.md`. v2.2 §3'ün dördüncü ölçüsü.

**Soru.** §3: "LCOM4'ün mantığı sınıf yerine modüle; Python'un asıl birimi
budur". İki değişken: MCOH (modül birimleri arasında ortak global ve kullanım
kenarı) ve MCOH-S (yalnız ortak global). Bağımsız sinyal: modülü
`from M import ...` ile kullananlar, bileşenleri rastgeleden az kullanmalı.

**Karar.** İkisi de eklenmedi.

**Ölçüm.** R (dokunulan / beklenen bileşen) medyanı iki değişkende 1.0 (eşik
< 0.95); MCOH-S ayrıca yozlaşıyor (modüllerin %79.5'i tamamen dağınık). Seçim
yapılan çiftlerle sınırlanınca da (sonradan eklenen analiz) sonuç aynı.

**Gerekçe.** Ön kayıtlı koşul tetiklendi. Sinyal tasarımının bir zaafı da
bulundu: tamamen dağınık modülde R tanım gereği 1. Sinyalin dağınık olmayan
modüllerle sınırlı hâli ölçülmedi; bu sınırlama sonuçtan sonra yapılırsa veri
seçimi olurdu. Ret ön kayıtlı koşula dayanıyor.

**Maliyet.** v2.2 §3'ün dört ölçüsünden biri eklenemedi; modül düzeyinde bir
kohezyon ölçüsü yok. Bulgu olarak: modül birimleri nadiren ortak bir modül
global'i paylaşıyor.

**Sonraki aday için ders.** Dağınık modüllerde sinyalin tanım gereği nötr
olduğu ön kayıtta ele alınmalı (FUTURE.md).

## K17 — Kör etiketler: R4 eklenmez, `god_class` kapısı değişmez

> Karara bağlandı 2026-09-23. Kod, alan, şema değişmez. Sonuç ve
> sınırlılıklar: `experiments/hardening/god-class-labels.md`.

**Soru.** K10'un ön kaydı R4'ü (durumlu metotlarda LCOM3-HM) "etiketli
örneklemle sınanacak aday" bırakmıştı. 32 sınıflık kör örneklem etiketlendi.

**Etiketleyici.** Claude Sonnet 5, her sınıf ayrı sohbette; insan değil,
ikinci etiketleyici yok.

**Ölçüm.** 4 god, 22 not_god, 6 unsure. Ağırlıklı kesinlik/duyarlılık:
bugünkü kapı %9.5 / %33.2, R4 %16.1 / %42.4. Kapıların ateşlediği hücrelerde
kararlı god oranı 1/13 ve 2/13; hiçbirinin ateşlemediği hücrede 2/6.

**Karar.** R4 eklenmez: fark tek sınıf, aralıklar örtüşüyor, "üstünlük" için
marj önceden tanımlanmamıştı ve 4 pozitifle savunulamaz. Bugünkü kapı değişmez:
yerine konacak desteklenmiş bir aday yok.

**Bulgu.** İki kapının da kesinliği bu etiketleyiciye göre düşük; büyük
sınıfların çoğu tek sorumluluğun kataloğu ya da framework arayüzü. Kohezyon
koşulu god sınıfları zenginleştirmiyor (örneklem küçük). README'ye sınırlılık
olarak yazıldı.

**Maliyet.** `god_class` kokusu, "bölünebilir sınıf" iddiasını büyük
sınıfların küçük bir kısmında taşıyor olabilir; bu, LLM tek etiketleyiciyle
ölçüldü ve insan etiketiyle doğrulanmadan kapı değiştirilmez.

**Sonraki adım.** Aynı 32 sınıf için kör insan etiketi ve LLM ile uyum (κ).

**Ek (2026-12-22).** Etiketlerden bağımsız ikinci kanıt da kapıyı
desteklemedi: A7'de `god_class` sonraki hata düzeltmeleriyle ilişkili
çıkmadı (belirsiz; sayılar K4 ekinde). Bu bölümdeki "küçük bir kısımda
bölünebilir sınıf" bulgusu metinlere yansıdı: etiket artık "bölünmeli" değil
"yakından bakın" diye okunur (yol haritası A8). Kör insan etiketi adımı Faz
C'den sonraki yeniden tanıma bırakıldı.

## K18 — Hedef adı yoldan türer, `src/` kırpılmaz; koku hedefi biçimi şema 4'e

> Karara bağlandı 2026-09-28 (sertleştirme Blok 5, madde 1). Kod ve şema
> değişmez. Test: `tests/test_cli.py::TestOneNamePerTarget`.

**Soru.** Plan tek bir ad kuralı istiyordu: rapor, terminal, `advise` ve
`verify --applied` aynı biçimi kullansın, `src/` düzeni tespit edilirse önek
kırpılsın ve raporda `root_package` yazılsın. Dogfooding'de aynı birimin üç
adı görüldü (friction F4).

**Bugünkü durum, ölçülerek.** Sınıf ve fonksiyonun adı zaten her komutta
aynı: `modül:Ad`, modül adı taranan köke göre yoldan türer
(`src.app.orders:Widget`). `advise` hedefi, `verify`'ın eşleştirmesi ve
`--applied` bu adı kullanır; test üçünü tek adla uçtan uca sınar. Farklı
görünen iki şey var: `arch` tablosu ortak öneki yalnızca gösterimde kırpar
(başlıkta "under `src`" yazar), ve modül düzeyi fonksiyonların koku hedefi
`modül.fonk` biçimindedir; sınıf ve metotlarda `modül:Sınıf`,
`modül:Sınıf.metot`.

**Karar 1: `src/` kırpılmaz.** İçe aktarma adını dosya sisteminden bilmek
güvenilir değil. "`__init__.py` olmayan baştaki dizini at" kuralı ad alanı
paketlerinde (PEP 420) yanlış: `examples/layered_project`'te hiçbir dizinde
`__init__.py` yok, kural `src.domain.entities`'i `domain.entities` mi yoksa
`entities` mi yapacağını söyleyemez. Doğru adı paketleme meta verisi
(`pyproject.toml`) bilir; onu okumak ayrı bir iş. Kırpmak ayrıca her raporun
kimliğini değiştirir: v2 deneyinin sabit hedefleri
(`experiments/run_advice_v2.py`, `run_verify_v2.py`:
`src.services.order_service:OrderService`) bu adla kayıtlı.

**Karar 2: koku hedefi biçimi şema 4'e ertelenir.** `modül.fonk` →
`modül:fonk` doğru düzeltme, ama `verify` kokuları iki rapor arasında
`etiket @ hedef` dizgesiyle eşleştirir (`verify/diff.py::_smell_keys`). Aynı şema sürümünde biçim değişirse 2.x raporuyla
karşılaştırmada her modül fonksiyonu kokusu "gitti" + "geldi" diye görünür;
aritmetik geçerli, anlamca boş bir delta (invariant). Düzeltme şema artışı
ister ve zaten bekleyen şema 4 paketine eklendi (PEP 727 LOC, FUTURE.md).

**Maliyet.** Kullanıcı `src.` önekli adı görmeye devam eder. Koku listesinde
iki ayraç biçimi yan yana durur. Bu deponun kendi taramasında 41 kokunun 37'si
modül fonksiyonu kokusu (`experiments/hardening/self/scan-*.json`); hepsi
`modül.fonk` biçiminde.

**Etki.** Yok: kod ve şema değişmedi.

**Ek (2026-12-19, yol haritası A3): Karar 2 uygulandı.** Şema 4'te modül
fonksiyonunun koku hedefi `modül:fonk`. `advise` kokuyu fonksiyona artık son ek
aramasıyla değil tam adla bağlıyor. `verify` şema 3 ile 4'ü zaten
karşılaştırmadığı için sahte "gitti + geldi" deltası oluşmaz.

## K19 — DAM ve CAM Python'dan çıkar; `data_class` DAM'sız tanımlanır; şema 4

> **Durum: onaylandı (2026-12-19).** Uygulama aynı tarihli. DAM ve CAM'in
> çıkması kullanıcı kararıdır (2026-11-16, `docs/urun-yol-haritasi.md`); yeni
> `data_class` tanımını (**Y2**) kullanıcı ölçümü görerek onayladı. Y0, Y1 ve
> ret koşulu ölçümden önce yazıldı; Y1 reddedildi, **Y2 ölçüm görüldükten
> sonra** tanımlandı. Betik: `experiments/hardening/data_class_gate.py`.

**Karar 1: DAM ve CAM çıkar.** `classes[].dam`, `dam_strict`, `cam` ve
`cam_skipped_reason` alanları Python raporundan, `advise` ve `explain`
prompt'larından, izinli tahmin metriklerinden, `verify` deltasından ve
terminal tablosundan çıkar. CAM'e özgü `null` nedeni ve dipnotu da gider.
`annotation_coverage` (K11) kalır; kendi başına bir ölçüdür.

Gerekçe, daha önce ölçülmüş sayılarla: CAM sınıfların %15.9'unda bilgi
taşıyor, gerisinde projenin annotation alışkanlığını gösteriyor (K7). DAM
uygun 19 projenin 7'sinde sınıfları hiç ayırmıyor; yerine aranan EXP adayı da
reddedildi (K12). K7 ikisini tutarken şema artışını, donmuş `prompts.py` ve
`smells.py`'yi gerekçe göstermişti. Dondurma kalktı, şema zaten artıyor.
**K7'nin ve K12'nin "kalır" kararları bu kararla geçersizdir**; ölçümleri
geçerlidir.

**İlk aday Y1 (ölçümden önce yazıldı, reddedildi).** DAM koşulu, "sınıfın en az
bir kendi attribute'u var" koşuluyla değişir:

| Koşul | Şema 3 | Şema 4 (Y1) |
|---|---|---|
| NOM ≤ 5 | var | aynı |
| WMC ≤ NOM + 2 | var | aynı |
| public metotların ≥ %70'i erişimci | var | aynı |
| DAM ≥ 0.5 | var | **yok** |
| en az bir kendi attribute'u | DAM `null` değilse örtük | **açık koşul** |

Kendi attribute'u: `class_metrics.assigned_attributes` (sınıf düzeyi atama
ya da annotation, `self.x = ...`, `__slots__`).

Gerekçe: etiketin işi yüksek LCOM4'ü bağlama oturtmaktır. Bunu yaratan şey
attribute başına bir erişimcidir; attribute'un `_` ile başlaması değil.
Attribute koşulu kalır, çünkü verisi olmayan sınıf veri taşıyıcısı değildir.
Koşulsuz hali (**Y0**) karşılaştırma için ölçülür.

**Ret koşulu (ölçümden önce).** Y1'in yeni etiketlediği sınıflar elle okunur
(40'tan çoksa tohumlu 40'lık örnek). Soru: sınıfın public metotları başlıca
kendi tuttuğu değerleri mi dışarı veriyor? "Evet" payı %80'in altındaysa Y1
reddedilir.

**Karar 3: şema 4.** Alan kaldırmak ve `data_class`'ın anlamını değiştirmek
`schema_version`'ı 3'ten 4'e çıkarır (`docs/04` §1). Faz A'nın sonraki işleri
aynı yayımlanmamış şema 4'e girer, sürümü yeniden artırmaz. `verify` şema 3
raporlarını reddeder; kullanıcı `before` raporunu yeniden üretir.

**Ölçüm** (26 proje, 13 738 sınıf; `results/data-class-gate.json`). Eski kural
26 projenin hepsinde envanterdeki `data_class` sayısını birebir veriyor.

| Kural | Etiketli sınıf | library | cli | web_app | ml_research | LCOM4 ≥ 2 olan |
|---|---:|---:|---:|---:|---:|---:|
| Şema 3 (DAM ≥ 0.5) | 12 | 3 | 9 | 0 | 0 | 4 |
| Y0 (yalnızca DAM'sız) | 45 | 6 | 11 | 28 | 0 | 14 |
| Y1 (+ kendi attribute'u) | 44 | 5 | 11 | 28 | 0 | 13 |
| **Y2 (erişimci kendi attribute'unu döndürür)** | **22** | 5 | 11 | 6 | 0 | 5 |

**Y1 reddedildi.** Yeni etiketlediği 32 sınıfın tamamı okundu
(`data-class-verdicts.json`); 10'u (%31) kendi verisini dışarı veriyor, koşul
%80'di. Kalan 22'nin nedeni erişimci tanımının gevşekliği:

- 7'si saleor'un graphene tipleri: `@staticmethod` içinde `return root.x`.
  `interface._is_accessor` ilk parametreyi alıcı sayıyor, oysa statik metodun
  alıcısı yok; okunan veri başka nesnenin.
- 15'i netbox'ın strawberry tipleri: `def scope(self): return self.scope`.
  Sınıf `scope` adında bir attribute tanımlamıyor.

**Karar 2: `data_class`'ın yeni tanımı Y2.** NOM ≤ 5 **ve**
WMC ≤ NOM + 2 **ve** public metotların ≥ %70'i **kendi erişimcisi**: alıcısı
olan (statik olmayan) ve gövdesi, sınıfın kendi tanımladığı bir attribute'u
döndüren tek bir `return` olan metot. DAM koşulu kalkar; "en az bir
attribute" koşulu tanımın içindedir, ayrıca yazılmaz.

- `smells.data_class.min_dam` config anahtarı ve `dam` kanıt alanı kalkar;
  yeni eşik ya da kanıt alanı eklenmez.
- Eski kuralın 12 sınıfının hepsi etiketli kalır, 10 sınıf eklenir. Onunun
  onu da yukarıdaki okumada "evet" idi.
- Fikstürlerin altın değeri değişmez: `layered_project`'te yalnızca `Customer`
  etiketli.

**Sınırlar.** Y2 bu korpusa bakılarak tanımlandı; %100'lük isabet bağımsız bir
doğrulama değildir. Okumayı Claude yaptı, insan etiketi yok. Etiket seyrek
kalıyor (13 738 sınıfın 22'si) ve asıl işini, yani yüksek LCOM4'ü açıklamayı,
yalnızca 5'inde yapıyor. Eski kuraldan gelen iki zayıf örnek sürüyor: awscli'nin
`PromptToolkitKeyBindings` ve `LiveTailKeyBindings` sınıfları tek erişimcili,
ama işleri iç içe fonksiyonlarda (WMC onları görmüyor; yol haritası A5).
Üst sınıfta tanımlı bir attribute'u döndüren erişimci sayılmaz; kaç sınıfı
etkilediği ayrıca ölçülmedi.

**Uygulama.**

- Erişimci tanımı `analysis/interface.py`'de değişti; `public_interface`'in
  `accessors` alanı da bu yüzden yeni anlamı taşır.
- Korpus ürün koduyla yeniden tarandı (`results/corpus-inventory.json`): 26
  projede `data_class` toplam 22 ve proje proje Y2 ile aynı; envanterde başka
  hiçbir sayı değişmedi.
- DAM ve CAM'in tanımı silinmedi, `experiments/hardening/retired_metrics.py`'ye
  taşındı. K7, K8 ve K11'in betikleri bu tanımla yeniden koşuldu: `coverage.json`
  ve `annotation-coverage.json`'da yalnızca `schema_version`,
  `metric-distribution.json`'da ek olarak yalnızca `data_class` oranı değişti.
  Commit'teki dosyalar şema 3 halinde bırakıldı, çünkü belgeler onları
  alıntılıyor.
- Kalkan iki config anahtarı "unknown key" yerine nedenini söyleyen bir hatayla
  reddedilir. Maliyeti: README'nin eski örnek config'ini kopyalamış kullanıcı
  o satırları silmek zorunda.
- advice şeması 2'de kalır: alan yapısı değişmedi, izinli metrik adları azaldı.
  Eski bir öneri belgesindeki DAM/CAM tahmini "doğrulanamaz" sayılır, ıska
  sayılmaz.

## K20 — LOC: imzaya gömülü `Doc("...")` belgesi sayılmaz

> Karara bağlandı 2026-12-19 (yol haritası A3, kullanıcı onayı). Şema 4.
> Betik: `experiments/hardening/signature_docs.py`.

**Karar.** Parametre ya da dönüş annotation'ındaki `Annotated[T, Doc("...")]`
içinde, `Doc(` ile kapanış parantezi arasındaki satırlar LOC'a girmez. İç içe
fonksiyonların imzaları da dahildir. K1'in docstring kuralıyla aynı sınır: satır
`Annotated`'ın başka bir parçasıyla paylaşılıyorsa (`b: Annotated[int, Doc("x")]`)
koddur ve sayılır.

Tanıma dardır: adı `Doc` (ya da `x.Doc`) olan, tek argümanı düz metin olan ve
`Annotated`'ın meta verisinde duran çağrı. Gövdedeki `Doc(...)`, değişken
alan `Doc(TEXT)`, f-string ve tırnaklı annotation kod sayılır.

**Gerekçe.** K1 ile aynı (Goodhart): belgeyi silmek ölçüyü iyileştirmemeli.
PEP 727 belgeyi docstring'den imzaya taşır; K1 docstring'i dışlarken bunu
sayıyordu.

**Maliyet.**
- İsimle tanınır: kullanıcının kendi `Doc` sınıfı da belge sayılır, başka adla
  import edilen (`Doc as D`) tanınmaz.
- Belge için açılan `Annotated[` ve `],` satırları sayılmaya devam eder;
  belgeyi `Annotated` sarmalayıcısıyla birlikte silmek LOC'u hâlâ biraz
  düşürür.

**Etki.** 26 projenin yalnızca birinde, fastapi'de (25'inde hiçbir fonksiyon
değişmedi):

| fastapi (134 fonksiyon ve metot) | Şema 3 | Şema 4 |
|---|---:|---:|
| Toplam LOC | 11 315 | 5 464 (−%51.7) |
| LOC ≥ 40 | 49 | 47 |
| `long_method` | 11 | 11 |
| `FastAPI.get` | 357 | 98 |
| `param_functions.Query` | 300 | 133 |

40 fonksiyon değişti. Hiçbir `long_method` uyarısı kalkmadı: 40'ın altına
inen iki fonksiyon dallanma koşulunu zaten karşılamıyordu. Eşikler yeniden kalibre
edilmedi: diğer 25 projede dağılım aynı.

Önceki not (`metric-distribution.md` §5) 11 fonksiyonun 40 satırı yalnızca bu
yüzden aştığını söylüyordu; bu ölçümde 2 (`Security` 46 → 13,
`FastAPI.websocket` 41 → 22). Eski sayının betiği depoda yok, farkın nedeni
incelenmedi.

## K21 — Döngüler: yükleme anında kapanan (kesin) ve ertelenmiş

> **Durum: onaylandı ve uygulandı (2026-12-19).** Karar 5'i kullanıcı buldu,
> Karar 6'yı ve Karar 4'ün istisnasız halini kullanıcı koydu. Yol haritası A4.
> Betikler: `experiments/hardening/cycle_kinds.py` (çıktı
> `results/cycle-kinds.json`) ve `import_fix_effect.py`
> (`results/import-fix-effect.json`). D1, D2 ve seçim kuralı ölçümden önce
> yazıldı; `script` türü ve Karar 4-6 **ölçüm görüldükten sonra** eklendi.

**Soru.** `LV-CYCLE` bütün import'ları eşit sayıyordu. Fonksiyon içindeki ya
da `TYPE_CHECKING` altındaki import çoğunlukla döngüyü kırmak için oradadır;
araç onu modül başı import'la aynı ağırlıkta, kesin ihlal olarak gösteriyordu.

**Karar 1: kesin döngü (D1).** `LV-CYCLE`, yalnızca modül gövdesinin en üst
düzeyindeki import'larla oluşan döngüdür. Kesin ihlal olarak kalır ve
`--fail-on-violation`'ı tetikler.

**Karar 2: ertelenmiş döngü.** Bütün import'larla oluşan ama aynı modül
kümesiyle kesin döngü olmayan bileşen. İçinde daha küçük bir kesin döngü
bulunabilir; o ayrıca `LV-CYCLE` olarak raporlanır.

- Raporda ayrı bir listede durur (`deferred_cycles`), `violations`'ta değil.
  CI'ı, ratchet'i ve `advise`/`explain` prompt'larını etkilemez.
- Kanıtı, döngüyü kapatan import'lardır: kaynak, hedef, dosya, satır ve tür
  (`function`, `type_checking`, `script`, `conditional`). Kapatan import `u → v`:
  `v`'den `u`'ya modül başı import'larla yol var. Hiçbiri tek başına
  kapatmıyorsa liste boş kalır ve rapor bunu söyler.
- JSON bütün listeyi taşır, terminal ilk beşini ve kalanın sayısını gösterir
  (pandas'ta tek döngüyü 186 import kapatıyor).

**Karar 3: ertelemek çözmek değildir.** Modül başı import'u fonksiyona taşımak
kesin döngüyü kaldırır ama bağımlılık durur. Eski `verify` ve `diff` bunu
"ihlal çözüldü" diye gösterirdi (Goodhart). Kaybolan bir `LV-CYCLE`'ın bütün
üyeleri sonraki raporda tek bir ertelenmiş döngünün içindeyse "deferred, not
resolved" diye ayrı gösterilir; `violations.removed` ve `fixed_findings`'te yer
almaz.

**Karar 4: paket içindeki modül önekinsiz import'a bağlanmaz.** Ölçüm bir hata
gösterdi: flask'taki `import typing` `flask/typing.py`'ye, saleor'daki
`from prices import Money` `saleor/core/prices.py`'ye kenar kuruyordu. Mutlak
import'ta iki eşleme kalkar:

- **Sonek:** `json` → `pkg.json`, `pkg` bir paketse (`__init__.py` taşıyorsa).
  `src/` gibi paket olmayan köklerde sonek eşleşmesi aynen kalır.
- **Kök paketken tam ad:** önekinsiz mutlak import, tarama kökü paket olsa da
  kökteki aynı adlı modüle bağlanmaz (Python 3'ün mutlak import kuralı).
  `flask/` taranırken `import typing` `flask/typing.py` değildir; kod kökün
  modülünü ancak tam adıyla (`flask.typing`) ya da göreli import'la alır. Alt
  paket kökünde de yalnızca tam zincir (`pandas.core.frame`) kırpılır, son
  parça (`core.frame`) değil.

> **Kaldırılan istisna.** İlk taslak kök paketken yalnızca standart kütüphane
> adlarını reddediyor, diğerlerini (`botocore`, `graphql`) bağlıyordu. Bu, Karar
> 6'nın ilkesini bozuyordu: aynı paket üst klasörden taranınca awscli'de 473,
> saleor'da 56 kenar farklıydı. Kullanıcı kararıyla istisna yok. Böylece
> standart kütüphane listesine de gerek kalmadı: sonuç Python sürümünden liste
> olmadan bağımsız. `stdlib_names.py` pakete **taşınmadı**; yalnızca K21
> tablosunun ara sütunlarını yeniden üretmek için deney klasöründe duruyor.

Karar 4 olmadan Karar 1 anlamını yitirir: pydantic, rich, flask, click ve
redash'teki eski modül başı döngülerin **tamamı** bu sahte kenarlardan
oluşuyordu.

**Karar 5: göreli import tam ada çevrilir ve yalnızca tam eşleşir.** Eski
`_absolute_name` iki yerde yanlıştı:

- `__init__.py`'yi sıradan modül sayıp bir seviye fazla yukarı çıkıyor.
  `pkg/a/__init__.py`'deki `from .models import A`, `pkg.a.models` yerine
  `pkg.models` oluyor. Kenar ya kayboluyor ya da yanlış modüle bağlanıyor:
  saleor'da `graphql.app.dataloaders`, kendi `dataloaders/utils`'i yerine
  `graphql.app.utils`'e.
- Tarama kökü paketse, kökteki modüllerin `from . import x`'i atılıyor.

Yeni kural Python'unkidir: tek nokta modülün paketidir, `__init__.py`'de paket
modülün kendisidir, her ek nokta bir üst pakettir. Sonuç köke göre tam addır;
sonek aramasına düşmez, kökün dışında kalan import kenar kurmaz. Kökün dışına
çıkıp geri giren import kökün içidir (`sqlalchemy/orm` taranırken
`from ..orm.context import QueryContext`). Kural
`importlib.util.resolve_name` ile karşılaştırılarak test edildi.

İlk ölçüm bunu kaçırdı: betik ürünün `_absolute_name`'ini kullanıyordu ve
kendini ürünün grafiğiyle denetliyordu, aynı hata iki tarafta da vardı.

**Karar 6: kökün kendi `__init__`'ine de kenar kurulur.** Tarama kökü paketse
`from . import x` (kökte) ve `from flask import x`, alt paketlerde olduğu gibi
paketin `__init__`'ine kenar kurar. Gerekçe: sonuç tarama köküne bağlı
olmamalı. Bu kenar olmadan requests, fastapi, click, flask ve redash paket
klasöründen taranınca 0, üst klasörden taranınca 1 kesin döngü gösteriyor.

Betik bunu sınar (`scan_root_differences`): aynı dosyalar üst klasörden taranmış
gibi adlandırılır, kenarlar (tür ve satırla) karşılaştırılır. **Kökü paket olan
22 projenin 22'sinde fark sıfır**, hem betiğin kenarlarında hem ürünün
grafiğinde. `tests/test_import_cycles.py` bunu üç yerde sabitler: kayıtlı ölçüm,
korpus indirilmişse 22 projenin her biri ürünün bugünkü koduyla, ve korpussuz
çalışan küçük bir paketin iki kökten `arch` çıktısı (kenar, kesin ve ertelenmiş
döngü, Ca/Ce).

**Değişmeyenler.** Ca, Ce, instability ve derinlik bütün import'ları saymaya
devam eder (Karar 4-6 oradaki kenarları da değiştirir, ölçümü aşağıda). Katman
ihlalleri (`LV-DIR`, `LV-SKIP`) ertelenmiş import'ta da ihlaldir. `in_cycle` yalnızca kesin
döngüyü gösterir. Scan şeması 4'te kalır, arch şeması 1 → 2 olur.

**Etki (26 proje).** Hücreler döngü sayısı / modül sayısı / proje sayısı:

| | Eski | Karar 4 (istisnalı) | + Karar 5 | + Karar 6 | **istisnasız (ürün)** |
|---|---:|---:|---:|---:|---:|
| Eski `LV-CYCLE` tanımı (bütün import'lar) | 53 / 1 037 / 22 | 54 / 957 / 22 | 62 / 1 582 / 22 | 59 / 2 609 / 24 | 57 / 2 604 / 24 |
| **D1: kesin döngü** | 33 / 425 / 16 | 25 / 311 / 11 | 40 / 191 / 11 | 44 / 252 / 16 | **42 / 247 / 16** |
| D2: kesin döngü | 34 / 428 / 16 | 26 / 313 / 12 | 41 / 193 / 12 | 45 / 254 / 16 | 43 / 249 / 16 |
| **D1 ile ertelenmiş döngü** | 39 / 982 / 20 | 40 / 904 / 19 | 43 / 1 516 / 19 | 39 / 2 536 / 20 | **39 / 2 536 / 20** |
| Kenar | 25 728 | 25 093 | 26 032 | 26 314 | 25 795 |

- Betik, ürünün grafiğini ve ertelenmiş döngülerini her projede son sütunla
  karşılaştırır ve fark varsa durur; 26 projede fark yok. "Eski" sütunu
  dondurulmuş eski koddan (`experiments/hardening/retired_imports.py`).
- Kullanıcının bağımsız ölçümü (40 / 191 / 11 ve 43 / 1 516 / 19) üçüncü
  sütunla aynı; kök kenarını bilerek dışarıda bırakmıştı.
- Karar 4, 635 kenar siliyor, eklemiyor. 349'u saleor'da, 94'ü pydantic'te.
  Silinen kenarların kaynak satırlarındaki adlar listelendi: standart
  kütüphane dışında kalanlar, biri hariç üçüncü taraf paket adı.
- Karar 5, 1 013 kenar ekliyor, 74 yanlış kenar siliyor. Eklenenlerin 421'i
  saleor'da, 210'u mealie'de, 191'i netbox'ta. Daha çok döngü ama daha az modül:
  saleor'un 211 modüllük kesin döngüsü yanlış kenarlarla birleşiyordu, yerine
  toplam 24 modüllük 7 döngü var.
- Karar 6, 282 kenar ekliyor. Kesin döngüsü olan projelere requests, fastapi,
  click, flask ve redash katılıyor; sqlalchemy'nin iki döngüsü (9 modül) tek
  döngüde birleşiyor (35 modül).
- İstisnanın kalkması 519 kenar siliyor: awscli'de 468, saleor'da 51.
  saleor'unkiler yanlış `graphql` kenarlarıydı; awscli'ninkiler gerçekti
  (Maliyet).
- Ertelenmiş modül sayısı yüksek: yt-dlp'nin ertelenmiş döngüleri 986 modül (Karar 6 olmadan
  53), saleor'unkiler 825. Bunlar ihlal değil bilgi; raporun asıl
  içeriği modül listesi değil kapatan import'lardır.
- Ertelenmiş 39 döngüyü 704 import kapatıyor: 424 fonksiyon içi, 245
  `TYPE_CHECKING`, 34 `__main__` bloğu, 1 koşullu. Her birinde tek başına
  kapatan en az bir import var. 39 döngünün 13'ü içinde kesin bir döngü de
  taşıyor.
- Yol haritasındaki 53 / 1 037 ve 33 / 425 ilk sütunla aynı. "571 fonksiyon
  içi import'un 220'si döngü gizliyor" yeniden üretilemedi: eski ad
  çözümüyle 626'da 276, ürünün çözümüyle 639'da 307. Eski tanım bilinmiyor,
  farkın nedeni incelenmedi.

**Ca/Ce, katman ve DCC etkisi** (eski ve yeni import çözümü, aynı kod):

- **Ca/Ce:** 5 237 modülün 1 912'sinde (%36,5) en az biri değişti, 24 projede.
  Ca 937 modülde arttı, 171'inde azaldı; Ce 437'de arttı, 633'te azaldı.
  En büyük düşüşler sahte kenarlardan (pydantic `typing` Ca 55 → 0, saleor
  `graphql.product.types.collections` Ca 125 → 2), en büyük artışlar kökün
  `__init__`'inden (redash 0 → 68). awscli'de `botocore.exceptions` Ca 74 → 2
  ise gerçek kayıptır (Maliyet). nanoGPT ve segment-anything'de değişiklik yok.
- **Katman ihlali:** korpusta katman beyan eden proje yok, orada ölçülemez.
  Beyanı olan iki yerde değişmedi: `examples/layered_project` 4 → 4, bu depo
  12 → 12 (`LV-DIR` + `LV-SKIP`, kümeler aynı).
- **DCC:** 13 738 sınıftan birinde değişti: awscli
  `botocore.args:ClientArgsCreator` 10 → 9 (`EndpointResolverBuiltins as
  EPRBuiltins` takma adı artık proje içi sayılmıyor). Uyarı eşiğinin aynı
  tarafında kalıyor. Takma ad kararı toplam 6 adda değişti.
- K16'nın betiği (`module_cohesion.py`) dondurulmuş eski çözücüyle çalışır,
  sonucu değişmedi. Hatanın K16'nın kararına etkisi incelenmedi (`FUTURE.md`).

**Reddedilen adaylar.**
- **D2** (modül düzeyindeki `if`/`try` import'ları da kesin sayılsın). Çalışma
  zamanı açısından daha doğru, ama önceden yazılan kural en az 3 projede fark
  istiyordu. Kural Karar 6'dan ve istisnanın kalkmasından sonra yeniden
  uygulandı: fark yine yalnızca click'te (`_compat` ↔ `_winconsole`, Windows'a özel dal), D1 seçildi. Eski
  ad çözümüyle de 2 projede.
- **`tentative: true` ile `violations`'ta bırakmak.** `tentative` katman
  atamasındaki belirsizliktir; ertelenmiş döngü belirsiz değil, farklı bir
  olgudur. Ayrıca ratchet ve prompt'lar `violations`'ın hepsini okuyor.

**Maliyet.**
- `try`/`if` altındaki import'la kapanan ve yüklemede gerçekten çalışan döngü
  bilgi düzeyine iner (korpusta 1). Türü `conditional` olarak görünür.
- Kendi dizininden betik olarak çalıştırılan dosyanın komşu modülünü önekinsiz
  import etmesi artık kenar kurmaz. Korpusta tek örnek: yolov5
  `log_dataset.py` → `wandb_utils`.
- **awscli'nin `botocore`/`s3transfer` kenarları kaybolur.** awscli bu iki
  paketi kendi içinde taşıyor ve takma adla önekinsiz sunuyor; kenarlar gerçekti.
  468 modül çifti gider, kesin döngüleri 7 / 23'ten 5 / 18'e iner. `sys.modules` ya da
  `sys.path` ile takma ad veren her projede aynı olur. Çözümü tahmin değil beyan:
  `FUTURE.md` "takma ad beyanı".
- Paket olmadığı halde kökünde `__init__.py` duran bir depo paket sayılır;
  oradan önekinsiz import'lar kenar kurmaz. Korpusta kaç projede olduğu
  ölçülmedi.
- `from paket import altmodül` pakete de kenar kurar. Yalnızca
  alt modül alan import'ların paket kenarı sayılmasa kesin döngü 42 yerine 27
  olurdu. Paketin `__init__`'i gerçekten
  yüklendiği için kenar kalır. **K25 bunu değiştirdi:** yalnızca alt
  modül alan import pakete kenar kurmaz.
- 2.x kullanıcısının CI'ında bazı `LV-CYCLE` ihlalleri kalkar.

## K22 — CC: iç içe fonksiyonların karmaşıklığı ikinci bir değerle gösterilir

> **Durum: dört kararıyla onaylandı (2026-12-20).** Yol haritası A5.
> Betik: `experiments/hardening/nested_complexity.py`, çıktı:
> `results/nested-complexity.json`. Adaylar D ve S ile seçim gerekçesi ölçümden
> önce yazıldı; Karar 3 ve 4 **ölçüm görüldükten sonra** yazıldı.

**Soru.** CC iç içe tanımlara inmez: bir kapatma barındıran fonksiyon, kendi
mantığı basitse basit görünmelidir. Bedeli, dalları iç fonksiyonlarda duran
fonksiyonun hiç uyarı almaması: yt-dlp `build_format_selector` CC 3, içindeki 18
fonksiyonla 126. Ayrıca dalları iç fonksiyona taşımak CC'yi düşürür ve `verify`
bunu "improved" sayar; kod sadeleşmemiştir (Goodhart).

**Karar 1: CC'nin anlamı değişmez, ikinci bir değer eklenir (aday D).**
`cyclomatic_complexity_with_nested` = 1 + fonksiyonun ve gövdesindeki, her
derinlikteki fonksiyonların (içteki sınıfların metotları dahil) bütün karar
noktaları. Sayma kuralı CC'ninkidir: yalnızca gövde, dekoratör ve varsayılan
değer sayılmaz. İç fonksiyonun kendi `+1`'i **eklenmez**. İki sonucu var:

- Kodu iç fonksiyona taşımak D'yi değiştirmez; CC düşüp D aynı kalıyorsa dal
  azalmamış, yer değiştirmiştir.
- Dalı olmayan kapatma (sıradan dekoratör) D'yi artırmaz: D = CC.

Alan her fonksiyon ve metotta vardır, iç fonksiyon yoksa CC'ye eşittir. `null`
olmaz. Bu belgede kısaca D ya da `CC+`.

**Karar 2: değişmeyenler.** WMC, `long_method`, `god_class`, CC eşikleri,
`advise` hedef seçimi, prompt'lar, izinli tahmin metrikleri ve ratchet CC'yi
kullanmaya devam eder. Alan eklendiği için scan şeması 4'te kalır.

**Karar 3: eşiksiz, yalnızca JSON'da.** Yeni değer uyarı ya da koku üretmez ve
CI'ı kırmaz: 10 / 20 eşikleri CC için kalibre edildi, yeni değer için değil.
Onaylanan taslakta `scan`'in terminalinde ayrı bir bilgi bölümü de vardı (CC'si
sınırın altında, yeni değeri üstünde olan ilk beş fonksiyon). Aşağıdaki ret
kuralı tuttuğu için bölüm **yapılmadı**.

**Karar 3'ün ret kuralı (kullanıcı, örneklem okunmadan önce yazıldı).** 12'lik
örneklemde en az 6 fonksiyon gerçekten okunması zor değilse, Karar 3'teki
terminal bölümü kaldırılır ve değer yalnızca JSON'da kalır.

Okuma ölçütü (Claude, yine okumadan önce): fonksiyon **zor**dur, eğer ne
yaptığını anlamak için iç fonksiyonların dallarını dış fonksiyonla ya da
birbirleriyle birlikte izlemek gerekiyorsa, ya da iç fonksiyonlardan biri kendi
başına zor izlenen bir algoritmaysa. **Zor değil**dir, eğer iç fonksiyonlar adı ve imzasıyla
geçilebilen küçük yardımcılarsa, birbirinden bağımsızsa ya da dallar düz ve
sıralıysa (eleme, varsayılan atama). Kararsız kalınan fonksiyon "zor değil"
sayılır: kuralın bölümü kaldırma yönünde.

**Örneklemin sonucu: 6 zor, 6 zor değil. Kural tuttu, bölüm kaldırıldı.**
Okuyan Claude; sayılar görülerek, kör olmayan tek bir okuma.

| Fonksiyon | CC → D | Karar | Neden |
|---|---:|---|---|
| mypy `MessageBuilder.report` | 8 → 11 | zor değil | tek küçük yardımcı, adı ve imzası yetiyor |
| pydantic `dataclasses.dataclass` | 3 → 21 | zor değil (kararsız) | uzun ama iki iç fonksiyon ayrı, adımlar sıralı |
| awscli `_execute_async` | 9 → 16 | zor | iki eşzamanlı görev `nonlocal` durumu paylaşıyor |
| yt-dlp soundcloud `_entries` | 9 → 13 | zor değil | iç fonksiyon küçük bir aday seçici; zorluk zaten dışta |
| sqlalchemy `_decorate_polymorphic_switch` | 4 → 12 | zor | birinin `None` / `False` / fonksiyon dönüşünü diğeri yorumluyor |
| pandas `_prep_ndarraylike` | 8 → 10 | zor değil | kısa bir dönüştürücü |
| mypy `check_enum_new` | 8 → 10 | zor değil | tek koşullu yüklem |
| yt-dlp `_get_sponsor_chapters` | 6 → 15 | zor değil (kararsız) | düz ve yorumlu eleme; filtre girdisini de değiştiriyor |
| saleor `CheckoutLinesInfo….batch_load` | 1 → 22 | zor | üç kat geri çağrı, veri katlar arasında sırayla eşleniyor |
| fastapi `get_request_handler` | 3 → 23 | zor | bütün iş tek iç fonksiyonda, derin iç içe |
| pydantic `simplify_schema_references` | 5 → 25 | zor | dört iç fonksiyon aynı sayaçları değiştiriyor |
| rich `pretty.traverse` | 1 → 62 | zor | CC'si 48 olan özyinelemeli iç fonksiyon |

Sonuç sınırda: kararsız iki fonksiyondan biri "zor" sayılsaydı bölüm kalırdı.
Sonradan bakıldı, kararı etkilemedi: D ≥ 20 olan 5 fonksiyonun 4'ü, D < 20
olan 7'nin 2'si zor. Daha yüksek bir sınırın bölümü kurtarıp kurtarmayacağı ayrı
bir örneklem ister.

**Karar 4: taşımak azaltmak değildir.** `verify` ve `diff`'te CC düşmüş ama
`CC+` düşmemişse fark satırına "moved into nested functions, not reduced" notu
eklenir (metotta sınıfın satırına, metot adıyla; aynı adlı metotlar
eşlenemediği için atlanır). Verdict ve tahmin puanlaması değişmez: "CC down" tahmini yine
tutmuştur, çünkü CC gerçekten düştü.

**Ölçüm (26 proje, 39 485 fonksiyon ve metot).**

| | CC | D (önerilen) | S |
|---|---:|---:|---:|
| ≥ 10 | 2 643 | 2 813 | 2 891 |
| ≥ 20 | 613 | 676 | 702 |
| CC'den farklı olduğu birim | | 1 048 | 1 435 |

- 1 435 birim (%3,6) iç fonksiyon barındırıyor, toplam 2 202 iç fonksiyon.
- **CC < 10 ama D ≥ 10 olan 170 birim var, 21 projede.** 29'unda D ≥ 20. Yol
  haritasındaki 170 / 21 ve 3'e karşı 126 sayılarıyla aynı.
- 170'in yalnızca 4'ü bugün `max_nesting` uyarısı alıyor; PARAMS uyarıları
  sayılmadı. 117'si 40 satırdan uzun ama CC koşulunu tutmadığı için
  `long_method` değil.
- 170'in 57'sinde tek başına CC ≥ 10 olan bir iç fonksiyon var. Kalan 113'ünde
  değer dış ve iç fonksiyonların birikmesinden geliyor; hiçbir parça tek başına
  eşiği aşmıyor.
- En çok: yt-dlp 45, saleor 31, sqlalchemy 22, pandas 17. flask, pipx,
  nanoGPT, whisper ve segment-anything'de yok.
- En büyükler: `build_format_selector` 3 → 126, rich `pretty.traverse` 1 → 62,
  yt-dlp `_json_ld` 3 → 49.
- 12'lik rastgele örneklem okundu (yukarıdaki tablo): yarısı zor. 170'in
  tamamı için oran bu kadar küçük bir örneklemden kestirilemez.

**Reddedilen adaylar.**
- **S: CC'lerin toplamı.** Her iç fonksiyon dalı olmasa da 1 ekler. Boş bir
  kapatma değeri artırır ve 78 birimi yalnızca bu yüzden eşiğin üstüne çıkarır;
  taşıma altında değişmez değildir.
- **İç fonksiyonları ayrı birim olarak raporlamak.** Rapora 2 202 birim (%5,6)
  ve 104 uyarı ekler, ama 170'in yalnızca 57'sini yakalar; birikmeyi görmez.
  Satırlar dış fonksiyonun LOC'unda zaten var, iki kez sayılırdı. Kimlik de
  bozulur: 37 birimde aynı adlı birden çok iç fonksiyon var, `verify` hangisini
  eşleyeceğini bilemez.
- **CC'yi değiştirmek.** Yol haritası kararı: CC'nin anlamı sabit. Dekoratör ve
  fabrika fonksiyonları karmaşık görünürdü, eski ölçümler ve eşikler geçersiz
  kalırdı.
- **WMC'yi D ile hesaplamak.** 411 sınıfın değeri değişir, WMC ≥ 50 olan sınıf
  305'ten 317'ye çıkar. `god_class` kapısını da değiştireceği için bu kararın
  dışında; istenirse A8'de ele alınır.

**Maliyet.**
- Birbirinden bağımsız küçük iç fonksiyonlar barındıran fabrika fonksiyonu
  (`create_app` gibi) yüksek D alır. Korpusta bunların payı ayrıştırılmadı.
- Terminal kullanıcısı bu 170 fonksiyonu görmez; değer JSON okuyana açık.
- `diff`, CC'si taşımayla eşiğin altına inen fonksiyonun bulgusunu "resolved"
  listesinde ve sayımında tutar, ama aynı notla gösterir (`moved_findings`;
  aynı anda kalkan `long_method` da). K21'deki ertelenmiş döngüden farkı budur:
  o, çözülenlerden çıkar. Ratchet değişmez: taşıma CI'dan geçer.
- Metotları taşımayla küçülen sınıfın WMC bulgusu kalkarsa o bulguda not yoktur;
  sınıfın fark satırındaki not metotları söyler.
- `max_nesting` de iç tanımlara inmez; aynı körlük orada da var, ölçülmedi.

## K23 — Modül boyutu: fonksiyon sayısı, sınıf sayısı, toplam karmaşıklık

> **Durum: onaylandı ve uygulandı (2026-12-20), şema 4.** Yol haritası A6.
> Kullanıcı taslağı Karar 3 değişikliğiyle onayladı: taslaktaki üç terminal
> sütunu yok, değerler yalnızca JSON'da. Betik:
> `experiments/hardening/module_size.py`, çıktı: `results/module-size.json`.
> Adaylar R, T, M ve seçim gerekçesi ölçümden önce yazıldı; Karar 3 ve 4 ölçüm
> görüldükten sonra.

**Soru.** Rapor fonksiyonu ve sınıfı ölçer, modülün kendisini ölçmez. Çok sayıda
küçük fonksiyon taşıyan dosyanın büyüklüğü hiçbir satırda görünmez. Satır sayısı
tek başına yanıltır: korpusun en uzun modülü (netbox `un_locode`, 111 555 satır)
yalnızca veridir.

**Ne işe yarar, ne işe yaramaz.** Değer tek başına gizli modül bulmuyor: sınırı
aşan 74 modülün 73'ünde zaten fonksiyon ya da sınıf bulgusu var. Asıl kullanımı
Faz D'deki hotspot analizinin **karmaşıklık ekseni** olmak. Değişim sıklığı
dosya başına sayılır; karşısına her dosyada tanımlı, dosya düzeyinde tek bir
karmaşıklık değeri gerekir. WMC bunu karşılamaz: yalnızca sınıfı ölçer, sınıfsız
dosyada değeri yoktur.

**Karar 1: üç alan.** `modules[]`'a eklenir, hiçbiri `null` olmaz:

- `function_count`: raporun modül fonksiyonları (`functions[]` uzunluğu). Metotlar
  sayılmaz, onları sınıfın NOM'u gösterir. `@overload` taslakları ve koşullu
  tanımlar (K5) raporda olmadığı gibi burada da yoktur.
- `class_count`: raporun sınıfları (`classes[]` uzunluğu).
- `total_complexity`: Karar 2.

**Karar 2: toplam karmaşıklık, dosyanın bütün karar noktaları + 1 (aday M).**
K22'nin kuralının modüle uygulanmasıdır. Fonksiyon başına `+1` eklenmez.
Metotlar (dunder dahil), iç fonksiyonlar, koşullu tanımlar ve **modül gövdesi**
sayılır; varsayılan değer ve dekoratördeki dallar da, çünkü modül yüklenirken
çalışırlar. Dalsız modülde 1'dir.

- Yardımcı fonksiyon çıkarmak, yani iyi bir refactoring, değeri artırmaz. CC
  toplamı (R, T) her çıkarılan fonksiyonda 1 artardı.
- Fonksiyon sayısı zaten ayrı alanda; toplam onu ikinci kez saymaz.
- Raporun başka yerde göstermediği kodu da görür: nanoGPT `train` betiğinin
  fonksiyonlarının CC toplamı 11, dosyanınki 56.

**Karar 3: eşiksiz, yalnızca JSON'da.** Uyarı, koku, ratchet bulgusu, prompt
alanı ve terminal sütunu üretmez. Taslak `scan`'in "Modules" tablosuna üç sütun
öneriyordu; kullanıcı kararıyla çıkarıldı. Değer tek başına yeni bir şey
göstermediği için tabloyu genişletmesi gerekçesiz kalıyordu.

**Karar 4: `verify` ve `diff` karşılaştırmaz.** Kodu başka dosyaya taşımak bu
modülde düşüş, orada artış gösterir; tek modüle bakıp "improved" demek yanlış
olur.

**Ölçüm (26 proje, 5 237 modül).**

| | p50 | p90 | p99 |
|---|---:|---:|---:|
| `function_count` | 0 | 5 | 26 |
| `class_count` | 1 | 6 | 24 |
| `total_complexity` (M) | 6 | 49 | 268 |
| Kod satırı | 83 | 446 | 2 303 |

Yol haritasının sınırlarıyla (≥ 20 fonksiyon ve toplam ≥ 50):

| Toplam | Modül | Proje | Hiç bulgusu olmayan |
|---|---:|---:|---:|
| R (raporda görünen birimlerin CC toplamı) | 84 | 17 | 5 |
| T (dosyadaki her fonksiyonun CC toplamı) | 85 | 17 | 5 |
| **M (önerilen)** | 74 | 17 | **1** |

- **Yol haritasındaki gerekçe düzeltildi.** "83 modül hiç uyarı almıyor"
  yalnızca *modülün kendisi* için bir uyarı olmadığı anlamında doğru. Bu
  modüllerin neredeyse hepsinde fonksiyon ya da sınıf düzeyinde bulgu var (R ile
  84'ün 79'unda, M ile 74'ün 73'ünde). Yani alan gizli kalmış modülleri değil,
  zaten uyarı alan modüllerin büyüklüğünü gösterir. 83'e karşı 84 farkının nedeni
  incelenmedi.
- En çok büyük modül (M ile): saleor 22, mypy 14, pandas 9. 9 projede yok.
- Uzunluktan farklı bir şey söylüyor, ama çoğu zaman değil: satır sayısıyla sıra
  korelasyonu proje medyanında 0,87 (en düşük 0,67). En uzun %1'deki 52 modülün
  9'unda M < 50. 1 407 modülde (%27) hiç dal yok.
- Adaylar büyük ölçüde aynı sıralamayı verir (M ile R 0,96, M ile T 0,96; proje
  medyanı). Seçim sıralamaya değil Karar 2'deki özelliğe dayanır. Ayrıştıkları
  yer: 139 modülde R sıfırken M dal gösteriyor (modül gövdesi, dunder metot,
  koşullu tanım ya da iç içe sınıf).
- Bulgusu olmayan en karmaşık modüller: netbox `settings` 91, fastapi `_compat`
  87, awscli'nin içindeki `six` 81, saleor `dataloaders.products` 81.
- En büyükler: mypy `checker` 1 930 (42 fonksiyon, 12 sınıf), `semanal` 1 770,
  yt-dlp `YoutubeDL` 1 173.

**Reddedilen adaylar.**
- **R.** Okuyan rapordan kendisi toplayabilir, ama dunder metotları, iç
  fonksiyonları ve modül gövdesini görmez; yardımcı çıkarmayı cezalandırır.
- **T.** Her fonksiyonu görür ama modül gövdesini görmez ve aynı cezayı taşır.
- **Fonksiyon sayısına metotları katmak.** Tek büyük sınıflı modül "çok
  fonksiyonlu" görünürdü; onu NOM ve `god_class` zaten gösteriyor. Sınırı aşan
  modül 74'ten 366'ya çıkardı.

**Maliyet.**
- `total_complexity` fonksiyonların CC'lerinin toplamı **değildir**; okuyan
  toplayınca farklı sayı bulur. `docs/metrics.md`'de yazılı.
- Eşik olmadığı için büyük modül kendiliğinden öne çıkmaz. Eşik ancak A7'nin
  hata geçmişi ölçümü boyutun ayırt ediciliğini gösterirse tartılır.

## K24 — `diff` kapısı: envy adayı düşürmez, taşınan kodun bulgusu yeni değildir

> **Durum: üç düzeltmenin kapsamını kullanıcı onayladı (2026-12-25), uygulandı;
> yayın: 3.1.0.** Eşleme kuralının ayrıntıları ve 0,8 eşiği Claude'un seçimidir.
> Diff şeması 1 → 2; scan şeması 4'te kalır. Betik:
> `experiments/hardening/diff_trial.py`, rapor: `diff-trial.md`.

**Soru.** 3.0.1'in kapısı (`--fail-on new-violation`) üç dış projenin 180
commit'inde 33 kez düştü; elle etiketlemede 5'i yanlış alarmdı. Üçü envy adayı
(biri aynı zamanda dosya taşınması), biri yalnızca ad değişikliği, biri `from .
import x` döngüsü. Sonuncusu bu kararın dışında.

**Karar 1: `feature_envy_candidate` kapıyı düşürmez.** Koku isim tabanlıdır ve adı
zaten "aday" der: `t.cast` ya da `signal.SIGTERM`'de modülü nesne sayar. Yol
haritasının kuralı da budur: isme dayanan ölçü tek başına uyarı üretmez.

- Kokunun tanımı, `scan`, `explain`, `advise` ve baseline'ın içeriği değişmez.
- Yeni aday `new_findings`'te durur, `non_gating_findings`'te tekrarlanır; terminal
  ve yorum "candidate, does not fail the build" der.

**Karar 2: taşınan kodun önceden de olan bulgusu yeni değildir.** Bulgunun kimliği
adı içerir; ad değişince aynı bulgu hem yeni hem çözülmüş görünüyordu. Eşleşme
(`diff/moves.py`) ancak hepsi doğruysa kurulur:

- Eski adın tanımı `head`'de yok, yenininki `base`'de yoktu. Raporun göstermediği
  `if`/`try` altındaki tanım da "var" sayılır. Eski dosya `head`'de
  ayrıştırılamıyorsa içindekiler kaybolmuş sayılmaz.
- Satırların en az %80'i ortak: biçimden bağımsız satırlar (`ast.unparse`),
  docstring ve fonksiyonun kendi adı hariç, parametreler dahil; 2 × ortak / toplam.
- Bire bir: iki yönde de bu kadar benzeyen ikinci aday yok.
- Kabı (dosyası ya da sınıfı) böyle eşlenmiş ve adı aynı kalmış birim kabını izler;
  gövdesine bakılmaz. Taşınmamış kodda da bakılmıyor.

Eşleşen adla **aynı türden** bulgu `base`'de varsa bulgu `relocated_findings`'e
geçer, `new_findings` ve `fixed_findings`'te yer almaz. Yoksa yeni kalır. Katman
ihlali ve döngü de dosya taşınmasını izler. Baseline varken eski adın orada kabul
edilmiş olması da gerekir: ad değiştirmek kabul edilmemiş bulguyu kabul ettirmez.
`moved_findings`'in anlamı (K22) değişmez.

*Neden var olan algılama değil.* `refactoring_types.detect` yeniden adlandırmayı
yalnızca aynı dosyada ve birebir gövdeyle tanıyor, dosya taşınmasını görmüyor,
adları modülsüz veriyor. Güven değeri de bir eşiğin karşılığı değil: `inline` ve
`extract_method` 0,6 ya da 0,9 sabitidir. `refactorings` alanı değişmedi.

*Neden 0,8.* Doğru cevabı bilinen bir sınama: 180 commit'te değişen dosyaların
bütün adları değişmiş gibi yapıldı ve en az 10 satırlık fonksiyonların kendi eski
haline eşlenip eşlenmediği sayıldı.

| Eşik | Doğru | Yanlış | Eşlenmeyen |
|---|---:|---:|---:|
| 0,5 | 7 937 | 0 | 2 133 |
| 0,6 | 8 949 | 0 | 1 121 |
| 0,7 | 9 472 | 0 | 598 |
| **0,8** | 9 699 | 0 | 371 |
| 0,9 | 9 752 | 0 | 318 |

Yanlış eşleme hiçbir eşikte yok; koruyan şey asıl bire bir şartıdır (düşük eşikte
aday çoğaldığı için eşlenmeyen artıyor). 0,9 biraz daha çok buluyor ama taşınırken
düzenlenen kodu kaçırır. Aynı
commit'lerde gerçekten kurulan eşlemeler 0,9'da 65, 0,8'de 76, 0,6'da 87. 0,9'un
kaçırdığı 13 eşlemeden biri bulgu taşıyor (click 4f776f28, `Option.consume_value` →
`_consume_value`, benzerlik 0,89). 0,8'in altında adı da işi de değişmiş görünen
çiftler başlıyor (pipx e7c05bf8, 0,75: `_changeable_interpreter_path` →
`_interpreter_path_problem`); kapı kararında onları yeni saymak daha güvenli. Bu
okuma yalnızca adlara bakılarak yapıldı.

**Karar 3: yorumda aynı nedenli bulgular tek satır.** `too_many_params` ile PARAMS,
`long_method` ile CC, `god_class` ile NOM/WMC/LCOM4, `layer_misfit` ile DCC. Satır
hepsinin adını ve ölçülen değeri (önce→sonra) taşır; eşik değeri yazılmaz. Başlık
bulguyu ve satırı ayrı sayar. JSON ve terminal bulguları tek tek verir.

**Neden diff şeması 2.** `non_gating_findings` ve `relocated_findings` yalnızca
eklenen alanlardır, tek başına sürüm artırmazdı. Ama taşınan bulgu artık
`new_findings` ve `fixed_findings`'te değil: bu iki alanın anlamı değişti.

**Etki (180 commit).** Kırmızı 33'ten 27'ye indi; 147 yeşilin hepsi yeşil kaldı,
çökme yok.

| Etiket | 3.0.1 | Şimdi |
|---|---:|---:|
| Gerçek | 16 | 16 |
| Sınırda | 12 | 10 |
| Yanlış alarm | 5 | 1 |

- Yeşile dönen yanlış alarmlar: click 3cbaa76b ve 333c28d7, healthchecks 7b6f2c5a
  ve 49c9797e. Kalan fe3ad76e, `from . import x` döngüsüdür;
  K25 onu da yeşile döndürdü (26 kırmızı).
- Yeşile dönen iki sınırda commit (click 7df2f823, healthchecks ca8b9c03) tek
  bulgusu envy adayı olanlardır: Karar 1'in doğrudan sonucu.
- Taşınmış sayılan bulgu 4, dört ayrı commit'te. İkisinde (click 4f776f28, pipx
  f05f89e3) başka bulgular kapıyı yine düşürüyor.
- Yorum: 33 kırmızının 180 bulgusu 135 satıra iniyor (3.0.1'in bulgularıyla).

**Maliyet.**
- Gerçek kıskançlık da kapıdan geçer; yalnızca listede görünür.
- Baseline kullanan proje, adı değiştiren PR'da `rlens baseline update` koşmazsa
  sonraki karşılaştırmada bulgu yeni ada göre yeni sayılır: dosya adla tutulur, eski
  PR'ın eşlemesi bilinmez. Yorum ve terminal bunu söyler.
- Kabını izleyen metot baştan yazılmış olabilir; aynı adı taşıyan eski bulgusu onu
  affeder. Taşınmamış metotta bugün de böyledir.
- Birbirinin kopyası iki fonksiyon birlikte taşınırsa ve dosyaları eşlenmemişse
  bulguları yeni kalır (belirsizlik).
- Yalnızca `path` altındaki dosyalar aranır; dışarıdan gelen kodun bulgusu yenidir.
- Düzeltmeler ölçümün yapıldığı commit'lerden çıktı; başka projelerdeki yanlış
  alarm oranı ölçülmedi.

## K25 — `from paket import altmodül` pakete kenar kurmaz

> **Durum: onaylandı ve uygulandı (2026-12-27); yayın: 3.1.0.** Scan şeması 5, arch
> şeması 3. Adaylar, koşullu bağlama kararı ve seçim kuralı ölçümden önce yazıldı.
> Aşağıda "bugün" K25'ten önceki kuraldır (`retired_imports.build_k21_graph`).
> Betik: `experiments/hardening/package_edges.py`, çıktı:
> `results/package-edges.json`.

**Soru.** `from . import x`, `x` alt modül olsa da hem `x`'e hem paketin
`__init__`'ine kenar kuruyordu. `__init__` alt modüllerini import ettiği için bu
ikinci kenar kesin döngü kapatıyordu. Örnek click fe3ad76e: commit `termui.py`'ye
yalnızca `from . import _compat` ekliyor, kapı `click ↔ core ↔ decorators ↔
termui` döngüsüyle düşüyor. K21 bunu biliyordu ve "paket gerçekten yüklenir"
diye bırakmıştı. Ama `from .x import f` ve `import paket.x` de paketi yükler, ürün
onlarda pakete kenar kurmaz: aynı bağımlılık yazılışına göre farklı sayılıyordu.

**Adaylar.** Yalnızca `from <paket> import ad1, ad2` değişir; alt modülün kendi
kenarı hep kalır.

- **A:** ifadedeki bütün adlar taranan alt modülse paket kenarı kurulmaz. En az
  biri değilse (nesne, `*`, taranmayan modül) kurulur.
- **B:** A gibi, ama `__init__.py` o adı modül düzeyinde açıkça başka bir şeye
  bağlıyorsa kenar kalır, çünkü Python önce özniteliğe bakar. Koşullu bağlama da
  sayılır (`TYPE_CHECKING` ve `__main__` blokları hariç): yüklemede çalışabilir.

**Seçim kuralı** (K21'dekinin aynısı): B, kesin döngülerin modül kümelerini A'ya
göre en az 3 projede değiştiriyorsa B, yoksa daha basit olan A.

**Etki (26 proje).** Hücreler döngü / modül / proje:

| | Bugün | A | B |
|---|---:|---:|---:|
| Kesin döngü | 42 / 247 / 16 | 27 / 138 / 11 | 27 / 138 / 11 |
| Ertelenmiş döngü | 39 / 2 536 / 20 | 44 / 1 578 / 21 | 44 / 1 578 / 21 |
| Kenar (modül çifti) | 25 795 | 24 572 | 24 573 |

- **Sonuç: A.** B kesin döngüyü hiçbir projede değiştirmiyor; bütün korpusta tek
  kenar farkı var: requests `help` → `__init__` (`from . import __version__`;
  `__init__` bu adı `.__version__` modülünün aynı adlı değişkenine bağlıyor).
- A'nın 27 / 138 / 11'i K21'in "alt modül import'ları sayılmasa" sayısıyla 26
  projenin hepsinde aynı.
- **Döngüler:** bugünkü 42 kesin döngünün 26'sı aynı modüllerle bulunmuyor. 17'si
  bütünüyle kalkıyor, 9'unun yerinde daha küçük döngüler kalıyor. Ertelenmiş
  döngünün sayısı artıyor, modülü azalıyor: yt-dlp'nin 986 modüllük iki döngüsü
  53 modüllük beş döngüye iniyor.
- **Ca/Ce:** 5 237 modülün 1 132'sinde (%21,6), 20 projede en az biri değişiyor,
  hepsi azalarak: Ca 201, Ce 933 modülde. instability 1 000 modülde değişiyor,
  133'ünde `null` oluyor. En büyük düşüşler: saleor `product` Ca 92 → 14 ve
  `account` 62 → 3, redash kökü 68 → 27, saleor `graphql.meta.resolvers` Ce 75 → 41.
- **Katman:** beyanı olan iki yerde ihlaller birebir aynı: `examples/layered_project`
  `LV-DIR` 1, `LV-SKIP` 3, `LV-CYCLE` 1; bu depo 2, 10, 0.
- **DCC etkilenmez:** takma ad kararı `_Resolver`'ı doğrudan çağırır
  (`project_module_predicate`), değişen `_targets`'ı değil.
- **Tarama kökü (K21 Karar 6):** kökü paket olan 22 projede iki adayda da fark sıfır.
- **click fe3ad76e:** ebeveyninde de aynı nedenle bir döngü var (`click ↔ core ↔
  decorators`, `core.py`'deki `from . import types`). A ile ikisinde de kesin döngü
  kalmıyor, kapı yeşil. K24'ün 180 commit'i yeniden koşuldu: 27 kırmızı 26'ya indi,
  değişen tek commit bu; 16 gerçeğin hepsi kırmızı, yeşilden kırmızıya dönen yok.

**Elle bakılan döngüler.** Döngüsü değişen 14 projenin her birinden en küçüğü
(eşitlikte alfabetik ilki). Döngüden silinen her kenarın ifadesine ve paketin
`__init__`'ine bakıldı. 14'ünde de alınan ad alt modülün kendisi, `__init__`'in
tanımladığı bir şey değil: sahteydi, gerçek bağımlılık kaybolmadı.

| Proje, döngü | Silinen kenarı kuran ifade | Kalan |
|---|---|---|
| requests, 7 modül | `api`: `sessions`; `utils`: `certs` | yok |
| fastapi, 9 | `applications` ve dördü daha: `routing`, `params` | 7 |
| attrs, 10 | `_make`, `_next_gen`, `setters`: `_compat`, `_config`, `setters` | yok |
| click, 3 | `core`: `types` | yok |
| flask, 8 | `app`: `cli`; `wrappers`: `json`; dördü: `typing as ft` | yok |
| sqlalchemy/orm, 35 | 23 modül: `attributes`, `base`, `exc`, `util`, `collections` | 5, 7 ve 2 |
| pandas `ops`, 2 | `array_ops`: `missing` | yok |
| yt-dlp `utils`, 3 | `_utils`: `traversal` | 2 |
| awscli `lightsail`, 2 | `push_container_image`: `helptext` | yok |
| netbox `netbox.tables`, 2 | `tables`: `columns` | yok |
| saleor `mutations.product`, 3 | `product_create`, `product_update`: `product_cleaner` | yok |
| redash, 5 | `query_runner`, `utils`, `requests_session`: `settings`, `utils` | yok |
| mealie `safehttp`, 2 | `fetch`: `flaresolverr` | yok |
| detectron2 `engine`, 2 | `defaults`: `hooks` | yok |

**Karar: A.** Kural yazılışa bağlı olmaktan çıktı: `from . import x`,
`import paket.x` gibi yalnızca `x`'e bağlar.

**Reddedilen: B.** Python'a daha yakın, ama `__init__` gövdesini çözümleyen ayrı
bir kural ister ve korpusta tek kenar değiştirir.

**Şema.** `docs/04` §1'e göre alan anlamı değişirse sürüm artar; scan 4 ve arch 2
yayımlandığı için ikisi de arttı:

- **`SCHEMA_VERSION` 4 → 5:** `modules[].ca`, `ce`, `instability`, `LV-CYCLE` ve
  `deferred_cycles` değişir. `verify` şema 4 taban raporunu taramadan reddeder,
  çıkış 1; kullanıcı tabanı yeni sürümle yeniden üretir. Artırılmasaydı hiç
  değişmeyen kodda `verify` bir döngüyü "gone", küçüğünü "new" gösterirdi
  (denendi). `explain --report` eski raporu okumaya devam eder.
- **`ARCH_SCHEMA_VERSION` 2 → 3:** kenarlar, `depth` ve `in_cycle` de değişir. Arch
  raporunu şemasına bakarak okuyan komut yok; kullanıcıya bedeli yok.
- **Artmayanlar:** advice, explain, diff (2) ve baseline (1). Alanlarının anlamı
  aynı; `diff` iki tarafı da aynı sürümle tarar.

**Yükseltme etkisi.** Döngünün kimliği modül listesidir, küçülen döngü yeni ad alır.

- **Baseline dosyası olan proje kırmızı olabilir.** Baseline kendi sayacını taşıdığı
  için sessizce okunur; küçülen döngü "yeni bulgu" olur ve ilgisiz bir PR'da kapı
  düşer (küçük bir git deposunda denendi). Korpusta 6 projede 11 yeni ad çıkıyor:
  sqlalchemy 3, pandas, yt-dlp ve detectron2 2'şer, fastapi ve netbox 1'er. Çare:
  yükseltirken `rlens baseline update`.
- **Baseline'sız `diff` ve Action etkilenmez:** iki taraf da yeni kuralla taranır.
- Yükseltmeden bağımsız, bugün de olan davranış: bir döngüyü kısmen çözen commit,
  kalan küçük döngü yüzünden kapıyı düşürür (aynı denemede görüldü).

**Baseline kararı (kullanıcı, 2026-12-27).** CHANGELOG'daki yükseltme notu yeter:
`rlens baseline update`. Kapının kuralı değişmez; kabul edilmiş bir döngünün alt kümesi
kendiliğinden kabul edilmiş sayılmaz. O fikir `FUTURE.md`'de.

**Maliyet ve sınırlar.**
- Paketin `__init__`'i `from . import x`'te gerçekten çalışır; yan etkisine duyulan
  bağımlılık artık bu yazılışta da görünmez.
- `__init__` adı `*` ile nesneye bağlıyorsa B de görmez. A'nın kenar kurmadığı
  1 393 ifadenin 34'ü `*` kullanan paketten alıyor (bu sayım ilk ölçümden sonra
  eklendi). Geçici, depoda olmayan bir betikle ada göre 15'e indirildi, onlar okundu:
  9'unda (hepsi mealie, `from mealie.routes._base import controller`) alınan
  şey fonksiyon. Fonksiyonun tanımlandığı modüle kenar yine var; `routes._base` bugün
  de hiçbir kesin döngüde değil, seçim değişmez.
- Taranmayan modül (dışlanan klasör, C uzantısı) nesneden ayırt edilemez: paket kenarı
  ve olası sahte döngü kalır. Korpusta sayılmadı.
- Döngülere tek kişi, Claude, baktı; değişen 26 döngünün 12'si okunmadı.

## K26 — `hotspots`: değişiklik sayısı × toplam karmaşıklık, eşiksiz

> **Durum: tanımı kullanıcı onayladı (2026-12-28), uygulandı; yayın: 3.2.0.** Tanım
> `docs/03` §2.2.1'de. Aşağıda "uygulama kararı" denenler Claude'un seçimidir.
> `HOTSPOTS_SCHEMA_VERSION` 1; öteki şemalar aynı.

**Soru.** Bulgu listesi kodun bugünkü halini gösterir, neyin önce ele alınacağını
söylemez. Hiç dokunulmayan karmaşık dosya ile her hafta değişen karmaşık dosya aynı
görünür.

**Karar: skor = değişiklik sayısı × `modules[].total_complexity`** (K23).

- **Değişiklik:** HEAD'den erişilen, birleştirme olmayan, pencerede kalan ve dosyaya
  dokunan commit. Dosyayı açan ve yalnızca adını değiştiren commit de sayılır.
- **Pencere:** HEAD'in commit tarihinden 365 gün geriye (`--days`).
- **Eşik, uyarı, koku, kapı, renk yok.** Çıktı bunun kötü kodun kanıtı olmadığını söyler.
- **Dormant:** pencerede hiç değişmemiş, dallı (karmaşıklığı 1'den büyük) dosyalar.

**Gerekçe ve sınırı.** Fikir Adam Tornhill'in hotspot yaklaşımından; kaynak metin bu
karar için yeniden okunmadı, alıntı yok. Sayısal dayanak A7'dir: bu çarpım boyutu
eşlenmiş dosyaları 0,612 [0,576; 0,648] ile ayırdı (8 proje), değişiklik sayısı tek başına
0,582 [0,523; 0,640]. **Bu bir keşif sonucudur, doğrulama değil:** 18 metrik tek tek
denendi, birinin tesadüfen geçmesi beklenir.

**Ölçümden farklar.** A7 sabit bir `T0`'da ölçtü ve yeniden adlandırmayı izlemedi; ürün
HEAD'de ölçer ve izler. A7'nin 0,612'si bu yüzden ürünün sıralaması için birebir ölçülmüş
bir değer değildir.

**Uygulama kararları.**

- **`git log` değil, plumbing** (`rev-list`, `diff-tree`): `diff.renames`,
  `log.showSignature`, `log.showRoot` gibi kullanıcı ayarları sayıyı değiştirmez. Benzerlik
  sınırı sabittir (`-M`, `-l1000`).
- **Kendi tarih süzgecimiz.** `git log --since` tarihi sıralı olmayan geçmişte erken
  durabilir (on commit'lik bir depoda denendi: penceredeki 2 commit yerine 1); `--since-as-filter` git 2.37 ister. Tarihi HEAD'inkinden sonra görünen ata
  sayılır: HEAD'den önce yapıldığı kesindir.
- **Adın yeniden kullanımı.** `A → B` taşındıktan sonra açılan `A` kendi sayısıyla başlar.
  Silinip yeniden açılan yol tek dosyadır. Paralel dalda eski ada yapılan değişiklik bugünkü
  ada yazılır. HEAD'e ulaşmamış taşıma yok sayılır.
- **Kopya izlenmez** (`-C` yok): kopyalanan ya da bölünerek açılan dosya kendi ilk
  commit'iyle başlar.
- **Çalışma ağacı.** Karmaşıklık diskteki dosyadan, sayı commit'lerden gelir. HEAD'de
  olmayan dosya sıralanmaz, commit edilmemiş değişikliği olan dosya dormant sayılmaz;
  ikisi de çıktıda ve JSON'da (`files_not_in_head`, `uncommitted_files`) söylenir.
- **Sığ klon.** Sınır commit'inin ebeveyni olmadığı için bütün dosyaları eklemiş görünür;
  sayılmaz. Uyarı yalnızca sınır pencerenin içindeyse verilir (`history_complete`).
- **Kısmi klon.** Git eksik içeriği kendiliğinden indirir; komut ağa çıkmasın diye bu
  kapatılır. İçerik eksikse yalnızca birebir taşımalar izlenir ve söylenir
  (`exact_renames_only`).
- **JSON tamdır,** `--top` yalnızca tabloyu keser: varsayılan 10 ile sessizce kesilmiş
  bir rapor yanıltırdı. Dormant listesi de tabloda 5, JSON'da tamdır.

**Ölçüm (2026-12-28).** Bu depo ile click, pipx ve healthchecks'in `_diff-trial`
klonları; pandas ve netbox korpusun sabit commit'lerinde, `_history` nesneleriyle. Git
süresi `read_history`'nin tek başına süresidir (aynı makine, üç koşunun en uzunu).

| Proje | Commit | Taranan dosya | Dormant | Git | İlk sıra |
|---|---:|---:|---:|---:|---|
| RefactorLens | 137 | 80 | 0 | 0,60 sn | `src/rlens/cli.py` 33 × 240 |
| click | 260 | 32 | 8 | 0,33 sn | `src/click/core.py` 63 × 562 |
| pipx | 822 | 82 | 2 | 0,38 sn | `src/pipx/package_specifier.py` 71 × 562 |
| healthchecks | 426 | 230 | 19 | 0,36 sn | `hc/front/views.py` 30 × 176 |
| pandas | 881 | 385 | 107 | 0,56 sn | `pandas/core/generic.py` 51 × 849 |
| netbox | 1 425 | 785 | 34 | 0,97 sn | `netbox/netbox/views/generic/bulk_views.py` 41 × 235 |

- Plan yazılırken yapılan geçici denemenin dört ilk sırası aynı çıktı. `cli.py` orada
  234'tü; 6 fark bu komutun kendi kodudur.
- **Bağımsız sayım:** her projede ilk 40 dosya (click'te değişen 20'nin hepsi) `git log
  --follow` ile tek tek sayıldı; 220 dosyanın 218'i aynı. Fark eden ikisi (click
  `_base_utils.py` 2'ye karşı 9, pipx `subprocess_runner.py` 12'ye karşı 48) `--follow`'un
  kopya saydığı, başka dosyadan bölünmüş dosyalardır (benzerlik %63 ve %56): bölen commit
  kaynak dosyayı silmiyor.
- Bütün komut pandas'ta 4,5, netbox'ta 6,3 sn sürdü (dosyalar önbellekte; ilk koşular 7,6
  ve 12,5), `scan` aynı yerde 18,6 ve 19,0 sn. Git'in payı 1 sn'nin altındadır.

**Maliyet.**
- Sıralama dosya düzeyindedir: büyük dosyanın hangi fonksiyonunun değiştiği görünmez.
- Bölünen dosyanın yeni parçası geçmişsiz başlar, olduğundan soğuk görünür.
- Toplu biçimlendirme commit'i de değişikliktir, ayıklanmaz. Korpusta ilk 10'a etkisi küçük,
  ilk sıraya etkisi yok (korpus eki); dormant listesine etkisi ölçülmedi.
- Commit alışkanlığı sayıyı değiştirir: işi tek commit'e sıkıştıran ekipte sayılar
  küçülür. Projeler arasında skor karşılaştırılmaz.

### K26 eki — `advise --by hotspot` (2026-12-29; yayın: 3.2.0)

**Kural.** Adaylar `advise`'ınkilerle aynıdır (eşik aşan sınıf ve fonksiyonlar); yalnızca
sıra değişir ve **turludur**: dosyalar yukarıdaki skora göre azalan sırada, ilk turda her
dosyanın en öndeki hedefi, ikinci turda ikincileri, böyle sürer. Dosya içinde ve eşit
skorda varsayılan sıra geçerlidir. Skoru 0 olan (değişmemiş ya da HEAD'de olmayan) dosyanın
hedefleri elenmez, bütün turlardan sonra gelir. Pencere sabit 365 gün; ağırlık ve eşik yok.
Prompt'a yalnızca dosyayı değiştiren commit sayısı girer, skor ve sıra girmez. Varsayılan
(`severity`) git'e bakmaz.

**Neden turlu.** İlk denemede sıra düz skor sırasıydı. Skor dosyanındır ve ilk sıradaki
dosyada en az 5 aday vardı: dört projede de ilk 5 hedefin 5'i tek dosyadan geldi.

**Ölçüm (`--dry-run` ile aynı seçim, ağsız).** Yukarıdaki `_diff-trial` klonları varsayılan
ayarlarla, bu depo kendi `rlens.yaml`'ıyla ve bu değişikliğin kodu içindeyken. "Farklı":
ilk 5'te olup `severity`'nin ilk 5'inde olmayan hedef.

| Proje | Aday hedef | `severity`: dosya | Düz sıra: dosya / farklı | Turlu sıra: dosya / farklı | İlk dosya (aday hedefi) |
|---|---:|---:|---:|---:|---|
| RefactorLens | 109 | 5 | 1 / 5 | 5 / 4 | `src/rlens/cli.py` 35 × 243 (12) |
| click | 30 | 3 | 1 / 2 | 5 / 3 | `src/click/core.py` 63 × 562 (5) |
| pipx | 188 | 4 | 1 / 5 | 5 / 4 | `src/pipx/package_specifier.py` 71 × 562 (19) |
| healthchecks | 36 | 4 | 1 / 5 | 5 / 2 | `hc/front/views.py` 30 × 176 (5) |

Seçilen hedeflerin daha yararlı öneri ürettiği ölçülmedi.

### K26 eki — eski adlar: küçük düzeltme ve bırakılan dal başına eşleme (2026-12-30; yayın: 3.2.0)

**Değişen.**

- **Silinip yeniden açılan, sonra taşınan dosya** silinmeden önceki sayısını korur: silinen
  dosya, adın sonraki ilk kullanımıdır. Kural yalnızca dosyaya dokunan commit'lerin yanında
  paralel dal yoksa uygulanır; öteki dosyalarda sayım eskisi gibidir.
- **Taşıma sınırı (`-l1000`) aşılırsa** uyarı çıkar, JSON'da `rename_limit_exceeded` doğru
  olur. Git bunu stderr'de söyler; çevrilmeyen ayar adı (`diff.renameLimit`) aranır.
- **Eksik geçmişte sayı alt sınır değildir.** Sığ klonda, kısmi klonda ve sınır aşılınca,
  eski adı başka dosya aldıysa onunki fazla çıkabilir. Bu yüzden modele "at least N"
  denmez; bulunan sayı ve gerçeğin farklı olabileceği yazılır.

**Etki.** 30 git geçmişinde (korpusun 26'sı; click, pipx, healthchecks ve bu depo; 365 gün ve
bütün geçmiş) tek dosyanın sayısı değişti: pipx'in bütün geçmişinde
`tests/pipx/test_env_parsing.py` 4 → 7. Süre aynı.

Ayarda kullanılmayan 20 000 rastgele geçmişte (git çıktısı taklit edilerek) eski kodun doğru
saydığı hiçbir geçmiş bozulmadı. 848 geçmişte sonuç değişti: 1039 dosyanın sayısı doğruya
yaklaştı, 12'sininki uzaklaştı. O 12 dosyanın geçmişini eski kod da yanlış sayıyordu.
Gerçek git ile kurulan 184 rastgele ekip akışında da bozulan yok; tek fark, eski kodun da
yanlış saydığı bir dosyanın 4 yerine 6 çıkması (doğrusu 1; aşağıdaki "aynı commit" sınırı).

**Bilinen sınırlar** (her biri gerçek git ile denendi; kullanıcıya `docs/commands.md`
söylüyor). Birleştirme commit'inin kendisindeki taşıma ve `git subtree add` izlenmez. Eski
ada yeni dosya konduktan sonra eski adı kullanan dalın değişiklikleri yeni dosyaya yazılır.
Taşıma ile eski ada yeni dosya aynı commit'teyse taşıma izlenmez. Taşıma pencereden eskiyse
eski adı kullanan dalın değişiklikleri yerini bulmaz. İki dalda ayrı açılan, ya da paralel
dalda silinip yeniden açılan dosyanın adı sonradan değişirse değişikliklerin bir kısmı eksik
kalır.

**Denendi, bırakıldı: dal başına eşleme.** Eski ad → bugünkü dosya eşlemesi her commit için
ayrı tutuldu, birleştirmenin içindeki taşımalar da okundu. Yeniden önerilmeden önce:

- **Kazanç küçük:** 30 gerçek geçmişin 2'sinde fark çıktı; netbox'ta varsayılan taramada
  olmayan 22 `migrations/` dosyası (bütün geçmişte 31) ve pipx'teki yukarıdaki dosya.
- **Yapay ekip geçmişlerinde** (denetçinin ölçümü, 282 geçmiş) eski kod 44, yeni kod 25
  sapma verdi.
- **İki denetimin ikisi de ciddi gerileme buldu:** önce `git revert`, sonra dalda yazılıp
  ayrı PR'a bölünen ve daldan silinen dosya (doğrusu 7, eski 7, yeni 1).
- **Kendi rastgele sınamamız bunu göstermedi:** 40 000 geçmişte yanlış yoktu, çünkü üreteç
  gerçek ekip akışlarını (PR bölme, squash, cherry-pick) kapsamıyordu.
- **Süre:** netbox'ta yaklaşık 1,7 kat; 300 dosyalık taşıma ve 20 birleştirmede 1 yerine
  11,8 sn (yönetici ölçümü).

### K26 eki — korpusta sınama (2026-12-31)

Tanım ve ürün değişmedi. 26 projenin sabit commit'leri, depo kökü, varsayılan ayar. Kayıt ve
yeniden üretme: `experiments/hardening/hotspots-corpus.md`.

- **Sağlamlık:** çökme, `null`, negatif değer ve yanlış rlens uyarısı yok. Komut 1,2-9,0 sn,
  git payı en çok 0,96 sn.
- **Sayım:** 7664 dosyanın 7608'inde `git log --follow` ile aynı commit'ler sayıldı. 56
  farkın 55'i ürünün izlemediği kopya, biri iki boş dosyanın eşleşmesi; açıklanamayan yok.
- **İlk 10** (dolu olan 22 proje, ortanca ortak dosya): yalnız karmaşıklıkla 8, yalnız
  değişiklik sayısıyla 7-8, 180 günle 8,5 (en az 4), 730 günle 9 (20 proje, en az 6).
- **Toplu commit'ler** (dosyaların %10, %25, %50'sinden çoğu) çıkarılınca ortanca hep 10; en az
  6, 8 ve 9. İlk sıra hiç değişmedi.

Bu ölçüm sıralamanın yararını göstermez.

Ölçümde bulunan hata, Python'un taranan koda verdiği uyarıların ekrana düşmesi, 3.2.0'da
düzeltildi.

**Açık sorular** (karar kullanıcınındır): varsayılan tarama `test/` dizinini de dışlamalı
mı; kopyalanarak açılan dosya kaynağın geçmişini almalı mı (yalnız yolov5'te ilk 10'u, 2
dosyayla, değiştiriyor).

## K27 — Açık ihlali giderebilecek taşıma `rejected` olmaz

> **Durum: kullanıcı onayladı, uygulandı (2027-01-01); yayımlanmadı.**
> `ADVICE_SCHEMA_VERSION` 2 → 3; öteki şemalar aynı.

**Soru.** Hedef `domain`'de, model `target_layer_after: infrastructure` diyor,
`domain → infrastructure` yasak: öneri her zaman `rejected` oluyordu. Ama hedefin modülü
`infrastructure`'ı zaten import ediyorsa kodu oraya taşımak ihlali giderebilir. Denetim
doğru olabilecek öneriyi reddediyordu.

**Karar.** Hedefin `violations` listesinde aynı yönde (`layers == [X, Y]`) bir `LV-DIR` ya da
`LV-SKIP` kaydı varsa bu kural reddetmez; `status` metrik bağlantısına göre `linked` ya da
`unlinked` olur ve ihlali adıyla anan bir not düşülür. Kayıt yoksa ret aynen kalır. Şemada
olmayan katman adı ve modelin `constraints_respected: false` beyanı yine reddeder.

**Ayrıntılar.**

- **`constraint_agreement` `null`'dır.** Liste modül düzeyindedir; ihlali yapan kod başka
  bir sınıfa ait olabilir. Araç taşımanın ihlali giderdiğini bilemez, not da "can remove"
  der. Modelin beyanı bu durumda ne doğru ne yanlış sayılır. Beyan `false` ise alan eskisi
  gibi `true`'dur.
- **`LV-LEAK` sayılmaz** (denetçi bulgusu). Bu kural annotation'daki adı projedeki sınıflarla
  yalnız ada göre eşler. Kendi `Order`'ını döndüren bir `domain` sınıfı, `infrastructure`'da da
  `Order` varsa import olmadan bu kaydı alıyor; yasak taşıma kabul ediliyor, not da modülün o
  katmanı kullandığını söylüyordu. Modül o katmanı gerçekten import ediyorsa kendi `LV-DIR`
  ya da `LV-SKIP` kaydı vardır (`allow_skip` kapalıyken). `LV-CYCLE` katman yönü değildir, o da sayılmaz.
- **`tentative` ihlal de sayılır**, notta yazar. Birden çok kayıtta ilki ve kalanların sayısı
  gösterilir.
- **İhlaller istemden değil hedeften okunur:** istemdeki liste 10 kayıtta kesilse de sonuç
  aynıdır. Katman kuralları hiç gönderilmediyse (`--no-arch-context`) katman denetimi eskisi
  gibi yapılmaz; ne ret ne not vardır.
- **Modele giden istemler aynıdır.** Not kullanıcı içindir.

**Seçenekler.**

- *Kuralı olduğu gibi bırakmak:* yanlış ret sürer.
- *Yön kuralını kaldırmak:* ihlali olmayan modülde yeni ihlal öneren taşıma da geçerdi.
- *`rejected` bırakıp not düşmek:* okuyan, oranları sayan ve `apply`'ın uyarısı öneriyi yine
  yanlış sayardı.

**Maliyet.** Modülün ihlali başka bir sınıftaysa, kötü bir taşıma da reddedilmeden geçer;
notu okuyup karar vermek kullanıcıya kalır. `rejected` oranı şema 2 ile 3 arasında
karşılaştırılamaz.

**Ölçülmüş etki.** Depodaki kayıtlarda etkisi yok.

- `experiments/v2/runs`: 99 koşu, 134 öneri, 2 `rejected`. İkisi de yön kuralından, aynı
  yanıttan (`qwen/qwen3.8-27b`, `OrderService`, `application → infrastructure`). Fikstür o
  günkü haliyle (d33f620) bugünkü kodla tarandı: bu modülün açık ihlali yok. Yeni kuralla da
  2'si `rejected` kalır.
- `bench/results`: `rejected` durumlu kayıt yok.
- `experiments/v2`'de açık katman ihlali olan tek hedefe (`ReportView`, `presentation →
  infrastructure`) `infrastructure`'a taşıma hiç önerilmedi. Kuralın gerçek modellerde ne
  sıklıkta işleyeceği bilinmiyor.

FINDINGS-2'deki `rejected` sayıları eski kuralla ölçüldü ve değişmez; yeni kuralla toplanacak
oranlarla karşılaştırılmaz.

**Aynı parçada, tanım dışı.** `apply` reddedilmiş öneriyi uygulamadan önce uyarır, notları
gösterir ve raporuna `advice_status` ile `advice_notes` alanlarını yazar (salt yeni alan;
`APPLY_SCHEMA_VERSION` 1).

## Korpustaki etki

26 projelik kalibrasyon korpusunda (13 738 sınıf, 39 485 fonksiyon+metot) şema
2 ile şema 3 aynı kod üzerinde karşılaştırıldı:

| Karar | Etki |
|---|---|
| K1 LOC | Fiziksel uzunluğu ≥ 5 olan fonksiyonların medyanında yeni LOC eskisinin %84.6'sı; en alt %10'da %40 veya daha az. `long_method` 2 054 → 1 550 (−%24.5): kaybolan 504 uyarının 40 satırı docstring, yorum ve boş satırlarla aşılıyordu. Tür bazında kayıp: ml_research −%29.0 (93 → 66), library −%28.7 (609 → 434), web_app −%25.8, cli −%20.9 — belge yoğun kod en çok cezalandırılıyordu. |
| K2 LCOM4 | 6 294 sınıf (%46) `0` → `null`. Başka hiçbir LCOM4 değeri değişmedi. |
| K3 DCC | 318 sınıfta (%2.3) toplam 345 referans eksildi; 239'u netbox'ta Django'nun `class Meta(BaseForm.Meta)` deyimi. DCC elle sayımında kesinlik %96.1 → %97.4 (152 referans, 31/36 sınıf birebir). |

## Şema 2 → 3 özeti

| Alan | Şema 2 | Şema 3 |
|---|---|---|
| `functions[].loc`, `methods[].loc` | fiziksel satır, boş/yorum/docstring dahil | kod token'ı içeren satır; boş, yorum, docstring hariç |
| `classes[].lcom4` (metotsuz sınıf) | `0` | `null` |
| `classes[].dcc` | kendi iç içe sınıflarını sayar | saymaz |

`verify`, şema 2 ve 3 raporlarını karşılaştırmayı reddeder (invariant). Bir
projeyi yeni sürüme geçiren kullanıcı `before` raporunu yeni sürümle yeniden
üretmelidir.

## Şema 3 → 4 özeti (3.0.0'da yayımlandı)

| Alan | Şema 3 | Şema 4 | Karar |
|---|---|---|---|
| `classes[].dam`, `dam_strict`, `cam`, `cam_skipped_reason` | var | yok | K19 |
| `data_class` kokusu | DAM ≥ 0.5 ister | erişimci sınıfın kendi attribute'unu döndürmeli | K19 |
| `classes[].public_interface.accessors` | ilk parametreden okuyan her tek satırlık metot | yalnızca kendi attribute'unu döndürenler | K19 |
| `functions[].loc`, `methods[].loc` | imzadaki `Doc("...")` belgesi dahil | hariç | K20 |
| `modules[].smells[].target` | `modül.fonk` | `modül:fonk` | K18 |
| `violations[]` içinde `LV-CYCLE` | bütün import'larla oluşan döngü | yalnızca modül başı import'larla oluşan | K21 |
| `deferred_cycles[]` | yok | ertelenmiş import'la kapanan döngüler ve kapatan import'lar | K21 |
| `functions[]`, `methods[]`: `cyclomatic_complexity_with_nested` | yok | CC, iç fonksiyonların karar noktalarıyla birlikte | K22 |
| `modules[]`: `function_count`, `class_count`, `total_complexity` | yok | modül boyutu; toplam karmaşıklık dosyanın bütün karar noktaları + 1 | K23 |
| `modules[].ca`, `ce`, `instability` | paket içi modül önekinsiz ada bağlanır, `__init__.py`'de göreli import bir seviye fazla çıkar | Python'un import kuralı | K21 |

**Korpus etkisi (Faz A bitiş denetimi, 2026-12-22).** Her değişikliğin korpus
ölçümü kendi kararında: K19 `results/data-class-gate.json`; K20 fastapi'de
fonksiyonların toplam LOC'u 11 315 → 5 464, diğer 25 projede değişiklik yok;
K21 kesin döngü 33 / 425 modül → 42 / 247, ertelenmiş 39, 5 237 modülün
1 912'sinde Ca ya da Ce değişti; K22 170 fonksiyon CC < 10, içindekilerle
≥ 10; K23 yeni alanlar, var olan değer değişmez; K18 yalnızca hedef biçimi.
Korpus envanteri (`corpus.py inventory`, 26 proje) 2026-12-22'de bugünkü
kodla yeniden üretildi: `results/corpus-inventory.json` 2026-12-19'daki
(K19) dosyayla birebir aynı. Envanterin saydığı modül, sınıf, fonksiyon,
metot, mantık satırı ve koku sayılarını K20–K23 değiştirmedi.

**`verify` şema 3 tabanını reddeder** (K19 Karar 3). 2026-12-22'ye kadar
yalnızca "Not comparable" uyarısı basıp sayıları "bilgi için" gösteriyor ve
0 ile çıkıyordu. Artık taramadan önce durur, çıkış kodu 1: hangi raporun
hangi şemada olduğunu ve tabanın bu sürümle nasıl yeniden üretileceğini
söyler (`tests/test_cli.py::TestVerifyCommand::test_older_schema_*`).
`diff_reports` kütüphane düzeyinde uyumsuzluğu işaretlemeye devam eder;
`diff`, `apply` ve `loop` iki tarafı da kendisi tarar.

## Şema 4 → 5 özeti (yayın: 3.1.0)

| Alan | Şema 4 | Şema 5 | Karar |
|---|---|---|---|
| `modules[].ca`, `ce`, `instability` | `from paket import altmodül` pakete de bağımlılık sayılır | yalnızca alt modüle | K25 |
| `violations[]` içinde `LV-CYCLE`, `deferred_cycles[]` | paket kenarı döngü kapatabilir | paket kenarı yalnızca `__init__`'ten bir ad alınınca vardır | K25 |
| `violations[]` içinde `LV-DIR`, `LV-SKIP` | katmanı aşan `from paket import altmodül` iki ihlal: pakete ve alt modüle | yalnızca alt modüle | K25 |

Alan yapısı aynıdır. `verify` şema 4 tabanını reddeder.

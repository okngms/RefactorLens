# Ürün yol haritası

**Durum:** aktif kapsam belgesi (2026-12-19). `docs/STATUS.md` "Sıradaki iş"
buraya işaret eder. `docs/02` ve `docs/03` plan belgeleri olarak durur; bu
belgeyle çeliştikleri yerde bu belge geçerlidir.

## Ürün tanımı

RefactorLens iki katmanlı bir üründür:

1. **Ölçüm katmanı (temel).** Python kodunun tasarım metrikleri, kokuları,
   bağımlılıkları ve zaman içindeki değişimi. Model ve anahtar gerektirmez;
   `scan`, `arch`, `diff`, ratchet ve GitHub Action tek başına kullanılabilir
   kalır.
2. **Yapay zekâ katmanı (üstte).** Ölçümlere dayanan öneri (`advise`), öneriyi
   izole branch'te deneme (`apply`, `chartests`, `loop`) ve modelin tahminini
   doğrulama (`verify`). Bu katmanın değeri ölçümün doğruluğuna bağlıdır; bu
   yüzden ölçüm önce sağlamlaşır.

Üç kullanıcı tipi de hedeftir ve bağımlılık sırasıyla ele alınır: önce tek
geliştirici (kurulum, anlaşılır çıktı, öneri), sonra ekip (PR'da `diff`,
ratchet, Action), sonra teknik lider (geçmiş, hotspot, rapor).

Bizi ayıran şey yapay zekâ katmanının doğrulama kısmıdır: modelden ölçülebilir
tahmin almak, öneriyi testlerin arkasında denemek ve tahmini ölçerek
puanlamak. Benzer araçlarda (aşağıda "Piyasa") ölçüm genişliği bizden fazla;
o alanda yarışılmaz, fikir alınır.

## Kapsam kararları (kullanıcı)

| Tarih | Karar |
| --- | --- |
| 2026-11-11 | Tez çalışması askıda; öncelik sağlam bir ürün. Tez, ürün kilometre taşından sonra yeniden ele alınır. |
| 2026-11-11 | LensBench v1 pilot olarak kapandı (ön kayıt N9). Kayıtlar korunur. Ön kayıt §8'deki dondurma kalktı. |
| 2026-11-16 | Ürün iki katmanlı: ölçüm temel, yapay zekâ onun üstünde. Üç kullanıcı tipi de hedef. |
| 2026-11-16 | Python'da güvenilmeyen metrikler çıkar: DAM ve CAM Python analizöründen kaldırılır. Tip bilgisi olan diller için şemada yerleri kalabilir. |
| 2026-11-16 | 2.4 komutları tek başına yayımlanmaz; Faz A'nın metrik düzeltmeleriyle aynı sürümde çıkar (kullanıcı eski metriklerle bir sürüm, hemen ardından şeması değişen ikinci bir sürüm görmesin). |
| 2026-11-16 | Önce Python bitirilir (Faz A–E), diğer diller ondan sonra (Faz F). C# hazırlığı da Faz E'den önce başlamaz. |
| 2026-11-16 | Jupyter defterleri (`.ipynb`) kapsam dışı. Araç paket tarzı Python kodunu ölçer. |
| 2026-11-16 | Python'da isimle çözümleme kalır (kilitli "yalnızca `ast`" kararı). Tip çıkarımı eki bekler. |
| 2026-11-16 | Benzer araçlardan ölçüm tarafında fikir alınır; yapay zekâ katmanı kendimiz geliştirilir. |
| 2026-12-20 | **İlk kararlı ürün sürümü 3.0.0'dır; o zamana kadar PyPI'a yeni sürüm çıkmaz.** 3.0.0, Faz A ve 2.4 komutlarıyla birlikte Faz B'de yayımlanır ve README ile CHANGELOG'da ilk kararlı ürün sürümü olarak tanıtılır. Eski sürümler silinmez (PyPI bir dosya adını silinse de yeniden kabul etmez; 1.0.0 zaten kullanıldı). |
| 2026-12-22 | A7 sonucu kabul edildi. `total_complexity` için eşik konmaz: etki sıralama için yararlı, uyarı için küçük; büyük modüllerin 73/74'ünde zaten bulgu var (K23). Faz D'de kullanılır. |
| 2026-12-22 | A8: `god_class` kapısı değişmez (A7 belirsiz). Kullanıcıya görünen metinler "büyük ve belki odaksız, yakından bakın" anlamına çekilir. Tanım Faz C'den sonra yeniden ele alınır. |
| 2026-12-22 | README'ye yazılır: LCOM4 ve `god_class`'ın hata geçmişiyle ilişkisi doğrulanamadı. |
| 2026-12-22 | A9 "bekler"e taşınır. |
| 2026-12-22 | Faz D'de ilk iş hotspots. Gerekçe A7'nin **keşif** sonucu (karar gerekçesi olarak ön kayıtlı değildi): boyut kontrollü sıralamada en güçlü ayrım "önceki değişim sayısı × `total_complexity`", 0,612 [0,576; 0,648]. |
| 2026-12-28 | **Faz C kapandı.** Action bu depoda ve üç dış projenin kullanıcının hesabındaki **kopyalarında** denendi; gerçek ekip kullanımı denenmedi ve Faz E ölçütüne kaldı. Sıradaki iş Faz D'nin ilk işi `hotspots`. |
| 2026-12-28 | **`hotspots` tanımı onaylandı:** son 12 aydaki değişiklik sayısı × `total_complexity`, eşiksiz; koku çarpanı girmez. Ayrıntı `docs/03` §2.2.1 ve K26. |
| 2026-12-19 | Kullanıcı planlamayı bu belgeye göre devretti. Bu belgedeki "karar verildi" maddelerinin bir kısmı Claude'un önerisidir ve kullanıcı tarafından tek tek onaylanmadı; aşağıda **(öneri)** ile işaretli. Kullanıcı istediği maddeyi "onay bekliyor"a çevirebilir. |

## Çalışma kuralları

- AGENTS.md'deki kilitli kararlar ve invariant'lar geçerlidir. Bir kilitli
  kararı değiştirmek yalnızca kullanıcının açık kararıyla ve bu belgeye
  yazılarak olur.
- **"karar verildi"** yazan işler uygulanır. **"onay bekliyor"** yazan işler
  uygulanmaz; sırası gelince kullanıcıya sorulur. **"yapılmaz"** yazanlar
  önerilmez.
- Metrik ekleyen, çıkaran ya da anlamını değiştiren her iş: tanım kararı
  (`docs/v2-tanim-kararlari.md`, K19'dan devam), elle hesaplanmış altın değer,
  test ve korpus ölçümü. Yeni ölçü ilk sürümde eşiksiz ve kokusuz raporlanır;
  eşik ya da uyarı korpus ölçümünden sonra gelir.
- **İsme dayanan ölçüler** (öneri): eklenmeden önce kesinlikleri elle sayımla
  ölçülür (DCC'de yapıldığı gibi) ve tek başına uyarı üretmezler; uyarı ancak
  sayım tabanlı bir ölçüyle birlikte verilir.
- **Rapor şeması tek seferde değişir.** Faz A'nın ilk şema değişikliği
  `schema_version`'ı 4'e çıkarır; Faz A'nın sonraki işleri aynı
  yayımlanmamış şema 4'e girer ve şemayı yeniden artırmaz. Şema 4, Faz B'deki
  sürümle yayımlanır.
- **Başka araçlardan kod kopyalanmaz.** Fikir ve tanım alınabilir; kaynağı
  belgeye yazılır. Özellikle AGPL lisanslı araçlardan (repowise) kod alınmaz;
  RefactorLens MIT'tir.
- `bench/results/` altındaki pilot kayıtları silinmez, değiştirilmez.

## Fazlar

### Faz A — Ölçümü düzelt (şema 4) · karar verildi

| # | İş | Durum | Kanıt ve not |
| --- | --- | --- | --- |
| A0 | 2026-11-11'deki yerel, commit'lenmemiş 2.4.0 hazırlığını "yayımlanmamış" hale getir: `__version__` 2.3.0'a döner, `CHANGELOG.md`'deki 2.4.0 başlığı "Unreleased" olur; README'deki "v2.4.0 released" ifadeleri düzeltilir (AGENTS.md 2026-12-19'da düzeltildi). Hazırlıktaki diğer belge düzeltmeleri (STRUCTURE sağlayıcılar, `docs/02` Aşama 6 ölçütü, FUTURE "Deneyler") kalır. `rlens diff` tablo çıktısındaki `[yellow]+[/]` hatası düzeltilir (`cli.py` 1207 ve 1209, `markup=False`), terminal çıktısını sınayan testle. | karar verildi | 2026-11-16 kararı: 2.4 tek başına yayımlanmaz |
| A1 | DAM ve CAM Python analizöründen çıkar. `data_class` DAM'sız yeniden tanımlanır. İkisi prompt'tan, izinli tahmin metrikleri listesinden ve rapordan çıkar. Şema 4'e geçiş bu işle başlar. | **bitti** (2026-12-19, K19) | CAM tipik projede sınıfların %28'inde hesaplanıyor, %16'sında bilgi veriyor; DAM adlandırma alışkanlığını ölçüyor (K7, K12, `coverage.md`) |
| A2 | Prompt hataları (dondurma kalktığı için artık düzeltilebilir): LOC etiketi `# physical lines` yanlış (K1'den beri); fonksiyon hedefinde izinli metrik listesi sınıf metriklerini de içeriyor, hedef türüne göre liste. | **bitti** (2026-12-19) | `FUTURE.md` "v2.4 prompt revizyonu için birikenler" (friction F2, F3) |
| A3 | Şema 4 paketinin bekleyen iki maddesi: LOC imzaya gömülü belgeyi (PEP 727 `Doc(...)`) saymasın; modül fonksiyonlarının koku hedefi `modül.fonk` → `modül:fonk` (K18). | **bitti** (2026-12-19, K20 ve K18 eki) | fastapi'de fonksiyonların toplam LOC'u 11 315 → 5 464; diğer 25 projede değişiklik yok |
| A4 | Döngülerde ayrım: modül başı import'larla oluşan kesin döngü / yalnızca fonksiyon içi, koşullu ya da `TYPE_CHECKING` altındaki import'la kapanan döngü. İkincisinde ilgili import'un dosyası ve satırı gösterilir; kesin ihlal değil, bilgi düzeyinde başlar. | **bitti** (2026-12-19, K21) | Korpusta kesin döngü 33 / 425 modül → 42 / 247, ertelenmiş 39 (kapatan import'un dosya ve satırıyla). Import çözümü de düzeltildi: 5 237 modülün 1 912'sinde Ca ya da Ce değişti. Eski not (571'de 220) yeniden üretilemedi (K21) |
| A5 | İç içe fonksiyonların karmaşıklığı. Mevcut CC'nin anlamı değişmez; dış fonksiyona "içtekilerle birlikte" ikinci bir değer eklenir (tanım kararıyla; ayrı birim olarak raporlamak tanım kararında gerekçesiyle reddedilir ya da seçilir). | **bitti** (2026-12-20, K22; yalnızca JSON'da, `verify`/`diff` notuyla) | 170 fonksiyon bugün CC < 10, içindekilerle ≥ 10 (21 proje); yt-dlp `build_format_selector` 3'e karşı 126 |
| A6 | Modül boyutu: modüldeki fonksiyon sayısı, sınıf sayısı ve toplam karmaşıklık. İlk sürümde eşiksiz. | **bitti** (2026-12-20, K23; yalnızca JSON'da). Eşik konmaz (kullanıcı kararı, 2026-12-22): A7'de etki var (S3: 8 proje, C 0,572 [0,511; 0,634]) ama uyarı için küçük; Faz D'de kullanılır | 83 modül (17 proje) ≥ 20 fonksiyon ve toplam CC ≥ 50; modül düzeyinde uyarı yok, ama neredeyse hepsinde fonksiyon ya da sınıf bulgusu var (düzeltme, K23). Satır sayısı tek başına yanıltıcı (veri tabloları) |
| A7 | **Hata geçmişiyle doğrulama** (`experiments/`, ürün kodu değil): korpus projelerinde dosyalar geçmiş bir commit'te ölçülür, sonraki pencerede aldıkları hata düzeltme commit'leri sayılır. Her metriğin sonradan hata alan dosyaları ayırt edip etmediği, **dosya boyutu kontrol edilerek** ölçülür. Soru, yöntem ve eşik ölçümden önce yazılır. Sonuç A8'i ve LCOM4'ün yerini belirler. | **ölçüldü** (2026-12-22, `experiments/hardening/defect-history.md`): S1 LCOM4 belirsiz (5 proje), S2 belirsiz, A7 A8'i belirlemez; S3 `total_complexity` var | Yöntem repowise'ın yayımladığı ölçümden (21 proje; AUC 0,737; yalnızca dosya boyutu 0,742). Literatür: El Emam ve ark. 2001 (boyut kontrolü), Rahman ve Devanbu 2013 |
| A8 | `god_class`'ın yeniden ele alınması (K4 süreciyle; durumsuz metot oranı kanıt alanı adayı). | **bitti** (2026-12-22, kullanıcı kararı): kapı değişmez, çünkü A7 belirsiz (G1: 7 proje, RF +0,008 [−0,065; 0,182]; G2: 8 proje, −0,015 [−0,161; 0,256]). Kullanıcıya görünen metinler yumuşatıldı: terminal notu, `explain --no-llm` cümlesi, README. Tanım **Faz C'den sonra** yeniden ele alınır (K4 ve K17 notları) | A7 belirlemedi. LLM etiketlemesinde isabet ~1/10 (K17); ≥ 20 metotlu sınıfların %8,5'inde metotların yarısı `self` kullanmıyor |

**Bitti ⇔** her iş için tanım kararı yazılı; altın değerler ve testler yeşil;
korpus yeniden tarandı ve etkisi belgelendi; `verify` şema 3 raporlarını
anlaşılır bir hatayla reddediyor.

**Denetim (2026-12-22): dört ölçüt tutuyor, Faz A bitti.**
- Tanım kararı: A1 K19, A3 K20 ve K18 eki, A4 K21, A5 K22, A6 K23, A7 ön kayıt
  (`defect-history.md`), A8 K4 ve K17 ekleri. A0 ve A2 metrik anlamını
  değiştirmedi (sürüm durumu ve prompt etiketi); tanım kararı gerekmiyor.
- Testler: dört kontrol yeşil (2249 paket testi, 10 atlandı; 91 fikstür testi).
- Korpus: envanter bugünkü kodla yeniden üretildi, 2026-12-19 dosyasıyla birebir
  aynı; her işin korpus etkisi kendi kararında, özeti
  `docs/v2-tanim-kararlari.md` "Şema 3 → 4 özeti".
- `verify`: **eksikti, tamamlandı.** Şema 3 tabanıyla yalnızca "Not comparable"
  uyarısı basıp 0 ile çıkıyordu; artık taramadan önce hatayla duruyor (çıkış 1)
  ve tabanın nasıl yeniden üretileceğini söylüyor (iki test).

### Faz B — Yayın ve ilk kullanım · karar verildi · bitti (2026-12-24)

**Kanıt (2026-12-24 denetimi):** `v3.0.0` etiketi ae9f6b0'ı gösteriyor; test
(Python 3.11-3.14) ve yayın işleri yeşil; PyPI'da 3.0.0 wheel ve sdist var
(2026-12-23). PyPI'dan temiz venv'e kurulumdan sonra `scan .`, `explain .
--no-llm` ve `advise . --dry-run` 0 ile bitti. Paketteki 74 `.py` dosyası
depodakiyle aynı. README komut tablosunun CLI ile aynılığını
`tests/test_docs.py` denetliyor.

- Faz A ile 2.4 komutları (`apply`, `chartests`, `loop`, `diff`, `baseline`,
  Action) tek sürümde yayımlanır: **3.0.0, ilk kararlı ürün sürümü**
  (kullanıcı kararı, 2026-12-20). O zamana kadar PyPI'a yeni sürüm çıkmaz.
  README ve CHANGELOG 3.0.0'ı ilk kararlı ürün sürümü olarak tanıtır.
  Etiketi ve yayını kullanıcı yapar.
- README kullanıcıya göre yeniden yazılır: ne işe yarar, kurulum, ilk tarama,
  çıktının nasıl okunacağı; araştırma ayrıntıları ayrı belgeye taşınır.
  **Bitti (2026-12-23):** `docs/metrics.md`, `docs/commands.md`,
  `docs/research.md`; `tests/test_docs.py` koddan ayrışmayı yakalıyor.
- `rlens scan .` çıktısının sonunda "sıradaki adım" yönlendirmesi.
  **Bitti (B1, 2026-12-22):** yalnızca etkileşimli terminalde; boru ve
  `--format json` görmez.
- En sık üç kullanıcı hatası (config bulunamadı, 0 dosya, sağlayıcı ya da
  anahtar yok) için anlaşılır hata mesajı ve testi. **Bitti (B1,
  2026-12-22):** config yoksa bilgi satırı (hata değil); 0 dosyada neden ve
  desenlerin geldiği config; model ya da anahtar ilk istekten önce
  denetleniyor. Ek (kullanıcı, B1): köşeli parantezli yollar rich
  biçimlendirmesinde kaybolmuyor; `verify` şema hatası `git stash pop`
  adımını söylüyor.
- **Genel OpenAI uyumlu sağlayıcı**: adres ve anahtarla her uyumlu servis.
  Kullanıcı kendi modelini bağlar. **Bitti (B2, 2026-12-22):**
  `provider.name: openai_compatible`; `base_url` zorunlu, `api_key_env`
  değişkenin adı (yoksa anahtarsız istek); anahtar config'e yazılamaz.
- Yapay zekâ katmanının dayanıklılığı: boş, anlamsız ya da kesik yanıt,
  kota ve zaman aşımı kullanıcıya anlaşılır biçimde bildirilir (pilotta
  görülen hatalar: N4, N8, N9). **Bitti (B2, 2026-12-22):** her mesaj ne
  olduğunu ve ne yapılacağını söylüyor; `advise`'da biten hedefler kalıyor,
  rapor kısmi olduğunu ve nedenleri yazıyor; okunamayan yanıt önbelleğe
  yazılmıyor; sunucunun geri yansıttığı anahtar `***`.
- **Bitti ⇔** temiz bir ortamda `pip install` ve README'deki ilk üç komut
  hatasız çalışır; README'de yayımlanan sürümün bütün komutları var; sürüm
  PyPI'da.

### Faz C — Ekip kullanımı · karar verildi · bitti (2026-12-28)

- Action ve ratchet önce bu depoda, sonra 3–5 gerçek Python projesinde
  çalıştırılır. Yanlış alarmlar ve takılma noktaları kayda geçer ve düzeltilir.
- **Bitti ⇔** kendi depoda ve en az üç dış projede Action çalışıyor; kayıt
  `docs/` altında.
- **Kanıt (2026-12-28):** Action bu depoda (PR #1,
  #2, #3) ve click, pipx, healthchecks'in **kullanıcının hesabındaki kopyalarında**
  (3.1.0; üç PR, dört koşu) beklenen sonucu verdi. Kopyalardaki PR'lar gerçek
  commit'lerden hazırlandı; projelerin kendi depolarında ya da kendi ekipleriyle
  denenmedi. Kayıt: `docs/action-denemeleri.md`.
- **Kapanış (kullanıcı kararı, 2026-12-28):** ölçütteki "dış proje" kopyalarla
  karşılanmış sayıldı. Gerçek ekip kullanımı Faz E ölçütüne taşındı.

### Faz D — Zaman ekseni · karar verildi

- **İlk iş: `hotspots`** (kullanıcı kararı, 2026-12-22), sonra `history`
  (`docs/03` Aşama 1-2): değişim sıklığı × karmaşıklık. Literatürde en güçlü
  kanıtı olan aday (aşağıda). Gerekçe A7'nin **keşif** sonucu, ön kayıtlı
  doğrulayıcı soru değil: uygun 11 projenin 8'inde boyut kontrollü sıralamada "önceki
  değişim sayısı × `total_complexity`" 0,612 [0,576; 0,648], tek başına
  önceki değişim 0,582 (`experiments/hardening/defect-history.md`).
  **Karmaşıklık ekseni `modules[].total_complexity`'dir** (K23, kullanıcı
  kararı, 2026-12-20): değişim sıklığı gibi dosya düzeyindedir ve sınıfsız
  dosyada da tanımlıdır. `docs/03` §2.2'deki formülün WMC'si bunun yerine geçmez.
  **Tanım onaylandı, komut (2026-12-28) ve `advise --by hotspot` (2026-12-29) kodlandı
  (K26), korpusta sınandı (2026-12-31, `experiments/hardening/hotspots-corpus.md`);
  yayımlanmadı.** Üç parça da bitti; sürüm kullanıcıya sorulacak.
- **Birlikte değişen dosyalar** **(öneri)**: "bu dosya genelde şununla birlikte
  değişir, ama bu değişiklikte yok". `diff`'e ve hotspot'a girer. Fikir
  code-maat ve repowise'dan.
- `advise`'ın hedefi hotspot sırasına göre seçebilmesi (`advise --by hotspot`). Kodlandı
  (2026-12-29), yayımlanmadı.
- Tek dosyalık HTML rapor (`docs/03` Aşama 3).
- **Bitti ⇔** her özellik için `docs/03`'teki ölçüt; birlikte değişim için
  korpus ölçümü.

### Faz E — "Python tarafı tamam" kararı · onay bekliyor

- Ölçüt önerisi: Faz A–D bitti; gerçek ekip kullanımının en az bir aylık
  kaydı var; açık "yanlış alarm" kaydı kabul edilebilir düzeyde.
- Gerçek ekip kullanımı Faz C'den buraya kaldı (kullanıcı kararı, 2026-12-28):
  Faz C'nin dış projeleri kopyaydı, kendi ekipleri Action'ı kullanmadı.
- Karar kullanıcınındır. LensBench v2'nin tetikleyicisi bu karardır
  (`FUTURE.md`).

### Faz F — Diğer diller · onay bekliyor (Faz E'den önce başlamaz)

- Çekirdek ile Python analizörünün ayrılması (`docs/03` Aşama 0).
- Önce C#, sonra Java. Çekirdek metrikler her dilde aynı ad ve anlamla;
  dile özgü metrikler yalnızca o dilin analizöründe. DAM ve CAM tip bilgisi
  olan dillerde yeniden değerlendirilir.
- **Açık kararlar (kullanıcı):** AGENTS.md'deki "Python only" ve "yalnızca
  `ast`" kilitli kararlarının nasıl güncelleneceği; dil başına derleyici aracı
  (doğruluk) mı, çok dilli ayrıştırıcı (tek paket) mı; yayın kanalları.

## Bekleyenler ve yapılmayacaklar

| İş | Durum | Not |
| --- | --- | --- |
| Test kurcalama kontrolleri (`diff` ve `apply`: silinen ya da atlanan test, susturulan lint/tip denetimi) | onay bekliyor | skylos `done` benzeri; küçük iş |
| Modül toplulukları (import grafiğinden kümeler, paket yapısıyla uyum) | onay bekliyor | pyscn'den. Katman beyanı olmayan projelerde mimari yorumu; önce korpusta ölçülmeli |
| Kalıtım (proje içi derinlik alt sınırı, alt sınıf sayısı, çoklu kalıtım), yalnızca bilgi amaçlı | onay bekliyor | Taban referanslarının %80'i tek sınıfa çözülüyor; değerler çerçeveye çok bağlı |
| Bilişsel karmaşıklık | onay bekliyor | CC ile sıra korelasyonu 0,97; CC ≥ 10 ya da iç içelik ≥ 4 en kötülerin %87'sini zaten yakalıyor |
| Ajan entegrasyonu (`verify`/`apply`'ı MCP ya da skill olarak sunmak) | onay bekliyor | Benzer araçların hepsi bunu yapıyor; 2026-11-16 kararı yapay zekâ katmanını kendimizin geliştirmesi |
| Kök paket adının `pyproject.toml`'dan okunması (`root_package`, K18; eski A9) | bekler | Kullanıcı kararı 2026-12-22; `FUTURE.md`'de "istenirse" |
| Modül gövdesi ölçümü | bekler | 5.237 modülün 47'sinde (%0,9) gövde karmaşıklığı ≥ 5; önce betik ağırlıklı ayrı bir korpus |
| Test kapsamı okuma | bekler | Değerlendirilmedi |
| Tip çıkarımı eki (`[typed]`) | bekler | Kilitli "yalnızca `ast`" kararı |
| Katman çıkarımı (klasör adlarından) | bekler | Katmanlı yapının yaygınlığı ölçülmedi |
| Jupyter defterleri | yapılmaz | 2026-11-16 kararı |
| Ölü kod, kod tekrarı | yapılmaz | pyscn ve skylos bu alanda çok ileride |
| Tek bir 0–100 kalite puanı | yapılmaz | Tutturulacak sayıya dönüşür; pyscn, bilerek kötü yazılmış fikstürümüze B verdi |
| LensBench v2 ve FINDINGS-3 | bekler | Faz E kararından sonra, yeni ön kayıtla (`FUTURE.md`) |

## Piyasa (2026-11-16 taraması)

Kaynak: PyPI kayıtları ve araçların kendi belgeleri; GitHub yıldız sayıları
doğrudan alınamadı. Rakamlar araçların kendi beyanıdır.

| Araç | İlk sürüm | Lisans | Ne yapıyor | Bizim için |
| --- | --- | --- | --- | --- |
| pyscn | 2025-09 | MIT | Ölü kod, tekrar, karmaşıklık, CBO, LCOM4, katman kuralları, modül toplulukları, hotspot, 0–100 puan, HTML; ajanlara MCP ile bağlanır | En yakın ölçüm rakibi. Fikir: modül toplulukları |
| skylos | 2025-05 | Apache-2.0 | Ölü kod, güvenlik; ajan değişikliği için `done` kapısı (testleri koşar, silinen ya da zayıflatılan testleri yakalar) | Test kapımızın kapsamlı bir benzeri. Fikir: test kurcalama kontrolleri |
| repowise | 2026-03 | AGPL-3.0 | Kod ve git geçmişi indeksi; dosya sağlık puanı, hotspot, birlikte değişim, sahiplik | Fikir: hata geçmişiyle doğrulama ve birlikte değişim. Kod alınmaz |
| radon, wily, xenon | 2012–2018 | — | Fonksiyon metrikleri; wily git geçmişi boyunca | Eski nesil; son sürümleri 2023–2024 |
| complexipy, tach, import-linter | 2019–2024 | — | Bilişsel karmaşıklık; modül sınırları | Dar kapsamlı |

Taranan açık kaynak araçların belgelerinde görülmeyen, bize özgü kalan kısım:
modelden metrik tahmini alıp doğrulamak, tahmin tutmayınca geri bildirimle
yeniden denetmek, refactoring türünü ve geride kalan sarmalayıcıyı tespit
etmek, taşındı/silindi ayrımı.

**Literatür (değişim geçmişi):** Rahman ve Devanbu (ICSE 2013) ve Majumder ve
ark. (2020, 700 proje) süreç metriklerinin hataları kod metriklerinden daha
iyi öngördüğünü bildiriyor. Tornhill ve Borg (2022) düşük kaliteli kodda daha
çok hata ve daha uzun çözüm süresi bildiriyor; ölçüm tek bir ticari aracın
puanına dayanıyor.

## Ölçümlerin kaynağı

Faz A ve "Bekleyenler"deki korpus sayıları 2026-11-11'de keşif amaçlı, ön
kayıtsız bir ölçümden gelir (26 projelik `corpus.txt`); ölçüm betiği depoda
değildir. Bir iş uygulanırken sayılar depodaki bir betikle yeniden üretilir ve
tanım kararına o çıktı yazılır.

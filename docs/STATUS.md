# STATUS — 2027-01-01

## Sürüm
**3.2.0 PyPI'da (2027-01-01; aynı gün doğrulandı).** `hotspots`, `advise --by hotspot` ve
denetçi düzeltmeleri (A, A2, B); scan şeması 5, arch 3, diff 2, advice aynı, hotspots 1.
`v3.2.0` etiketi bbd081c'yi gösteriyor; main testleri (Python 3.11-3.14, koşu 53126929150)
ve etiketin test ve yayın koşusu (53127287233) yeşil, PyPI'da wheel ve sdist var. PyPI'dan
temiz venv'e kurulumda (Windows) `rlens 3.2.0 (report schema v5)`; kurulan paketle yalnız
`--version` denendi, öteki komutlar denenmedi.
**3.1.0 PyPI'da (2026-12-27; aynı gün doğrulandı).** K24, K25 ve ekip belgesi; scan
şeması 5, arch 3, diff 2. `v3.1.0` etiketi 27bfa20'yi gösteriyor; etiketin test
(Python 3.11-3.14) ve yayın işleri ile main koşusu yeşil, PyPI'da wheel ve sdist var.
PyPI'dan temiz venv'e kurulumda (Windows, Python 3.14) `rlens 3.1.0 (report schema
v5)`; `scan .`, `arch .`, `explain . --no-llm` ve `advise . --dry-run` 0; `verify`
şema 4 raporunu reddediyor (1). Kurulan paket satır sonları dışında etiketin
`src/rlens`'iyle aynı; sdist'te `bench/results`, `.env`, `.claude` ve `.cursor` yok.
**3.0.1 PyPI'da (2026-12-25; aynı gün doğrulandı).** Yalnız Action düzeltmeleri
ve PR yorumunun metni; şemalar aynı. `v3.0.1` etiketi 1c6039e'yi gösteriyor;
etiketin test (Python 3.11-3.14) ve yayın işleri yeşil, PyPI'da wheel ve sdist
var. PyPI'dan temiz venv'e kurulumda `scan .`, `explain . --no-llm` ve
`advise . --dry-run` 0; kurulan 74 `.py` dosyası etiketle aynı.
**3.0.0 PyPI'da (2026-12-23; doğrulandı 2026-12-24).** İlk kararlı ürün sürümü;
`v3.0.0` etiketi ae9f6b0'ı gösteriyor. Etiketin test (Python 3.11-3.14) ve
yayın işleri yeşil, PyPI'da wheel ve sdist var. PyPI'dan temiz venv'e kurulan
paketle `scan .`, `explain . --no-llm` ve `advise . --dry-run` 0 ile bitti.
Scan şeması 4 yayımlandı: sonraki alan anlamı değişikliği şemayı artırır.
Action ya da ürün değişikliği yeni sürüm ister.
**v2.3.0 PyPI'da** (doğrulandı 2026-10-02). `v2.3.0` tag'i ile GitHub Actions
üzerinden, Trusted Publishing (OIDC) ile; yayın işi tag ile `__version__`'ı
derlemeden önce karşılaştırıyor. İçerik: `CHANGELOG.md` 2.3.0. Önceki: v2.2.0
(2026-09-23), v2.1.0 (2026-09-22), v2.0.0 (2026-09-10).

## Bitenler
- **Açık ihlali giderebilecek taşıma artık `rejected` değil (2027-01-01, K27). Yayımlanmadı.**
  - **Kural:** hedefin modülünde o yasak yönde `LV-DIR` ya da `LV-SKIP` varsa öneri
    reddedilmiyor, ihlali adıyla anan bir not alıyor; `constraint_agreement` `null`. Advice şeması 3; 1 ve 2 okunuyor.
  - **`apply`** reddedilmiş öneriyi istekten önce söylüyor (stderr) ve yine uyguluyor; rapora
    `advice_status` ve `advice_notes` eklendi. `loop` böyle iterasyonları adıyla gösteriyor.
  - **`advise`'ın Markdown raporu** notları ve ret nedenini hiç göstermiyordu; gösteriyor.
  - **Yanlış tipte alan:** `addresses_smells` `null` ya da sayı, `confidence` aşırı büyük
    sayı olunca `advise` çöküyordu; düzeltildi. Tek dizge artık tek etiket.
  - **Denetçi: 1 orta, 2 küçük bulgu doğrulandı.** Orta (sahte `LV-LEAK` yasak taşımayı
    geçiriyordu) ve bir küçük (`loop` raporunda satır sonu) düzeltildi; `allow_skip` açık.
  - **İstemler aynı:** yerel sahte sunucuyla eski ve yeni kodun `advise`, `apply` ve `loop`
    istekleri birebir aynı.
  - **Etki:** kayıtlı deney verisinde değişen öneri yok (2 `rejected`, ikisi de kalıyor).
  - Dört kontrol yeşil: 3263 paket testi (10 atlandı), 91 fikstür testi.
- **README tabloları PyPI için düzeltildi, depo yayımlanan 3.2.0'a geçti (2027-01-01).**
  Ürün davranışı değişmedi; README düzeltmesi PyPI'a bir sonraki yayınla gider.
  - **Gözlem (kullanıcı):** PyPI sayfasında kutu çizgileri metin satırlarından kısa kalıyor,
    sütunlar tutmuyor. Yazı tipi nedeni incelenmedi.
  - `README.md`: `scan` ve `verify` örnekleri Markdown tablosu. `scan` değerleri bugünkü
    çıktıyla aynı (`tests/test_docs.py` satırları sırasıyla karşılaştırıyor).
    `tests/test_packaging.py` README'de kutu çizim karakterine izin vermiyor.
  - README `readme_renderer` 46.0 ile işlendi, örnek tablolar `<table>` oldu; PyPI
    sayfasının kendisinde görülmedi.
  - `.github/workflows/refactorlens.yml`: Action etiketi ve `version` 3.2.0. **Bu haliyle
    GitHub'da henüz koşmadı;** ilk koşusu bir sonraki PR'da olacak.
  - `AGENTS.md`: 3.2.0 satırı, son sürüm ve yaklaşık test sayısı.
  - Dört kontrol yeşil: 3192 paket testi (10 atlandı), 91 fikstür testi.
- **3.2.0 sürüm hazırlığı (2027-01-01).** Denetçi bulguları dışında ürün davranışı değişmedi.
  - `__version__`, CHANGELOG başlığı ve "Upgrading from 3.1.0", README ve
    `action/README.md`'deki etiket, `publish.yml`'in baş yorumu 3.2.0; belgelerdeki
    "yayımlanmadı" notları "yayın: 3.2.0" oldu.
  - **Yükseltme notları 3.1.0 ile karşılaştırıldı:** `scan`, `arch` (10 proje) ve `diff`
    (3 proje, son 25 commit) raporları tarih ve sürüm alanları dışında aynı. Yerel sahte
    sunucuyla `advise`: katman beyanı olmayan 5 projede 3.1.0'ın önbelleği olduğu gibi
    kullanıldı (yeni istek yok); `--metric-rules` ile 4 hedefin 4'ü, `god.py` ve
    `reporting.py`'ye katman beyan edilince 4 hedefin 1'i yeniden soruldu.
  - **Paket denemesi:** wheel ve sdist depo dışında üretildi, `twine check` geçti. Temiz
    venv'de (Windows, Python 3.14) `rlens 3.2.0`; küçük bir git projesinde `scan`, `arch`,
    `hotspots` (tablo ve JSON), `advise --by hotspot --dry-run`, `explain --no-llm`, `diff`
    ve 3.1.0 raporuyla `verify` 0. Kurulan 81 `.py` dosyası satır sonları dışında
    `src/rlens` ile aynı.
  - **Denetçi: 5 doğrulandı, 0 elendi.** 3'ü bu sürümde düzeltildi ya da belgelendi, 2'si
    açık ("Açık kararlar"da):
    - Mimari blokta en çok 10 ihlal ve 10 koku listeleniyor (`advise/prompts.py::MAX_LISTED`).
      Liste kesilince hedefin kendi kokuları metotlarınkinden önce geliyor.
      60 ihlalli denemede blok 208 token ekliyor. Korpusun bakılan projelerinde bir sınıfta en
      çok 71 koku var (sqlalchemy `SQLCompiler`). `budget.max_tokens_per_call`'un yalnız kod
      bağlamını sınırladığı `docs/commands.md`'ye yazıldı.
    - `app:key:` ve `[id].py` gibi adlar terminalde olduğu gibi yazılıyor.
    - Patch blokunun sonu belirsizse ret, CHANGELOG'un yükseltme notuna eklendi.
  - **İlk kullanıcı: kurulum ve ilk tarama 2 adımda, sorunsuz; 3 takılma düzeltildi, kalanı
    açık** ("Açık kararlar"da). Düzeltilenler: `verify --applied`'ın eşleşmeyen girdisi hata
    (`verify/prediction.py::check_applied`); yanlış hedef adında biçim ve "did you mean"
    (`analysis/target_names.py`); git deposu olmayan yerde komuttan bağımsız mesaj.
  - Dört kontrol yeşil: 3191 paket testi (10 atlandı), 91 fikstür testi.
- **Python'un taranan koda verdiği uyarılar ekrana düşmüyor (2027-01-01).** Ayrıştırma
  `analysis/parser.py::parse_source`'tan geçiyor; süzgeç yalnız o çağrıyı sarıyor.
  `-W error` altında dosya atlanmıyor, string annotation'daki sınıf DCC'den düşmüyor.
  Aynı hata `class_metrics`, `refactoring_types` ve `chartests/generator`'da da vardı,
  düzeltildi. `architecture.py::_names_in` bırakıldı: metni `ast.unparse` üretiyor, denenen
  13 örnekte uyarı çıkmadı. `tokenize` de uyarı üretmedi (Python 3.14'te denendi).
- **`hotspots` korpusta sınandı (2026-12-31). Faz D parça 3; ürün davranışı değişmedi.**
  - **Kayıt:** `experiments/hardening/hotspots_corpus.py` ve `hotspots-corpus.md`; sonuçlar
    depodan yeniden üretilebiliyor (`.cache/_history` ister, ağ kullanmaz).
  - **Sağlamlık:** 26 projede çökme yok, bütün komut en çok 9,0 sn, git payı en çok 0,96 sn.
  - **Sayım:** 7664 dosyanın 56'sı `git log --follow`'dan farklı; 55'i kopya, 1'i iki boş
    dosyanın eşleşmesi, açıklanamayan yok.
  - **Duyarlılık (ilk 10, ortanca ortak dosya):** karmaşıklıkla 8, 180 günle 8,5, 730 günle 9,
    toplu commit'ler çıkınca 10. Sıralamanın yararı ölçülmedi.
  - **Bulunan hata:** Python'un `SyntaxWarning`'leri ekrana düşüyordu; 2027-01-01'de
    düzeltildi.
  - Dört kontrol yeşil: 3117 paket testi (10 atlandı), 91 fikstür testi.
- **Parça B: `hotspots` sayımında küçük düzeltmeler (2026-12-30). Yayımlanmadı.**
  - **Silinip yeniden açılan, sonra taşınan dosya** silinmeden önceki sayısını koruyor;
    paralel dal varken sayım eskisi gibi. 30 gerçek geçmişte tek fark pipx'te bir dosya.
  - **Taşıma sınırı aşılınca** uyarı ve `rename_limit_exceeded` var.
  - **Modele "at least N" gitmiyor:** eksik geçmişte sayı fazla da olabilir; bulunan sayı ve
    gerçeğin farklı olabileceği yazılıyor.
  - **Dal başına eşleme denendi, bırakıldı** (kullanıcı kararı): kazancı küçük, iki denetimde
    de ciddi gerileme çıktı. Gerekçe ve bilinen sınırlar K26 ekinde.
  - **Denetçi:** ilk denetim 5 doğrulandı, 0 elendi. İkinci denetimde 7 bulgu doğrulandı:
    5'ini yönetici yeniden üretti (PR bölme gerilemesi, sığ klonda "at least", iki dalda
    ayrı adlar, sonradan ad değişimi, yavaşlık); 2 küçük madde (pencereden eski taşıma, aynı
    commit'te taşıma ve eski ada yeni dosya) git denemesiyle doğrulandı.
  - Dört kontrol yeşil: 3082 paket testi (10 atlandı), 91 fikstür testi.
- **Parça A2: `apply`/`loop` dosyayı bozmuyor, aynı adlı tanımlar (2026-12-29).
  Yayımlanmadı.**
  - **Patch:** dosya ve patch `parser.source_lines` ile bölünüyor; silinmeyen her satır
    bayt bayt kalıyor. Eklenen satır dosyanın en sık satır sonunu alıyor. Son satır patch'in
    eklediğiyse satır sonuyla bitiyor, `\ No newline at end of file` yazılmışsa bitmiyor.
  - **Patch ya bütün uygulanıyor ya nedeniyle reddediliyor:** ret alanlar hunk dışındaki
    değişiklik satırı, yeni dosyada `+`'sız dolu satır, `---`/`+++`'sız bölüm, taşıma, kopya,
    dosya izni, oluşturulup silinen dosya ve dosyayla uyuşmayan silme. Aynı dosyanın iki
    bölümü özgün metinde birleşiyor. Yanıttaki çit satır satır okunuyor; blokun sonu
    belirsizse ret.
  - **Kayıtlı gerçek yanıtlar:** `bench/results`'taki 641 kayıt (193 farklı yanıt) eski ve
    yeni kodda aynı: 188'i ayrıştı, 148'i uygulandı, sonuçlar ve ret nedenleri değişmedi.
  - `Denetçi: 7 doğrulandı, 0 elendi`; hepsi patch okumasında, aynı parçada düzeltildi.
  - **Aynı dosyada iki kez ölçülen ad:** `apply` ve `loop` modele sormadan 1 ile duruyor
    (`apply/runner.py::require_single_definition`); `chartests` durmuyor. `verify --advice`
    böyle hedefin tahminini "unverifiable" sayıyor (iki dosyalı `pkg` durumunda da).
  - **Koku etiketi:** her fonksiyon kendi ölçümünün kokusunu alıyor
    (`selector._function_smells`). Korpusun 20 projesinde eşik aşan 1204 fonksiyon hedefinin
    hiçbirinde etiket değişmedi; bu projelerde aynı dosyada iki kez ölçülen ad yok.
  - Dört kontrol yeşil: 3067 paket testi (10 atlandı), 91 fikstür testi.
- **Denetçi bulguları, parça A düzeltildi (2026-12-29). Yayımlanmadı.**
  - **Yanlış tanım:** `advise` ve `loop`, adı birden çok kez tanımlı hedefte ilk tanımın
    (çoğunlukla `@overload` taslağının) kodunu gönderiyordu. Artık ölçümün saydığı
    tanımlardan, ölçülen satırdaki gidiyor (`context._find_node`); yoksa hedef hatayla
    atlanır. `loop`'ta yalnız `@overload` durumu düzeldi; gerçek yeniden tanım parça A2'de bitti.
  - **Etkisi:** eşik aşan hedeflerden kodu değişen: `_diff-trial` klonlarında click 4/30,
    pipx 0/188, healthchecks 0/36; korpusun 27 projesinde 49/5837. İncelenen hiçbir
    projede ilk 5 hedef değişmedi. Korpusta değişen 112 birimin hepsinde aynı adlı daha
    önceki bir tanım var; geri kalanların istemi bayt bayt aynı. Ölçülüp bulunamayan
    hedef yok.
  - **Geçmiş deneyler etkilenmedi:** `examples/` altındaki `.py` dosyalarının git
    geçmişindeki 30 farklı içeriğinin hiçbirinde aynı adlı iki üst düzey tanım,
    `@overload` ya da form feed yok.
  - **`--dry-run`:** beş komut istemi rich'ten geçirmeden yazıyor (`cli._echo_prompt`).
    Testler 80 sütunda, basılanın sahte sağlayıcıya gidenle aynı olduğunu denetliyor.
  - **Form feed:** satır numarasıyla dilimleyen yerler `parser.source_lines` kullanıyor
    (`context`, `chartests`). `apply/patch.py` parça A2'de düzeltildi.
  - `Denetçi: 3 doğrulandı, 0 elendi`; üçü de önceden vardı, bu parçadan gelmiyor
    (parça A2'de düzeltildi).
  - Dört kontrol yeşil: 2905 paket testi (10 atlandı), 91 fikstür testi.
- **İki yeni alt ajan rolü eklendi (2026-12-29, kullanıcı onayı). Yalnız belge; ürün
  davranışı değişmedi.**
  - `denetci`: riskli parçada ve sürüm hazırlığında bağımsız denetim. `ilk-kullanici`:
    her sürümden önce wheel ve kullanıcı belgeleriyle ilk kurulum denemesi. Tanımlar
    `.claude/agents/`'ta, ne zaman çalıştıkları `docs/planlayici.md` "Öteki roller"de.
  - `denetci` ilk kez `v3.1.0..9e69490` aralığında çalıştı. `Denetçi: 7 doğrulandı,
    0 elendi`; bulgular "Açık kararlar / bilinen sorunlar"da. Yararı birkaç riskli parça
    sonra değerlendirilecek; yarar yoksa kaldırılır.
  - `ilk-kullanici` henüz çalıştırılmadı.
- **İki eski hata düzeltildi (2026-12-29). Yayımlanmadı.**
  - **Git yokken Python izi:** `diff`, `apply`, `chartests`, `loop` ve `bench run` iz
    basıyordu; artık "`git` was not found" deyip 1 ile çıkıyorlar, `diff --format json`
    ve `pr-comment`'te stdout boş. Kaynak tek yerde çözüldü (`apply/worktree.py::git`,
    `GitNotFound`); `bench` da artık onu kullanıyor. Çalışma dizini yoksa "git yok"
    denmez. `baseline update` ve `loop --dry-run` git'e hiç bakmıyor, etkilenmiyordu.
  - **Aynı modül adını taşıyan iki dosya:** hedefin kodu artık her zaman ölçüldüğü
    dosyadan geliyor (`context._find_module`); `target_for` da yolu dolduruyor, `loop`
    aynı düzeltmeyi alıyor. Yalnız ikinci dosyada bulunan hedefte `loop` iz basıyordu.
  - **Öteki projelerde metin aynı:** click, pipx, healthchecks ve iki fikstürde böyle bir
    çift yok; bütün hedeflerle `advise --dry-run` çıktısı ve `advise` (268 hedef) ile
    `loop` (1846 ad) istemlerinin önbellek anahtarları değişiklikten önce ve sonra aynı.
  - **`apply`, `chartests`, `loop`:** dosyayı yalnız modül adıyla seçiyor, modele yanlış
    dosyayı gönderip ona dokunan patch'i kabul edebiliyordu. Artık hedefi içeren dosya
    seçiliyor (`apply/runner.py::target_path`); ikisi de içeriyorsa model sorulmadan iki
    yolu yazan hatayla 1. Modül adı tek dosyadaysa davranış aynı.
  - `verify` düzeltilmedi ("Açık kararlar"ın ilk maddesi).
  - Dört kontrol yeşil: 2864 paket testi (10 atlandı), 91 fikstür testi.
- **`advise --by hotspot` kodlandı (2026-12-29, K26 eki). Faz D parça 2; yayımlanmadı.**
  - **Ne yapar:** aynı adayları (eşik aşanlar) dosyanın `hotspots` skoruna göre turlu
    sıralar: önce her dosyanın ilk hedefi, sonra ikinciler. Seçilen
    hedefleri sayılarıyla gösterir, `--dry-run`'da da. Varsayılan `severity` git'e bakmaz.
  - **Prompt:** yalnızca "dosyayı N commit değiştirdi" bloğu; eksik geçmişte gerçeğin farklı olabileceği,
    HEAD'de olmayan dosyada blok yok. Bilgi hedefin üstünde taşınır, bu yüzden dry-run,
    önbellek tahmini ve gerçek çağrı ayrışamaz. Eşik testleri bloğu kapsıyor.
  - **Rapor:** advice JSON'a `selection` eklendi; sürüm 2'de kaldı (`docs/04` §1).
  - **Varsayılan aynı:** click, pipx, healthchecks ve iki fikstürde `advise --dry-run`
    çıktısı değişiklikten önceki ve sonraki kodla bayt bayt aynı.
  - **Neden turlu:** düz skor sırasında dört projede de ilk 5 hedefin hepsi tek dosyadan
    geldi; turlu sırada beş ayrı dosyadan geliyor (K26 eki). Yararı ölçülmedi.
  - Dört kontrol yeşil: 2825 paket testi (10 atlandı), 91 fikstür testi.
- **`advise` artık `--dry-run`'ın gösterdiği metni gönderiyor (2026-12-29). Yayımlanmadı.**
  - **Hata:** gerçek çağrıya `scheme` ve `metric_rules` geçmiyordu. Mimari blok ve
    `--metric-rules` metni modele gitmiyor, katman kuralı denetimi (`rejected`)
    çalışmıyor, dry-run'ın önbellek tahmini yanlış anahtara bakıyordu. 49a8a7e
    (2026-09-05) ile girdi; v2.0.0-v3.1.0 arasındaki bütün sürümlerde var.
  - **Düzeltme:** dry-run, önbellek tahmini ve gerçek çağrı aynı `prompt_options`
    sözlüğünü alıyor (`cli.py`).
  - **Katmanı bilinmeyen hedef:** onarım isteği ilk istekte olmayan katman alanlarını
    istiyordu ve öneri, modele gösterilmeyen kurallarla `rejected` olabiliyordu.
    `request_advice` artık blok yoksa ikisini de yapmıyor; `loop` ve `bench` için de geçerli.
  - **`loop --dry-run` tersini yapıyordu:** mimari bloğu göndermesine rağmen göstermiyordu
    (v3.0.0-v3.1.0). İkisi de şemayı artık `loop/runner.py::_scheme`'den alıyor;
    `loop`'un gönderdiği metin aynı.
  - **Etki (`advise`):** katmanı beyan edilmiş hedefler ve `--metric-rules` koşuları; öteki
    istemler ve önbellek anahtarları aynı. Şemalar değişmedi.
  - **Yayımlanmış sonuçlar etkilenmedi:** deney betikleri ve `bench` bu komuttan
    geçmiyor, ikisini de kendileri veriyor. 5a kayıtlarında dört koşulu da bulunan 20
    (model, hedef, tekrar) grubunun hepsinde dört istem özeti birbirinden farklı.
  - Testler sağlayıcının aldığı metne bakıyor, eşik denetimi dahil
    (`tests/test_advise_sent_prompt.py`).
  - Dört kontrol yeşil: 2781 paket testi (10 atlandı), 91 fikstür testi.
- **`rlens hotspots <path>` kodlandı (2026-12-28, K26). Faz D parça 1; yayımlanmadı.**
  - **Ne yapar:** `scan`'in ölçtüğü dosyaları son 365 gündeki (`--days`) değişiklik
    sayısı × `total_complexity` ile sıralar; hiç değişmemiş karmaşık dosyaları ayrı
    listeler. Eşik, uyarı, kapı yok; ağ ve model çağrısı yok; dosya yazmaz.
  - **Kod:** `src/rlens/hotspots/` (`churn.py`, `score.py`), `report/hotspots.py`.
    `HOTSPOTS_SCHEMA_VERSION` 1; öteki şemalar ve komutlar aynı.
  - **Denetim:** ilk sıralar plandaki yerel denemeyle aynı (click `core.py` 63 × 562,
    pipx `package_specifier.py` 71 × 562, healthchecks `views.py` 30 × 176, bu depo
    `cli.py` 33). Altı projede 220 dosya `git log --follow` ile sayıldı: 218'i aynı, ikisi
    bölünmüş dosya. Git kısmı pandas'ta 0,56, netbox'ta 0,97 sn.
  - **Kendi aracımız:** değişiklik yeni bulgu üretmedi (öncesi ve sonrası 237).
  - Dört kontrol yeşil: 2757 paket testi (10 atlandı), 91 fikstür testi.
- **Faz C kapandı, `hotspots` planı yazıldı (2026-12-28). Yalnız belge; ürün davranışı
  değişmedi.**
  - **Kapanış kullanıcı kararı.** Dış projeler kopyaydı; gerçek ekip kullanımı (en az bir
    aylık kayıt) Faz E ölçütüne taşındı. Faz E hâlâ "onay bekliyor".
  - **`hotspots` tanımı onaylandı, uygulanmadı:** son 12 aydaki değişiklik sayısı ×
    `total_complexity`, eşiksiz, koku çarpanı yok. Tanım, gerekçe ve üç parça `docs/03`
    §2.2.1'de; eski formül üstünde notla duruyor. K26 kodla birlikte yazılacak.
  - Dört kontrol yeşil: 2704 paket testi (10 atlandı), 91 fikstür testi.
- **Action 3.1.0, üç dış projenin kopyalarında GitHub'da koştu (2026-12-28). Yalnız
  kayıt; ürün davranışı değişmedi.**
  - **Sonuç:** üç PR, dört koşu, hepsi beklendiği gibi. click yeşil; taban PR açıkken
    ilerleyince de yeşil ve yorum yerinde güncellendi. pipx kırmızı (105 yeni bulgu).
    healthchecks `fail-on: none` ile yeşil, yorumda bir bulgu. Yanlış alarm yok.
  - **Takılma noktası:** iş akışı dosyası `main`'de yokken koşu başlamadı, eklenince
    başladı. Neden GitHub belgesinden doğrulanmadı.
  - **Sınır:** seçilmiş commit'ler, kullanıcının hesabındaki kopyalar; gerçek geliştirme
    PR'ı ve gerçek fork denenmedi.
  - Kayıt: `docs/action-denemeleri.md`; yorumların tam metni
    `experiments/hardening/results/action-trial/`. Kopyalar silinebilir.
  - Dört kontrol yeşil: 2704 paket testi (10 atlandı), 91 fikstür testi.
- **Depo yayımlanan 3.1.0'a geçti (2026-12-27).** Ürün davranışı değişmedi.
  - `.github/workflows/refactorlens.yml`: Action etiketi ve `version` 3.1.0. **Bu
    haliyle GitHub'da henüz koşmadı;** ilk koşusu bir sonraki PR'da olacak.
  - `AGENTS.md`: 3.1.0 satırı, son sürüm ve yaklaşık test sayısı.
  - Etiket ile `version`'ın eşitliğini `tests/test_action.py` zaten denetliyor.
  - Dört kontrol yeşil: 2704 paket testi (10 atlandı), 91 fikstür testi.
- **3.1.0 sürüm hazırlığı (2026-12-27).** Ürün davranışı değişmedi.
  - `__version__`, CHANGELOG başlığı, README ve `action/README.md`'deki Action
    etiketi 3.1.0. `publish.yml`'in başındaki yorum artık yalnız o etiketi gönderiyor
    (`git push origin v3.1.0`); iş akışı aynı.
  - **CHANGELOG'da eksikti, eklendi:** K25, katmanı aşan `from paket import altmodül`
    için iki `LV-DIR`/`LV-SKIP` yerine bir tane verir (3.0.1 ile yan yana denendi).
    `version` verilmeyen Action en yeni paketi kurduğu için sürüm kendiliğinden gelir.
    `docs/04` ve K25 özeti de tamamlandı.
  - `.claude` sdist'ten çıkarıldı (testli); `docs/planlayici.md` sdist'te duruyor.
  - **Paket denemesi:** temiz klondan wheel ve sdist, `twine check` geçti. Temiz
    venv'de `rlens 3.1.0`; `scan`, `arch`, `explain --no-llm`, `advise --dry-run` 0;
    kurulan 76 `.py` dosyası satır sonları dışında `src/rlens` ile aynı. `verify` şema 4
    raporunu reddediyor (1). 3.0.1'in baseline'ıyla küçülen döngü kapıyı düşürüyor,
    `rlens baseline update` sonrası 0. Action'ın 47 testi bu wheel ile geçti; açılan
    sdist'te `test_cli.py` ve `test_packaging.py` geçti.
  - Dört kontrol yeşil: 2704 paket testi (10 atlandı), 91 fikstür testi.
- **Ekip için kademeli başlama yolu yazıldı (2026-12-27). Yalnız belge.**
  - **Karar (kullanıcı):** pipx'te 60 commit'in 24'ü kırmızı olsa da varsayılan
    eşikler ve kapının kuralı aynı kalır; bunun yerine ekibe yol gösterilir.
  - **Yol:** `docs/commands.md`, "Starting with a team": önce yalnızca yorum, sonra
    eşikleri ekibin linter sınırına getirmek, en son kapı. README ve
    `action/README.md` örnekleri artık `fail-on: none` ile başlıyor.
  - **Ölçüm:** `warn: 16` ile kırmızı 24 → 16; etiketli 60'ta 12 → 8, ama "gerçek"
    9 commit'in 4'ü kaçıyor. `diff-trial.md`, "Bağımsız deneme".
  - `docs/planlayici.md`: her commit'te mesajdan sonra "İşlevsel özet" verilir.
  - Dört kontrol yeşil: 2703 paket testi (10 atlandı), 91 fikstür testi.
- **`from . import x` yanlış döngüsü düzeltildi (2026-12-27, K25). 3.1.0'da.**
  Tanımı, şema artışlarını ve baseline kararını kullanıcı onayladı.
  - **Kural:** alınan bütün adlar taranan alt modülse paketin `__init__`'ine kenar
    kurulmaz; nesne, `*` ya da taranmayan modül varsa kurulur.
  - **Etki (26 proje):** kesin döngü 42 → 27, modül 247 → 138; 5 237 modülün
    1 132'sinde Ca ya da Ce azaldı. `diff` denemesinin 180 commit'i: 27 → 26
    kırmızı, 16 gerçeğin hepsi kırmızı, click fe3ad76e yeşil.
  - **Şema:** scan 5, arch 3. `verify` şema 4 tabanını reddeder.
  - **Yükseltme:** baseline dosyası olan projede küçülen döngü yeni bulgu sayılır;
    CHANGELOG `rlens baseline update` diyor. Kapının kuralı değişmedi (`FUTURE.md`).
  - Eski kural `experiments/hardening/retired_imports.py`'de donduruldu; K21'in iki
    betiği yeniden koşuldu, kayıtlı sonuçları aynı. Ölçüm: `package_edges.py`.
  - Dört kontrol yeşil: 2702 paket testi (10 atlandı), 91 fikstür testi.
- **Çalışma düzeni tek sohbete geçti (2026-12-27).** Ana sohbet yöneticidir:
  planlar, dağıtır, denetler, kod yazmaz. Kodlamayı onun başlattığı `kodlayici`
  alt ajanı yapar. Commit, push ve yayın yine kullanıcıda.
  - Yeni: `.claude/agents/kodlayici.md`; `docs/planlayici.md` yönetici rolüne
    uyarlandı ve depoya girdi. `CLAUDE.md` iki role ayrıldı.
  - `AGENTS.md`'nin eski durum satırları ve `STRUCTURE.md` düzeltildi.
  - Ürün kodu ve testler değişmedi. Dört kontrol yeşil: 2623 paket testi (10
    atlandı), 91 fikstür testi.
- **Dış proje denemesi, parça 1 (2026-12-25): `diff` kapısında üç düzeltme (K24).
  3.1.0'da.** Deneme: 3.0.1, click, pipx ve healthchecks'in 60'ar commit'inde
  yerelde koşuldu: 180'de 33 kırmızı; elle etiket 16 gerçek, 12 sınırda, 5 yanlış
  alarm. Kapsamı kullanıcı onayladı.
  - **Envy adayı kapıyı düşürmez;** listede "candidate, does not fail the build"
    diye durur. JSON'da `non_gating_findings`.
  - **Adı değişen ya da taşınan kodun önceden de olan bulgusu yeni değil,**
    "Findings moved with the code" (`relocated_findings`). Eşleme `diff/moves.py`; kesin
    değilse bulgu yeni kalır. Diff şeması 2; baseline dosyaları geçerli.
  - **Yorumda aynı nedenli bulgular tek satır,** ölçülen değerle.
  - **Sonuç:** aynı 180 commit'te 27 kırmızı; 16 gerçeğin hepsi kırmızı, 147
    yeşilin hepsi yeşil. Yeşile dönenler 4 yanlış alarm ve tek bulgusu envy olan
    2 sınırda commit. Kalan yanlış alarm click fe3ad76e.
  - **Sınır:** düzeltmeler bu commit'lerden çıktı. Sonradan aynı projelerin başka 180
    commit'inde denendi (`diff-trial.md`, "Bağımsız deneme"); yeni projede denenmedi.
    Baseline kullanan proje adı değiştiren PR'da
    `rlens baseline update` koşmalı.
  - Kayıt: `experiments/hardening/diff-trial.md`. Yerel denemedir; Faz C'nin "üç
    dış projede Action" ölçütünü karşılamaz.
  - Dört kontrol yeşil: 2623 paket testi (10 atlandı), 91 fikstür testi.
- **3.0.1, parça 2 (2026-12-25): GitHub denemesi ve sürüm hazırlığı.**
  - **Deneme:** parça 1'in Action'ı (326df93) PR #3'te iki koşuda, dörder işle
    beklenen sonucu verdi: kapı, salt okunur izin, yorumun yerinde
    güncellenmesi, yabancı yorumların değişmemesi, araç hatası. Yanlış alarm yok.
  - **Denenmeyen:** gerçek fork'tan PR ve main'in ilerlediği durum. 3.0.0 paketi
    kurulduğu için yorumun yeni metinleri de görülmedi. Kayıt:
    `docs/action-denemeleri.md`.
  - **Sürüm:** `__version__`, CHANGELOG başlığı ve belgelerdeki Action etiketi
    3.0.1. Yayından sonra `.github/workflows/refactorlens.yml` de 3.0.1'e geçti
    (Action etiketi ve `version`).
  - **Paket:** temiz klondan derlendi, `twine check` geçti; içinde
    `bench/results` ve özel dosya yok. Temiz venv'de `rlens 3.0.1`; `scan .`,
    `explain . --no-llm` ve `advise . --dry-run` 0. `diff --format pr-comment`
    kısa SHA ve "No new findings" yazıyor. Action'ın 47 testi bu wheel ile geçti.
  - Dört kontrol yeşil: 2569 paket testi (10 atlandı), 91 fikstür testi.
- **3.0.1, parça 1 (2026-12-24): Action düzeltmeleri.** Kapsamı kullanıcı
  onayladı. Commit 326df93; CI Python 3.11-3.14'te yeşil.
  - **Salt okunur token (fork PR'ı):** yorum yazılamazsa uyarı; sonuç iş
    özetinde, kapı her durumda uygulanıyor.
  - **Yorum:** gizli işaretle başlayan ve aynı token'ın yazdığı yorum
    güncelleniyor. İşaret `path`'in özetini taşıyor; `path` başına bir yorum.
    `path` `.` değilse yorumun sonunda yazıyor.
  - **Taban:** `base` girdisi; yoksa HEAD'in ikinci ebeveyni PR head'i ise
    HEAD^1; değilse `base.sha` ile merge-base. Eksik geçmişte `fetch-depth: 0`
    diyen hata.
  - **Araç hatası:** iş kırmızı (`fail-on: none` iken de), neden yorumda ve
    özette. Kapıdan ayrımı: `rlens` yorumu ancak karşılaştırma bitince yazar;
    çıkış 1 iken stdout'ta yorum varsa kapı, yoksa hata.
  - **`--format pr-comment`:** karşılaştırma yapıldıysa ve yeni bulgu yoksa
    bunu yazıyor; SHA bir kez ve kısa. JSON ve terminal değişmedi.
  - `checkout@v7` ve `setup-python@v7` (Node 24); belgelerdeki ve bu depodaki iş
    adı `refactorlens`.
  - Testler action.yml'ın betiklerini gerçek `git`, `gh` ve `rlens` ile, sahte
    API'ye karşı koşuyor (`tests/action_support.py`). Aynı testler PyPI'daki
    3.0.0 paketiyle de geçiyor (`RLENS_ACTION_BIN`).
  - **Bilinen sınırlar:** paket kurulumu düşerse yorum güncellenmiyor, neden
    yalnız günlükte. PR head'i checkout edilmişken taban `base.sha`'ya bağlı;
    GitHub'ın onu ne zaman tazelediği incelenmedi.
  - Dört kontrol yeşil: 2569 paket testi (10 atlandı), 91 fikstür testi.
- **Faz C, adım 1 (2026-12-24): Action bu depoda, GitHub'da koştu.** Bilerek
  hazırlanmış iki deneme PR'ı beklenen sonucu verdi: #1 (temiz) yeşil, #2 (yeni
  bulgulu) kırmızı ve yorumda iki bulgu. İkisinde de testler yeşil, yanlış alarm
  yok, izin ya da kurulum sorunu görülmedi.
  - `.github/workflows/refactorlens.yml`: README'deki kullanım, yayımlanmış
    Action etiketi ve aynı sürüme sabit `version`. Yerel `./action` değil: amaç
    dış kullanıcının göreceği yolu denemek.
  - **`.rlens-baseline.json` eklenmedi:** karşılaştırma tabanı PR'ın base
    commit'i. Var olan bulgular base'de de olduğu için kapıyı düşürmez; dosya
    ise main değiştikçe elle tazelenmek ister ve eskirse yanlış sonuç verir.
  - Kayıt: `docs/action-denemeleri.md` (yalnız GitHub'daki gerçek koşular).
  - Bulunan dokuz sorunun sekizi 3.0.1 için düzeltildi (üstteki madde); eşiğin
    PR'daki `rlens.yaml`'dan okunması bilinçli tasarım olarak kaldı.
  - Dört kontrol yeşil: 2521 paket testi (10 atlandı), 91 fikstür testi.
- **CI kırmızıydı, testler ortamdan bağımsız yapıldı (2026-12-23).** GitHub'da
  "Package tests" adımı 3d49d89'dan (2026-10-03) beri her push'ta düşüyordu.
  - **Neden:** typer, `GITHUB_ACTIONS`, `FORCE_COLOR` ya da `PY_COLORS`
    tanımlıysa `--help` çıktısını renkli yazıyor; renk kodları düz metin
    aramasını bozuyor. Düşen testler `test_action.py` (3d49d89) ve
    `test_explain_cli.py` (143023f) içindeydi. Ürün hatası değil.
  - **Düzeltme:** `tests/conftest.py` bu değişkenleri typer içe aktarılmadan
    kaldırıyor; `tests/test_ci_environment.py` ilgili testleri renk zorlanan ayrı bir
    süreçte koşuyor.
  - CI taklidi: sığ temiz klon, yeni venv (`.[dev]`), boş git ayarı, anahtarsız,
    `GITHUB_ACTIONS`, `CI`, `FORCE_COLOR`, `COLUMNS=100`: 2497 geçti, 32
    atlandı. Normal ortamda 2519 geçti, 10 atlandı; fikstür 91.
  - Düzeltmeden sonra CI Linux'ta, Python 3.11-3.14'te yeşil (2026-12-24).
- **3.0.0 sürüm commit'i hazırlandı (2026-12-23).**
  - Sürüm numarası, "Production/Stable" sınıflandırması, CHANGELOG ("Upgrading
    from 2.3.0" ile), README'de iki cümle, `action/` belgeleri, `docs/06` notu.
  - `bench/results/` sdist'ten çıkarıldı (pilotun ham kayıtları; depoda duruyor).
  - `tests/test_packaging.py`: Action örneklerindeki etiket ve CHANGELOG'un en
    üst başlığı `__version__` ile aynı; ham kayıtlar sdist dışında.
  - Paket denemesi: wheel ve sdist temiz klondan derlendi, `twine check`
    geçti, wheel temiz venv'de `rlens 3.0.0` diyor ve `scan`, `explain
    --no-llm`, `advise --dry-run` 0 ile bitiyor.
  - Dört kontrol yeşil: 2516 paket testi (10 atlandı; COLUMNS=100 ile de), 91
    fikstür testi.
- **README işinden çıkan üç küçük düzeltme (2026-12-23), ayrı commit.**
  - Modelli `explain` projenin yolunu göndermiyor: `root:` satırı istemden
    kalktı, rapordaki `root` alanı duruyor. Eski `explain` önbelleği bir kez
    geçersiz kalır. `tests/test_prompt_privacy.py` beş model komutunun yerel
    sahte sunucuya giden isteklerini (onarım ve `loop` geri beslemesi dahil)
    yol için tarar; `advise`, `apply`, `chartests` ve `loop` zaten temizdi.
  - `provider.name: anthropic` config'te reddediliyor; `KNOWN_PROVIDERS` ile
    adaptör listesinin aynılığı testli. `env.example`'dan anahtar satırı çıktı.
  - `explain --help` komutun `--no-llm` olmadan deneysel olduğunu söylüyor.
  - Dört kontrol yeşil: 2510 paket testi (10 atlandı; COLUMNS=100 ile de), 91
    fikstür testi.
- **Faz B: README yeniden yazıldı (2026-12-23).** Okuyucu aracı ilk kez gören
  Python geliştiricisi; 880 satırdan 332 satıra indi.
  - Ayrıntı üç İngilizce belgeye taşındı: `docs/metrics.md` (tanımlar,
    eşikler, kokular, sınırlılıklar), `docs/commands.md` (komutlar, bütün
    seçenekler, tam `rlens.yaml`), `docs/research.md` (deneyler, LensBench,
    korpus, dogfooding). Çıkanlar: yol haritası tablosu, sürüm anlatımı,
    "(unreleased)" etiketleri. Geliştirme kurulumu STRUCTURE.md'de.
  - Metin 3.0.0 yayımlanmış gibi yazıldı; Action örneği `@v3.0.0` diyor.
    `action/README.md` ve `__version__` sürüm commit'inde düzeldi.
  - Eskimiş ifadeler koda göre düzeltildi: `selector` bulgusu kapandığı için
    öz tarama 10 `LV-SKIP` + 2 `LV-DIR` (toplam 12).
  - `tests/test_docs.py`: komut tablosu ve seçenekler CLI ile birebir, YAML
    örnekleri yükleyiciden geçiyor, tam config varsayılanlara eşit, örnek
    çıktı bugünkü çıktı, bağlantılar ve çapalar var olan hedeflere gidiyor.
  - Yazarken bulunan beş tutarsızlığın üçü düzeltildi (aşağıdaki madde).
    İkisi belgelendi ve öyle kalıyor: `arch.conventions` ile
    `arch.min_confidence` kabul ediliyor, etkisi yok; `apply` testler bozulsa
    da (`broken`) 0 ile bitiyor.
  - Dört kontrol yeşil: 2495 paket testi (10 atlandı; COLUMNS=100 ile de), 91
    fikstür testi. `tests/test_nested_complexity.py`'de yola bağlı bir test
    (`pytest-316` klasöründeki "31") düzeltildi.
- **Faz B2 bitti (2026-12-22): yapay zekâ katmanı.** Önce ayrı bir test
  düzeltmesi, sonra B2.
  - **Test düzeltmesi:** `tests/test_cli_guidance.py` satır sarmasına bağlıydı
    (typer'ın hata kutusunda kırılan satır arasına `│` giriyor). Karşılaştırma
    boşluk ve kutu karakterleri silinerek yapılıyor (`contains`). COLUMNS 80,
    100, 120, 200'de ve uzun `--basetemp` ile 22/22.
  - **`openai_compatible`** (`providers/generic.py`, `openai_compat.py`'nin
    alt sınıfı): `base_url` yoksa örnekli mesaj; `provider.api_key_env`
    büyük harfli değişken adı olmalı (`[A-Z_][A-Z0-9_]{0,63}`; `gsk_...` gibi
    küçük harfli anahtar ad sayılmaz), değilse değer basılmadan red;
    `provider.api_key`/`token`/`key` alanı da basılmadan red; ad yoksa
    `Authorization` gönderilmiyor. `is_local` localhost'u tanıyor.
  - **Hata türleri:** `ProviderEmptyReply` (`null`, `""`, boşluk; üç
    sağlayıcıda), `ProviderBadResponse` (JSON değil ya da biçim yanlış).
    Mesajlar: zaman aşımı, 429/kota, 503, bağlantı, 401/403, 413, JSON
    olmayan gövde — her biri ne yapılacağını söylüyor. `scrub` istek
    başlığındaki anahtarı sunucu metninden siliyor.
  - Bulgu ve düzeltme: `max_retries: 0` iken reddedilen bağlantı "Request
    failed after retries" diye bitiyordu; artık `ProviderUnavailable` ve
    adresi söylüyor.
  - **`advise` kısmi rapor:** hedefe özgü hatalar (fazla büyük, kesik, boş,
    okunamaz, zaman aşımı) yalnızca o hedefi atlıyor; kota, sunucu ve yetki
    hatası koşuyu durduruyor. Rapor her durumda yazılıyor; `failed` alanı
    (hedef ve neden; alan eklemek advice şemasını artırmaz) ve Markdown'da
    "Partial report" bloğu. Çıkış 1: koşu durduysa ya da hiçbir hedef
    bitmediyse. Kesik/fazla büyük yanıt artık `budget.skipped`'e değil
    `failed`'e yazılıyor ("skipped (budget)" yanlış adlandırmaydı).
  - **Önbellek:** `advise` yanıtı ayrıştırıldıktan sonra yazıyor
    (`advisor.remember`); `unstructured` sonuçta ne ilk yanıt ne onarım
    yazılıyor; onarımla düzelende ikisi. `explain` okunamayan yanıtı,
    `chartests` biçimsiz yanıtı yazmıyor. `apply`'ın patch yanıtları
    değişmedi: uygulanamayan patch modelin ölçülen denemesidir.
  - **İnceleme düzeltmeleri (2026-12-23):**
    - `said()` önce siliyor, sonra kırpıyor (300. karakterde bölünen anahtarın
      başı sızıyordu). Aynı sıra hatası başka yerde yok; `bench`'teki kırpma
      temizlenmiş metinde.
    - `safe_url` ve `url_secrets` (`providers/base.py`): `base_url`'deki
      kullanıcı bilgisi ve sorgu hiçbir mesajda yok. `httpx.InvalidURL` artık
      yakalanıyor; YAML hatası satırı alıntılamıyor.
    - `advise`: okunabilir tek yanıt yoksa çıkış 1 (`unstructured` dahil).
      Yalnızca bütçe yüzünden hiç sorulmayan koşu ve `explain` 0 kaldı.
    - Önbellek yazılamazsa koşu sonunda stderr'e bir uyarı
      (`cli._warn_uncached`, `ResponseCache.warning`).
  - **İkinci inceleme düzeltmeleri (2026-12-23):**
    - `base_url` sorgusu: yol artık sorgudan önce (`…/v1/chat/completions?a=b`);
      üç sağlayıcı ortak `providers/base.py::endpoint`'i kullanıyor.
    - 401/403 metni gönderilene göre (`base.py::_rejected`): anahtarsız
      `openai_compatible` → `provider.api_key_env`; `ollama` → anahtar
      göndermediğini söylüyor; adreste kullanıcı bilgisi → onu denetle (httpx
      onu `Authorization` olarak yolluyor ve Bearer anahtarını eziyor); anahtar
      gönderildiyse metin aynı.
    - Hiç modül ölçülmeyen koşu: ortak `report/empty.py`. `advise` "Nothing
      over threshold" demiyor; `explain` (`--no-llm` dahil), `arch` ve `verify`
      de nedeni söylüyor. Çıkış kodları değişmedi. `apply`, `chartests`,
      `loop` zaten hedef bulunamadı diye 1 ile bitiyor; dokunulmadı.
    - `tests/test_report.py` satır sarmasından bağımsız: 7 çıktı testi dosyası,
      4 `--basetemp` uzunluğu ve COLUMNS 80/100/200 ile yeşil.
    - Dört kontrol yeşil: 2423 paket testi (10 atlandı; COLUMNS=100 ile de),
      91 fikstür testi.
  - **Ölçülemeyen projede kapılar (2026-12-23):**
    - `verify --fail-on-regression`, `diff --fail-on regression` ve
      `new-violation`: karşı tarafta modül varken şimdiki tarafta hiç modül
      yoksa çıkış 1 ve tek satır neden (`cli._unmeasured_gate`). Bayrak yoksa
      ya da karşı taraf da boşsa 0. En az bir modül ölçüldüyse davranış aynı.
    - `diff` nedeni söylüyor; yol olarak geçici kopya değil kullanıcının yolu
      ve revizyon yazılıyor. JSON alanları ve şema değişmedi. PR yorumuna
      yolsuz tek satır eklendi. Action `diff`'in çıkış kodunu taşıdığı için o da
      düzeldi (`tests/test_action.py`).
    - Ratchet: `rlens baseline update` hiçbir şey ölçemezse dosyaya dokunmuyor
      ve 1 ile bitiyor (eskiden kabul edilmiş bulguları siliyordu). `diff
      --fail-on new-violation` iki taraf da boşken, kullanılan baseline
      dosyasında bulgu varsa 1 ile bitiyor; dosya yoksa ya da boşsa 0.
    - Dört kontrol yeşil: 2460 paket testi (10 atlandı; COLUMNS=100 ile de),
      91 fikstür testi.
  - B1 kararı CHANGELOG'da: anahtar yoksa önbellek dolu olsa da komut duruyor.
  - Yeni: `tests/test_provider_resilience.py` (122 test, yerel sahte HTTP
    sunucusu; gerçek servise gidilmiyor), `tests/test_empty_scan.py` (64 test).
- **Faz B1 bitti (2026-12-22): hata mesajları ve yönlendirme.** README ve
  sürüm commit'i kullanıcı kararıyla bu parçada yok.
  - rich biçimlendirmesi: `pr[a]oj` klasörü `proj` görünüyordu. `_fail` mesajı
    kaçırıyor; `cli.py`'deki rapor yolları, `Skipping ...` ve uyarı satırları,
    terminal ve `arch` başlığı, atlanan dosya nedenleri, notlar, `verify`
    uyumsuzluk satırı ve `advise`'ın modelden gelen üç alanı da
    (`evidence`, `destination layer`, `addresses`). `bench` günlüğü
    `markup=False`.
  - `verify` şema hatası `git stash` → `rlens scan` → `git stash pop` diyor.
  - Config yok: `scan` ve `arch` bilgi satırı basıyor (`--format json`'da
    stderr). Açıkça verilen ve olmayan `--config` zaten typer kullanım hatası
    (çıkış 2); değişmedi.
  - 0 dosya: `report/terminal.py::empty_scan_message` dizinde `.py` yok mu,
    desenler mi seçmedi ayırıyor; ikincisinde desenleri, config dosyasını ve
    alt dizin tuzağını söylüyor. Çıkış kodu 0 kaldı.
  - Sağlayıcı: `providers.check_ready` model ve anahtarı ilk istekten önce
    denetliyor (`advise`, `explain`, `apply`, `chartests`, `loop`; `bench`
    değil). Mesajlar YAML satırlarını, projedeki `.env`'i ve `ollama`'yı
    söylüyor; `.env.example`'a (yalnızca bu depoda var) işaret etmiyor.
    Davranış farkı: önbellekte yanıt olsa da anahtar yoksa artık duruyor
    (incelenmedi: önbellekten anahtarsız çalışan kullanıcı var mı).
  - `scan` sonunda "sıradaki adım" (`cli.next_steps`): bulgu varsa `explain
    --no-llm` ve `advise`, rapor yazıldıysa `verify`. Yalnızca
    `console.is_terminal` iken.
  - Yeni test dosyası `tests/test_cli_guidance.py` (22 test).
  - Dört kontrol yeşil: 2271 paket testi (10 atlandı), 91 fikstür testi.
- **Faz A bitti (2026-12-22): A7 kararları ve bitiş denetimi.** Kullanıcı A7
  sonucunu kabul etti; beş kararı yol haritasında (Kapsam kararları tablosu).
  - `total_complexity` için eşik yok; Faz D'de kullanılır (A6 satırı).
  - **A8 bitti:** `god_class` kapısı değişmez. Kullanıcıya görünen metinler
    tarandı; kesin hüküm veren iki yer vardı ve yumuşatıldı: `scan` terminali
    etiket görününce "large and possibly unfocused: take a closer look" notu
    basıyor (`report/terminal.py::GOD_CLASS_NOTE`), `explain --no-llm`
    cümlesine aynı anlam eklendi. README tablo satırı ve sınırlılık bölümü de.
    Prompt'ta kokunun sözlü tanımı yok (yalnızca etiket adı), değişmedi.
    K4 ve K17'ye ek. Tanım Faz C'den sonra yeniden ele alınır.
  - README'ye "Known limitation: no validated link to later bugs" (LCOM4 ve
    `god_class` belirsiz, `total_complexity` 0,572, eşiksiz).
  - A9 "Bekleyenler"e taşındı ("bekler"). Faz D'nin ilk işi `hotspots`
    (gerekçe A7 keşif sonucu, keşif olduğu yazılı).
  - **Bitiş denetimi:** dört ölçüt tek tek denetlendi (yol haritası Faz A,
    "Denetim"). Eksik olan `verify`'dı: şema 3 tabanını yalnızca uyarıyla
    karşılaştırıp 0 ile çıkıyordu. Artık `cli.py::_schema_mismatch` ile
    taramadan önce çıkış 1 (K19 Karar 3; `CHANGELOG` "Changed"). Korpus
    envanteri yeniden üretildi, birebir aynı (zaman dosyası geri alındı);
    etki özeti `v2-tanim-kararlari.md` sonunda.
  - Dört kontrol yeşil: 2249 paket testi (10 atlandı), 91 fikstür testi.
- **Faz A7 ana ölçümü yapıldı (2026-12-22).** `defect_measure.py`, 11 proje,
  4 102 dosya. Denetim 2 1,25'te tutmadı (0,543), §5 gereği sınır 1,10 (0,517);
  denetim 1 (AUC 0,801) ve 3 tuttu. **S1 LCOM4 Belirsiz** (yalnızca 5 projede
  sayılabildi; ortalama 0,522, üst uç 0,549). **S2 G1 ve G2 Belirsiz → A7, A8'i
  belirlemez.** **S3 `total_complexity` Var** (8 proje, 0,572 [0,511; 0,634]).
  Keşif: en güçlüsü önceki 12 aydaki değişiklik × `total_complexity` (0,612).
  pandas ve saleor çıkarılınca doğrulayıcıların yönü değişmiyor; G1/G2'nin işareti
  sıfır civarında dönüyor. §6'nın önerileri (LCOM4 için README notu, S3 için eşik
  tartışması) kullanıcıya bırakıldı; ürün koduna ve README'ye dokunulmadı.
  Yeni: `defect_measure.py`, `tests/test_hardening_defect_measure.py`,
  `results/defect-history.json`. İlk koşu sonuç üretmeden çöktü (sapma 4).
- **Faz A7 adım 1–3 bitti (2026-12-22): etiket sınandı.**
  `experiments/hardening/defect_history.py` geçmişi indirir (~600 MB,
  `.cache/_history/`), `T0` birimlerini ve düzeltme etiketlerini çıkarır.
  26 projenin 11'i uygun (sınır 8). Etiket kesinliği 88'de 78 (%88,6), kapı
  (%80) geçti; yanlışların çoğu "fix" diye yazılmış tip/lint commit'leri.
  Kaçırma örnekleminde 44'te 6 düzeltme. Bir sapma yazıldı (örneklem `T0`
  birimlerine dokunan commit'lerden). Metrik hesaplanmadı. Ayrıntı:
  `defect-history.md` "Ölçüm".
- **Faz A7 ön kaydı yazıldı (2026-12-20), kullanıcı onayladı (2026-12-22).** Onayla gelen üç düzeltme §2'de: `Revert` commit'i sayılmaz;
  sözcükler tam sözcük eşleşir (conventional commit önekleri dahil); dışlama
  listesinden test/doc/changelog/ci sözcükleri çıktı.
  `experiments/hardening/defect-history.md`: soru, veri, hata düzeltme
  commit'inin tanımı ve sınanması, boyut eşlemesi, karar kuralı. Hiçbir commit
  geçmişi indirilmedi.
- **Faz A6 bitti (2026-12-20): modül boyutu (K23).** Scan şeması 4'te kaldı.
  - `modules[]`'a `function_count`, `class_count`, `total_complexity` (dosyanın
    bütün karar noktaları + 1) eklendi. Eşiksiz, yalnızca JSON'da; terminal
    sütunu yok (kullanıcı kararı), `verify`/`diff` karşılaştırmaz.
  - Değer tek başına gizli modül bulmuyor (74'ün 73'ünde zaten bulgu var). Asıl
    kullanımı Faz D hotspot analizinin karmaşıklık ekseni; `docs/03` §2.2'deki
    formül WMC'den buna çevrildi.
  - Testler: `tests/test_module_size.py` (elle değerler, ölçülen aday M ile
    eşitlik), `tests/test_hardening_module_size.py`.
  - Dört kontrol yeşil: 2193 paket testi (10 atlandı), 91 fikstür testi.
- **Faz A5 bitti (2026-12-20): iç fonksiyonların karmaşıklığı (K22).** Scan
  şeması 4'te kaldı, CC'nin anlamı değişmedi.
  - Yeni alan `cyclomatic_complexity_with_nested`, eşiksiz, yalnızca JSON'da.
  - Terminal bölümü **yapılmadı**: kullanıcının önceden yazdırdığı ret kuralı
    tuttu (12'lik örneklemde 6 fonksiyon okunması zor değil; sonuç sınırda, K22).
  - CC düşüp bu değer düşmezse `verify`, `diff` ve PR yorumu "complexity moved
    into nested functions, not reduced" der; verdict değişmez. Böyle kalkan CC
    bulgusu "resolved" listesinde aynı notla durur; sayım ve ratchet değişmez.
  - Korpusta 170 fonksiyon (21 proje) CC < 10 ama içindekilerle ≥ 10.
  - Dört kontrol yeşil: 2177 paket testi (10 atlandı), 91 fikstür testi.
- **Windows'ta yönlendirilen çıktı çökmesi düzeltildi (2026-12-20).** Boruya ya
  da dosyaya giden tablo, yerel kodlamada (cp1254) `→` yüzünden
  `UnicodeEncodeError` veriyordu. `cli.main` yönlendirilmiş akışı UTF-8 yapar;
  `PYTHONIOENCODING` seçimi korunur, taşınamayan karakter `?` olur.
  Okuyan uç erken kapanınca (`| head`) çıkan `OSError` traceback'i de giderildi.
  Testler: `tests/test_output_encoding.py`.
- **Faz A4 bitti (2026-12-19): kesin ve ertelenmiş döngü, import çözümü
  (K21).** Arch şeması 2; scan şeması 4'te kaldı.
  - `LV-CYCLE` yalnızca modül başı import'larla (korpusta 42 döngü, 247 modül,
    16 proje). Kalanı `deferred_cycles`'ta (39 / 2 536 / 20), kapatan import'un
    dosya, satır ve türüyle; CI'ı, ratchet'i ve prompt'ları etkilemez.
  - Kesin döngü ertelenmişe düşünce `verify`, `diff` ve PR yorumu "deferred, not
    resolved" der, çözülmüş saymaz.
  - Import'lar Python 3'ün kuralıyla çözülür: önekinsiz ad paketin içindeki
    modüle bağlanmaz (istisna yok, kullanıcı kararı), göreli import tam eşleşir,
    kökün `__init__`'ine kenar kurulur. Standart kütüphane listesine gerek
    kalmadı, ürüne girmedi.
  - Tarama kökünden bağımsızlık testle sabit: 22/22 projede fark sıfır
    (`tests/test_import_cycles.py`).
  - Ölçülen etki: 5 237 modülün 1 912'sinde Ca ya da Ce değişti; DCC tek
    sınıfta (10 → 9); katman ihlali fikstürde (4) ve bu depoda (12) aynı,
    korpusta katman beyan eden proje yok.
  - Maliyet: awscli'nin takma adla sunduğu `botocore`/`s3transfer` kenarları
    (468 çift). `FUTURE.md` "takma ad beyanı".
  - Yeni: `retired_imports.py` (eski çözücü, dondurulmuş), `import_fix_effect.py`.
  - Dört kontrol yeşil: 2146 paket testi (10 atlandı), 91 fikstür testi.
    Korpus indirilmemişse 22 test daha atlanır.
- **Faz A3 bitti (2026-12-19): `Doc(...)` LOC'tan çıktı, koku hedefi
  `modül:fonk`.** Öneri maddesiydi, kullanıcı onayladı. İkisi de şema 4'te.
  - K20: imzadaki `Annotated[T, Doc("...")]` belgesi LOC'a girmez
    (`func_metrics._signature_doc_lines`). Ölçüm
    (`experiments/hardening/signature_docs.py`): fastapi'de toplam LOC
    11 315 → 5 464, LOC ≥ 40 49 → 47, `long_method` 11 → 11; diğer 25
    projede değişiklik yok. Eski notun "11 fonksiyon" ve "%38" sayıları
    yeniden üretilemedi (`metric-distribution.md` §5 düzeltme notu).
  - K18 Karar 2: modül fonksiyonunun koku hedefi `modül:fonk`; `advise`
    kokuyu fonksiyona tam adla bağlar (önce son ek aramasıydı).
  - Dört kontrol yeşil: 1951 paket testi (10 atlandı), 91 fikstür testi.
- **Faz A2 bitti (2026-12-19): prompt hataları.** Öneri maddesiydi, kullanıcı
  onayladı.
  - LOC etiketi "physical lines" yerine gerçek tanımı (K1) söylüyor.
  - İzinli metrik listesi ve JSON örneği hedef türüne göre
    (`advise/prompts.py::METRICS_BY_KIND`); `verify`'ın ölçtükleriyle aynı
    olduğu testle sabit. Listede olmayan tahmin uyarıyla atılır.
    `rationale_metric_link` denetimi değişmedi.
  - `SYSTEM_INSTRUCTION` ve `--metric-rules` bloğu değişmedi; ikisi hâlâ sınıf
    metriklerinin adını da anıyor.
  - Bulgu: `bench.suite.prompt_hash` bu değişikliği görmüyor (`FUTURE.md`,
    LensBench v2).
  - Dört kontrol yeşil: 1934 paket testi (10 atlandı), 91 fikstür testi.
- **Faz A1 bitti (2026-12-19): DAM ve CAM çıktı, scan şeması 4.** K19
  kullanıcı tarafından onaylandı.
  - Rapor, tablo, `advise`/`explain` prompt'ları, izinli tahmin metrikleri ve
    `verify` deltası. Eski öneri belgesindeki DAM/CAM tahmini "doğrulanamaz".
  - `data_class` (Y2): erişimci, sınıfın kendi attribute'unu döndürmeli;
    statik metot sayılmaz. Önceden yazılan aday Y1 kendi ret koşuluna takıldı.
    Korpusta 12 → 22 sınıf, eski 12'nin hepsi duruyor.
  - `metrics.cam_min_annotation_coverage` ve `smells.data_class.min_dam`
    kalktı; eski config nedenini söyleyen bir hatayla reddedilir.
  - DAM/CAM tanımları `experiments/hardening/retired_metrics.py`'ye taşındı;
    eski ölçümler onunla aynen üretiliyor (K19 "Uygulama").
  - Dört kontrol yeşil: 1926 paket testi (10 atlandı), 91 fikstür testi.
- **Faz A0 bitti (2026-12-19).** 2.4.0 hazırlığı yayımlanmamış hale getirildi
  ve `rlens diff` tablo hatası düzeltildi.
  - `__version__` 2.3.0; `CHANGELOG.md` "Unreleased"; README durum notu,
    bölüm başlıkları ve sürüm tablosu (2.4 komutlarının PyPI'da olmadığı
    yazılı); `docs/06` 2.4 notu.
  - `action/README.md` ve `action/action.yml` var olmayan `v2.4.0` etiketini
    gösteriyordu; `<release-tag>` yapıldı ve Action'ın sonraki sürüme kadar
    çalışmayacağı yazıldı (PyPI'daki 2.3.0'da `diff` yok). **Faz B'de gerçek
    etiketle doldurulacak.**
  - `cli.py`: `diff` satırları `[yellow]+[/]` yazısını düz metin basıyordu
    (`markup=False`). İşaret artık renkli; bulgu metni `escape()` ile
    korunuyor. İki yeni test (`tests/test_diff_command.py`), düzeltmeden önce
    ikisi de kırmızıydı.
  - Dört kontrol yeşil: 1913 paket testi (10 atlandı), 91 fikstür testi.
- **2.4.0 yayına hazırlandı (2026-11-11).** Kullanıcı kararı: 2.4.0
  benchmark sonucu olmadan yayımlanır. `__version__` 2.4.0; `CHANGELOG.md`
  2.4.0 girdisi (eksik kalan Gemini/NVIDIA sağlayıcıları, `models.yaml`
  `removed`, boş yanıt düzeltmesi eklendi; LensBench maddesi pilot notuyla).
  README (durum, LensBench bölümü, sürüm tablosu, "Next"), AGENTS.md faz
  tablosu, STRUCTURE.md (sağlayıcı dosyaları; "No Gemini … adapters yet"
  düzeltildi), `docs/02` Aşama 6 bitiş ölçütü (gerekçesiyle) ve `docs/06`
  2.4.0 notu güncellendi. Scan şeması 3, advice şeması 2 (değişmedi).
  Dört kontrol yeşil: 1911 paket testi (10 atlandı), 91 fikstür testi.
  - Yayın öncesi kapsam denetimi (`docs/02` §1 ve aşamalar, kodla):
    kararı olmadan yapılmamış iki madde çıktı, `advise`'ın
    `expected_refactoring_type` alanı ve ensemble modu; ayrıca `docs/06`'daki
    Structural Opacity / Gameability Index. Kullanıcı kararıyla ertelendi:
    `docs/02` §1.2 notu, `docs/06` ve `docs/00` satır notları, `FUTURE.md`
    (ikisi LensBench v2 maddesinde, ensemble ayrı madde).
    `expected_refactoring_type` istemi değiştirdiği için v2'nin ön kaydından
    önce karara bağlanmalı.
  - Paket derlendi (`refactorlens-2.4.0` wheel + sdist), temiz bir venv'e
    kuruldu: `rlens --version` 2.4.0, `rlens scan` çalışıyor, sağlayıcılar
    gemini/groq/nvidia/ollama.
- **LensBench v1 pilot olarak kapatıldı (2026-11-11, kullanıcı kararı).**
  Ürün kilometre taşına ulaşınca, ürünün son haliyle yeni ön kayıtlı bir
  deney (LensBench v2) yapılacak. Boş yanıtı yakalayan adaptör düzeltmesi
  kaldı (aşağıdaki madde).
  - Ön kayıt: §9 **N9** (nemotron'un uzun girdide boş/anlamsız çıktısı,
    teşhis tablosu, sıfır birim, pilot kararı) ve yeni **§10 Pilot
    dersleri** (uzun girdi seçim testi; ücretsiz kota süreleri ve bütçe
    planı; her birincil model için önceden yazılmış yedek; bench'in
    dondurulmuş ayrı kopyadan koşulması).
  - Kayıtlar korunur, pilot olarak raporlanır: gpt-oss-120b 48,
    gpt-oss-20b 48, Gemini 34 birim. `bench/results/` altında hiçbir şey
    silinmedi, `models.yaml` değişmedi, `rlens bench report`
    çalıştırılmadı, hiçbir oran hesaplanmadı.
  - `FUTURE.md` → "Deneyler: LensBench v2" (tetikleyici: 2.5.0
    yayımlandığında). `docs/03`'ün "LensBench ve FINDINGS-3 tamamlanmış"
    önkoşulu kullanıcı kararıyla kaldırıldı, gerekçesi orada.
- **Nemotron bench istemlerinde kullanılamıyor; koşu durdu (2026-11-11).**
  Eski Gemini süreci kapanmıştı (kayıt 34'te kaldı). Koşu yeni
  `models.yaml` ile başladı, Groq modelleri bitmiş sayıldı;
  `nvidia/nemotron-3-ultra-550b-a55b`'nin ilk öneri çağrısı (istem 2362
  token) `content: null`, `finish_reason: stop`, 6 token (hepsi
  `reasoning_tokens`) döndürdü. İki denemede aynı. **NVIDIA için hiç birim
  kaydedilmedi.**
  - Kod hatası düzeltildi: `openai_compat` boş içeriği sessizce geçiriyordu,
    `advise` `TypeError` ile çöktü. Artık yanıtın şeklini (finish_reason,
    mesaj alanları, usage) yazan `ProviderError`; koşu durur.
    `test_providers.py` +2.
  - Teşhis denemeleri (bench içeriği yok; `textwrap.py`'nin ilk N
    karakteri, "What does this code do?"): "Say ok." ve kısa JSON isteği
    düzgün; 513, 1071, 2044 (2247 token üretip) ve 2933 token'lık
    istemlerde `content` boş. Üretilen metin anlamsız: varsayılanla
    `reasoning_content` "\ufffd的那些\ufffd那些";
    `chat_template_kwargs.enable_thinking=false` ile `content` "."; `thinking=false` ile
    ")I)),))-…"; `/no_think` ile boş. Seçim denemesi (b) kısa istemle 2646
    kelime üretmişti; sorun uzun girdide. Sebep (sağlayıcı tarafı mı, geçici
    mi) incelenmedi.
  - Dört kontrol yeşil: 1911 paket testi (10 atlandı), 91 fikstür testi,
    ruff temiz.
- **N8: Gemini birincil setten çıktı, yerine NVIDIA NIM (2026-11-10).**
  Kullanıcı kararı, hiçbir oran hesaplanmadan (`rlens bench report`
  çalıştırılmadı, sonuç dosyası açılmadı, `bench/results/` altında hiçbir
  dosya silinmedi).
  - Sağlayıcı `nvidia` (`providers/nvidia.py`, `NVIDIA_API_KEY`). Groq'un
    istek mantığı `providers/openai_compat.py`'deki ortak sınıfa taşındı;
    Groq ve NVIDIA ondan türüyor (çıktı sınırı alanı: Groq
    `max_completion_tokens`, NVIDIA `max_tokens`). 429/503/413/kopan bağlantı
    `base.post_with_retry`'dan geliyor. `config.KNOWN_PROVIDERS`,
    `env.example` güncellendi.
  - Seçim kuralı denemeden önce ön kayda yazıldı (N8). Denemeler:
    `nvidia/nemotron-3-ultra-550b-a55b` (a) 1,4 s, (b) 117,5 s → geçti,
    `primary: true`; `deepseek-ai/deepseek-v4.1-flash` (a) 300 s'de zaman
    aşımı → geçmedi, eklenmedi.
  - `models.yaml`: üçüncü birincil satır NVIDIA; Gemini yeni `removed`
    listesinde (koşulmaz). `rlens bench report --models` çıkarılan modelin
    kaydını (`journal.jsonl`) okur (`bench.runner.partial_result`; yalnızca
    aynı suite/istem/proje özetli birimler), tabloda "34/48 (removed)" ve
    ayrı "Removed from the primary set" bölümüyle gösterir, hükme katmaz
    (`verdict_items(..., removed)`). Yeni `--root` seçeneği kayıtların
    yerini verir.
  - Ön kayıt: §9 N8, §5 tablosu, §7 sınırlılık. `prompt_hash`
    `b4e04b5ebd198adb`, `suite_hash` `05a5c58a0239ffc6` aynı; `models.yaml`
    sha256 `ad83722beb5ce112`.
  - Testler: `test_providers.py` +11, `test_bench.py` +7. Durum: 1909 paket
    testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **Kopan bağlantı koşuyu durdurmuyor (2026-10-24).** `WinError 10054` ile
  koşu durmuştu; kopan bağlantı artık 503 gibi `ProviderUnavailable`
  (ön kayıt N7 eki). Koşu durumu: 120b 48, 20b 48, Gemini 17.
- **503 kotayı yakmıyor, kopya sonuç dosyası yazılmıyor (2026-10-22).**
  2026-10-21'de Gemini'nin günlük 20 isteği üç 503 dalgasında (× 7 deneme)
  bitti, tek birim tamamlanmadı. 503 artık en çok bir kez yeniden denenir
  (`MAX_UNAVAILABLE_RETRIES`; ön kayıt N7 eki). Ayrıca yeniden başlatılan
  koşu, içeriği en yeni sonuç dosyasıyla aynıysa yeni tarihli kopya yazmaz
  (`bench/results/` altında model başına üç özdeş JSON birikmişti; eski
  kopyalar koşu bitince silinecek). Koşu durumu: 120b 48, 20b 48, Gemini 13.
- **N7: 503 koşuyu durdurmuyor (2026-10-21).** Gemini yeniden denemelerden
  sonra da 503 ("high demand") döndürünce tüm koşu duruyordu. Tükenen 503
  artık `ProviderUnavailable` (`ProviderRateLimited` alt türü): rotasyon
  sıradakine geçer, bekler, yeniden dener. Ön kayıt §9 N7. Koşu durumu
  2026-10-21: gpt-oss-120b 48/48, gpt-oss-20b 48/48 (ikisi bitti), Gemini
  13/48. Süreç 2026-10-18 akşamı durmuştu (bilgisayar kapanması/uyku ve 503);
  yeniden başlatıldı.
- **FINDINGS-3 literatür bağı taslağı (2026-10-18).** `docs/findings-3-literatur.md`:
  SWE-Refactor (arXiv:2602.03712), EMSE 2026 (doi:10.1007/s10664-026-10925-0;
  özet ön baskıdan, arXiv:2510.03914), SpecBench (arXiv:2605.30314), ayrıca
  Liu ve diğ. (ASE 2025) ve Midolo ve diğ. (Python, arXiv:2601.13139). Her
  kaynak birincil sayfasından, özet düzeyinde okundu; tam metin okunmadı.
  Sonuçlardan bağımsız; FINDINGS-3'ün ilgili çalışmalar bölümüne taşınacak.
  LensBench koşusu sürüyor (2026-10-18 00:06: 120b 38, 20b 45, Gemini 6).
- **Blok 3 açığı: eşik mantığı taşındı (2026-10-17).** `class_violations`,
  `function_violations` `report.terminal`'den yeni
  `src/rlens/analysis/thresholds.py`'ye; `advise.selector` artık sunum
  katmanına geri çağırmıyor. Davranış aynı (testler değişmeden geçti, yalnız
  import yolları). Kendi taraması: 13 → 12 ihlal, kalkan
  `selector → terminal`, yeni yok (`docs/self-architecture.md` §2).
  `importlinter` okumasını sınıra çekmek **ertelendi**: 14 çağrı yeri, biri
  unutulursa beyan sessizce kaybolur; Blok 5 ile.
- **LensBench N6 — Gemini günde 20 istek (2026-10-17).** Ücretsiz katman
  sınırı; kullanıcı kararı: beklenir (kalan ~5–15 gün). Birim en çok 15
  çağrı ister, günlük sınıra sığar. Koşu ayrık süreçte sürüyor; durum için
  `bench/results/run.log` ve kayıt satır sayıları.
- **LensBench N5 — zaman aşımı ve onarımda yutulan sağlayıcı hataları
  (2026-10-17).** Gemini'nin 3. biriminde 60 s zaman aşımıyla koşu durdu.
  Bench'in 180 s / 6 deneme ayarı yalnızca adaptörü seçiyordu; çağrılar
  proje varsayılanıyla gidiyordu → artık birim config'inde 300 s / 6
  (`bench.runner.TIMEOUT_SECONDS`, `MAX_RETRIES`). Tükenen zaman aşımı
  `ProviderTimeout`; döngüde `timeout` boşluğu (rapor sağlayıcı sınırı
  sütunu). `apply`/`advise` onarım çağrıları artık kota ve zaman aşımını da
  yutmuyor (`PROVIDER_SIDE_ERRORS`); biten birimlerin etkilenmediği
  kayıtlardan doğrulandı. Testler +8 (1882 paket, 10 atlandı; 91 fikstür).
- **LensBench N4 — qwen kullanılamıyor, yerine Gemini (2026-10-03).**
  - `qwen/qwen3.8-27b` Groq ücretsiz katmanında her isteği 429 "Request too
    large … OTPM Limit 1000" ile reddediyor (tek cümlelik istek dahil); hiç
    birim tamamlanmadı. Bu 429 kota sanılıp sonsuza dek bekleniyordu: gövdesi
    "Request too large" diyen 429 artık `ProviderRequestTooLarge`, yeniden
    denenmez (`providers/base.py`).
  - Kullanıcı kararı: qwen yerine Gemini ücretsiz katmanından bir model.
    Yeni `src/rlens/providers/gemini.py` (`generateContent`, anahtar başlıkta,
    düşünme parçaları atlanır, `MAX_TOKENS` → `ProviderTruncated`);
    `advised_wait` Gemini'nin "retry in Ns" ve `retryDelay` önerisini okur.
  - Ön kayıt §9 N4 yazıldı. Seçim kuralı denemeden önce konuldu (preview
    olmayan en yeni flash, ücretsiz katmanda çağrı geçiyorsa; deneme istemi
    "Say ok."): **`gemini-3.8-flash`** (2026-10-17). `models.yaml` sha256
    `6497f5585a66fdca`; `prompt_hash`/`suite_hash` yeniden hesaplandı, aynı.
    §5 tablosu ve §7 sınırlılığı (iki sağlayıcı) güncellendi.
  - Koşu ayrık süreç olarak sürüyor (oturumdan bağımsız; çıktı
    `bench/results/run.log`, `.gitignore`'a eklendi). Başlarken kayıtlar:
    gpt-oss-120b 18, gpt-oss-20b 17, Gemini 0 birim.
  - Testler: `test_providers.py` +11. Durum: 1874 paket testi (10 atlandı),
    91 fikstür testi, ruff temiz.
- **Kullanıcı kararları (2026-10-03) ve ön kaydın dondurulması.**
  - LensBench: şimdilik ücretsiz modeller, liste düzenlenebilir ve
    genişletilebilir → `bench/lensbench-v1/models.yaml` (birincil set:
    groq `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`;
    Groq hesabında bu iş için kullanılabilir başka model yoktu, Ollama kurulu
    değil). `rlens bench run --models`, `rlens bench report --models`:
    hükümler yalnızca birincil setle; `primary: false` eklenen modeller
    tablolarda görünür, hükmü değiştirmez (testle sabit).
  - Ön kayıt taslaktan değişti (ilk çağrıdan önce): model eşiği 4 → 3,
    "dörtte üç" üç modelde "hepsi"; karar eşikleri aynı. Belge **dondu**:
    `prompt_hash` b4e04b5ebd198adb, `suite_hash` 05a5c58a0239ffc6.
  - Yayın: 2.4.0 LensBench sonuçlarıyla. Tip çıkarımı atlandı (FUTURE.md).
    Action Marketplace'te listelenmez, tag ile kullanılır (FUTURE.md).
  - Bench koşusunda sağlayıcı yeniden denemesi 6 (ücretsiz katmanda
    `Retry-After`'a uyulur); günlük kotaya takılan koşu aynı komutla sürer.
    **Düzeltme (N5, 2026-10-17):** bu ayar uygulanmıyordu; çağrılar 60 s / 3
    denemeyle gidiyordu. Artık 300 s / 6.
  - Durum: 1853 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
  - **LensBench v1 gerçek koşusu sürüyor** (üç model × 48 birim). Ön kayıt
    işletme notları (§9): N1 — istek başına sınır (HTTP 413) ölçüm boşluğu,
    birim `provider_limit`, yeniden denenmez; `apply`/`advise` onarım
    çağrısındaki 413 artık `rejected`/`unstructured` sayılmaz. N2 — günlük
    kota (429, `gpt-oss-120b` 200 000 token/gün, birim başına ~14 000):
    birim yeniden koşulur; `--models` kotaya takılan modeli bırakıp sıradakine
    geçer, `--wait-minutes` bekler. N3 — kesilen öneri yanıtı: bench'te
    öneri çağrıları da 16 384 çıktı sınırıyla; aşan yanıt `output_limit`
    boşluğu, yeniden denenmez. Komut:
    `rlens bench run --suite bench/lensbench-v1/suite.yaml --models
    bench/lensbench-v1/models.yaml --wait-minutes 30`.
- **v2.4 Aşama 6 — LensBench altyapısı ve ön kayıt taslağı** (koşu yok).
  - Ön kayıt `docs/lensbench-v1-onkayit.md`: H1 (geri besleme), H3 (aşırı
    güven), H4 (tür), **H5 yeni** (kalıntı: NOM/LCOM4 "down" sarmalayıcı
    kalınca daha çok tutmaz — Aşama 4 bunu ölçülebilir yaptı); H2 ertelendi.
    Eşikler `src/rlens/bench/report.py` sabitleriyle birebir.
  - Yeni: `src/rlens/bench/{suite,runner,report}.py`, `rlens bench run`
    (`--dry-run` çağrı sayısı), `rlens bench report`, suite
    `bench/lensbench-v1/suite.yaml`. Projeler geçici git depolarına
    kopyalanıp içerik özetiyle donar; önbellek yok; birim başına kayıt
    (`journal.jsonl`, git dışı), kesilen koşu sürer; rapor özetleri farklı
    sonuçları birleştirmez.
  - `run_loop`: `arch_context`, `metric_rules` parametreleri; iterasyonda
    `advice_status` (kısıt uyumu).
  - Testler: `test_bench.py` 18 (gerçek suite şekli ve maliyeti, hedeflerin
    varlığı, koşu/devam, kaynak projeye dokunulmaması, karar kuralları).
  - **Kullanıcı kararı bekleyen:** model listesi (≥ 4) ve bütçe; ön kayıt §5.
  - Durum: 1848 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **v2.4 Aşama 5 — `rlens diff`, baseline/ratchet, GitHub Action** (kararlar
  `docs/02` Aşama 5 durum notunda).
  - Yeni: `src/rlens/diff/` (ref'ler depo dışında ayrık worktree'lerde;
    `verify` deltası, Goodhart, değişen dosyalarda refactoring türü; bulgu
    kümeleri ve ratchet; PR yorumu), CLI `rlens diff base..head`
    (`--path`, `--format table|json|pr-comment`, `--fail-on
    none|regression|new-violation`, `--baseline`), `rlens baseline update`,
    `action/action.yml` + `action/README.md` + gerçek örnek yorum.
    `verify/diff.py`'deki iki anahtar fonksiyonu herkese açık adla verildi.
  - Testler: `test_diff_command.py` 13 (gerçek iki commit'lik depo; ağaç
    temiz, worktree kalmıyor; ratchet; baseline), `test_action.py` 6
    (action'ın betiği yerelde koşuldu: yorum dosyası, çıkış kodu).
  - Örnek PR yorumu (layered kopyası, `main` → `loop` branch'i): OrderService
    improved (WMC 56→26), `god_class` çözüldü, PricingService'te yeni LCOM4
    eşik aşımı, 4 Extract Class / 26 sarmalayıcı.
  - **Kullanıcı kararı:** Marketplace listelemesi `action.yml`'i depo kökünde
    ister; şu an `action/` altında (tag ile kullanılabilir).
  - Durum: 1830 paket testi (10 atlandı), 91 fikstür testi, ruff temiz; paket
    test süresi ~3 dk (gerçek git depolu testler).
- **v2.4 Aşama 4 — refactoring türü tespiti** (tip çıkarımı hariç; kararlar
  `docs/02` Aşama 4 durum notunda).
  - Yeni: `analysis/refactoring_types.py` (rename, extract class, move method,
    extract method, inline, unknown; her biri `confidence` ile; taşınan
    üyenin arkasındaki delege eden sarmalayıcılar listelenir). `apply`
    raporunda `refactorings`, terminal/markdown satırı; `loop` tablosunda
    "Kind" sütunu.
  - Testler: `test_refactoring_types.py` 12 (beş tür, sarmalayıcı, yeniden
    yazılmış üye, kenarlar), `test_apply_runner.py` +2.
  - Gerçek veri (`loop` branch'leri): dört Extract Class, 26 sarmalayıcı;
    ilk sürüm iki birimi `unknown` bıraktı (yeniden yazılmış `discount_for`,
    kurucu bağlaması), kural düzeltildi, testli.
  - **Kullanıcı kararı bekleyen:** tip çıkarımı (`[typed]` extra, jedi/pyright)
    "yalnızca `ast`" kilitli kararıyla çelişiyor.
  - Durum: 1811 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **v2.4 Aşama 3 — `loop` ve kalibrasyon** (kararlar `docs/02` Aşama 3 durum
  notunda).
  - Yeni: `src/rlens/loop/feedback.py` (yön, kapı, arayüz; eşik yok),
    `loop/runner.py` (HEAD'den bağımsız iterasyonlar, durma kuralları,
    iterasyon başına ve toplam doğruluk/kapı/suspicious/Brier/ECE/çağrı),
    `report/loop.py`, `files.write_loop`, CLI `rlens loop` (`--target`,
    `--max-iter`, `--dry-run`), config `loop.max_iter` (3).
    `request_advice(feedback=...)`: verilmezse istem değişmez.
  - **Kabul (gerçek Groq, layered kopyası):** 3 iterasyon; 2/4, 2/4, broken
    (kurucu imzası değişti, 43 test hata, kapı reddetti, branch silindi).
    Brier 0.301 → 0.279. Geri besleme NOM/DCC tahminini değiştirmedi
    (tek koşu). Kullanıcının deposu temiz.
  - Plandan sapma: `confidence` zorunlu yapılmadı (AGENTS kilitli kararı).
  - Durum: 1797 paket testi (10 atlandı), 91 fikstür testi, ruff temiz; paket
    test süresi ~135 sn.
- **v2.4 Aşama 2 — `chartests` ve davranış kapısı 2.0** (kararlar `docs/02`
  Aşama 2 durum notunda).
  - Yeni: `src/rlens/chartests/generator.py` (istem, ayrıştırma, ön
    doğrulama: geçmeyen test fonksiyonu atılır, kalanlar ikinci koşuda da
    geçmeli; kapı seviye 2), `apply` testsiz projede kapı 2 ile çalışıyor
    (`no_gate` sonucu), `rlens chartests` komutu (`reports/chartests-*.py`),
    config `chartests` (`enabled_when_no_tests`, `per_method_cases`,
    `python`), fikstür `examples/untested_project` (Stock: NOM 6, WMC 18,
    LCOM4 1; elle hesaplandı, testle sabit).
  - **Kabul (gerçek Groq):** 15/15 test mevcut kodda geçti, patch kapı 2'den
    geçti; sonuç `mixed` (WMC 18→15, LCOM4 1→2, DCC 0→1), tahmin 2/2.
    Kullanıcının deposu temiz, commit tek dosya.
  - Test yazarken bulunan: kavrayışa çevirmek CC'yi düşürmez (`for`/`if`
    sayılır); ilk test örneği bu yüzden `unchanged` çıktı ve örnek
    düzeltildi. Gerçek koşuda model aynı hatayı yaptı (öneri 2: WMC 18→19).
  - README: testsiz proje ve `rlens chartests`; "kodunu çalıştırmaz"
    maddesine ikinci istisna (model yazımı test kodu, worktree'de).
  - Açık: kapı seviye 3 (hypothesis eşdeğerlik, opsiyonel); `tests.command`
    ile chartests'in birlikte kullanımı.
  - Davranış değişikliği: `tests.command` yokken `apply` artık reddetmiyor,
    kapı 2'ye geçiyor (`chartests.enabled_when_no_tests` varsayılan true);
    eski reddetme testi buna göre güncellendi.
  - Durum: 1786 paket testi (10 atlandı), 91 fikstür testi, ruff temiz; paket
    test süresi ~105 sn.
- **v2.4 Aşama 1 — `rlens apply`** (`docs/02` §11; kararlar `docs/02` Aşama 1
  durum notunda).
  - Yeni: `apply/prompts.py` (patch istemi `expected_effect` taşımaz; tek
    ```diff bloğu; onarım istemi), `apply/runner.py` (worktree → patch → tek
    onarım → kapı → yalnızca dokunulan dosyaları commit → `verify` ölçümü →
    worktree kaldırılır, branch kalır; her hata yolunda iz kalmaz),
    `report/apply.py`, `files.write_apply`, CLI `rlens apply` (`--advice`,
    `--target`, `--suggestion`, `--dry-run`).
  - **Gerçek koşunun bulduğu altı sorun, hepsi düzeltildi ve testli:**
    1. Öneri metni prompt'a boş gidiyordu (`details` değil `sketch`); test
       artık `advise`'ın kendi `Suggestion` sınıfından okuyor.
    2. Groq yanıtı 3072 tokende sessizce kesiyordu (`finish_reason: length`,
       doğrudan API çağrısıyla ölçüldü) → `ProviderTruncated`,
       `provider.max_output_tokens`, `apply.max_output_tokens`; `advise`
       kesilen hedefi atlıyor (önceden `unstructured` sayılırdı).
    3. Ham yanıtlar saklanmıyordu → `replies` raporda.
    4. Onarım istemi uzun patch'i tekrarlayıp Groq TPM sınırını (8000) aştı
       ve koşuyu düşürdü → uzun patch tekrarlanmıyor, onarım hatası ilk
       denemeyi silmiyor.
    5. Model numarasız hunk yazdı, `git apply` konumlandıramadı → birebir
       içerik eşleşmeli uygulayıcı (CRLF korunur, atomik).
    6. `git add -A` 15 `.pyc`'yi branch'e koydu → yalnızca dokunulan dosyalar.
  - **Kabul:** layered_project'in git kopyasında gerçek koşu: patch ilk
    denemede kabul, 71 test geçti, `improved` (WMC 56→26, LCOM4 5→4), tahmin
    2/4; NOM `same` — sınıfta delege eden sarmalayıcılar kaldı (FINDINGS'in
    kalıntı gözleminin `apply` ile üretilmiş ilk örneği; tek koşu, bulgu
    değil). Kullanıcının deposu her adımda temiz; commit tek dosya.
  - Not: yanıt önbelleği `advise`'daki gibi projenin `.rlens-cache/`'ine
    yazılır; `apply` onu temiz ağaç denetiminde saymaz.
  - Durum: 1759 paket testi (10 atlandı), 91 fikstür testi, ruff temiz; paket
    test süresi ~75 sn (gerçek git depolarıyla `apply` testleri).
- **v2.3.0 yayın hazırlığı** (kullanıcı isteğiyle, 2.1.0/2.2.0 deseni).
  - `__version__` 2.3.0; CHANGELOG "Unreleased" → "2.3.0 — 2026-09-30" (giriş
    paragrafı: şema 3 değişmedi; tek davranış değişikliği bilinmeyen eşik
    adı). Bölüm sırası 2.1.0 ile aynı; Documentation'a Blok 5'in README
    ekleri yazıldı.
  - sdist dışlama listesine `experiments/hardening/self`.
  - `publish.yml`: yayın işinde derlemeden önce tag ile `__version__`
    karşılaştırması; uyuşmazsa `::error::tag vX but __version__ is Y` ile
    durur. Yerelde iki durumla koşuldu; `test_packaging.py::TestPublishGuard`
    (adım Build'den önce; betik bash varsa gerçekten koşulur, 3 test).
  - README durum satırı ve yol haritası (v2.3 satırı), AGENTS faz tablosu,
    workflow yorumu, `docs/06` 2.3.0 notu.
  - **Yerel doğrulama:** sdist + wheel derlendi, `twine check` geçti. sdist
    724 KB, 281 girdi; `hardening/self`, `.cache`, mutation kaydı,
    `.rlens-work`, `.env` yok; `src/rlens/apply/` var. Wheel temiz bir 3.14
    ortamında kuruldu (`rlens 2.3.0 (report schema v3)`, `scan --format json`
    çalışıyor). Açılmış sdist'te, sdist'ten kurulan paketle 1705 paket + 91
    fikstür testi geçti.
  - README ve STRUCTURE `.env.example` diyordu; izlenen dosya ilk commit'ten beri
    `env.example`. Belgeler dosyaya göre düzeltildi (dosya yeniden adlandırılmadı).
  - Yan olay: ilk sdist açma denemesi (tar, Windows yolu) başarısız oldu ve
    geçici sanal ortam repo kökünde oluştu; silindi, doğrulama Python ile
    açılan sdist'te tekrarlandı.
- **Sürüm adlandırması (kullanıcı kararı, 2026-09-29):** planlanan v3 ve v4
  2.x hattında kalıyor: **v3 → v2.4**, **v4 → v2.5**. Plan içeriği değişmedi
  (`docs/02`, `docs/03`; `00`, `06`'ya adlandırma notu). README yol haritası,
  AGENTS faz tablosu ve "No auto-fix" kararının metni güncellendi: v2.4
  `apply` yalnızca izole worktree/branch'e yazar, kullanıcının testleriyle
  kapıdan geçer, asla merge etmez.
- **v2.4 Aşama 0 — davranış kapısı ve worktree altyapısı** (`docs/02` §11).
  - `src/rlens/apply/`: `worktree.py` (repo kontrolü, temiz ağaç — izlenmeyen
    dosya da kirli —, `.rlens-work/<run-id>/` worktree ve `rlens/<run-id>/<hedef>`
    branch, yerel `info/exclude`), `patch.py` (dokunulan dosyalar, izin kümesi,
    depo dışına çıkan yol, `git apply --check`), `gate.py` (seviye 1: test
    komutu, kabukta, zaman limitiyle).
  - Config: `tests.command` (yoksa `apply` çalışmayacak), `tests.timeout`
    (300), `apply.allow_files`, `apply.keep_failed`.
  - Testler: `test_apply_worktree.py` 19 (gerçek git depoları; her senaryoda
    kullanıcının HEAD, branch, `status` ve dosyası değişmiyor), config 4.
  - Maliyet: paket test süresi ~23 → ~60 sn (worktree kurulumu, Windows).
  - Durum: 1702 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 5 — rapor, kullanım ve dokümantasyon.** Durum notu
  `docs/v2-sertlestirme.md`. Sertleştirme planının beş bloğu kapandı.
  - **Madde 1 (adlandırma), K18:** sınıf/fonksiyon adı zaten her komutta
    `modül:Ad`. `src/` kırpılmadı: layered_project'te hiçbir dizinde
    `__init__.py` yok (PEP 420), dosya sisteminden içe aktarma adı
    bilinemez; ayrıca v2 deney hedefleri bu adlarla kayıtlı. Modül
    fonksiyonu koku hedefi `modül.fonk` → `modül:fonk` şema 4 paketine
    (FUTURE.md; PEP 727 LOC ile birlikte). Test: `TestOneNamePerTarget`.
  - **Madde 2 (config mesajları):** bilinmeyen eşik adı sessizce yok
    sayılıyordu — README'nin kendi örneği `max_nestings` dahil; artık hata.
    `scan: ['.']` yığın iziyle çöküyordu; artık hata. Mesajlar geçerli
    seçenekleri ve en yakın adı söylüyor (uzak adda öneri yok). 8 test.
  - **Madde 3 (`--format`):** `scan`/`arch` json, `verify` json/markdown;
    stdout yalnız yük, durum satırları stderr; UTF-8 (Windows cp1254'te
    yönlendirmeyle denendi). 6 test.
  - **Madde 4 (README):** eksik olan `arch` bölümü, koku tablosu,
    `--no-arch`, ihlal kodu/alias tablosu ve Arcan ilişkisi,
    `suspicious`/`moved`, kalibrasyon, katman eşikleri, `--format`. Bugün
    hiçbir ihlalin `tentative` olmadığı açıkça yazıldı. README döngüsü
    geçici bir messy_project kopyasında baştan sona uygulandı (1 Groq
    çağrısı; anahtarın kopyası silindi).
  - **Madde 5:** STRUCTURE test ağacına 17 eksik dosya; bayat "488" (3 yer)
    ve "under two seconds" düzeltildi; AGENTS ~1700; `docs/04` §7 ad kuralı
    ve `--format`.
  - Durum: 1679 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 4 — test ve hijyen.** Durum notu `docs/v2-sertlestirme.md`.
  - **Madde 1:** `arch` ihlal tablosunun son sütunu `Certainty` (`firm` /
    `tentative`). D3-D6 tek tek kontrol edildi: D4, D5, D6 kodda kapalıydı;
    D3'ün `docs/04` §6 ayağı (`rejected` dar kuraldır) eklendi. Terminal
    genişliği ve fikstür biçimi önceden çözülmüştü.
  - **Madde 2:** `tests/test_properties.py`, 6 özellik (NOM, LCOM4, PARAMS,
    metotsuz sınıf, Ce/Ca, rapor JSON round-trip). `derandomize=True`,
    veritabanısız: CI'da flaky olmasın. `hypothesis` yalnız `dev` ekstrasında.
  - **Madde 3:** `experiments/hardening/mutation.md`. mutmut 3 Windows'ta WSL
    istiyor (WSL'de Python yok, Docker kapalı, başlatılmadı) → kendi `ast`
    üreteci (`mutation.py`, kesilirse kayıttan sürer). 745 mutant: %85.2 →
    %92.5. 110 hayatta kalanın 54'ü yeni testlerle öldü
    (`tests/test_mutation_survivors.py`, 39 test); kalan 56'nın her biri
    kategorili gerekçeyle belgede. İlk koşu oturum kapanırken 200/745'te
    kesilmişti; kayıt dosyası bunun için eklendi.
  - **Mutation'ın bulduğu kod sorunu:** aynı önek iki katmanda beyan edilirse
    atama beyan sırasına kalıyordu; artık config hatası.
  - **Madde 4:** CI 3.11-3.14 matrisi ve `ruff format --check` zaten vardı;
    Trusted Publishing gerçek PyPI'da iki yayında çalıştı (TestPyPI denemesi
    gereksiz kaldı).
  - Durum: 1664 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 2 — gerçek projede dayanıklılık ve hız.** Sonuç:
  `experiments/hardening/robustness.md`; betik `robustness.py` (26 projede
  `scan`/`arch`/`advise --dry-run` CLI olarak, alt süreçte).
  - **Madde 1:** çökme yok (78 komutun hepsi çıkış 0), atlanan dosya yok.
  - **Madde 2 (süre):** yt-dlp `scan` 23–30 sn (beş ölçüm 23.3–29.9; ilk
    35.0 sn'lik ölçüm eşzamanlı test koşusuyla kirlenmişti). Hedef < 30 sn
    sağlandı, pay dar. `data_class` arayüzü yalnızca sayısal koşullar
    geçince kuruyor (19.2 → 18.6 sn; korpus envanteri birebir aynı).
    **Sapma:** dosya hash'li önbellek yapılmadı (DCC/Ca/Ce proje-geneli
    girdilere bağlı, dosya başına önbellek bayat sonuç verir); paralel ölçüm
    FUTURE.md'ye, profil sayılarıyla. Kabuldeki "önbellek hit testi"
    uygulanamaz; `docs/v2-sertlestirme.md`'ye durum notu yazıldı.
  - **Madde 3:** katmansız `arch` zaten anlamlıydı; uçtan uca 4 test
    (`test_cli.py::TestUndeclaredLayers`), not metni yönlendiriyor.
  - **Madde 4 — iki hata:** (a) bağlam 12000'e göre kuruluyor, 4000'i aşan
    prompt atlanıyordu; 74 hedeften 31'i hiç sorulmuyordu. Bağlam artık
    `min(max_context_tokens, max_tokens_per_call)` ile kuruluyor
    (`context_budget`); varsayılan değerler değişmedi. (b) İmza bloğunun
    başlığı bütçe kontrolünde yoktu (httpx 4013 > 4000); kontrol artık
    gönderilen metni ölçüyor (`assemble`), değişmez testi 68 bütçede.
    Sonuç: atlanan 31 → 10 (9 dev sınıf iskeleti + 1 fonksiyon).
  - Testler: `test_context.py` +70 (değişmez 68, `context_budget` 2),
    `test_cli.py` +5. Durum: 1617 paket testi (10 atlandı), 91 fikstür testi,
    ruff temiz.
- **Sertleştirme Blok 3 — dogfooding** (`docs/v2-sertlestirme.md`). Sonuç:
  `docs/self-architecture.md`; pürüzler `experiments/hardening/friction.md`;
  ham raporlar `experiments/hardening/self/`. Kabul kriterlerinin dördü de
  sağlandı (ihlal/koku listesi, 3 hedefli döngü ve `verify` raporu, README
  "RefactorLens on itself", her pürüzün kararı).
  - **Katman beyanı** kök `rlens.yaml`'da. Plandaki beyan (`report/`
  altyapı) 25 ihlal, `report/` sunum 12 ihlal; ek 13'ünün hiçbiri tasarım
  sorunu değil, B seçildi. 12'nin 9'u varsayılan şemanın (port/adaptör)
  sonucu; 3'ü gerçek: `advise.selector → report.terminal` ve iki
  `analysis → integrations.importlinter`.
  - **Döngü:** Groq `openai/gpt-oss-120b`, üç fonksiyon hedefi
  (`public_interface`, `translate`, `render_verify`), üçü de "yardımcı
  çıkar". En dar yorumla uygulandı (iki sapma belgede). Davranış kapısı
  geçti; tahmin 9/9, 1 doğrulanamayan (fonksiyon için DCC).
  - **Bulgu:** hedefler "improved" ama modül toplam CC'si üçünde de arttı
  (33→36, 23→26, 21→26); `_collect_class_attributes` CC 27 ile kritik
  eşiğin üstünde ve `verify` tablosunda görünmüyor (F5 → FUTURE).
  - **Düzeltilen hata (F1):** fonksiyon hedefinin katmanı prompt'a
  "unknown, confidence 0.00" diye gidiyordu. `ModuleReport`'a
  `layer_source`/`layer_confidence` eklendi (şema değişmez), `selector`
  geçiriyor. Test: `test_selector.py::TestFunctionTargetLayer` (3).
  - README: katman beyanı ve varsayılan şema (F6/F7; prefix'ler taranan
  dizine göre — kodda doğrulandı), "RefactorLens on itself". FUTURE: F2/F3
  (donmuş prompt), F5. `docs/04` §7 modül alanları; STRUCTURE.
  - `pyproject.toml`: `experiments/hardening/self` ruff dışında. `ruff format .`
    advice markdown'ındaki modelin kod bloğunu yeniden biçimlendirmişti; bloklar
    JSON'daki özgün metinden geri yazıldı (üçü de JSON'la birebir).
  - Durum: 1542 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **`explain` Blok 2 — şablon katmanı, `rlens explain --no-llm`**
  (`docs/v2.1-explain.md` Blok 2). Yayınlanmadı; CHANGELOG "Unreleased".
  - `src/rlens/explain/template.py`: `translate(payload, config)` →
    `TemplateReading` (özet, cümleler, hesaplanamayanlar). Her eşik bulgusu
    (sınıf: NOM/WMC/LCOM4/DCC, katmana göre eşik; fonksiyon ve metot:
    CC/PARAMS/NESTING) değer + eşik + metriğin tanımıyla; her koku kanıt
    alanlarıyla (`SMELL_TEMPLATES`, tanınmayan etiket için genel cümle);
    `null` metrikler nedenleriyle sayılır (CAM nedeni rapordan). Derecelendirme
    sıfatı yok (`graded_terms` testle boş). Tanımlar kodla/`docs/04` §2 ile
    karşılaştırıldı (NOM dunder hariç, PARAMS alıcı hariç).
  - `report/explain.py`: `render_template`, `template_markdown` (başlık özneyi
    söylediği için cümle başındaki "özne: " terminalde ve markdown'da
    tekrarlanmaz; JSON'da tam). `report/files.py`: `write_explain_template`
    (`explain-template-*.json/.md`, `"mode": "template"`).
  - `cli.py`: `--no-llm` sağlayıcı, `.env`, önbellek ve bütçeye dokunmaz;
    `--dry-run` ile birlikte çıkış 1.
  - **Blok 2 kararı ("başka bir dil" metni):** terminal uyarısı düzeltildi
    ("a threshold is a cut-off in the measured distribution, not a verdict on
    the code"); sıfat yasağı kalmıyor, kalkmadı. Explain **prompt'undaki** aynı
    ifade değişmedi — prompt hash'ini değiştirir; açık sorunlara yazıldı.
  - Fikstürde (`messy_project`, LCOM4 2/4): 11 eşik bulgusu, 3 koku; altın
    değerler elle (OrderManager NOM 25 uyarı, LCOM4 4 kritik, DCC 8 uyarı, WMC
    49 bulgu yok; `mark_paid` 3/1; `build_shipping_label` 7/5).
  - README (explain bölümü, "Next"), CHANGELOG "Unreleased", STRUCTURE
    (`explain/` paketi hiç listelenmemişti, eklendi), `docs/v2.1-explain.md`
    durum notu.
  - Testler: `test_explain_template.py` 19, `test_explain_cli.py`'de bir
    beklenti metni güncellendi. Durum: 1539 paket testi (10 atlandı), 91
    fikstür testi, ruff temiz.
- **v2.2.0 yayını** — hazırlık asistan, yayın kullanıcı. Karar asistanın (kullanıcı yetkisiyle):
  v2.2'nin ölçü işi bitti, "Unreleased"ta üç rapor alanı (K13, K14) ve
  README'de kullanıcıya dönük `god_class` uyarısı (K17) vardı.
  - `__version__` 2.2.0; `CHANGELOG.md` 2.2.0 (Added: K13/K14 alanları;
    Documentation: K17 uyarısı, K15/K16 ölçüm kararları). Şema 3, 2.1.0
    raporlarıyla karşılaştırılabilir.
  - README durum satırı ve Roadmap v2.2 satırı; "Next" `explain` şablon
    katmanı + katman çıkarımı. Anotasyon kapsamı 2.1.0'da çıktığı için v2.2
    sürüm satırına yazılmadı (faz olarak v2.2, sürüm olarak 2.1.0).
  - AGENTS faz tablosu v2.2; yaklaşık test sayısı ~1100 → ~1500.
  - `docs/06` sürüm haritasına 2.2.0 notu; workflow yorumundaki tag örneği.
  - **Yerel doğrulama:** sdist + wheel derlendi, `twine check` geçti; wheel
    temiz 3.14 ortamında kuruldu (`rlens 2.2.0 (report schema v3)`, `scan`
    çalışıyor, yeni alanlar raporda); açılmış sdist'te 1520 paket + 91 fikstür
    testi geçti. sdist 653 KB, `.cache` yok.
- **v2.2, 10. oturum — `god_class` kör etiketleri, K17**. Sonuç:
  `experiments/hardening/god-class-labels.md`.
  - **Etiketler** `yanitlar.md`'den `god-class-verdicts.json`'a işlendi (32/32,
    kimlikler örneklemle birebir). Etiketleyici **Claude Sonnet 5**, her sınıf
    ayrı sohbet — insan değil. #01'in JSON'unda kaçışsız tırnak vardı; yalnız
    okurken kaçışlandı, karar değişmedi, kaynak dosyaya dokunulmadı.
  - **Sonuç:** 4 god / 22 not_god / 6 unsure. Ağırlıklı kesinlik/duyarlılık:
    bugünkü kapı %9.5 / %33.2, R4 %16.1 / %42.4; fark tek sınıf
    (`healthchecks.Profile`). En yüksek god oranı hiçbir kapının ateşlemediği
    hücrede (2/6).
  - **K17:** R4 eklenmez (fark ölçülebilir değil, marj önceden yoktu); bugünkü
    kapı değişmez. **Bulgu:** iki kapının da kesinliği bu etiketleyiciye göre
    düşük — büyük sınıfların çoğu tek sorumluluğun kataloğu. README'ye
    sınırlılık olarak yazıldı, LLM etiketleyici olduğu açıkça belirtildi.
  - **Sınırlılık:** LLM etiketleyici (döngüsellik, aynı model ailesi), tek
    etiketleyici, 26 kararlı etiket, körlük kayıttan doğrulanamıyor.
- **v2.2, 9. oturum — modül düzeyi kohezyon (§3), K16: reddedildi**. Ön kayıt ve ölçüm: `experiments/hardening/module-cohesion.md`.
  Aracın koduna dokunulmadı.
  - **İki değişken** (K9'un dersiyle): MCOH (ortak global + kullanım kenarı),
    MCOH-S (yalnız ortak global). **Bağımsız sinyal:** modülü
    `from M import ...` ile kullananlar bileşenleri rastgeleden az kullanmalı;
    beklenti kesin kombinatorikle (rastgelelik yok).
  - **Sonuç:** R medyanı iki değişkende 1.0 (eşik < 0.95) → ikisi de ret;
    MCOH-S ayrıca yozlaşıyor (modüllerin %79.5'i tamamen dağınık).
  - **Sonradan eklenen analiz:** seçim yapılan çiftlerle sınırlanınca da aynı
    (R medyanı 1.0). Yığılmanın nedeni kesin: tamamen dağınık modülde R tanım
    gereği 1. Daha fazla ayıklama sonuca göre veri seçmek olurdu; yapılmadı.
  - **Bulgu:** modül birimleri nadiren ortak bir modül global'i paylaşıyor;
    bağ çoğunlukla çağrıyla. §3'ün "asıl birim modül" iddiası bu ölçüyle
    desteklenmedi. İkinci deneme için tasarım dersi FUTURE.md'de.
  - Testler: `test_module_cohesion.py` 8. Durum: 1520 paket testi (10
    atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 8. oturum — sınıfsız kod kapsamı, K15**. Kapsam:
  `docs/v2.2-sinifsiz-kod.md`; ölçüm: `experiments/hardening/unreported.py`.
  Aracın koduna dokunulmadı.
  - **Soru üçe ayrıldı ve ölçüldü:** koşullu tanımlar (K5), betik tarzı modül
    kodu, modül düzeyi kohezyon.
  - **Koşullu tanımlar:** 223 (fonksiyonların %0.4'ü); çoğu `TYPE_CHECKING`
    ya da uyumluluk dalı (`PYDANTIC_V2`, `PY3`, sürüm/platform). Rapora
    alınsalar aynı adlı birim çakışması 1 → 48. **K15: raporlanmaz**, çürütme
    koşulu kayıtta.
  - **Betik kodu:** tipik projede mantığın %2.6'sı; nanoGPT %54, httpie %17,
    rich %12. Yeni birim yok (FUTURE.md).
  - **Modül düzeyi kohezyon:** sonraki ölçü; kenar adayları ve K9'un dersi
    (çağrı kenarı / durumsuz birim) kapsam belgesinde.
  - **Yakalanan kendi hatam:** ilk sayım `@overload` taslaklarını birim sayıp
    109 kimlik çakışması gösterdi; rapor birimleriyle yeniden sayıldı (bugün
    1, koşullularla 48).
  - `corpus.line_coverage` küme döndüren `logic_sets`'e ayrıldı (sayımlar
    aynı, testle).
  - Testler: `test_hardening_unreported.py` 8. Durum: 1512 paket testi (10
    atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 7. oturum — duck typing yapısal kuplajı (§3), K14**.
  Ön kayıt ve ölçüm: `experiments/hardening/duck-coupling.md`.
  - **Tanım:** parametreler üzerinden farklı `(parametre, attribute)` çifti;
    plan "farklı ad" diyordu, sapma ön kayıtta gerekçeli.
  - **Sonuç:** (b) tipli çiftlerde üye payı medyanı %90 (16 proje, eşik %60),
    (c) yayılım 25/25, (a) kesinlik 30/30 → **çürütülmedi.** (a) zayıf kanıt
    olarak kaydedildi (büyük ölçüde uygulamayı sınıyor); asıl kanıt (b).
  - **Karardan önce düzeltilen kendi hatam:** yeniden bağlama kuralı `except
    as`, `import as` ve `match` yakalamalarını görmüyordu (ad düz metin);
    24 406 çiftin 5'i. Ön kaydın kuralı değişmedi, uygulama düzeltildi.
    Gerçek kodda olamayan `global p` için yazdığım test kaldırıldı.
  - **Rapora bir alan:** `functions[].duck_coupling` (şema 3 içinde). `src`'ye
    taşındı; ölçüm yeniden koşuldu, aynı hash.
  - **Bulgu:** parametreli fonksiyonların %31'i (tipik proje) argüman
    attribute'una erişiyor; modül fonksiyonlarının %40'ında değer > 0 — DCC'nin
    görmediği birimler.
  - Testler: `test_duck_coupling.py` 11. Durum: 1504 paket testi (10
    atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 6. oturum — dinamik opaklık (§3), K13**. Ön kayıt ve
  ölçüm: `experiments/hardening/dynamic-opacity.md`.
  - **Ön kayıt:** v2.2'nin kendi çürütme koşulunun "bakımlı/ihmal edilmiş"
    yarısı korpusta ölçülemediği için ölçülebilir koşullarla yeniden yazıldı
    (elle kesinlik, metaprogramlama kütüphanelerinde yoğunlaşma, uygulama
    tutarlılığı); bu açıkça yazıldı.
  - **Sonuç:** kesinlik 27/30 (%90); attrs, sqlalchemy, pydantic üçü de korpus
    medyanının (34.5 / 1000 fonksiyon) üstünde; belirteç tutarsızlığı 0 →
    **çürütülmedi.**
  - **Rapora iki alan** (şema 3 içinde): `functions[].dynamic_sites`,
    `classes[].dynamic_attribute_hooks`. Eşik, koku, yön yok; prompt'a girmez.
    Aday `src`'ye taşındı; ölçüm yeniden koşuldu, çıktılar aynı hash.
  - **Bulgu:** 1 805 noktanın %59'u `**kwargs` aktarımı; kütüphaneler üstte
    (medyan 67.5), cli altta (21.6); tür içi fark büyük (requests 182, rich 5).
  - **Yakalanan kendi hatam:** taşırken gövde iki kez dolaşıldı (`_walk_body`
    zaten alt düğümleri veriyor), noktalar çift sayıldı; altın değer testleri
    yakaladı, düzeltildi.
  - `CHANGELOG.md`'ye "Unreleased" bölümü açıldı.
  - Testler: `test_dynamic_opacity.py` 11. Durum: 1493 paket testi (10
    atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 5. oturum — PySmell etiketleri (§2)**. Ön kayıt ve
  ölçüm: `experiments/hardening/pysmell-labels.md`. Aracın koduna dokunulmadı.
  - **Soru:** on kokunun elle verilmiş etiketi PySmell'in kendi metrik
    sütunlarıyla (tek eşik / iki eşikli `ve`-`veya`) yeniden üretilebiliyor mu;
    okuma kuralı ölçümden önce (hata ≤ max(1, ⌈0.02·N⌉)).
  - **Ön kayıtlı okuma:** tek eşik — LargeClass (1 hata), MultiplyNested (2);
    kural — LongLambda (4), LongTernary (5); bağımsız — LongMessageChain (7,
    sınır 6), LongParameterList (13), ComplexContainerComprehension (10);
    yetersiz pozitif — LongMethod (2), LongScopeChaining (6), LongBaseClassList
    (0).
  - **Sonradan eklenen (ön kayıtta yok, ayrı yazıldı):** PySmell'in
    `detector.py`'si okundu; dedektörler genel eşik kullanıyor. Elle etiket
    statistics-based kuralından beş kokuda yalnızca 4-8 satırda ayrılıyor.
  - **Sonuç:** etiketler §2'nin varsaydığı dış kehanet değil, PySmell'in
    eşiklerinin uzman onayı. Yeni kokular için yalnızca literatür eşiği
    (madde 8); geçerlilik (madde 9) başka bir bağımsız sinyalden gelmeli.
    İstisnalar LongParameterList ve ComplexContainerComprehension.
  - **Ölçüm sırasında yakalanan kendi hatam:** uyumu iki ondalıkla yazdığım
    için 0.977 değeri 0.98 görünüp tek eşik sonucuyla çelişiyor sanıldı;
    tablo artık farklı satır sayısını yazıyor.
  - Testler: `test_hardening_pysmell_labels.py` 10. Durum: 1482 paket testi
    (10 atlandı), 91 fikstür testi, ruff temiz.
- **v2.1.0 yayını** — hazırlık asistan, yayın kullanıcı tarafından. v2.0.0'dan bu yana pakete giren
  şema 3, uygulama düzeltmeleri (import çözücü, CC, `@overload`, DCC), K6/K8/
  K10/K11 ve `explain` PyPI'daki kullanıcıya ulaşmıyordu.
  - `__version__` 2.1.0. Sürüm adı: yeni komut + şema değişikliği → minor
    (semver); `docs/06` §2.3'e "katman çıkarımı 2.1.0'a girmedi, sonraki sürüme
    kaydı" notu.
  - `CHANGELOG.md` (yeni): kırılan şema, değişen varsayılan (LCOM4 5/10),
    eklenen alanlar ve komut, koku kuralları, şema artırmayan uygulama
    düzeltmeleri. STATUS'taki "bir sonraki yayında CHANGELOG'da yazılmalı"
    maddesi bununla kapandı.
  - **README'de `rlens explain` hiç yoktu**; "Reading the measurements back
    (experimental)" bölümü eklendi, puanlanmadığı ve iki koşuda sıfat yasağına
    uyulmadığı yazıldı. Durum satırı ve Roadmap v2.1.0.
  - CI matrisine 3.14 (classifier beyan ediyordu; açık madde kapandı).
  - `tests/test_packaging.py`: CHANGELOG'un ilk girdisi `__version__` olmalı,
    linkler mutlak olmalı (2 test).
  - AGENTS.md faz tablosu, `docs/04` §1 (şema 3 → 2.1.0).
  - Durum: 1472 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 4. oturum — DAM ve fiili açıklık, K12** (bu oturum). Ön kayıt ve
  ölçüm: `experiments/hardening/exposure.md`. Aracın koduna dokunulmadı.
  - **K7'nin çürütme koşulu tetiklenmedi** (kütüphanelerin 7'sinde 6
    yayılım); DAM kalır. DAM donmuş iki dosyada geçtiği için aday onun yanına
    yazıldı.
  - **DAM varyans ayrıştırması (K7'nin açık bıraktığı):** η² 0.74 sınıf
    ağırlıklı, 0.50 proje başına en fazla 200 sınıf → ön kayıtlı okuma
    **kararsız**. README'deki "mostly" cümlesi ölçülen aralıkla değiştirildi.
  - **EXP (sınıf dışından `X.a` erişimi, ad tekse çözülür):** (a)
    çözülebilirlik medyanı %44.7 < %50 → **reddedildi**. Diğerleri geçti:
    DAM'ın sessiz olduğu 7 projenin 7'sinde yayılım, adlandırmayla tutarsız
    proje 2/15, elle kesinlik 25/30 (%83; 5 yanlış isim çakışması, kararlar
    dosya:satırla `exposure-verdicts.json`'da).
  - **Bulgu:** `_` konvansiyonu kodda uyuluyor (15 projenin 13'ünde `_`
    attribute'lar dışarıdan daha az erişiliyor); darboğaz `ast`-yalnız isim
    çözümü. Annotation ile çözüm FUTURE.md'ye yazıldı.
  - Testler: `test_exposure.py` 10. Durum: 1470 paket testi (10 atlandı), 91
    fikstür testi, ruff temiz.
- **v2.2, 3. oturum — anotasyon kapsamı (§3), K11**. Ön kayıt ve
  ölçüm: `experiments/hardening/annotation-coverage.md`.
  - **Ön kayıt ölçümden önce;** bağımsız sinyal PEP 561 `py.typed`. Sonuç:
    py.typed medyanı %100, diğerleri %59.6; 9'un 8'i genel medyanın üstünde;
    sınıf değeri CAM'in iç kapsamıyla her sınıfta aynı → **çürütülmedi.**
    Tek istisna (attrs %11.4) ön kayıtta öngörülen `.pyi` yanlış negatifi,
    doğrulandı (10 `.pyi` dosyası).
  - **Rapora üç alan** (şema 3 içinde): `functions[].annotation_coverage`,
    `functions[].returns_annotated`, `classes[].annotation_coverage`. Eşik,
    koku, yön yok. `param_count` ve kapsam tek yardımcıdan
    (`parameter_slots`); davranış değişmedi.
  - **Fikstür altın değerleri** alanlar bağlanmadan önce elle yazıldı ve ilk
    denemede tuttu (`ReportBuilder` 0.3333, `Order`/`Invoice` null, ...).
  - **Bulgular:** korpus medyanı %82.4 (library %99.5, web_app %56.7,
    ml_research %54.4); proje içinde iki kutuplu (%75.9 tam, %12.8 hiç);
    26 projenin 7'si %3'ün altında.
  - **Düzeltilen doğrulanmamış iddia:** README ve AGENTS "Python kodunun
    çoğu annotation'sız" diyordu; ölçülen cümleyle değiştirildi (invariant
    aynı, gerekçesi ölçüldü).
  - Testler: `test_annotation_coverage.py` 21, `test_hardening_annotations.py`
    9. Durum: 1460 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 2. oturum — etiketli veri, durumsuz metot adayları, K10**.
  Ön kayıt, ölçüm ve sonuçlar: `experiments/hardening/stateless-gate.md`;
  karar: `docs/v2-tanim-kararlari.md` K10.
  - **Yol 1 — etiketli veri: kullanılamaz.** PySmell'in (commit `233afeb`) elle
    incelenen 300 Large Class etiketi tek bir `CLOC >= 37` eşiğiyle 1 hatayla
    ayrılıyor: etiket boyutu kodluyor. PeerJ 2023 veri seti aynı etiketleri
    kullanıyor; MLCQ Java. Kohezyon kapısı için Python etiketi yok.
  - **Yol 2 — ön kayıtlı dört aday.** Çürütme koşulları ölçümden **önce**
    yazıldı (K9'un zayıflığı giderildi) ve betik tarafından mekanik uygulandı:
    - R1 (taslak arayüz istisnası): çürütme yok, kaldırdığı 3 sınıf kapının
      %3.1'i → **uygulandı (K10).**
    - R2 (alıcısız metotlu sınıflar): (b) ile reddedildi — kurgusu gereği;
      birleşik R1+R2 ön kayıtta yoktu, eklenmedi.
    - R3 (durumlu LCOM4): (c) ile reddedildi, p75 = p90 = p95 = 2.
    - R4 (durumlu LCOM3-HM, eşik 3): çürütmeleri geçti → kodlanmadı, etiketli
      örneklemle sınanacak aday.
  - **K10 uygulaması.** `class_metrics.is_stub_body`, `stub_method_names`,
    `stub_method_share`; `ClassReport.stub_methods` alanı (şema 3 içinde);
    `god_class` taslak payı ≥ 0.5 olan sınıfta verilmez, kanıt alanları ve
    metrikler aynı. Korpusta `god_class` 96 → 93; deney fikstürlerinde taslak
    yok, kokular aynı (ölçüldü). Deney betikleri taslak tanımını artık
    `src`'den alıyor; R1 yeniden koşuldu, sonuç aynı.
  - **Kör etiketli örneklem hazır, etiketlenmedi.** `god_class_sample.py`:
    156 büyük sınıftan (K10 sonrası) bugünkü kapı × R4 hücrelerine göre 32
    sınıf (seed 20260922). Etiketleyenin gördüğü dosya yalnız kimlik/konum;
    kılavuz `god-class-labeling.md` etiketlerden önce yazıldı; `summary` tek
    karar eksikken sonuç üretmez; kesinlik/duyarlılık hücre büyüklükleriyle
    ağırlıklı. Asistan etiketlemedi: kapı sonuçlarını gördüğü için kör değil.
  - **Tutarlılık denetimleri:** hücreler 53 + 40 = 93 (koku sayısı, envanterle
    aynı), 53 + 17 = 70 (R4); `god_class_gate` taslak arayüzleri ayrı sayıyor
    (96 − 3 = 93) ve dağılım tablosu bunu gösteriyor.
  - **Yakalanan eski hata:** `distribution.py` Windows konsolunda (cp1254)
    tablodaki `≈` yüzünden 1 ile çıkıyordu; dosyalar print'ten önce yazıldığı
    için sonuçlar doğruydu ama çıkış kodu yanlıştı. Konsol çıktısı karakter
    hatasına dayanıklı yapıldı. Önceki oturumlarda çıkış kodu denetlenmemişti.
  - AGENTS.md kilitli `god_class` kararına K9/K10 notu (karar yeniden açılmadı).
  - Testler: `test_stub_interfaces.py` 23, `test_hardening_stateless_gate.py`
    17, `test_hardening_god_class_sample.py` 9, `god_class_gate` +1. Durum:
    1430 paket testi (10 atlandı), 91 fikstür testi, ruff temiz.
- **v2.2, 1. oturum — `god_class` kapısı adayları (§5b); ikisi de reddedildi**. Ölçüm: `experiments/hardening/density-gate.md`; karar:
  `docs/v2-tanim-kararlari.md` K9. Aracın koduna, metriklere, eşiklere
  dokunulmadı.
  - **Dokuz madde iki literatür adayı için yazıldı:** LCOM3-HM (Hitz-Montazeri,
    çağrı kenarsız bileşen) ve doğrudan TCC (Lanza-Marinescu God Class). TCC'nin
    özgün dolaylı biçimi ortak yardımcıyla yine her şeyi bağladığı için aday
    değil.
  - **LCOM3-HM kapıyı boyuta indiriyor:** boyut koşulunu geçen 159 sınıfın
    157'sinde ateşliyor; yeni ateşlenen 61 sınıf dağılım tablosunun "yalnız
    çağrı kenarı yüzünden elenen" 61'iyle aynı (iki yol tutarlı).
  - **TCC'nin persentil eşiği yok:** p5 = p10 = p25 = 0, medyan 0.059; 1/3
    sınıfların %73.8'ini işaretliyor.
  - **Asıl bulgu — durumsuz metot:** büyük sınıfların %41'inde (65/159)
    metotların çoğu hiçbir `self.<attr>`'a dokunmuyor. Türleri: kardeşine
    devreden 2 481, `self`'i kullanmayan 1 018, `@staticmethod` 285, taslak
    283. Çağrı kenarı sorunu bunun öbür yüzü.
  - **Bugünkü kapının yanlış pozitifleri:** ateşleyen 96 sınıfın 44'ü durumsuz;
    sekizi açıkça şüpheli — taslak arayüzler (`mypy.NodeVisitor` 83/83 `pass`)
    ve `@staticmethod` resolver'lı graphene tipleri (saleor, beş sınıf).
    README'ye sınırlılık olarak yazıldı.
  - **Kanıtın gücü açıkça yazıldı:** önceden yazılan çürütme koşulu (yeni
    ateşlenenlerin çoğu durumsuz) karşılanmadı (61'in 21'i); reddi taşıyan iki
    koşul sonuçlardan sonra formüle edildi. Ret "kabul için yeterli gerekçe
    yok" diye kayıtlı.
  - `density_gate.py`; `tests/test_hardening_density_gate.py`, 14 test (altın
    değerler elle). Tekrar üretilebilir (aynı hash). Durum: 1380 paket testi
    (10 atlandı), 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1b, 6. oturum — eşik kararı; Blok 1b kapandı**. Karar: `docs/v2-tanim-kararlari.md` K8; ölçüm:
  `experiments/hardening/thresholds.md`; persentil kaynakları `docs/04` §3.
  - **Kural korunan eşiklerden türetildi:** uyarı = proje medyanında payı
    ≤ %6.9 (CC ≥ 10'un payı), kritik = ≤ %1.2 (CC ≥ 20'nin payı) olan en küçük
    tamsayı. Kural gürültüye üst sınır; daha tutucu eşikler (NOM, WMC,
    NESTING) düşürülmez — doğruluk verisi yok.
  - **LCOM4 2/4 → 5/10.** ≥ 4 %7.5 (sınırın üstü), ≥ 5 %5.5; ≥ 10 %1.1.
    ≈ p95 / p99. Tipik projede en az bir eşiği aşan sınıf %21.7 → %11.0,
    yalnızca LCOM4 yüzünden işaretlenen %11.0 → %1.1. Kendi deposunda (66
    sınıf) eşik aşan sınıf 6 → 1; eski altısının altısı yalnız LCOM4'tü.
  - **Değişmeyenler:** DCC 7 (%4.8; tür farkı var ama araç türü bilmez,
    `by_layer` katman içindir), PARAMS 5 (yalnızca-anahtar parametreleri
    saymamak kokuların %24.9'unu kaldırırdı — tanım değişikliği, FUTURE.md),
    diğerleri kuralın içinde.
  - **Şema artmadı:** LCOM4 eşiği hiçbir kokuya girmiyor (`god_class` kendi
    `lcom4: 3`'ünü taşıyor, K4); scan raporu eşik değişince birebir aynı —
    testle sabit.
  - **Deney fikstürleri v2.0.0 eşiklerini sabitliyor.** `test_severity_property`
    yakaladı: `messy_project`'te `OrderManager` (LCOM4 4) yeni varsayılanla
    `critical`'dan `warn`'a iniyordu; deney yeniden koşulsa prompt değişirdi.
    `examples/messy_project/rlens.yaml` ve `examples/layered_project/rlens.yaml`
    `lcom4: {warn: 2, critical: 4}` taşıyor; `test_explain_cli.py` fikstürü de.
  - `thresholds.py`: LCOM4 adayları (iki payda), kullanıcıya görünen etki,
    yalnızca-anahtar parametreler. Doğrulama: ≥ 2 / ≥ 4 payları dağılım
    tablosuna birebir eşit; `too_many_params` sayımı her projede raporun koku
    sayısına eşit olmak zorunda. Tekrar üretilebilir (aynı hash).
  - Dağılım tablosu yeni varsayılanlarla yeniden üretildi (yalnızca iki LCOM4
    eşik satırı değişti); belgeye v2.0.0 değerleri not olarak düşüldü.
  - README config bloğu ve kalibrasyon notu; `docs/04` §3 persentil tablosu.
  - `tests/test_hardening_thresholds.py`, 15 test; varsayılanı sınayan 5 test
    yeni değerlere çekildi. Durum: 1366 paket testi (10 atlandı), 91 fikstür
    testi, ruff temiz.
- **Sertleştirme Blok 1b, 5. oturum — kapsama tablosu (madde 3)**.
  Ölçüm: `experiments/hardening/coverage.md`; karar: `docs/v2-tanim-kararlari.md`
  K7. Aracın koduna, metriklere ve eşiklere dokunulmadı.
  - `coverage.py`: her metrikte birimler `null` / **tanım gereği belli** /
    **bilgi taşıyan** diye ayrılır. Tanım gereği belli: tek adlı metotlu
    sınıfta LCOM4 = 1, parametreli tek metotlu sınıfta CAM = 1.0, tek
    attribute'lu sınıfta DAM ∈ {0, 1}. Betik bu kuralları korpusun tamamında
    metriğin kendisiyle denetler (uymayan 0). Ayrım ölçüsü: bilgi taşıyan
    değerlerde p10 ≠ p90. Tekrar üretilebilir (iki koşu, aynı hash).
  - **On metrik tartışmasız:** CC, LOC, PARAMS, NESTING, NOM, WMC, DCC, Ca, Ce,
    I birimlerin %96-100'ünde hesaplanıyor, uygun her projede ayırıyor.
  - **CAM: sorun kapsama, ayrım değil.** Bilgi taşıyan pay %15.9 (yt-dlp,
    awscli, netbox, redash < %0.5), ama hesaplandığı 8/8 projede ayırıyor
    (p10 medyanı 0.14, p90 0.84). Dağılım tablosunun "p75'ten itibaren 1.0"
    bulgusu tanım gereği 1.0 değerlerinden geliyordu; `metric-distribution.md`
    Bulgu 6'ya düzeltme notu düşüldü.
  - **DAM: sorun ayrım ve türe bağlı.** Bilgi taşıyan pay %59.9 ama tipik
    projede değerlerin %86.5'i tek değerde (19 projenin 17'sinde 0); 7 projede
    hiç yayılım yok (web_app'in 5'inden 4'ü), kütüphanelerde 7'de 6'sında var.
  - **LCOM4:** sınıfların %21.8'i tanım gereği 1. Dağılım tablosundaki
    "LCOM4 ≥ 2 → %32" paydası bunları içeriyor — eşik kararına girdi.
  - **K7: CAM ve DAM tutulur.** Düşürmek şema artışı ve `smells.py` kanıt alanı
    (`data_class`'ın `dam`'ı) + `prompts.py` metrik listesi değişikliği demek;
    ikisi deney protokolü sonrası donmuş. CAM'in eksiği v2.2'nin annotation
    kapsamı ölçüsü, DAM'ın yeniden tanımı v2.2. Çürütme koşulu kayıtta.
    README'ye "Known limitation: DAM and CAM on real code" eklendi.
  - Hijyen: kesilen bir `corpus.py fetch` commit'siz bir klon bırakıyor ve
    sonraki `fetch` `rev-parse HEAD`'de düşüyor (bkz. açık sorunlar).
  - `tests/test_hardening_coverage.py`, 23 test. Durum: 1351 paket testi (10
    atlandı), 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1b, 4. oturum — framework giriş noktaları**.
  Karar: `docs/v2-tanim-kararlari.md` K6; ölçüm: `experiments/hardening/entry-points.md`.
  - **Ölçüm planı düzeltti.** Plan "dekoratörle tanımlanan fonksiyonlar ayrı ele
    alınır" diyordu. Korpusta 5+ parametreli 2 238 fonksiyonun 542'si
    dekoratörlü ama yalnızca 17'si giriş noktası; gerisi `@classmethod`, `@doc`,
    `@final`. "Dekoratör varsa muaf" pandas'ın API metotlarını gizlerdi.
  - **Kural:** `analysis/entry_points.py` parametre listesinin kimin tasarımı
    olduğuna bakar — `cli` (click/typer), `web_route` (yol string'i `/` ile
    başlayan HTTP fiili / `route`), `signal_handler` (`receiver`, `listens_for`),
    `fixture`. Celery görevi bilinçli olarak dışarıda. `FunctionReport.entry_point`
    alanı eklendi (şema 3 içinde, `04` §1: alan eklemek sürüm artırmaz).
  - **İlke: metrik gerçeği söyler, koku yorumlar.** `param_count` ve terminal
    eşik rengi değişmez; `too_many_params` verilmez; `advise` parametre eşiğini
    hedef gerekçesi saymaz (CC gibi diğerleri geçerli); terminal satırı türü
    yazar. Kanıt alanları değişmedi.
  - **Etki:** korpusta 2 238 → 2 221; RefactorLens'in kendi kodunda 20 → 15 (beş
    typer komutu). Dogfooding notu "büyük kısmı typer" diyordu — ölçüm çeyrek.
    Kalan gürültü dekoratörsüz API yüzeyinden; eşik kararının konusu.
  - Yakalanan hatalar: rich `[cli]`'yi stil etiketi sanıp yutuyordu (çıktıyı
    sınayan test yakaladı, `escape` ile düzeltildi); belgelere black `main` için
    "31 parametre" yazılmıştı — 31 dekoratör sayısıydı, parametre 29 (ölçülüp
    düzeltildi).
  - Dağılım tablosu ve envanter yeniden üretildi (`too_many_params` cli 35 → 34,
    web_app 21 → 20).
  - `tests/test_entry_points.py`, 49 test. Durum: 1338 paket testi, 91 fikstür
    testi, ruff temiz.
- **Sertleştirme Blok 1b, 3. oturum — dağılım tablosu**. Ayrıntı:
  `experiments/hardening/metric-distribution.md`. Aracın koduna ve eşiklere
  dokunulmadı.
  - `distribution.py`: 26 proje, şema 3; proje başına persentil (50/75/90/95/99),
    tür ve genel değer projelerin medyanı, havuz karşılaştırma için; metrikte
    < 30 değeri olan proje katılmaz; `null` ayrı. Tekrar üretilebilir; `god_class`
    ateşlenme sayısı raporların koku sayısına eşit (96) — iki yol tutarlı.
  - **Fonksiyon eşikleri makul:** CC warn ≈ p93, critical ≈ p99, PARAMS ≈ p95,
    NESTING ≈ p97, LOC 40 ≈ p93.5. Sorun uçlarda: CC ≥ 10 black'te %18.5,
    awscli'de %1.6.
  - **LCOM4 warn = 2 sınıfların %32'sini işaretliyor (≈ p68)**; diğer uyarı
    eşikleri p93-99. En net kalibrasyon adayı.
  - **DCC:** havuz p90 = 7, proje medyanı 4.25 — ağırlıklandırma burada fark
    ediyor. Tür bağımlı: DCC ≥ 7 web_app %11.5, cli %2.1.
  - **Koku oranları türe göre 5-10 kat:** `too_many_params` library 93 / web_app
    21 (1000 fonksiyonda); `god_class` library 17 / cli 1.3 (1000 sınıfta).
  - **K1'in sınırı bulundu:** fastapi parametreleri imzada `Annotated[..., Doc("""...""")]`
    ile belgeliyor; kod satırlarının %38'i bu string'ler, `Query`'nin LOC'u 300.
    Şema 3'te düzeltilmedi (şema 4 gerektirir, tek proje ailesinin deyimi).
  - CAM p75'ten itibaren 1.0, DAM p75 0: tabloda da ayırt edici değiller.
  - `god_class` kapısı korpusun tamamında: 159 büyük sınıfın 61'i yalnızca çağrı
    kenarı yüzünden eleniyor (%38; K4).
  - Belgeye yazılan doğrulanmamış yorumlar (ör. "black dal yoğun olduğu için")
    yayından önce çıkarıldı; yalnızca ölçülen iddialar kaldı.
  - `tests/test_hardening_distribution.py`, 12 test. Durum (o oturum sonu):
    1289 paket testi, 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1b, 2. oturum — tanım kararları, scan şeması 3**. Kararlar ve gerekçeler: `docs/v2-tanim-kararlari.md`. Kararları
  kullanıcının yetkisiyle asistan verdi; her birinin gerekçesi, maliyeti ve
  korpustaki etkisi kayıtta.
  - **K1 LOC:** kod token'ı içeren satır; boş, yorum ve docstring (iç içe
    tanımlarınkiler dahil) hariç. Gerekçe Goodhart: fiziksel satırda belgeyi
    silmek LOC'u "iyileştirir" ve hiçbir kontrol görmez. `func_metrics.code_lines`
    `tokenize` ile kesin; kaynak metin zorunlu parametre. Korpusta medyan
    fonksiyon %15 kısaldı, `long_method` 2 054 → 1 550.
  - **K2 LCOM4:** metotsuz sınıfta `null` (invariant düzeltmesi). 6 294 sınıf
    (%46) `0` → `null`; başka hiçbir LCOM4 değişmedi.
  - **K3 DCC:** sınıfın kendi iç içe sınıfları sayılmaz. 318 sınıf, 345 referans;
    239'u netbox'ta Django `class Meta(Base.Meta)` sahte bağımlılığıydı. DCC
    elle sayımı kesinlik %96.1 → %97.4.
  - **K4 `god_class` kapısı** değişmez (kanıt alanları FINDINGS için sabit; yeni
    yoğunluk ölçüsü v2.2'de dokuz maddeyle). **K5 `if`/`try` tanımları**
    raporlanmaz (aynı ad iki kez → `verify` kimliği; v2.2). İkisi
    `docs/v2.2-python-metrikleri.md` §5b'ye ve AGENTS.md kilitli kararlarına
    işlendi.
  - `SCHEMA_VERSION` 2 → 3. `docs/04` §1: sayaç ürün sürümü değildir; v3/v4
    plan dokümanlarındaki "şema 3/4" ifadeleri düzeltildi. README'ye LOC tanımı,
    şema 3 DCC oranları ve `verify` şema uyarısı eklendi.
  - **Yakalanan tutarsızlık:** DCC elle sayım çalışma kâğıdı DCC'yi kendi başına
    hesaplıyordu; K3 ona girmediği için özet şema 3'te sessizce eski sonucu
    üretti. Artık çalışma kâğıdı sayısı `dcc()`'ye eşit olmak zorunda.
  - Diğer tüm sertleştirme sonuçları (CC, CAM, kohezyon) şema 3 ile yeniden
    üretildi, değişmedi. `corpus-inventory.json`'da yalnız koku sayıları değişti.
  - Durum (o oturum sonu): 1277 paket testi, 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1b, 1. oturum — korpus.** Ayrıntı:
  `experiments/hardening/corpus.md`. Aracın koduna dokunulmadı.
  - **Korpus** (`corpus.txt`): 26 proje, dört tür — library 10, cli 6
    (black, mypy, httpie, yt-dlp, aws-cli, pipx), web_app 5 (healthchecks,
    netbox, saleor, redash, mealie), ml_research 5 (nanoGPT, yolov5,
    detectron2, whisper, segment-anything). Commit hash'iyle dondurulmuş.
    Blok 1'in `projects.txt`'i değişmedi ve korpusun birebir alt kümesi
    (testle). Stability-AI/stablediffusion erişilemez olduğu için
    segment-anything alındı.
  - **Kapsam = kullanıcının varsayılan taraması.** Varsayılan config zaten
    `migrations/` dışlıyor (saleor 1452, netbox 309 dosya); ek dışlama yalnızca
    mealie `alembic/`, pydantic `v1/`, mypy `test/ typeshed/`. "generated"
    başlıklı dosyalar okundu; çoğu elle yazılmış, dışlanmadı.
  - **Envanter** (`corpus.py inventory`): 5 237 modül, 13 738 sınıf, 39 485
    fonksiyon+metot, 1.12 milyon mantık satırı; ayrıştırılamayan dosya 0; tam
    tarama tek çekirdekte 60 s.
  - **Bulgu — ağırlıklandırma:** sınıfların %47'si iki projede (netbox 4 116,
    yt-dlp 2 323), ikisi de tek deyimin binlerce tekrarı. Havuzlanmış persentil
    eşiği bu deyime kalibre eder. Öneri: persentil proje başına, tür/genel
    değer projelerin medyanı.
  - **Bulgu — ölçülmeyen kod:** raporun birimleri mantık satırlarının genelde
    %87-99'unu kapsıyor; nanoGPT %44 (betik tarzı eğitim döngüsü), httpie %83
    (modül düzeyinde CLI tanımı). Tür öngörmüyor, deyim öngörüyor. README "What
    RefactorLens does not do"a yazıldı.
  - **Config tuzağı** yakalandı: `.cache/` depo içinde olduğu için config araması
    RefactorLens'in `rlens.yaml`'ını (`include: ["src/"]`) bulup taramayı
    boşaltırdı; betik config'i proje başına açıkça yazıyor, testli.
  - Ölçü tanımı iki kez düzeltildi (veri tabloları ve attribute docstring'leri
    mantık sayılıyordu; netbox yanlışlıkla %48 görünüyordu), testle sabit.
  - `tests/test_hardening_corpus.py`, 19 test. Durum (o oturum sonu): 1260
    paket testi, 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1, 3. oturum — Blok 1 kapandı.** Ayrıntı:
  `experiments/hardening/metric-accuracy.md` §5-§6. Kod değişikliği yok;
  yalnızca ölçüm, doküman ve test.
  - **CAM kapsamı** (`cam_coverage.py`): 1 678 sınıfın %47'sinde hesaplanıyor
    ama yalnızca %27'sinde ayırt edici (parametreli ≥ 2 metot; tek metotta CAM
    tanım gereği 1.0). %43'ünde hiç parametre yok. Kapsam iki kutuplu
    (proje ya tam annotation'lı ya hiç), bu yüzden eşik etkisiz: 0.5/0.7/0.9 →
    837/786/761 sınıf. Kendi deposunda hesaplanamayan 53 sınıfın 53'ü
    parametresiz, annotation eksikliği 0 — dogfooding gözleminin sebebi bu.
  - **Kohezyon** (`compare_cohesion.py`): LCOM4 ile `cohesion` 1.2.0 arasında
    **Spearman ρ = −0.62** (675 sınıf, beklenen yön). En çok ayrışan 25 sınıfın
    25'i tanım farkıyla açıklandı: 20 çağrı kenarı, 5 attribute'suz izole metot.
  - **Önemli bulgu — `god_class` kapısı:** LCOM4 çağrıyı bağ saydığı için ortak
    yardımcı metodu olan büyük sınıflar LCOM4 = 1-2 alıyor. Boyut koşulunu geçen
    107 sınıfın 36'sı LCOM4 koşulunda eleniyor, **34'ü yalnızca çağrı
    kenarları yüzünden** (`mypy.TypeChecker`, NOM 217). Uygulama hatası değil,
    tanım sonucu; README'ye sınırlılık olarak yazıldı.
  - İki ölçüm hatası ölçülerek yakalandı ve belgelendi: sınıflandırıcının ilk
    sürümü 18 sınıfı ölçmeden "ortak attribute" diye etiketledi (hepsi çağrı
    kenarıydı); karşılaştırma filtresi property getter/setter'ı iki metot sayıp
    sahte sapma üretti.
  - CAM'de şüphelenilen "yanlış sebep etiketi" hata değil: `no_annotated_parameters`
    iki durum için de doğru ve fikstürde belgeli. Kod değişmedi.
  - `docs/v2-sertlestirme.md` sıra satırı `docs/v2.2-python-metrikleri.md` ile
    hizalandı: Blok 1 → 1b → v2.2 → explain Blok 2 → Blok 3/2/4/5.
  - `tests/test_hardening_cohesion_cam.py`, 22 test. Durum (o oturum sonu):
    1241 paket testi, 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1, 2. oturum.** Ayrıntı:
  `experiments/hardening/metric-accuracy.md` §4.
  - **DCC elle sayım — kabul kriteri sağlandı.** 36 sınıf (12 proje × düşük/
    orta/yüksek DCC bandı, sabit tohum), 154 referans. **Kesinlik %96.1,
    duyarlılık %96.1**, 30/36 sınıf birebir doğru. Hatalar yüksek bantta
    (8/12 birebir) ama örneklemde hiçbir sınıf `dcc` eşiğini (7) geçmedi ya
    da altına inmedi. FP: kendi iç içe sınıfı 2, harici aynı ad 2, yerel ad
    1, modül aynı ad 1. FN: tip takma adı 5 (tek sınıf), aynı adlı iki sınıf
    1. README "DCC resolution" bölümü ölçülen oranlarla yeniden yazıldı —
    eski "third-party classes are not counted" iddiası ölçümle çelişiyordu.
  - Yöntem: `dcc_sample.py` ipucu üretir, karar vermez. Şüpheli her referans
    ve her FN adayı `dcc-verdicts.json`'a satır numarasıyla yazıldı;
    `summary` kararı eksik ya da bayat girdi görürse sonuç üretmez. Örneklem
    `--force` olmadan yeniden yazılamaz (bu oturumda yanlışlıkla yeniden
    üretildi; tohum sayesinde birebir aynı çıktığı doğrulandı, koruma sonra
    eklendi). `tests/test_hardening_dcc.py`, 26 test.
  - **Elle sayımın yakaladığı hata — ayrı commit:** tarama kökü alt paket
    olduğunda (`pandas/core`) import çözücüsü `pandas.core.` önekini
    kırpamıyordu; `pandas/core` import grafiği **0 kenar** veriyordu (1182
    mutlak importun 1179'u kayıp), Ca/Ce/instability/döngüler sessizce boştu.
    `root_package_name` artık `__init__.py` taşıyan dizin zincirini kullanıyor.
    pandas/core 0 → 1189 kenar; diğer 11 projede kenar sayısı aynı.
  - Durum (o oturum sonu): 1219 paket testi, 91 fikstür testi, ruff temiz.
- **Sertleştirme Blok 1, 1. oturum.** Ayrıntı ve tüm sayılar:
  `experiments/hardening/metric-accuracy.md`.
  - **Madde 1 — referans seti:** `experiments/hardening/projects.txt`, 12
    proje, commit hash'iyle dondurulmuş, seçim gerekçesiyle. Kapsam: 673
    dosya, 16 128 fonksiyon, 1 678 sınıf; ayrıştırılamayan dosya 0.
  - **Madde 2, CC kısmı — radon çapraz doğrulaması:** `compare_radon.py`.
    14 935 fonksiyonda (%92.6) değer birebir aynı; 1 193 farkın tamamı
    belgelenmiş tanım farkı, **sınıflandırılmamış fark 0 — CC kabul kriteri
    sağlandı.** Farkların %90'ı radon'un `assert`'e +1 vermesi. Yöntemin
    tespit gücü sınandı: düzeltilen dekoratör hatası geri konunca 2
    sınıflandırılmamış fark çıkıyor. Sınıflandırıcı
    `tests/test_hardening_compare.py` ile sınanıyor (radon kurulu değilse
    mutabakat testleri atlanır; CI radon kurmaz).
  - **Madde 3 — uç nokta testleri:** `tests/test_metric_edges.py`, 51 test.
    Dokuz uygulama hatası önce kırmızı testle yakalanıp düzeltildi: CC
    dekoratör/varsayılan/annotation ifadelerini sayıyordu; `except*`
    iç içelik düğümü değildi; `@overload` taslakları NOM'a giriyordu
    (`pandas.DataFrame` NOM −43); `@staticmethod`'un ilk parametresi `self`
    sanılıyordu; iç içe sınıfın `self`'i dıştakine yazılıyordu; DCC string
    annotation ve `import as` takma adlarını görmüyordu; arayüz
    getter/setter ve taslakları tekrar listeliyordu. Hiçbiri `docs/04`
    tanımını değiştirmez; fikstürler bu deyimleri içermediği için altın
    değerler ve FINDINGS verisi değişmedi.
  - **Düzeltmenin ürettiği yanlış pozitif referans setinde yakalandı:** ilk
    takma ad kuralı `from urllib3.exceptions import HTTPError as
    BaseHTTPError`'ı projedeki `HTTPError` saydı. Takma adlar artık import
    grafiğinin proje-içi modül çözücüsüne bağlı
    (`imports.project_module_predicate`). DCC'si değişen sınıflardan
    örneklem elle doğrulandı; `Literal[...]` ve `Annotated` meta verisi de
    ayrıca dışlandı.
  - Hijyen: `tests/test_cli.py` format hatası (başlangıçta
    `ruff format --check` kırmızıydı); `.cache/` git, ruff ve sdist dışında
    (sdist 337 KB doğrulandı); STRUCTURE.md yeni dosyalarla güncellendi.
  - Durum (o oturum sonu): 1187 paket testi, 91 fikstür testi, ruff temiz.
- v2 Aşama 0, 1, 1b, 3, 4; 5a toplama, 5b (12 vaka), FINDINGS-2.
- v2 düzeltme listesi ve `docs/SPEC-duzeltme-2.5*`; metrik sınıflandırması
  kendi koşuluyla çürütüldü, gruplama "kalıntı bırakıyor mu"ya çevrildi.
- **v2.0.0 yayın hazırlığı** (bu oturum, `docs/v2-kalan-kapsam.md §5`):
  - `__version__` 2.0.0; classifier Beta; proje URL'leri kanonik yazıma çekildi.
  - `ADVICE_SCHEMA_VERSION` 1 → 2. Gerekçe `04 §1`'de: alan eklemek sürüm
    artırmaz, ama kalibrasyon `confidence`'a dayanıyor ve v1 raporlarında bu
    alan yok — sürüm etiketi olmadan "güven verilmemiş" ile "eski format"
    ayırt edilemiyor. `experiments/v2/` ham verisi 1 taşımaya devam eder.
  - README: `<user>` → `okngms`, sekiz göreli link mutlak URL'ye (PyPI'da
    depo ağacı yok), durum satırı ve Roadmap v2, "future versions will
    suggest" bayat cümlesi düzeltildi.
  - AGENTS.md: üç kilitli karar (çıkarım beyanı ezmez; `confidence`
    opsiyoneldir ve yokluğu öneriyi düşürmez; `suspicious` davranış kapısını
    ikame etmez). STRUCTURE.md v2 dosyalarıyla, FUTURE.md K6 maddesiyle
    güncellendi.
  - `.github/workflows/publish.yml`: 3.11/3.12/3.13 matrisi, ruff + iki test
    suite'i; tag'de OIDC ile yayın, `needs: test`.
  - `tests/test_packaging.py` (7 test): placeholder yok, her link mutlak,
    sürüm tek kaynaktan, entry point ve `readme` alanı yerinde.
  - Hijyen: `ruff format` iki dosyada; ham deney verisi ruff dışına ve
    sdist dışına (387 → 143 girdi). Açılmış sdist'te iki suite de yeşil.
- Durum (v2.0.0 yayını): 1059 paket testi, 91 fikstür testi, ruff temiz.

## İlk dogfooding verisi (kendi deposu, 66 sınıf, 361 fonksiyon)

`docs/v2-sertlestirme.md` Blok 1'in sorusu — metrikler gerçek Python kodunda
nerede sapıyor — kısmen cevaplandı. Sonuç tek cümleyle: **sınıf metrikleri bu
kod tabanında sessiz, fonksiyon metrikleri gürültülü, gürültünün çoğu bir
framework deyiminden geliyor.**

- **Sınıf düzeyi hiçbir şey bulmadı.** `god_class` yok, `data_class` yok, LCOM4
  tamamı 1-3. Eşiği aşan 60 öğenin 51'i fonksiyon düzeyi (32 `long_method`,
  19 `too_many_params`).
- **DAM ölü.** 66 sınıfın neredeyse hepsinde 0.00 — dataclass'lar public
  attribute kullanır. Metrik Java'nın `private` alan geleneğini varsayıyor;
  Python'da ölçtüğü şey yok.
- **CAM 53 sınıfta (%80) hesaplanamadı.** Bilinen sınırlılık ama oran, metriğin
  pratikte kullanılamaz olduğunu gösteriyor.
- **`too_many_params` sistematik yanlış pozitif üretiyor.** 19 vakanın büyük
  kısmı typer komutları: `cli.advise` 11, `cli.explain` 10, `cli.verify` 8
  parametre. Bunlar CLI seçenekleri, kötü tasarım değil. `GroqProvider.generate`
  ve `OllamaProvider.generate` de 5 ile tam sınırda etiketleniyor.
  Blok 1'de eşik kalibre edilirken **dekoratörle tanımlanan giriş noktaları**
  ayrı ele alınmalı, yoksa metrik her CLI projesinde aynı gürültüyü üretir.
- **Araç kendi hakkında haklı olduğu yer:** `report.verify.verify_markdown`
  CC=30 / LOC=124, `cli.advise` CC=23 / LOC=195, `analysis.interface.public_interface`
  CC=27 / NESTING=5. Bunlar gerçekten büyük ve bilerek ertelenmiş değil.
- `rlens.cli` I=1.00 (Ce=25, Ca=0) — beklenen, giriş noktası.
  `analysis.scanner` I=0.86 ve `explain.explainer` I=0.80 de ağırlıklı olarak
  orkestrasyon modülleri.

## Sıradaki iş
### Güncel (2026-12-19): ürün yol haritası

Aktif kapsam belgesi **`docs/urun-yol-haritasi.md`**; bu bölümün altındaki
eski notlarla çeliştiği yerde o belge geçerlidir. Özet: tez askıda, öncelik
iki katmanlı sağlam bir ürün (ölçüm temel, yapay zekâ üstte); önce Python
bitirilir (Faz A–E), diğer diller sonra (Faz F); 2.4 komutları şema 4
düzeltmeleriyle aynı sürümde yayımlanır.

**Faz A bitti (2026-12-22). Faz B bitti: 3.0.0 PyPI'da (2026-12-23).**
**Faz C bitti (2026-12-28, kullanıcı kararı):** Action bu depoda ve üç dış projenin
kopyalarında koştu (`docs/action-denemeleri.md`); gerçek ekip kullanımı Faz E'ye kaldı.
PyPI'daki son sürüm 3.2.0.

**Sıradaki iş: Faz D'de yol haritasına göre `history`. Başlamadan kullanıcıya sorulacak:**
AGENTS.md'deki kilitli "No `history` command" kararıyla çelişiyor.

**Kullanıcıya sorulacak** ("Açık kararlar / bilinen sorunlar"): `god_class` tanımı ne zaman
ele alınacak; `LV-LEAK` import'a da bakmalı mı.

Bu deponun iş akışı 3.2.0'a geçti, GitHub'da ilk koşusu bir sonraki PR'da olacak.
Her yayında iş akışı ve AGENTS.md'nin sürüm satırları yayından **sonra** yükseltilir;
önce yükseltilirse iş akışı kırılır.

#### Henüz başka belgede olmayan bilgiler

- **Deneme dalları ve PR'ları asla birleştirilmez:** `action-trial-clean`,
  `action-trial-finding`, `action-trial-301`; PR 1, 2 ve 3.

Yol haritasındaki "karar verildi" / "onay bekliyor" / "yapılmaz" ayrımına uy.
"(öneri)" işaretli maddeler kullanıcının tek tek onaylamadığı ama uygulanacak
maddelerdir; uygulamadan önce özetinde bunu belirt.

### Önceki notlar (tarihsel; yukarıdaki blokla çelişirse geçersiz)

**v2.4 sürüyor** (planlanan v3; `docs/02`). Aşama 0-5 bitti (Aşama 4'ün
tip çıkarımı ve Aşama 5'in Marketplace yayını kullanıcı kararıyla atlandı,
`FUTURE.md`). LensBench v1 pilot olarak kapandı (ön kayıt N9).

Sıradaki: **2.4.0'ı yayımlamak** (kullanıcı: commit, `git tag v2.4.0`,
`git push --tags`; PyPI'da sürümü doğrulamak), sonra **v2.5 ürün işleri**
(`docs/03`; önkoşul güncellendi). LensBench v2 2.5.0 yayımlandığında, yeni
ön kayıtla (`FUTURE.md`).

Bu arada açık kalan, küçük ve bağımsız işler: `analysis`'in `importlinter`
çağrısını sınıra çekmek (Blok 5 ile; 14 çağrı yeri, giriş noktalarını
kapsayan bir testle); `explain` prompt'undaki eski "başka bir dil" ifadesi
(bir sonraki gerçek explain koşusuyla).

**Yayın:** 2.3.0 hazırlandı (2026-09-30, "Sürüm" bölümü). Önceki not: "Unreleased" büyüktü: `--no-llm`, `advise`'ın iki
bütçe düzeltmesi (hedeflerin %42'si sorulmuyordu), fonksiyon hedefi katman
düzeltmesi, `--format`, config hataları (bilinmeyen eşik adı artık hata —
davranış değişikliği), önek çakışması hatası, `Certainty` sütunu. v3'e
geçmeden önce **2.3.0** yayınlanması öneriliyor; kullanıcı onaylarsa
hazırlanır.

Blok 3'ten açık kalan mimari iş: `analysis`'in `importlinter` çağrısını
sınıra çekmek (eşik mantığı 2026-10-17'de taşındı). Blok 5 (rapor ve
kullanım) ile birlikte yapılması uygun.

**Yayın:** kullanıcı şimdilik istemiyor (2026-09-24). "Unreleased"ta
`--no-llm`, `advise`'ın iki bütçe düzeltmesi (hedeflerin %42'si
atlanıyordu), fonksiyon hedefi katman düzeltmesi ve belge var. `advise`
düzeltmesi gerçek projelerde görünür; yayın istendiğinde 2.3.0 hazırlanır.

### `god_class` sorusunun açık kalan işi
Kör etiketler geldi ve değerlendirildi (K17): R4 eklenmedi, kapı değişmedi.
Açık kalan tek adım **isteğe bağlı** ve kullanıcının: aynı 32 sınıfı kör
etiketleyen bir **insan** (kılavuz `god-class-labeling.md`, sonuçları görmeden)
ve LLM etiketleriyle uyum (Cohen κ). İnsan etiketleri düşük kesinliği
doğrularsa `god_class`'ın yeniden tanımı v2.2 sonrasının konusu.

### Diğer v2.2 adayları (hiçbiri başlamadı)
- **§2 PySmell kokuları:** etiket kontrolü bitti (`pysmell-labels.md`):
  etiketler literatür eşiği, dış doğrulama değil. Bir koku eklenecekse dokuz
  madde, eşik korpustan, geçerlilik başka bir bağımsız sinyalden.
- **PARAMS'ta yalnızca-anahtar parametreler** (FUTURE.md, K8 ölçümü).

**v2.2 §3 kapandı:** dört ölçüden üçü eklendi (K11 anotasyon kapsamı, K13
dinamik opaklık, K14 duck typing kuplajı), biri reddedildi (K16 modül
kohezyonu). DAM (K12), §2 etiket kontrolü ve K5 (K15) de kapandı. v2.2'de
açık kalanlar: `god_class` için isteğe bağlı insan etiketi (K17) ve §2'nin
kokuları (isteğe bağlı; literatür eşiği + korpus + bağımsız sinyal).

Şablon katmanı K11/K13/K14'ün betimsel alanlarını henüz söylemiyor; eklemek
eşiksiz alanlar için ayrı bir cümle türü ister (FUTURE.md adayı değil, küçük
bir iş — eşik bulgusu gibi görünmemeli).

Projeler yerelde yoksa: `python experiments/hardening/corpus.py fetch`
(~850 MB). Kohezyon betiği ayrıca `pip install cohesion==1.2.0` ister.

## Okunacak dokümanlar (sırayla)
0. **`docs/urun-yol-haritasi.md`** — aktif kapsam (2026-12-19). Önce bunu oku;
   aşağıdaki liste yalnızca yol haritasının işaret ettiği iş için gerekir
   (Faz A1-A3 için: `docs/v2-tanim-kararlari.md` K7, K12, K18; FUTURE.md
   "Şema 4 paketi" ve "v2.4 prompt revizyonu").

AGENTS.md → bu dosya → docs/v2.2-python-metrikleri.md (§2, §3, §5b) →
experiments/hardening/stateless-gate.md → experiments/hardening/density-gate.md
→ docs/v2-tanim-kararlari.md (K4, K7, K9, K10)
Etiketleme: experiments/hardening/god-class-labeling.md (etiketleyen için;
kapı çıktılarını okumadan).
LensBench v1 pilot kapanışı: docs/lensbench-v1-onkayit.md (N9, §10). Sonraki faz: docs/03 (v2.5, planlanan v4). Sertleştirme sonuçları: docs/self-architecture.md,
experiments/hardening/robustness.md, experiments/hardening/mutation.md,
docs/v2-tanim-kararlari.md K18. Blok 3 sonucu: docs/self-architecture.md;
Blok 2 sonucu: experiments/hardening/robustness.md.
Deney protokolü: docs/v2-duzeltme-asama5.md. Metrik sınıfları:
docs/SPEC-duzeltme-2.5.md ve SPEC-duzeltme-2.5-v2.md.

## Açık kararlar / bilinen sorunlar
- **`LV-LEAK` import'a bakmadan sahte ihlal üretebiliyor; tanım kararı, kullanıcıya
  sorulacak** (2027-01-01'de denendi, düzeltilmedi). `architecture.py::detect_interface_leaks`
  annotation'daki adı projedeki sınıflarla yalnız ada göre eşliyor. Hiç import yokken
  `dom/order.py`'de `def copy(self) -> Order` (kendi sınıfı) ile `inf/models.py`'deki `Order`
  kesin (`tentative` olmayan) ihlal veriyor; `from requests import Session` ile
  `infrastructure`'daki ilgisiz `Session` da. `arch`'ta ve modele giden ihlal listesinde
  görünür. K27 bu kaydı saymıyor. Korpusta ne sıklıkta olduğu ölçülmedi.
- **`arch.scheme.allow_skip: true` iken gevşek ayar daha katı** (2027-01-01'de denendi,
  düzeltilmedi). `presentation` modülü `infrastructure`'ı import ederken `arch` ihlal saymıyor,
  `advise` oraya taşımayı reddediyor; `allow_skip` kapalıyken aynı import `LV-SKIP` olduğu için
  öneri notla kabul ediliyor. İstem de aynı sorunu taşıyor: iki ayarda da "presentation must
  NOT import: infrastructure" yazıyor. İkisi de yalnız `allowed`'a bakıyor
  (`SchemeConfig.may_import`, `advise/prompts.py::format_architecture`). import-linter
  sözleşmesi `allow_skip`'i açıyor; orada sonuç denenmedi.
- **Bozuk advice dosyasında `apply` traceback veriyor** (2027-01-01'de denendi, düzeltilmedi;
  3.2.0'da da var): `suggestions` `["x"]` ise `AttributeError`, `null` ise `TypeError`.
- **`pkg.py` ve `pkg/__init__.py` birlikteyken birinin ihlali ötekinin hedefine de yazılıyor**
  (2027-01-01'de denendi, düzeltilmedi). Yalnız `pkg.py` `infrastructure`'ı import ederken
  `pkg/__init__.py`'deki fonksiyonun oraya taşınması da reddedilmiyor ve notu alıyor: ihlaller
  modül adıyla eşleniyor (`advise/selector.py::_violations_by_module`).
- **Modelin `null` verdiği `title` ve `sketch` raporda "None" yazıyor** (2027-01-01'de
  denendi, düzeltilmedi; `advisor.py::parse_advice`). `sketch`'inki `apply` istemine de girer.
- **Aynı dosyada iki kez tanımlanan hedefler `advise` çıktısında ve raporun `selection`
  alanında aynı adla yineleniyor** (2027-01-01, düzeltilmedi). Satır numarası yazılmadığı
  için hangisinin hangisi olduğu görünmüyor.
- **İlk kullanıcı denemesinin kalanları** (2027-01-01, düzeltilmedi):
  - `scan` çıktısı dosyaya ya da boruya gidince eşiği aşan değerler işaretsiz (yalnız renk).
  - Sayılar farklı ve farkı açıklanmıyor: `scan` "8 items", `explain` "11 findings and 3
    smells", `baseline` "14".
  - `explain` aynı fonksiyonu iki başlıkta gösteriyor (nokta ve iki nokta ile).
  - `--dry-run` hata vermeden önce istemin yarısını basıyor.
  - README'nin 4-6. adımları, arada yeniden `scan` çalıştırmanın `verify`'ın tabanını
    değiştirdiğini söylemiyor.
  - `arch`'ın Depth, Ca, Ce ve I sütunları README'de açıklanmıyor.
- **`chartests`, modülü doğru ama adı yanlış hedefte durmuyor** (2027-01-01'de koddan
  görüldü, düzeltilmedi). `utils:clasify` için hata yok, model çağrılıyor:
  `apply/runner.py::target_path` tek dosyalı modülde adın varlığına bakmıyor.
- **`explain`'in istemindeki ihlal listesi sınırsız** (2027-01-01'de koddan görüldü,
  `explain/prompts.py`; düzeltilmedi, ne kadar büyüdüğü ölçülmedi).
- **`pkg.py` ve `pkg/__init__.py` aynı adı tanımlıyorsa `verify` ikisinden yalnız birini
  ölçüyor** (2026-12-29'da denendi, düzeltilmedi). Raporda **son** gelen dosyayı tutuyor
  (`verify/diff.py::_index_entities`): iki dosyada da `same` varken `pkg/__init__.py`'deki
  düzeltme "değişmedi" çıktı. Tahminler parça A2'den beri "unverifiable"; ölçüm
  gösterimi aynı. Aynı dosyada iki kez tanımlı adda da böyle. Ad tekse doğru ölçüyor. Rapor
  kimliğine yol eklenmedi. Korpusta ne sıklıkta olduğu ölçülmedi.
- **Yan yana duran `pkg.py` ve `pkg/__init__.py`'de Python paketi import ediyor**
  (2026-12-29'da denendi). `pkg.py`'yi değiştiren bir patch'i `import pkg` yapan testler
  görmez; `apply`'ın davranış kapısı o dosya için boş yere geçebilir. Uyarı yok, karar
  verilmedi.
- **`loop` git'i ilk model çağrısından sonra arıyor** (2026-12-29'da görüldü,
  düzeltilmedi). Git yokken ve kirli ağaçta (koddan okunduğu kadarıyla depo dışında da)
  bir öneri çağrısı harcanıp sonra hata veriliyor; denetim `run_apply`'ın içinde.
- **`budget.max_tokens_per_call` denetimi mimari bloğu saymıyor** (2026-12-29'da görüldü;
  2027-01-01'de blok sınırlandı ve belgelendi, hesap aynı). `advise` yalnız bağlamın (kod ve
  imzalar) tahminine bakıyor (`PromptContext.estimated_tokens`); kanıt bloğu, mimari blok, `--metric-rules` metni ve
  yanıt şeması dışarıda. Gönderilen istek tavanı aşabilir; mimari blok artık gerçekten
  gittiği için fark büyüdü. Ne kadar büyüdüğü ölçülmedi.
- **Patch'te sessiz kayıp için kalan durum: hunk'ın sonundaki öneksiz satır**
  (2026-12-29'da denendi, bilerek bırakıldı). Var olan dosyanın hunk'ı `+x = 1` ve ardından
  `y = 2` ile biterse ikincisi açıklama sayılıp atlanıyor; `+` unutulmuş kod da olabilir,
  ayırt edilemiyor. Yeni dosyada, ya da ardından `+`, `-` veya girintili satır gelirse ret.
- **BOM'lu `.py` dosyası taranmıyor** (2026-12-29'da denendi, düzeltilmedi). Rapora
  "syntax error" ile atlanmış yazılıyor; Python böyle dosyayı çalıştırır. Patch uygulayıcısı
  BOM'u koruyor, ama dosya yalnız `apply.allow_files`'tan gelebilir.
- **`chartests` yanıtındaki koda ``` girerse blok orada kesiliyor** (2026-12-29'da
  denendi, düzeltilmedi; `chartests/generator.py::_FENCE`). Aynı hata `apply`'da düzeltildi.
- **Bütçe kırpması tek satırlık metodun imzasını da siliyor** (2026-12-29'da denendi,
  düzeltilmedi). `def a(self): return 1` yerine yalnız kırpma işareti kalıyor
  (`context._truncate_longest_methods`).
- **Hedefin dekoratörleri modele gitmiyor** (2026-12-29'da görüldü). Kesit `def`/`class`
  satırından başlıyor; `@dataclass` ya da `@app.command` gibi satırlar istemde yok.
  Değiştirmek bütün dekoratörlü hedeflerin istemini ve önbelleğini değiştirir.
- **Terminal raporlarında model metni hâlâ rich'ten geçiyor** (2026-12-29'da görüldü,
  düzeltilmedi). `advise` ve `explain` terminal çıktısında `:fire:` emojiye dönüyor,
  sekme boşluğa açılıyor (`report/advice.py`, `report/explain.py`).
- **`hotspots` birleştirmenin içindeki taşımayı ve `git subtree add`'i izlemiyor.** Önceki
  değişiklikler eksik kalıyor ya da aynı adlı başka dosyaya yazılıyor. Sınır olarak kabul
  edildi (2026-12-30, K26 eki).
- **Yalnız diskte harf büyüklüğü değişen dosya Windows'ta `hotspots`'ta sıralanmıyor**
  (2026-12-29'da görüldü); mesaj bunu söylüyor. Küçük, düzeltilmedi.
- **Faz C kapandı; `god_class` tanımının ne zaman ele alınacağı kullanıcıya
  sorulacak.** Belgeler ayrışıyor: yol haritası (A8) "Faz C'den sonra", AGENTS.md'deki
  kilitli karar "until v2.2" diyor. K4 eki yeniden ele almayı "gerçek projelerdeki
  kullanım kaydına" bağlıyor; o kayıt Faz E'ye kaldı. Karar gelene kadar tanım ve bu
  metinler değişmez.
- **Sürüm kararı verildi (kullanıcı, 2026-12-20):** ilk kararlı ürün sürümü
  **3.0.0**; Faz B'de yayımlanır, o zamana kadar PyPI'a yeni sürüm çıkmaz.
  Eski sürümler silinmez (`docs/urun-yol-haritasi.md` kapsam kararları).
- **`bench/results/` altında takip edilmeyen 6 sonuç JSON'u** (gpt-oss-120b ve
  gpt-oss-20b, 2026-10-18 ve 2026-10-21). `.gitignore` yalnızca
  `journal.jsonl` ve log dosyalarını dışarıda tutuyor. Pilot kaydı olarak
  commit'lenmeleri mi, `.gitignore`'a eklenmeleri mi kullanıcı kararı;
  silinmez.
- **Raporda bugün bir kimlik çakışması var** (K15 yan bulgusu): awscli
  `plugin.py`'de iki `_` fonksiyonu (`@...register`). `verify` fonksiyonları
  ada göre eşleştirdiği için ikisini aynı birim sayar. Korpusta tek örnek;
  çözüm (ör. kimliğe sıra eklemek) kimlik tasarımı ister.
- **`god_class` durumsuz sınıflarda yanlış pozitif veriyor** (K9). Taslak
  arayüzler K10 ile çıkarıldı (3 sınıf); `@staticmethod` resolver'lı graphene
  tipleri (5) ve yalnızca ortak yardımcıya devreden katalog sınıfları hâlâ
  koku alıyor. `docs/metrics.md`'de yazılı. A7 de kapıyı desteklemedi (belirsiz); kapı
  değişmedi, metinler yumuşatıldı (A8). Yeniden tanım Faz C'den sonra.
- **K10'un 0.5 sınırı bir tanım seçimi**, kalibre edilmiş eşik değil. Kısmen
  soyut bir sınıfın gerçek metotları god class oluşturuyorsa kaçırılır;
  korpusta böyle bir durum incelenmedi.
- **Etiketleme kitinin körlüğü dürüstlüğe dayanıyor.** `results/god-class-strata.json`
  depoda duruyor; etiketleyenin açmaması gerekiyor. Teknik bir engel yok.
- **`explain` prompt'u hâlâ "başka bir dil için kalibre edildi" diyor**
  (`src/rlens/explain/prompts.py`). Terminal notu Blok 2'de düzeltildi; prompt
  değişmedi çünkü prompt hash'ini ve önbelleği değiştirir ve kayıtlı iki
  koşuyla karşılaştırmayı bozar. Düzeltme bir sonraki gerçek explain koşusuyla
  birlikte yapılmalı. Sıfat yasağı kalıyor.
- **`--no-llm` PARAMS'ı iki kez söylüyor**: aynı fonksiyon için eşik cümlesi
  ve `too_many_params` koku cümlesi. İkisi de doğru; tekrar kasıtlı bırakıldı
  (eşik cümlesi tanımı taşıyor, koku cümlesi kokunun verildiğini).
- **`god_class` ile LCOM4 hücresi tutarsız görünebilir** (K8 maliyeti):
  koku LCOM4 ≥ 3 ile ateşler, uyarı rengi 5'ten başlar.
- **Deney fikstürlerinin eşikleri varsayılandan farklı** (K8). Fikstürle demo
  yapan kullanıcı LCOM4'ü 2/4 ile görür; config'te yorumla açıklandı.
- **Kesilen `corpus.py fetch` sürdürülemiyor.** Klon `git fetch` sırasında
  kesilirse dizinde commit'siz bir `.git` kalır; sonraki `fetch`,
  `compare_radon.fetch` içindeki `git rev-parse HEAD` (`check=True`) yüzünden
  düşer. Geçici çözüm: o projenin `.cache/<ad>` dizinini silip yeniden
  `fetch`. Kalıcı çözüm `rev-parse` başarısızlığını "önbellekte yok" saymak;
  uygulanmadı (bu oturumda bir kez yaşandı).
- **DAM web uygulamalarında sınıfları ayırmıyor** (K7, `coverage.md` Bulgu 3).
  Prompt'a ve rapora bilgi taşımayan bir 0 olarak girmeye devam ediyor;
  README'de yazılı. `data_class`'ın web_app'te hiç ateşlememesinin DAM
  koşulundan gelip gelmediği incelenmedi. Yeniden tanım v2.2.
- **Alt dizin taraması üst dizinin config'iyle boşalıyor** (Blok 2 girdisi).
  `rlens scan src/rlens` bu depoda 0 dosya buluyor: config yukarı doğru aranıp
  kökteki `rlens.yaml` bulunuyor, ama `include: ["src/"]` config dosyasının
  dizinine göre değil tarama köküne göre yorumlanıyor. Sessiz değil ("Check the
  `scan.include`" uyarısı veriliyor) ama kafa karıştırıcı. Korpus betikleri aynı
  tuzağa karşı config'i açıkça yazıyor (`corpus.py`). Yolları config dosyasının
  dizinine göre çözmek bir davranış değişikliğidir; tasarım kararı gerekir.
- ~~**K1 LOC imzaya gömülü belgeyi görmüyor.**~~ Şema 4 K20 ile düzeltildi.
- **`examples/sample_reports/` şema 1'de ve v0.2.0'dan kalma.** v2.0.0'dan beri
  bayat, hiçbir test onlara bağlı değil; şema 3'le yeniden üretilmeli. Blok 5
  (dokümantasyon) işi.
- ~~**LOC tanımı uygulamayla çelişiyor.**~~ Şema 3 K1 ile karara bağlandı. `docs/04 §2.3` "gövde satır sayısı
  (boş/yorum hariç)" diyor; uygulama `def` satırından son satıra boş ve yorum
  dahil sayar. FINDINGS-1/2'nin LOC verisi uygulamanın tanımıyla toplandı.
  Hangi tarafın düzeltileceği tanım kararıdır (`schema_version`). Mevcut
  davranış `test_metric_edges.py`'de sabit.
- ~~**Metotsuz sınıfta LCOM4: doküman `null`, uygulama `0`.**~~ Şema 3 K2 ile düzeltildi. "Hesaplanamayan
  metrik `null`" invariant'ı dokümanın tarafında; ama `null`'a geçmek koku
  eşiklerinin ve delta mantığının `None` karşılaştırmasını gerektirir.
  Deney protokolü açısından `smells.py` kanıt alanlarına dokunmadan
  yapılabilir mi, önce o incelenmeli. Mevcut davranış testte sabit.
- ~~**Bazı sınıflar hiç ölçülmüyor.**~~ K15 ile ölçüldü ve karara bağlandı
  (raporlanmaz). Eski not: modül düzeyinde `if TYPE_CHECKING:` /
  `try: ... except ImportError:` altında tanımlı sınıflar ve iç içe sınıflar
  rapora girmez. Referans setinde 135 fonksiyon — küçük ama sessiz. Tanımda
  yazılı değil; ya tanıma yazılmalı ya kapsama alınmalı.
- ~~**Metrik değerleri `schema_version` artmadan değişti.**~~ CHANGELOG 2.1.0
  "Fixed" bölümünde yazıldı. (Ayrıca şema 3 zaten 2.0.0 raporlarıyla
  karşılaştırmayı reddediyor.) `verify`'ın farklı `rlens_version`'da uyarı
  vermesi FUTURE.md'de, uygulanmadı.
- **`match` ve `except*` CC farkları yalnızca sentetik testle doğrulandı.**
  Referans setinin tag'leri 3.8/3.9 destekliyor, iki deyim de sette yok.
  Blok 1b korpusu en az bir 3.10+ proje içermeli.
- **Betik tarzı ve modül düzeyi kod ölçülmüyor.** nanoGPT'nin mantığının %56'sı,
  httpie'nin %18'i hiçbir metriğe görünmüyor (corpus.md Bulgu 2).
  `docs/metrics.md`'de yazılı. Kapsam genişletmesi (modül düzeyi kod için bir birim) v2.2'nin
  "modül düzeyi kohezyon" ölçüsüyle birlikte düşünülmeli.
- **`god_class` LCOM4 kapısı büyük sınıfların üçte birini kaçırıyor** (K4:
  v2.2'ye kadar bilinçli olarak açık; K9: iki yoğunluk adayı reddedildi). Ortak
  yardımcı metodu olan sınıflarda çağrı kenarları LCOM4'ü 1-2'ye indiriyor;
  boyut koşulunu geçen 107 sınıfın 34'ü yalnızca bu yüzden elenir. Tanım
  kararı; sıradaki işte 2. madde. `docs/metrics.md`'de sınırlılık olarak yazılı.
- ~~**DCC: sınıfın kendi iç içe sınıfı referans sayılıyor**~~ Şema 3 K3 ile düzeltildi. (elle sayımda 2/154
  yanlış pozitif). `docs/04 §2.2` "farklı proje-içi sınıf" diyor; kendi iç
  içe sınıfının "farklı" olup olmadığı tanımda belirsiz. `node.name` gibi
  dışlamak doğal görünüyor ama tanım kararıdır (`schema_version`).
- **DCC: harici aynı ad yanlış pozitifi bilinçli olarak kalıyor** (2/154).
  Adın modülde yalnızca harici importa bağlandığı durumda saymamak bunu
  kapatır ama DCC'yi import çözücüsünün doğruluğuna bağlar; çözücü
  düzeltmesinden önce aynı kural örneklemde 11 doğru pozitifi düşürürdü.
  Blok 1b korpusu genişleyince yeniden tartılacak. Gerekçe: metric-accuracy §4.
- STRUCTURE.md'deki test sayıları (488, 1052) bayat; AGENTS.md "Before every
  commit" bloğundaki `# 488` de öyle. Blok 5'e bırakıldı.
- **`explain`, sertleştirmenin önüne alındı.** Bilinen bedeli: metriklerin
  gerçek Python kodunda nerede saptığı henüz ölçülmedi, sapan bir ölçümün
  üstüne yorum katmanı koymak hatayı görünmez yapar. Azaltma olarak şablon
  katmanı yalnızca raporda yazan sayıyı aktarır; "iyi/kötü/yüksek" gibi
  kalibrasyona dayalı sıfatlar sertleştirme Blok 1 bitmeden kullanılmaz
  (sertleştirme Blok 1, explain Blok 1 değil).
  Ayrıntı: `docs/v2.1-explain.md` §6.
- **Sertleştirme yayından sonraya kaldı.** `docs/v2-sertlestirme.md` v2.0.0'ı
  beş bloğun sonrasına koyuyordu; sıra bilerek değiştirildi. Sonucu: Blok 1'in
  "metrikler gerçek projelerde nerede sapıyor" tablosu olmadan çıkıyoruz,
  README'nin Limitations bölümü hâlâ yalnızca fikstüre dayanıyor. Bloklar
  v2.1'e taşındı; kabul kriterleri değişmedi.
- Katman çıkarımı v2.1'de (beyan + import-linter ile çıkıyoruz).
- ~~Terminal genişliğine bağımlı testler.~~ Çözüldü: çıktı `flat()` ile
  düzleniyor (`tests/test_cli.py` ve `tests/test_explain_cli.py`), proje yolunu
  basan bölüm karşılaştırmaya girmiyor. 60-200 sütun arasında doğrulandı.
  `tmp_path` dizin adına testin kendi adını koyduğu için `..._thresholds_...`
  adlı bir testin kendi adı yüzünden düştüğünü unutma.
- **`explain` iki koşu sonucu: LLM katmanı sentez üretmedi.**

  1\. koşu (7 tespit): hepsi tabloyu cümleye çevirdi, dördü talimatta birebir
  yasak sıfat kullandı, `DAM=0.0` "all attributes are private" diye **ters
  okundu** (0.0 hiçbiri private değil demek).

  Şema `findings` şekline geçirildi, talimata karşı örnek eklendi,
  derecelendirme `graded_terms` ile etiketlenir oldu, kesme kokulu sınıfları
  öncelemeye başladı, DAM sözlüğüne yön eklendi.

  2\. koşu (4 tespit): **4/4 yine derecelendirdi** ("high", "low", "moderate").
  `single_metric_count` 7→0 düştü ama bu bir kazanım değil, **oyunlandı**:
  model "iki özne" şartını, aynı sınıfın on kopyasını listeleyerek karşıladı.
  Cümleler hâlâ tablo + sıfat.

  İki sonuç ayrılmalı:
  - **Derecelendirme talimatı tutmuyor.** 11 tespitin 11'i sıfat kullandı.
    Girdi kalitesinden bağımsız, sağlam bir bulgu.
  - **Sentez ölçülemiyor.** Özne/metrik saymak sentezi ölçmez; şeklin kendisi
    oyunlanabilir. Mekanik bir sentez ölçüsü tasarlanamadı, bu da bir bulgu.

  Karar: Blok 2 (deterministik şablon). LLM katmanı, şablona üstünlüğünü
  gösteremedi.
- **Depoya `rlens.yaml` eklendi (dogfooding).** Araç kendi deposunda
  koşturulduğunda fikstürleri ve `experiments/*/cases/*/project/` altındaki
  deney kopyalarını ölçüyordu. O kopyalar git'e girmez ama diskte durur; 2.
  koşudaki sahte gruplamanın sebebi buydu. `include: ["src/"]` ile temiz tarama
  66 sınıf veriyor, üçünde koku var: `ImportGraph`, `GroqProvider`,
  `OllamaProvider`. Bunlar Blok 3'ün ilk gerçek dogfooding verisi.
- ~~CI matrisi hiç koşmadı.~~ v2.0.0'da koştu. ~~3.14 classifier'ı var ama
  matriste yok.~~ 2.1.0 hazırlığında matrise eklendi; ilk koşusu 2.1.0 push'u.
  Yerel testler 3.14.3'te koşuyor.
- **sdist 337 KB → 554 KB.** Artış sertleştirme sonuç JSON'larından
  (`experiments/hardening/results/`, en büyüğü `coverage.json` 141 KB). Testler
  bunları okumuyor; sdist'ten çıkarmak mümkün, ama belgeler onlara mutlak
  linkle değil göreli yolla atıf yapıyor. Karar verilmedi.
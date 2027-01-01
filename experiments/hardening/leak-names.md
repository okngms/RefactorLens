# `LV-LEAK` adı yanlış sınıfa ne sıklıkta bağlıyor?

Betik: `leak_names.py`; çıktı: `results/leak-names.json`; tanımlar, seçenekler ve katman
haritaları ölçümden önce betiğin docstring'ine yazıldı (2027-01-01). Ürün değişmedi;
kuralın değişip değişmeyeceği kullanıcının kararıdır.

## 1. Soru

`LV-LEAK`, public metot imzasındaki adı projedeki üst düzey sınıflarla yalnız ada göre
eşler. Aynı adda son okunan modül kazanır, import'a bakılmaz. Bu eşleşmenin ne kadarı
yanlış, ürün neyi kaçırıyor?

## 2. Sonuç

- **Katmandan bağımsız bakınca az:** 26 projede 8611 modüller arası eşleşmenin 488'i
  (%5,7) sahte. Eşleşme olan 19 projenin 8'inde en az bir sahte
  var; projelerin medyanı %0, en az 50 eşleşmesi olan 9 projede medyan %0,8.
- **Varsayılan katmanla bakınca projeye çok bağlı:** saleor'da 123 `LV-LEAK`'in 101'i
  (%82) sahte, mealie'de 18'in hiçbiri. redash ve netbox'ta hiç `LV-LEAK` yok. Sahtelerin
  tamamı tek projeden geliyor; "ihlallerin yüzde kaçı sahte" sorusuna genel bir yanıt
  buradan çıkmaz.
- **Ürün 1308 eşleşmeyi kaçırıyor:** 792'si tırnaklı annotation, 472'si aynı adlı
  başka sınıfı seçtiği için.

## 3. Yöntem

**Geçiş:** ürünün baktığı annotation'da bir adın başka modüldeki bir sınıfa bağlanması.
Katman haritası ne olursa olsun ihlal yalnız bunlardan doğar. Her geçiş, adın yazıldığı
yerde gerçekte neye bağlı olduğuna göre sınıflanır: eşleşen sınıfın kendisi (doğru),
kendi modülündeki sınıf, projedeki başka sınıf, proje dışı (üçüncü parti, stdlib,
builtin), sınıf olmayan bağlama ya da hiç bağlama yok, çözülemedi. Ortadaki dördü
sahtedir; çözülemeyen sahte sayılmaz ama oranın paydasındadır.

**Denetimler, hepsi tuttu:** geçişler, her modüle ayrı katman verilip hiçbir import'a izin
verilmeyen şemada ürünün `detect_interface_leaks` çıktısıyla her projede birebir aynı;
Bölüm 5'teki ihlaller `analyse_project`'in `LV-LEAK`'leriyle birebir aynı;
`examples/layered_project`'in tek sızıntısı doğru; iki koşunun çıktısı birebir aynı.

## 4. Katmandan bağımsız geçişler

Benzersiz: (kaynak modül, ad) çifti. Hiç geçişi olmayan 7 proje tabloda yok (requests,
attrs, awscli, netbox, redash, nanogpt, whisper).

| Proje | Geçiş | Doğru | Kendi | Başka sınıf | Proje dışı | Sınıf değil | Çözülemedi | Sahte % | Benzersiz | Sahte % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mypy | 4233 | 4198 | 5 | 24 | 6 | 0 | 0 | 0,8 | 1601 | 1,1 |
| saleor | 2265 | 1987 | 0 | 200 | 73 | 5 | 0 | 12,3 | 666 | 17,0 |
| pandas | 519 | 231 | 95 | 34 | 0 | 0 | 159 | 24,9 | 150 | 6,0 |
| mealie | 518 | 514 | 0 | 4 | 0 | 0 | 0 | 0,8 | 347 | 0,9 |
| sqlalchemy | 438 | 438 | 0 | 0 | 0 | 0 | 0 | 0,0 | 122 | 0,0 |
| healthchecks | 147 | 147 | 0 | 0 | 0 | 0 | 0 | 0,0 | 84 | 0,0 |
| rich | 106 | 106 | 0 | 0 | 0 | 0 | 0 | 0,0 | 38 | 0,0 |
| httpx | 90 | 90 | 0 | 0 | 0 | 0 | 0 | 0,0 | 23 | 0,0 |
| fastapi | 64 | 41 | 0 | 0 | 23 | 0 | 0 | 35,9 | 8 | 25,0 |
| flask | 48 | 46 | 0 | 0 | 2 | 0 | 0 | 4,2 | 19 | 5,3 |
| detectron2 | 48 | 48 | 0 | 0 | 0 | 0 | 0 | 0,0 | 24 | 0,0 |
| black | 44 | 44 | 0 | 0 | 0 | 0 | 0 | 0,0 | 3 | 0,0 |
| click | 27 | 14 | 0 | 0 | 13 | 0 | 0 | 48,1 | 9 | 55,6 |
| httpie | 27 | 23 | 0 | 0 | 4 | 0 | 0 | 14,8 | 16 | 12,5 |
| yt-dlp | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0,0 | 15 | 0,0 |
| pydantic | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0,0 | 6 | 0,0 |
| pipx | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0,0 | 7 | 0,0 |
| segment-anything | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0,0 | 1 | 0,0 |
| yolov5 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0,0 | 1 | 0,0 |
| **Toplam** | 8611 | 7964 | 100 | 262 | 121 | 5 | 159 | 5,7 | 3140 | 4,9 |

Çözülemeyen 159 geçişin hepsi pandas'ta ve tek nedenden: korpus yalnız `pandas/core`'u
tarıyor, ad `from pandas import Series` gibi taranmayan bir modülden geliyor. Deponun
tamamı taransa bu neden kalkar; başka çözülemeyen çıkmadı.

**Ürünün kaçırdıkları** (ad başka modüldeki bir proje sınıfına çıkıyor, ürün bağlamıyor):

| Neden | Geçiş | Benzersiz |
|---|---:|---:|
| Tırnaklı annotation (`-> "Repo"`, `list["Repo"]`) | 792 | 279 |
| Aynı adlı başka sınıfı seçti | 472 | 133 |
| Takma ad (`import Repo as R`, `R = Repo`) | 42 | 13 |
| `*args` / `**kwargs` annotation'ı | 2 | 2 |
| Sınıf `if`/`try` altında | 0 | 0 |
| **Toplam** | 1308 | 425 |

Tırnaklıların 664'ü saleor'da, 54'ü click'te, 48'i netbox'ta, 24'ü rich'te, 2'si mypy'de.

**Tipik sahteler** (proje, dosya:satır tarama köküne göre):

| Yer | Ad | Ürünün seçtiği | Gerçekte |
|---|---|---|---|
| saleor `discount/models.py:144` | `Channel` | `graphql.channel.types` | `channel.models` |
| saleor `plugins/manager.py:262` | `TaxedMoney` | `graphql.core.types.money` | `prices` paketi |
| fastapi `routing.py:571` | `Response` | `openapi.models` | `starlette.responses` |
| click `core.py:1731` | `Tuple` (`t.Tuple`) | `types` | `typing` |
| pandas `frame.py:1654` | `DataFrame` | `interchange.dataframe_protocol` | dosyanın kendi sınıfı |

## 5. Varsayılan katmanlarla

Korpustaki projeler katman beyan etmiyor. **Haritalar bizim varsayımımızdır, projelerin
beyanı değildir;** yalnız dizin adlarına bakılarak ve sonuç görülmeden yazıldı, sonra
değiştirilmedi. Şema ürünün varsayılanı. healthchecks alınmadı: `hc/api` modelleri ve
görünümleri aynı dizinde tutuyor. Son iki satır kendi beyanlarıyla ölçüldü.

| Proje | Katmanlı modül | `LV-LEAK` | Doğru | Sahte | Benzersiz | Sahte | Kaçan ihlal |
|---|---:|---:|---:|---:|---:|---:|---:|
| redash | 137/167 | 0 | 0 | 0 | 0 | 0 | 0 |
| mealie | 343/395 | 18 | 18 | 0 | 15 | 0 | 0 |
| saleor | 1020/1164 | 123 | 22 | 101 | 38 | 31 | 13 |
| netbox | 493/777 | 0 | 0 | 0 | 0 | 0 | 0 |
| examples/layered_project | 8/10 | 1 | 1 | 0 | 1 | 0 | 0 |
| this repository | 54/81 | 0 | 0 | 0 | 0 | 0 | 0 |

"Doğru", adın doğru sınıfa bağlandığı demektir; o bağımlılığın projede gerçekten bir
tasarım sorunu olduğu anlamına gelmez, çünkü harita varsayımdır. saleor'da sahtelerin
49'u aynı adlı başka sınıf, 47'si proje dışı, 5'i sınıf olmayan bir ad. Kaçan 13'ün 9'u
tırnaklı, 4'ü yanlış sınıf.

## 6. Kural seçenekleri

Üç blok: bütün geçişler, saleor ve mealie'nin varsayılan katmanlı ihlalleri. "Eklenen",
bugün kaçan ama o kuralla görülendir.

| Seçenek | Geçiş | Doğru | Sahte | Çözülemeyen | Eklenen | saleor | Doğru | Sahte | Eklenen | mealie |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: bugünkü, yalnız ada göre | 8611 | 7964 | 488 | 159 | 0 | 123 | 22 | 101 | 0 | 18 |
| B: import'la çöz, çözülemeyeni atla | 8478 | 7964 | 0 | 0 | 514 | 26 | 22 | 0 | 4 | 18 |
| B: import'la çöz, çözülemeyende bugünkü eşleşme kalsın | 8637 | 7964 | 0 | 159 | 514 | 26 | 22 | 0 | 4 | 18 |
| C: B (atlayan) + tırnaklı adları da oku | 9270 | 7964 | 0 | 0 | 1306 | 35 | 22 | 0 | 13 | 18 |
| D: A, ama kaynak modül hedef modülü import ediyorsa | 7970 | 7788 | 178 | 4 | 0 | 6 | 6 | 0 | 0 | 17 |

B ve C'de sahte 0, ölçümün tanımı gereğidir (aynı çözümleyici); kanıtı §7'deki el
etiketidir. Seçenekler arasında karar verilmedi. Bilinmesi gerekenler:

- **B** sahteleri kaldırır, yanlış sınıfı seçtiği için kaçanları da bulur. Ad çözümü
  ürüne girmeli; betikteki sınama amaçlıdır, olduğu gibi taşınmamalı.
- **B ve C** yeni ihlal de ekler (saleor'da 4 ve 13): bugün temiz çıkan bir projede CI
  kapısı düşebilir.
- **D** ucuzdur ama iki yönde de eksik: 178 sahte kalır, 176 doğru eşleşme kaybolur
  (saleor'un 22 doğru ihlalinden 16'sı). Kaybolanlarda kaynak modülün, sınıfın tanımlı
  olduğu modüle import kenarı yok (ör. `__init__` üzerinden yeniden dışa verme).

**Çözülemeyen adda ne yapılsın** (karar verilmedi):

1. *Atla.* Ürünün "yanlış kenar, olmayan kenardan kötüdür" ilkesiyle uyumlu. Elle
   etiketlenen 16 çözülemeyenin 12'si aslında doğru eşleşmeydi; bunlar kaçardı.
2. *Bugünkü ad eşleşmesi kalsın.* Aynı 16'nın 4'ü sahte olurdu.
3. *Atla ve sayısını not olarak yaz* (annotation'sız sınıflardaki gibi).

Varsayılan katmanlı projelerde çözülemeyen hiç çıkmadı; seçim orada sonucu değiştirmezdi.

## 7. El etiketi

Kör örnek: etiketlenen dosyada sınıflandırıcının kararı yazmaz
(`leak-names-sample.json`, `leak-names-verdicts.json`). Etiketleri betiği yazan yapay zekâ
ajanı kaynak koda bakarak verdi; bağımsız ikinci bir etiketleyen yok.

| Tur | Örnek | Karar verilen | Uyan | Çözülemedi denen |
|---|---:|---:|---:|---:|
| 1 (tohum 20270101), düzeltmeden önce | 64 | 64 | 63 | 0 |
| 1, düzeltmeden sonra | 64 | 63 | 63 | 1 |
| 2 (tohum 20270102, yeni örnek) | 94 | 79 | 79 | 15 |

**İlk turdaki uyuşmazlık sınıflandırıcının hatasıydı** ve düzeltildi: pandas'ta `from
pandas import Series` "proje dışı" sayılıyordu, oysa taranmayan `pandas/__init__.py`
taranan sınıfı yeniden dışa veriyor. Böyle adlar artık "çözülemedi". Düzeltme 196 sahteyi
azalttı (684'ten 488'e): 159'u çözülemedi, 37'si doğru oldu. 2. tur düzeltmeden sonra,
ilk örnekte olmayan geçişlerden çekildi.

## 8. Sınırlılıklar

- Bölüm 5'in sahte oranı tek projeye (saleor) dayanıyor ve haritalar varsayım.
- Toplam geçişin yarısı mypy'den (4233); bu yüzden medyan ve proje satırları da verildi.
- Çözümleyici en iyi çabadır: `globals()`, `setattr`, `.pyi` dosyaları, kalıtılan iç içe
  sınıflar ve `Union` gibi bileşik takma tiplerin içi izlenmez. Kaçan sayısı bu yüzden
  alt sınırdır.
- El etiketi, sınıflandırıcının "kaçtı" dediğinin gerçekten kaçtığını doğrular;
  ikisinin birden kaçırdığını göstermez. Kaçan satırlarda etiketleyen "kaçtı" iddiasını
  görür; o satırlar kör değildir.
- Yalnız sınıf metotlarının imzası ölçüldü, ürün gibi; modül düzeyi fonksiyonlar değil.
- El etiketinde "kendi modülü" ve "sınıf değil" tabakaları küçük (5 ve 3): benzersiz
  örnekleri bu kadar, hepsi 1. turda etiketlendi.

# `hotspots` korpusta (Faz D, parça 3)

Betik: `hotspots_corpus.py`. Tanım: `docs/v2-tanim-kararlari.md` K26. Sorular ve yöntem
(§1-2) betikten ve sonuçtan önce yazıldı (2026-12-31).

**Bu ölçüm sıralamanın yararını göstermez.** İlk sıradaki dosyaların gerçekten önce ele
alınması gereken dosyalar olup olmadığına bakmaz. Yalnız komutun gerçek geçmişlerde
çalışıp çalışmadığını, sayının ikinci bir hesapla uyuşup uyuşmadığını ve ilk 10'un nelere
duyarlı olduğunu ölçer. Tanım, pencere ve ürün davranışı bu ölçümle değişmez.

## 1. Sorular

1. **Sağlamlık:** 26 projede çökme, yersiz ya da eksik uyarı, `null` ya da negatif değer
   var mı? Komut ve içindeki git payı ne kadar sürüyor?
2. **Sayım doğruluğu:** dosya başına değişiklik sayısı `git log --follow --no-merges` ile
   aynı mı? Fark varsa nedeni ne?
3. **Geçmiş sıralamaya ne katıyor:** ilk 10, yalnız `total_complexity`'ye ve yalnız
   değişiklik sayısına göre kurulan ilk 10'la kaç dosyada ortak? Kaç dosya dormant? İlk
   10'un ne kadarı test dosyası?
4. **Pencere:** 365 günün ilk 10'u, 180 ve 730 gününkiyle kaç dosyada ortak?
5. **Toplu değişiklikler:** çok sayıda dosyaya dokunan commit'ler sayılmazsa ilk 10 ne
   kadar değişiyor?

## 2. Yöntem

- **Girdi:** `corpus.txt`'teki 26 projenin sabit commit'leri ve `.cache/_history`'deki
  geçmişleri. O klonlara yazılmaz: `.cache/_hotspots/trees/<ad>` altında nesneleri
  paylaşan ayrı bir depo kurulur (toplam 638 MB, git dışı, silinebilir). Geçmişler sığ
  indirilmişti (sabit commit'ten 760 gün öncesine kadar). Geçmişi pencereye yetmeyen proje tabloda işaretlenir.
- **Kapsam deponun köküdür,** varsayılan ayarla (`rlens hotspots .`); projeye özel dışlama
  yok. `corpus.txt`'teki kapsam ve dışlamalar kullanılmaz, bu yüzden dosya sayıları öteki
  korpus ölçümlerinden farklıdır.
- **Git ayarları** kullanıcı ve sistem ayarlarından yalıtılır.
- **Yersiz ya da eksik uyarı:** sığ klon uyarısı, sınır commit'inin pencerede olup
  olmadığıyla; kısmi klon uyarısı hiç çıkmamasıyla; taşıma sınırı uyarısı, birebir
  taşımalardan sonra kalan eklenen × silinen `.py` dosyası çarpımıyla (1000²) karşılaştırılır.
- **Sayım:** taranan **her** dosya için, 365 günlük pencerede, commit **kümeleri**
  karşılaştırılır; yalnız sayılar değil. `--follow` da gerçek değildir, ikinci bir
  hesaptır: kopyayı da izler, paralel dallarda tek ad taşır. Farklar kuralla sınıflanır:

  | Sınıf | Ne zaman |
  |---|---|
  | `copy` | `--follow` kaynağı yerinde duran bir dosyaya geçti (kopya ya da bölünme) |
  | `split_rename` | kaynak silindi, ürün onu aynı commit'teki başka bir yeni dosyayla eşledi |
  | `other_source` | iki yol aynı dosya için farklı kaynak seçti |
  | `non_python_source` | kaynak `.py` değil |
  | `name_reused` | yol, içindeki dosya başka ada taşındıktan sonra yeniden kullanıldı |
  | `parallel_branch` | değişiklik, taşımaya paralel bir dalda ve öteki adla yapıldı |
  | `unexplained` | hiçbiri; ürün hatası adayı, elle bakılır |

- **Ortak dosya sayısı:** karmaşıklıkta ve değişiklik sayısında 10. sırada eşitlik
  olabilir. Eşitlik keyfi bozulmaz; mümkün olan en az ve en çok ortak sayı yazılır.
- **Test dosyası:** `test` ya da `tests` dizinindeki, ya da adı `test_*.py`, `*_test.py`,
  `tests.py`, `conftest.py` olan dosya. Varsayılan tarama yalnız `tests/` dizinini dışlar.
- **Toplu commit:** taranan dosyaların %10'undan, %25'inden, %50'sinden **çoğunu**
  değiştiren commit. Üç kesim de gösterilir, biri seçilmez. Dosya sayısına alt sınır yok;
  küçük projede birkaç dosyalık commit de "toplu" çıkar, bu yüzden özet ayrıca en az 100
  dosyalı projeler için verilir. Commit yalnız sayıdan düşülür, içindeki taşımalar izlenir.
- **Süre** ayrı dosyadadır ve tekrar üretilemez: komut bir kez, projeler sırayla; git payı
  `read_history`'nin üç koşusunun en uzunu.

**Sonuç görüldükten sonra yönteme eklenenler** (sorular aynı kaldı):

- Python'un taranan koda verdiği uyarılar ayrı sayılıyor. İlk koşuda httpie'de rlens'in
  uyarılarına karıştılar (§3).
- `--follow` sayısıyla kurulan ilk 10'la ortak dosya sayısı eklendi: farkların sıralamaya
  etkisi görünsün diye.
- `nanogpt`'nin sığ klon dosyasında inmemiş bir commit yazılı; beklenen uyarı yalnız
  HEAD'den erişilen sınır commit'leriyle hesaplanıyor.
- İlk metin, dosya sayılarının K26'daki pandas ve netbox satırlarından farklı olacağını
  söylüyordu. Yanlıştı, çıkarıldı: ikisinin dosya, commit ve dormant sayıları K26 ile aynı.

## 3. Sonuç

Tam tablolar: `results/hotspots-corpus-tables.md`. Ham sonuç: `results/hotspots-corpus.json`
(ikinci koşuda aynı çıktı; `--follow` izleri o koşuda ara sonuçtan okundu). Git 2.41, Windows 11, Python 3.14.

### 3.1 Sağlamlık

- **26 projenin hepsinde komut 0 ile bitti.** `null`, negatif ya da tutarsız değer yok;
  atlanan dosya yok. 7664 dosya tarandı: 3923'ü sıralandı, 2239'u dormant.
- **rlens'in uyarıları** üç pencerede de beklenenle aynı. 365 ve 180 günde uyarı yok. 730
  günde beş projede sığ klon uyarısı çıktı (rich, httpie, netbox, nanogpt, whisper);
  beşinde de sınır commit'i pencerenin içinde.
- **Yersiz uyarı bulundu, rlens'in değil Python'un:** httpie'de taranan bir dosyadaki
  `"\["` gibi kaçışlar için Python'un 5 `SyntaxWarning`'i kullanıcının ekranına (stderr)
  düşüyor. JSON çıktısı bozulmuyor. `scan` ve `arch` de aynısını yapıyor; hata
  `hotspots`'un değil, ortak dosya okumanın (`analysis/parser.py::parse_file`).
  Bu ölçümde düzeltilmemişti; 3.2.0'da düzeltildi, kayıtlı sonuçlar eski davranışındır.
- **Süre:** bütün komut 1,2-9,0 sn (en uzunu sqlalchemy), git payı 0,27-0,96 sn (awscli).

### 3.2 Sayım doğruluğu

7664 dosyanın 7608'inde ürün ve `--follow` **aynı commit'leri** saydı. 56 dosya farklı:

- **55'i `copy`:** `--follow`, kaynağı yerinde duran bir dosyanın geçmişine geçti. Ürün
  kopyayı izlemez; K26'da yazılı.
- **1'i `other_source`:** netbox `netbox/netbox/ui/__init__.py`. Dosya boş ve aynı commit'te
  iki boş dosya taşınmış; iki yol farklı kaynağı seçti. İkisi de 2 değişiklik sayıyor.
- **Açıklanamayan yok.** Paralel dal, adın yeniden kullanımı ve `.py` olmayan kaynak
  sınıflarına düşen dosya da yok.

Farklı dosyaların hiçbiri ürünün ilk 10'unda değil. `--follow` sayılarıyla sıralansaydı 25
projede ilk 10 aynı kalırdı; **yolov5'te 2 dosya değişirdi.** Orada `segment/train.py` ve
`segment/val.py` ilk 10'a girerdi. `--follow` ikisini kopya sayıyor: ürün 10 ve 7, `--follow`
85 ve 58 değişiklik buluyor.

İki hesabın uyuşması kanıt değildir: ikisi de git'in benzerlik kuralına dayanır, aynı yerde
aynı hatayı yapabilirler. Taramanın dışladığı dosyalar (`tests/`, `migrations/`)
karşılaştırılmadı.

### 3.3 Geçmiş sıralamaya ne katıyor

İlk 10'u dolu 22 projede (nanogpt, httpie, whisper ve segment-anything'de pencerede 10'dan
az dosya değişmiş):

| İlk 10'da ortak dosya | Ortanca | En az | En çok |
|---|---:|---:|---:|
| Yalnız karmaşıklığa göre ilk 10'la | 8 | 4 | 9-10 |
| Yalnız değişiklik sayısına göre ilk 10'la | 7-8 | 4-5 | 9 |

Aralık, 10. sıradaki eşitlikten gelir. Yani geçmiş, karmaşıklık listesinin ilk 10'unda tipik
olarak 2 dosyayı değiştiriyor; redash'te 6, pydantic, sqlalchemy ve pandas'ta 5. Değişen
dosyaların daha iyi seçim olduğu ölçülmedi.

- **Dormant:** taranan dosyaların %29'u (2239 / 7664). Projeler arası fark büyük: requests,
  httpx ve detectron2'de 0, yt-dlp'de 665.
- **Test dosyası:** ilk 10'lardaki 220 dosyanın 2'si, ikisi de sqlalchemy'de
  (`test/orm/declarative/`). Orada taranan 688 dosyanın 366'sı test: testler `test/`
  dizininde, varsayılan tarama yalnız `tests/`'i dışlıyor.

### 3.4 Pencere

| 365 günle ortak dosya | Proje | Ortanca | En az | En çok |
|---|---:|---:|---:|---:|
| 180 gün | 22 | 8,5 | 4 (pandas) | 10 |
| 730 gün (geçmişi yetenler) | 20 | 9 | 6 (redash) | 10 |

İlk sıradaki dosya 180 günde 22 projenin 19'unda, 730 günde 20'sinin 20'sinde aynı. Tipik
projede pencere az değiştiriyor, ama tek tek projelerde 180 gün 6 dosyaya kadar
değiştirebiliyor. `docs/03` §2.2.1'deki dört projelik denemenin 9-10 ortak dosyası (6 ay)
korpusa genellenmez. pandas'ın neden ayrıştığı incelenmedi.

### 3.5 Toplu değişiklikler

| Çıkarılan commit | 22 proje: ortanca / en az / 10'da 10 | En az 100 dosyalı 14 proje |
|---|---|---|
| Dosyaların %10'undan çoğu | 10 / 6 / 12 proje | 10 / 8 / 11 proje |
| Dosyaların %25'inden çoğu | 10 / 8 / 16 proje | 10 / 9 / 13 proje |
| Dosyaların %50'sinden çoğu | 10 / 9 / 19 proje | 10 / 9 / 13 proje |

İlk sıra hiçbir kesimde ve projede değişmedi. En büyük etki küçük projelerde: requests'te
(21 dosya) %10 kesimi 3 commit çıkarıyor ve ilk 10'un 4 dosyası değişiyor; orada bu kesim 3
dosyaya dokunan commit'i bile "toplu" sayar. Toplu commit'lerin **dormant** listesine etkisi
ölçülmedi: bütün dosyalara dokunan tek bir commit listeyi boşaltır.

## 4. Açık sorular

Karar değildir; hiçbiri uygulanmadı.

1. (Kapandı: gösterilmiyor, 3.2.0'da düzeltildi.) Python'un `SyntaxWarning`'leri kullanıcıya
   gösterilmeli mi? Yeniden üretme: git deposunda
   içeriği `X = "\["` olan bir `a.py`; `rlens hotspots .`, `scan .` ya da `arch .`.
2. Varsayılan tarama `test/` dizinini de dışlamalı mı? Yalnız `hotspots`'u değil bütün
   komutları etkiler.
3. Kopyalanarak açılan dosya kaynağın geçmişini almalı mı? 26 projenin birinde ilk 10'u
   değiştiriyor.
4. Toplu commit'ler dormant listesini ne kadar gizliyor?

## 5. Sınırlar

- Korpus 26 açık kaynak projedir; birleştirme alışkanlığı farklı kapalı ekipler yok.
- Commit'ler sabit ve çalışma ağacı temizdi. Kısmi klon ve taşıma sınırı bu korpusta hiç
  ortaya çıkmadı; onları `tests/test_hotspots.py` sınar.
- Toplu commit'te yalnız bugün taranan dosyalar sayılır; silinmiş ya da dışlanmış dosyalara
  dokunan commit "toplu" çıkmayabilir.

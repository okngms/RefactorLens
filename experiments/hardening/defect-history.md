# Hata geçmişiyle doğrulama — ön kayıt

**Kullanıcı onayı: 2026-12-22**, §2'deki üç düzeltmeyle (Revert, tam sözcük
eşleşmesi, daraltılmış dışlama listesi). Düzeltmeler ölçümden önce yazıldı.

Yol haritası A7. **Bu belge ölçümden önce yazıldı** (2026-12-20) ve sonuçlar
görüldükten sonra değiştirilmez. Sonuçlar "Ölçüm" bölümüne, sapmalar "Sapmalar"
bölümüne eklenir.

**Yazılırken ne biliniyordu.** Korpus projelerinin sabitlenmiş commit'teki
metrikleri (önceki ölçümlerden) ve o commit'lerin tarihleri. Hiçbir projenin
commit geçmişi indirilmedi: yerel kopyalar tek commit'lik (`--depth 1`). Yani
hangi dosyanın hata düzeltmesi aldığına dair hiçbir veri görülmedi.

## 1. Soru

Bir dosyanın bugünkü metriği, o dosyanın sonraki 12 ayda hata düzeltmesi alıp
almayacağı hakkında **dosya boyutunun söylediğinden fazlasını** söylüyor mu?

Boyut koşulu sorunun kendisidir. Büyük dosya hem daha çok hata alır hem de
hemen her metrikte yüksek çıkar; boyutu ayırmadan bulunan bir ilişki "uzun
dosyada çok hata olur" demekten öteye geçmeyebilir (El Emam ve ark. 2001).

Üç doğrulayıcı soru vardır; karar yalnızca bunlardan çıkar:

| # | Soru | Neyi belirler |
|---|---|---|
| S1 | LCOM4 boyuttan fazlasını söylüyor mu? | LCOM4'ün yeri (eşikli uyarı olarak kalması) |
| S2 | `god_class` alan dosyalar, aynı boydaki etiketsiz dosyalardan daha çok hata düzeltmesi alıyor mu? Kapının LCOM4 koşulu buna bir şey katıyor mu? | A8 |
| S3 | `total_complexity` boyuttan fazlasını söylüyor mu? | K23'ün açık bıraktığı eşik sorusu; Faz D ekseninin gerekçesi |

Diğer bütün metrikler **keşif amaçlıdır**: aynı tabloda raporlanır, tek başına
karar gerekçesi olmaz.

## 2. Veri

**Projeler.** `corpus.txt`'teki 26 proje; kapsam dizini ve dışlamalar aynı.
Proje eklenmez, sonuca bakılarak çıkarılmaz.

**Zaman.**
- `E` = `corpus.txt`'te sabitlenmiş commit.
- `T0` = `E`'nin ilk ebeveyn (`--first-parent`) zincirinde, commit tarihi
  `E`'den en az 365 gün önce olan en yeni commit.
- Pencere = `E`'den erişilen, `T0`'dan erişilmeyen, birleştirme (merge) olmayan
  commit'ler (`git log --no-merges T0..E`).

Metrikler `T0`'da, bugünkü `rlens` ile (şema 4) ölçülür. Pencere metriklerden
sonradır; sonuç geriye sızamaz.

**Hazırlık.** Geçmiş `git fetch --shallow-since` ile `E`'den 25 ay öncesine
kadar, ayrı bir dizine (`.cache/_history/`, git dışı) indirilir; korpusun var olan
kopyalarına dokunulmaz. 25 ay: 12 ay pencere + §4'teki keşif değişkeni için 12
ay + pay. Boyutu indirmeden bilinmiyor; toplam 10 GB'ı geçerse durulur ve
kullanıcıya sorulur.

**Birim.** `T0`'da kapsamda olan, ayrıştırılabilen ve en az bir kod satırı
taşıyan `.py` dosyası. Pencerede yeniden adlandırılan dosya izlenir
(`git -M`); silinen dosya, silinene kadar aldığı düzeltmelerle kalır; pencerede
doğan dosya sayılmaz.

**Boyut.** Dosyada en az bir kod token'ı taşıyan satır sayısı, docstring'ler
hariç (K1 kuralının dosyaya uygulanması).

### Hata düzeltme commit'i

Yalnızca commit mesajının **ilk satırına** bakılır, büyük/küçük harf ayrımı yok.
Sözcükler **tam sözcük** olarak eşleşir: `prefix` ya da `debugger` içindeki
`fix` ve `bug` sayılmaz. Conventional commit önekleri (`fix:`,
`fix(scope):`, `fix!:`) sözcük sayılır.

0. İlk satır `Revert` ile başlamaz (kullanıcı düzeltmesi, 2026-12-22).
1. Şu sözcüklerden biri geçer: `fix`, `fixes`, `fixed`, `fixing`, `bug`, `bugs`,
   `bugfix`, `bugfixes`, `hotfix`, `regression`, `crash`, `crashes`, `crashed`.
2. Şunlardan hiçbiri geçmez: `typo(s)`, `spelling`, `grammar`, `whitespace`,
   `lint`, `linting`, `flake8`, `pylint`, `isort`, `type hint(s)`,
   `type annotation(s)`.
3. Kapsamda 20'den fazla `.py` dosyası değiştirmez (toplu düzenleme).

Taslaktaki dışlama listesinde `test(s)`, `doc(s)`, `docstring(s)`,
`documentation`, `readme`, `changelog` ve `ci` de vardı; kullanıcı düzeltmesiyle
çıkarıldı (2026-12-22). Bu sözcüklerin dışarıda bırakacağı belge ve test
değişikliklerini aşağıdaki kod değişikliği şartı zaten saymıyor. Listede
kalsalardı, düzeltmeyle birlikte test ya da changelog satırı ekleyen commit'ler
kaybolurdu.

Bir dosya, böyle bir commit'te **kodu değiştiyse** düzeltme almış sayılır:
docstring'leri çıkarılmış `ast`'ı commit'ten önce ve sonra farklı olmalıdır.
Yorum, biçim ve belge değişikliği sayılmaz.

`issue`, `error`, `problem` gibi sözcükler bilerek yok: hata düzeltmesi olmayan
işlerde de geçerler. Bedeli, "Ensure ..." diye yazılan düzeltmelerin kaçmasıdır.

**Sonuç değişkeni.** Dosya pencerede en az bir düzeltme aldı mı (evet/hayır).
Düzeltme sayısı yalnızca duyarlılık denetiminde kullanılır; tek bir hatanın kaç
commit'e bölündüğü projenin alışkanlığıdır.

### Etiketin sınanması (metriklerle birleştirmeden önce)

- **Kesinlik.** Uygun projelerin (§3) her birinden, kural 0–3'ü geçen ve
  kapsamda kod değiştiren commit'lerden `sha256(proje + commit)` sırasıyla ilk
  8'i. Mesajı ve farkı okunur: *yanlış bir davranışı düzeltiyor mu?* (evet /
  hayır / belirsiz; belirsiz hayır sayılır). Örneklem ve tek tek gerekçeler
  depoya yazılır.
- **Kapı:** evet oranı **≥ %80** değilse ölçüme geçilmez. Kural bir kez,
  yalnızca bu okumaya dayanarak düzeltilir, "Sapmalar"a yazılır ve yeni bir
  örneklemle (sıradaki 8'er commit) sınanır. İkincisi de geçmezse ölçüm yapılmaz
  ve A7 "bu veriyle yanıtlanamadı" diye kapanır.
- **Kaçırma.** Aynı projelerden kuralı geçmeyen, kapsamda kod değiştiren 4'er
  commit; kaçının hata düzeltmesi olduğu raporlanır. Kapı değildir.

Okuyan Claude'dur, insan değil; bağımsız ikinci okuyucu yok.

## 3. Uygunluk

Proje, `T0`'da kapsam dizini varsa, en az **30** birimi varsa ve bunların en az
**10**'u düzeltme almış, en az **10**'u almamışsa girer. Giremeyenler nedeniyle
listelenir. Uygun proje **8'in altındaysa** hiçbir soru yanıtlanmaz, sonuç
"belirsiz"dir.

Küçük projeler (requests, nanoGPT, whisper gibi; sabitlenmiş commit'te 18, 15 ve
14 modül) bu sınırla büyük olasılıkla düşer.

## 4. Metrikler

Metrik fonksiyon, sınıf ya da modül düzeyindedir; sonuç dosya düzeyinde. Dosyaya
**en yüksek değer** taşınır: uyarı da tek bir birimin eşiği aşmasıyla çıkar.
Toplam ve ortalama kullanılmaz; toplam boyutun başka bir adıdır.

| Küme | Metrik |
|---|---|
| Doğrulayıcı | en yüksek LCOM4 (S1); `god_class` (S2); `total_complexity` (S3) |
| Keşif: fonksiyon | en yüksek CC, `cyclomatic_complexity_with_nested`, NESTING, PARAMS, fonksiyon LOC |
| Keşif: sınıf | en yüksek WMC, NOM, DCC |
| Keşif: modül | Ca, Ce, `function_count`, `class_count` |
| Keşif: koku | `long_method`, `too_many_params`, `feature_envy_candidate`; dosyadaki toplam bulgu sayısı |
| Keşif: süreç | `T0`'dan önceki 12 ayda dosyayı değiştiren commit sayısı; bunun `total_complexity` ile çarpımı (Faz D'nin hotspot fikri) |

Değeri `null` olan dosya (ör. sınıfsız dosyada LCOM4) o metriğin
karşılaştırmasına girmez; kaç dosyanın girdiği yazılır. `null` sıfır sayılmaz.

## 5. Yöntem ve boyut kontrolü

**Ana ölçü: boyut eşlemeli uyum, `C`.** Aynı projeden, biri düzeltme almış
diğeri almamış iki dosya seçilir. Yalnızca boyutları birbirine yakın çiftler
kalır: büyük olan küçüğün en fazla **1,25 katı**. `C`, bu çiftlerin kaçında
düzeltme alan dosyanın metriğinin daha yüksek olduğudur; eşitlik yarım sayılır.

- `C = 0,5`: metrik, aynı boydaki iki dosyayı ayırmıyor.
- `C = 0,55`: yüz çiftin 55'inde doğru olanı gösteriyor.

`C` proje başına hesaplanır. Bir metrikte proje, en az **100** uygun çifti ve bu
çiftlerde en az **10** farklı düzeltme almış dosyası varsa sayılır. Sonuç,
projelerin eşit ağırlıklı ortalaması ve %95 güven aralığıdır (proje değerleri
üzerinden t aralığı). Böylece yt-dlp'nin bin dosyası sonucu tek başına
belirleyemez. Metrik 8'den az projede hesaplanabiliyorsa sonucu "belirsiz"dir.

**İkinci yöntem (denetim).** Proje başına lojistik regresyon: düzeltme aldı mı ~
log(boyut) + log(1 + metrik), değişkenler standartlaştırılmış. Yalnızca metriğin
katsayısının projeler ortalamasındaki **işaretine** bakılır. İşaret ana ölçüyle
çelişirse sonuç "belirsiz"dir. Yakınsamayan proje bu denetimden çıkar, sayısı
yazılır.

**`god_class` (S2).** Etiket ikilidir ve seyrektir; `C` çoğunlukla eşitlik
üretirdi. Onun yerine etiketli her dosya, aynı projede boyutu 1,25 kat içinde
olan etiketsiz dosyalarla karşılaştırılır:
`RF` = etiketli dosyanın sonucu − eşlenenlerin ortalama sonucu; bütün etiketli
dosyalarda ortalaması. Güven aralığı projeleri yeniden örnekleyerek (10 000
tekrar, sabit tohum). İki küme ayrı hesaplanır:

- **G1:** `god_class` etiketli sınıfı olan dosyalar.
- **G2:** boyut koşulunu (NOM ≥ 20 ∧ WMC ≥ 50) geçen ama yalnızca LCOM4 < 3
  olduğu için etiket almayan sınıfı bulunan, `god_class`'ı olmayan dosyalar.

İkisinin eşleri de ne G1'de ne G2'de olan dosyalardır. Küme, en az **5**
projeden en az **20** eşlenmiş dosya içermiyorsa "belirsiz"dir. Eşi bulunamayan
dosyaların sayısı yazılır; en büyük dosyalarda bu beklenir.

**Ölçümün kendisini sınayan üç denetim.** Biri tutmazsa sonuç yorumlanmaz:

1. **Sinyal var mı:** boyutun tek başına (eşlemesiz) AUC'si, projeler
   ortalamasında ≥ **0,60**. Boyutun hatayla ilişkisi bilinen bir bulgudur;
   görünmüyorsa etiket çalışmıyordur.
2. **Boyut gerçekten kontrol edildi mi:** boyutun kendi `C`'si ≤ **0,53**.
   Aşarsa sınır 1,25'ten 1,10'a indirilir ve bütün metrikler onunla hesaplanır;
   yine aşarsa sonuç "belirsiz"dir.
3. **Yöntem yansız mı:** rastgele sayıdan oluşan sahte bir metrikte `C`'nin
   aralığı 0,5'i içerir (sabit tohum, bir kez çekilir).

**Duyarlılık (karar vermez, raporlanır):** 6 aylık pencere; sınır 1,10 ve 1,50;
20 dosya sınırı olmadan; düzeltme sayısıyla sıra korelasyonu. Doğrulayıcı bir
sonucun yönü bunlardan birinde dönerse sonucun yanında yazılır. Eşlemesiz AUC'ler
de yazılır: boyut kontrolünün neyi değiştirdiği görünsün.

## 6. Karar kuralı

**LCOM4 ve `total_complexity`:**

| Sonuç | Koşul |
|---|---|
| **Var** | ortalama `C` ≥ 0,55 **ve** aralığın alt ucu > 0,50 **ve** projelerin en az üçte ikisinde `C` > 0,50 **ve** regresyon işareti pozitif |
| **Yok** | aralığın üst ucu < 0,55 |
| **Belirsiz** | diğer her durum |

"Var" ile "Yok" aynı anda doğru olamaz. Aralığın tamamı 0,50'nin altındaysa "Yok"un
yanına "ters yönde" yazılır. 0,55 bir literatür değeri değildir; "pratikte fark
eder" demek için önceden seçilmiş en küçük etkidir.

**G1 ve G2:** "Var" ⇔ ortalama `RF` ≥ 0,10 ve alt uç > 0. "Yok" ⇔ üst uç
< 0,10. Gerisi "Belirsiz".

**Sonuçtan çıkan iş.** A7 ürün kodunu kendiliğinden değiştirmez. Her satır,
kullanıcıya götürülecek öneridir; uygulanması ayrı bir tanım kararı ister.

| Soru | Var | Yok | Belirsiz |
|---|---|---|---|
| S1 LCOM4 | Eşikli uyarı olarak kalır. | Öneri: LCOM4 uyarı eşiğini kaybeder, betimsel değer olur; ölçülmeye devam eder. | Değişmez; "doğrulanamadı" README'ye yazılır. |
| S3 `total_complexity` | Eşik tartışması açılır (K8 yöntemiyle). | Eşik önerilmez; Faz D belgesine eksenin pratikte boyut yerine geçtiği yazılır. | Eşik önerilmez. |

A8 için (S2):

| G1 | G2 | Öneri |
|---|---|---|
| Var | Yok | LCOM4 koşulu işini yapıyor; kapı kalır. |
| Var | Var | LCOM4 koşulu hatalı dosyaları eliyor; kapıdan çıkarılması önerilir. |
| Yok | Var | Koşul ters çalışıyor; kapının yeniden tanımı önerilir. |
| Yok | Yok | `god_class` bir risk işareti değil; etiketin yeniden tanımı ya da bilgi düzeyine indirilmesi önerilir. |
| Var | Belirsiz | Kapı kalır; LCOM4 koşulu hakkında sonuç yok. |
| diğer | | A7, A8'i belirlemez; eldeki kanıt K17'dir. |

S1 "Yok" ve G1 "Var" birlikte çıkabilir: LCOM4 tek başına bilgi taşımayıp büyük
sınıflar içinde taşıyabilir. O zaman iki satır ayrı ayrı uygulanır.

## 7. Beklenen güç

8–17 proje uygun olabilir. Proje `C`'leri 0,06 standart sapmayla dağılırsa
(varsayım, ölçülmedi) 12 projede aralık yaklaşık ±0,04 olur: 0,55'lik bir etki
ancak sınırda görülür. `god_class` için durum daha zor: korpusta sabitlenmiş
commit'te 93 etiketli sınıf var; uygun projelerdeki dosya sayısı daha az olacak.
**"Belirsiz" gerçekçi bir sonuçtur ve öyle raporlanır;** örneklem sonuca bakılarak
büyütülmez.

## 8. Bilinen sınırlar

- **İlişki nedensellik değildir.** "Var" çıkan metrik için "düşürürsen hata
  azalır" denemez.
- **Düzeltme alan dosya, hatalı dosya demek değildir.** Hata başka dosyada olup
  burada düzeltilmiş olabilir; çok kullanılan dosyanın hatası daha çabuk
  bulunur. Düzeltme commit'leri ilgisiz değişiklik de taşır.
- **Bazı sabitlenmiş commit'ler bakım dalında** olabilir (tag'ler). Orada pencere
  yalnızca geri taşınan düzeltmeleri görür. Hangi projelerin böyle olduğu ölçümde
  yazılır.
- **Commit yazma alışkanlığı projeye göre değişir.** Karşılaştırma proje içinde
  yapıldığı için oran farkı sonucu bozmaz; kaçırılan düzeltme `C`'yi 0,5'e çeker.
- **Yeniden adlandırma** dallanan geçmişte eksik izlenebilir.
- **Sınıf metriği dosya düzeyinde sınanıyor.** Dosyadaki düzeltmenin o sınıfa
  değip değmediğine bakılmaz.
- **Eşikler bu korpusun dağılımından türedi** (K8). Hata verisi kullanılmadığı
  için sonuç buradan sızmaz; ama başka projelere genelleme ayrıca gösterilmiş
  olmaz.

## 9. Uygulama sırası

1. `defect_history.py` ve testi: elle kurulmuş küçük bir git deposunda bilinen
   sonuçlar; `C` ve `RF` elle hesaplanmış örneklerde.
2. Geçmişin indirilmesi.
3. Uygunluk sayımı ve etiketin sınanması (§2). **Bu adımda metrik ile sonuç
   birleştirilmez.**
4. Ölçüm, bir kez. Betikte sonradan hata bulunursa düzeltilir, "Sapmalar"a eski
   ve yeni sonuçla birlikte yazılır.
5. Tanım kararına ve yol haritasına sonuç; öneriler kullanıcıya.

## Kaynaklar

- El Emam, Benlarbi, Goel, Rai (2001), "The confounding effect of class size on
  the validity of object-oriented metrics", IEEE TSE 27. Boyut kontrolünün
  gerekçesi.
- Zhou, Xu, Leung, Chen (2014), "An in-depth study of the potentially confounding
  effect of class size in fault prediction", ACM TOSEM 23. Etkinin genelde var
  olduğunu bildiriyor.
- Tahir ve ark. (2021, arXiv 2106.04687). Karşı görüş: sınıf boyutunun belirgin
  bir aracı ya da düzenleyici etkisini bulmuyor.
- Rahman ve Devanbu (2013): süreç metrikleri; §4'teki keşif değişkeni.
- repowise'ın kendi yayımladığı ölçüm: fikir oradan, kod alınmadı. Yol
  haritasındaki "21 proje, 0,737, yalnızca boyut 0,742" sayıları bu belge
  yazılırken yeniden doğrulanamadı; karar kuralı onlara dayanmıyor.

Makalelerin bu belge için yalnızca özetlerine bakıldı, tam metinleri okunmadı.

---

## Ölçüm

*Bu bölüm ölçümden sonra eklendi; yukarısı değiştirilmedi.*

```bash
python experiments/hardening/defect_history.py fetch    # ~2,5 dk, ~600 MB
python experiments/hardening/defect_history.py labels   # ~1 dk
```

Çıktılar: `results/defect-history-labels.json` (proje başına sayımlar),
`results/defect-history.json` (ana ölçüm),
`defect-label-sample.json` (çekilen örneklem, ikinci tur yedeğiyle),
`defect-label-verdicts.json` (okunan 132 commit, karar ve gerekçe).

### Adım 3: uygunluk ve etiketin sınanması (2026-12-22)

Bu adımda metrik hesaplanmadı, sonuçla birleştirilmedi.

**Uygunluk (§3): 26 projenin 11'i uygun** (sınır 8): rich, pydantic, pandas,
mypy, yt-dlp, awscli, healthchecks, netbox, saleor, mealie, detectron2.

| Proje | Birim | Düzeltme alan | Neden girmedi |
|---|---:|---:|---|
| requests | 0 | 0 | kapsam dizini `T0`'da yok (kod o zaman `requests/` altındaydı) |
| httpx, attrs, click, flask, black, nanogpt, yolov5, whisper, segment-anything | 14–29 | 0–23 | 30'dan az birim |
| fastapi, sqlalchemy, httpie, redash | 40–164 | 3–7 | 10'dan az düzeltme alan birim |
| pipx | 31 | 26 | 10'dan az düzeltme almayan birim |

Uygun projelerde birim ve düzeltme alan birim: rich 78 / 19, pydantic 69 / 33,
pandas 164 / 65, mypy 127 / 52, yt-dlp 1 106 / 92, awscli 370 / 21,
healthchecks 67 / 32, netbox 634 / 242, saleor 1 023 / 123, mealie 335 / 90,
detectron2 129 / 33.

**Kesinlik: 88'de 78 evet, %88,6.** Kapı (≥ %80) geçildi; ikinci tura gerek
kalmadı. 7 hayır, 3 belirsiz:

| Proje | Commit | İlk satır | Karar | Neden |
|---|---|---|---|---|
| rich | `50d2a457c8` | Fix typing for FloatPrompt | belirsiz | yalnızca tip parametresi, çalışma davranışı aynı |
| rich | `0c77fb744e` | typing fix | hayır | `cast` çağrılarını kaldırıyor |
| pydantic | `2e38ec444b` | Fix variance issue in `_IncEx` type alias | belirsiz | yalnızca statik tip |
| mypy | `fe4df128e9` | Fix `stubgen --no-analysis/--parse-only` docs | hayır | yardım metni |
| awscli | `e678480a2a` | Fix start-live-tail tests | hayır | test için parametre; kullanıcı davranışı aynı |
| healthchecks | `7b1971c185` | Fix type warnings a little better | hayır | tip anotasyonu |
| healthchecks | `5bc3570c30` | Fix unpacked but unused variables | hayır | kullanılmayan değişken |
| healthchecks | `a2f0af2d66` | Fix mypy warning | hayır | tip denetçisi uyarısı |
| netbox | `40eec679d9` | Fixes: #21696 - Upgrade to django-rq==4.0.1 | belirsiz | bağımlılık yükseltmesi |
| detectron2 | `0e6702d8c5` | Added diou and ciou losses for bbox regression | hayır | yeni özellik; `regression` burada "kutu regresyonu" |

Hataların çoğu tek bir türde: **tip denetçisi ve lint uyarısını "fix" diye
yazan commit'ler** (10'un 6'sı). Kod değişikliği şartı bunları elemiyor, çünkü
anotasyon ve `cast` `ast`'ta koddur. Proje başına en düşük oranlar healthchecks'te
(8'de 5) ve rich'te (8'de 6); diğer 9 projede 8'de en az 7.

**Kaçırma (kapı değil): 44'te 6 evet, 3 belirsiz.** Kuralın kaçırdığı
düzeltmeler büyük ölçüde "fix" demeden yazılanlar: "respect text.style in
panels", "Correct docs, logic for `model_construct`", "Avoid warning for
ArrowDtypes", "Remove false positive warnings", "Resolve TypeVar upper bounds",
bir güvenlik düzeltmesi ("Remove `url`, `desktop` and `webloc` from safe
extensions").

**Diğer sayımlar.** Uygun projelerde sığ geçmiş sınırına takılan commit 0;
metinle karşılaştırılan (ayrıştırılamayan) dosya 0; toplu düzenleme diye
dışlanan düzeltme commit'i 3 (yt-dlp 2, mealie 1); kod satırı olmadığı için
birim sayılmayan dosya 0–68 arası (en çok saleor ve netbox'ta).

**Bakım dalı.** pandas'ın penceresi büyük ölçüde "Backport PR ... on branch
2.2.x" commit'lerinden oluşuyor; saleor'un örneklemindeki commit'lerin çoğu da
çift PR numaralı geri taşımalar. §8'de öngörülen durum; ana ölçümde proje
listesiyle birlikte yazılacak.

### Adım 4: ana ölçüm (2026-12-22)

```bash
python experiments/hardening/defect_measure.py   # ~4 dk
```

Çıktı: `results/defect-history.json`. 11 proje, 4 102 dosya; bütün birimler
`T0` taramasında bulundu (eksik 0).

**Üç denetim (§5):**

| Denetim | Ölçülen | Koşul | Sonuç |
|---|---:|---|---|
| 1. Sinyal var mı: boyutun eşlemesiz AUC'si (11 proje ortalaması) | 0,801 | ≥ 0,60 | tuttu |
| 2. Boyut kontrol edildi mi: boyutun kendi `C`'si, sınır 1,25 | 0,543 | ≤ 0,53 | **tutmadı** |
| 2. aynı, sınır 1,10 (§5'in kuralı) | 0,517 | ≤ 0,53 | tuttu |
| 3. Yöntem yansız mı: rastgele metrikte `C` (8 proje) | 0,488 [0,451; 0,525] | aralık 0,5'i içerir | tuttu |

Denetim 2 1,25'te tutmadığı için §5 gereği **bütün metrikler 1,10 sınırıyla**
hesaplandı. Sonuç yorumlanabilir.

**Doğrulayıcı sorular (§6, aynen):**

| Soru | Sayılan proje | Ortalama | %95 aralık | > 0,5 olan proje | Regresyon (proje, ortalama katsayı) | Hüküm |
|---|---:|---:|---|---:|---|---|
| S1 LCOM4 (`C`) | **5** | 0,522 | [0,495; 0,549] | 4 / 5 | 5, +0,076 | **Belirsiz** |
| S3 `total_complexity` (`C`) | 8 | 0,572 | [0,511; 0,634] | 6 / 8 | 8, +0,531 | **Var** |

| Küme | Etiketli dosya | Eşlenen | Eşsiz | Proje | Ortalama `RF` | %95 aralık | Hüküm |
|---|---:|---:|---:|---:|---:|---|---|
| S2 G1 (`god_class`) | 73 | 51 | 22 | 7 | +0,008 | [−0,065; +0,182] | **Belirsiz** |
| S2 G2 (yalnızca LCOM4 < 3 yüzünden etiketsiz) | 47 | 40 | 7 | 8 | −0,015 | [−0,161; +0,256] | **Belirsiz** |

- **S1 LCOM4: Belirsiz.** Aralığın üst ucu 0,55'in altında (0,549), yani etki
  koşulu "Yok"a yakın; ama metrik yalnızca 5 projede sayılabildi (§5: 8'den az
  projede sonuç belirsizdir). 1,10 sınırında, LCOM4'ü olan dosyalar arasında
  6 projede 100 çift ya da 10 düzeltme alan dosya çıkmadı. §6: LCOM4 değişmez;
  "doğrulanamadı" README'ye yazılır (kullanıcıya bırakıldı, README'ye
  dokunulmadı).
- **S2: G1 Belirsiz, G2 Belirsiz.** §6 A8 tablosunda "diğer" satırı: **A7,
  A8'i belirlemez; eldeki kanıt K17'dir.** İki kümenin de ortalaması sıfıra
  yakın, aralıkları geniş.
- **S3 `total_complexity`: Var.** Aynı boydaki iki dosyadan sonradan düzeltme
  alanı yüz çiftin yaklaşık 57'sinde gösteriyor. §6: eşik tartışması açılır
  (K8 yöntemiyle); öneri, uygulanmadı. Proje değerleri: pandas 0,679, netbox
  0,670, detectron2 0,599, mealie 0,576, awscli 0,547, saleor 0,528, yt-dlp
  0,500, mypy 0,480.

**Keşif metrikleri — karar gerekçesi değil.** Aynı yöntem ve aynı eşikler;
"§6 kuralı" sütunu kuralın mekanik uygulamasıdır, hüküm değildir. 18 metrik
tek tek denendiği için birinin tesadüfen geçmesi beklenir.

| Metrik | Proje | Ortalama `C` | %95 aralık | > 0,5 | Regresyon | Eşlemesiz AUC | §6 kuralı |
|---|---:|---:|---|---:|---:|---:|---|
| önceki 12 aydaki değişiklik × `total_complexity` | 8 | 0,612 | [0,576; 0,648] | 8 | +0,858 | 0,793 | Var |
| önceki 12 aydaki değişiklik sayısı | 8 | 0,582 | [0,523; 0,640] | 6 | +0,652 | 0,759 | Var |
| en yüksek CC | 8 | 0,568 | [0,514; 0,621] | 7 | +0,363 | 0,720 | Var |
| en yüksek CC+ (iç içelerle) | 8 | 0,565 | [0,504; 0,626] | 7 | +0,359 | 0,722 | Var |
| en yüksek WMC | 5 | 0,548 | [0,488; 0,608] | 5 | +0,267 | 0,703 | Belirsiz |
| en yüksek NOM | 5 | 0,546 | [0,479; 0,614] | 4 | +0,171 | 0,680 | Belirsiz |
| `long_method` sayısı | 8 | 0,546 | [0,490; 0,601] | 6 | +0,299 | 0,637 | Belirsiz |
| en uzun fonksiyon (LOC) | 8 | 0,539 | [0,478; 0,600] | 4 | +0,200 | 0,708 | Belirsiz |
| Ca | 8 | 0,538 | [0,481; 0,594] | 6 | +0,182 | 0,595 | Belirsiz |
| Ce | 8 | 0,524 | [0,474; 0,575] | 5 | +0,129 | 0,666 | Belirsiz |
| `function_count` | 8 | 0,523 | [0,500; 0,546] | 6 | +0,099 | 0,620 | Yok |
| en yüksek PARAMS | 8 | 0,523 | [0,483; 0,563] | 6 | +0,112 | 0,680 | Belirsiz |
| en yüksek NESTING | 8 | 0,521 | [0,468; 0,575] | 5 | +0,087 | 0,681 | Belirsiz |
| bulgu sayısı | 8 | 0,510 | [0,486; 0,535] | 5 | +0,171 | 0,725 | Yok |
| `too_many_params` sayısı | 8 | 0,509 | [0,459; 0,560] | 4 | +0,063 | 0,617 | Belirsiz |
| en yüksek DCC | 5 | 0,505 | [0,401; 0,609] | 3 | +0,009 | 0,673 | Belirsiz |
| `class_count` | 8 | 0,495 | [0,455; 0,535] | 3 | −0,007 | 0,688 | Yok |
| `feature_envy_candidate` sayısı | 8 | 0,484 | [0,447; 0,521] | 3 | +0,020 | 0,627 | Belirsiz |

Eşlemesiz AUC'ler boyut kontrolünün ne yaptığını gösteriyor: hepsi 0,59–0,79
arasında. Boyut tek başına 0,801; boyut eşlenince metriklerin çoğu 0,5'e yakın
kalıyor.

**Duyarlılık (karar vermez).** "Yön" `C` için ortalamanın 0,5'e göre, `RF` için
0'a göre işareti.

| Denetim | LCOM4 | `total_complexity` | G1 | G2 |
|---|---|---|---|---|
| Ana ölçüm (sınır 1,10) | + Belirsiz (5) | + Var (8) | + Belirsiz (7) | − Belirsiz (8) |
| 6 aylık pencere | + Belirsiz (5) | + Var (8) | + Belirsiz (7) | **+** Belirsiz (8) |
| 20 dosya kuralı olmadan | + Belirsiz (5) | + Var (8) | + Belirsiz (7) | − Belirsiz (8) |
| Sınır 1,50 | + Belirsiz (8) | + Var (11) | **−** Yok (8) | **+** Belirsiz (9) |
| pandas ve saleor olmadan (sapma 3) | + Belirsiz (4) | + Belirsiz (6) | **−** Belirsiz (5) | − Belirsiz (6) |

Parantez içi sayılan proje. Ana ölçüm 1,10 sınırıyla yapıldığı için ön kaydın
"sınır 1,10" denetimi ana ölçümle aynıdır ve ayrı satır olarak yazılmadı.

- **LCOM4 ve `total_complexity`'nin yönü hiçbir denetimde dönmüyor.**
  `total_complexity`'nin hükmü pandas ve saleor çıkarılınca "Belirsiz"e
  düşüyor, çünkü 6 proje kalıyor (8'den az); ortalama 0,562.
- **G1 ve G2'nin yönü dönüyor** (G1 iki denetimde, G2 iki denetimde). İkisinin
  ortalaması sıfıra çok yakın olduğu için işaret bilgi taşımıyor; ana ölçümdeki
  "Belirsiz" hükmüyle tutarlı.
- Düzeltme sayısıyla sıra korelasyonu (11 projenin medyanı, boyut kontrolsüz):
  LCOM4 0,204, `total_complexity` 0,467.

## Sapmalar

1. **Kesinlik ve kaçırma örneklemi, `T0` birimlerinden birinin kodunu
   değiştiren commit'lerden çekildi** (2026-12-22). §2 "kapsamda kod
   değiştiren" diyordu; bu, pencerede yeni doğan dosyaları da kapsardı. Sınanan
   etiket birimlere verilen etiket olduğu için örneklem onu doğuran commit'lerle
   sınırlandı. Sonuç görülmeden, örneklem çekilirken yapıldı.
2. **Ön kayıtta açık kalan uygulama ayrıntıları.** `Revert` ilk satırın
   başındaki harflerle eşleşir (`Reverting` de sayılmaz). Ebeveyni indirilmemiş
   (sığ sınırdaki) commit atlanır ve sayılır. Ayrıştırılamayan dosyada değişiklik
   metinle karşılaştırılır ve sayılır. Kaçırma örnekleminde yeniden adlandırma
   izlenmez, yalnızca `T0`'daki yollara bakılır. Bu adımda üç durumun ikisinin
   sayısı sıfır çıktı.
3. **Ek duyarlılık denetimi (karar vermez):** pandas ve saleor çıkarılınca
   doğrulayıcı sonuçların (S1, S2'nin G1 ve G2'si, S3) yönü değişiyor mu. İki
   projenin penceresi geri taşıma ağırlıklı (adım 3). Kullanıcı isteğiyle,
   ölçümden önce, 2026-12-22'de eklendi. Etiket kuralı değişmedi.
4. **Ana ölçümün ilk koşusu sonuç üretmeden çöktü** (2026-12-22). Önceki 12
   ayın değişim sayımı `git log --format=@@@` çağırıyordu; git yer tutucusuz
   biçimi adlandırılmış biçim sanıp reddetti. `tformat:@@@` ile düzeltildi,
   testi eklendi, ölçüm bir kez daha çalıştırıldı. İlk koşu hiçbir sonuç
   yazmadı ve hiçbir sayı görülmedi.

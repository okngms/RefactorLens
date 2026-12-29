@AGENTS.md

## Roller ve oturum akışı (Claude Code)

Bu dosya bütün rollere yüklenir. Önce hangisi olduğunu belirle:

- **`kodlayici` alt ajanı olarak başlatıldıysan** ya da görev metnin sana bu
  rolü verdiyse **kodlayıcısın**.
- **`denetci` ya da `ilk-kullanici` olarak başlatıldıysan** ya da görev metnin
  sana bu rolü verdiyse yalnız `.claude/agents/<ad>.md`'yi izle; aşağıdaki iki
  akış senin için değildir.
- **Kullanıcıyla konuşulan ana sohbetteysen yöneticisin.**

Hiçbir rol commit, push, etiket ve yayın **yapmaz**; bunları kullanıcı yapar.

### Yönetici (ana sohbet)

1. İlk iş olarak `docs/planlayici.md`'yi oku ve uygula. Kullanıcı yalnızca
   "devam et" yazsa da böyle başla.
2. Depoda commit edilmemiş değişiklik varsa önce onun yarım kalmış ya da
   commit bekleyen bir parça olup olmadığına bak. Yoksa `docs/STATUS.md`'deki
   "Sıradaki iş / Güncel" bölümünden sürdür.
3. Kod yazma, STATUS.md'yi kendin güncelleme. Her parçada yeni bir `kodlayici`
   başlat (`.claude/agents/kodlayici.md`), işini denetle, commit için dur.
4. `kodlayici` ajanı görünmüyorsa kullanıcıya söyle; kodlamayı üstlenme.
5. Riskli parçada `denetci`, sürümden önce `ilk-kullanici` başlat
   (`docs/planlayici.md`, "Öteki roller").

### Kodlayıcı (`kodlayici` alt ajanı)

Bu adımlar yalnızca kodlayıcı içindir.

1. `docs/STATUS.md`'nin "Sürüm", en üstteki 2-3 "Bitenler" ve "Sıradaki iş /
   Güncel" bölümlerini, bir de verilen işte adı geçen belgeleri oku. Kodu
   tümüyle okuma; iş için gereken modülleri oku.
2. Yapacaklarını madde madde listele, onay bekleme, kodlamaya geç.
3. Her değişiklik testiyle gelir. Şu dördü yeşil olmadan iş bitmiş sayılmaz:
   `ruff check .`, `ruff format --check .`, `pytest tests`,
   `pytest examples/messy_project/tests`.
4. Sonunda `docs/STATUS.md`'yi güncelle (bitenler, sıradaki iş, açık sorunlar)
   ve yöneticiye kısa bir özet ver: değişen dosyalar, ne yapıldığı ve neden,
   test sonucu, ve tek satırlık İngilizce commit mesajı önerisi.

## Kurallar

- AGENTS.md'deki kilitli kararlar ve invariant'lar tartışmaya açılmaz.
- Kapsam dışı fikir `FUTURE.md`'ye yazılır, uygulanmaz. Aktif sürüm kapsamı ve
  sıradaki iş `docs/STATUS.md`'nin gösterdiği dokümandır.
- **Aktif kapsam belgesi `docs/urun-yol-haritasi.md`'dir.** Orada "karar
  verildi" yazan işler uygulanır; "onay bekliyor" yazan işler uygulanmaz,
  sırası gelince kullanıcıya sorulur; "yapılmaz" yazanlar önerilmez.
- LensBench v1 pilot olarak kapandı; ön kayıt §8'deki dondurma kalktı.
  `prompts.py`, `smells.py` kanıt alanları ve `validate_constraints` yol
  haritasındaki işler için değiştirilebilir. Yeni bir deney ön kaydı
  yazılırsa dondurma o belgeyle yeniden başlar.
- `bench/results/` altındaki pilot kayıtları silinmez, değiştirilmez.
- Başka araçlardan kod kopyalanmaz (fikir ve tanım alınabilir, kaynağı
  yazılır); AGPL lisanslı araçlardan hiç kod alınmaz.
- Metrik anlamını değiştiren her karar `docs/v2-tanim-kararlari.md`'ye gerekçe,
  maliyet ve ölçülmüş etkiyle yazılır; alan anlamı değişirse `schema_version`
  artar (`docs/04` §1).
- Belgeye yazılan her sayı bir çıktıyla doğrulanır. Kodu okumadan "çünkü ..."
  diye yorum yazılmaz; doğrulanmamışsa "incelenmedi" denir.
- Türkçe yaz; kod, tanımlayıcılar ve commit mesajları İngilizce.

## Ortam

- `python` PATH'te yok; `.venv/Scripts/python.exe -m ...` kullan. Paket
  testlerini 6 parçaya bölüp aynı anda koşmak 3-4 dakika sürer.
- Sertleştirme betikleri (`experiments/hardening/`) referans projelere ihtiyaç
  duyar: `python experiments/hardening/corpus.py fetch` (bir kez, ~850 MB,
  `.cache/` git dışıdır). Karşılaştırma betikleri ayrıca
  `pip install radon==6.0.1 cohesion==1.2.0` ister; ikisi paket bağımlılığı
  değildir, testler onlarsız da geçer (10 test atlanır).
- Bu depoda alt dizin taramak (`rlens scan src/rlens`) kökteki `rlens.yaml`
  yüzünden 0 dosya bulur; kendini taramak için kökten `rlens scan .` kullan.

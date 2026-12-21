# Horse Racing Tracker

## Proje amacı
ABD at yarışı verilerini çekip **tişört tasarımına değer** yarışları ve atları öne çıkaran kişisel bir web aracı.
Kullanıcı Etsy'de at yarışı temalı tişört satıyor; bu araç hangi yarış/atın o gün veya hafta öne çıktığını tarih bazlı gösterecek.
Amaç tüm sonuçları listelemek değil, **filtrelemek**.

## Kullanıcı hakkında
- Kod yazmadan önce, büyük adımlarda plan sun ve onay bekle.
- Filtreleme/puanlama modülünü (`filtering`) Claude yazar (kullanıcı 2026-12-18'de vazgeçti). Puan değerleri `filtering/scoring.py` başındaki sabitlerde; kullanıcı bunları ayarlayabilir.
- İletişim dili: Türkçe. Kod, değişken adları ve commit mesajları: İngilizce.

## İş kuralları (filtreleme mantığı)
ABD'de neredeyse her gün birçok hipodromda yüzlerce yarış koşulur; çoğu ilgisizdir.
Yarış sınıfları (aşağıdan yukarıya): Claiming → Allowance → Stakes → Graded Stakes (G3 < G2 < G1).

Filtre kuralları (2026-12-20'de güncellendi):
- **G1** ve **G2** yarışlar her zaman gösterilir.
- **G3** yarışlar sadece sürpriz kazanan varsa (ganyan ≥ $20) gösterilir.
- Grade'siz Stakes, Claiming, Allowance ve Maiden yarışlar gizlenir.
- **Takip listesindeki** (`watchlist.txt`) bir atın koştuğu yarış, kazansın kazanmasın her zaman gösterilir.
- Büyük organizasyonlar öne çıkarılır: Kentucky Derby, Preakness, Belmont (Triple Crown), Breeders' Cup, Saratoga sezonu vb.
- **Hikâye sinyalleri** (puanı artırır): sürpriz kazanan (yüksek ganyan), seri galibiyet, atın haberlerde veya liderlik listelerinde geçmesi.
- **Yaklaşan büyük yarışlar** da gösterilmeli; tişört yarıştan *önce* listelenmeli.

## Veri kaynakları
1. **Apify – Equibase scraper'ı** (ana veri): yarış sonuçları, grade, kazanan, jokey, antrenör, ganyan. Kullanım başına ücretli; gereksiz çağrı yapma, sadece ihtiyaç duyulan tarihleri çek.
2. **BloodHorse verisi** (hikâye/popülerlik katmanı): haberler, stakes entry'leri, liderlik listeleri. Resmi olmayan bir API; erişim yöntemi henüz netleşmedi.
- İki kaynak **at ismi** üzerinden birleştirilir. İsimler farklı yazılabilir (ör. "Sovereignty (KY)" ve "Sovereignty"), karşılaştırmadan önce normalize edilmeli.

## Mimari: 4 modül
Her modülün tek bir işi var; birbirine sadece net arayüzlerle bağlanırlar.
1. **fetcher**: API'lerden ham veriyi çeker. Başka iş yapmaz.
2. **database**: Ham veriyi tablolara kaydeder (yarışlar, atlar, sonuçlar).
3. **filtering**: Yarış/at önemli mi, tasarıma değer mi kararını verir; puan hesaplar. Veritabanına dokunmaz; atın geçmişi dışarıdan verilir.
4. **ui**: Tarih/hafta seçilir, filtrelenmiş sonuçlar gösterilir.

## Teknoloji (başlangıç önerisi, kesinleşmedi)
- Python
- SQLite
- Streamlit (ilk arayüz için; ileride değişebilir)
- Günlük otomatik veri çekme: cron veya GitHub Actions
Stack'i kesinleştirmeden önce kullanıcıyla konuş.

## Kurallar
- API anahtarları ve gizli bilgiler koda yazılmaz; `.env` dosyasında tutulur ve `.env` `.gitignore`'a eklenir.
- Küçük adımlarla ilerle; her çalışan adımdan sonra commit önerebilirsin.
- Yeni bağımlılık eklemeden önce nedenini söyle.
- Kod çalıştırılıp test edilmeden bir adım "bitti" sayılmaz.

## Alınan kararlar
<!-- Önemli kararları buraya tarih ve kısa gerekçeyle ekle. -->
- Veri kaynağı: Apify (Equibase) + BloodHorse ile başlanacak.
- Proje 4 modüle bölünecek; ayrı alt ajanlar kullanılmayacak, tek oturumda modül modül ilerlenecek.
- 2026-12-18: Stack kesinleşti: Python 3.13 + SQLite + Streamlit. Kişisel araç için en hızlı başlangıç.
- 2026-12-18: Apify token'ı henüz yok; fetcher önce `sample_data/` içindeki sahte veriyle geliştirilecek, ücretli çağrı yapılmayacak.
- 2026-12-18: Ortak veri yapıları (`Race`, `Result`, `Horse`), at ismi normalize ve ham veri parser'ı `common/` paketinde. 4 modül birbirine değil `common`'a bağımlı olsun diye. Kaynağa özel alan adları sadece `common/parsing.py`'de.
- 2026-12-18: Maiden yarışları ayrı bir sınıf (`RaceClass.MAIDEN`); Claiming/Allowance gibi gizlenir.
- 2026-12-18: G2/G3 ve grade'siz Stakes için "hikâye" = sürpriz kazanan (ganyan ≥ $20), seri galibiyet (≥ 2 üst üste), büyük organizasyon veya Saratoga sezonu. Hikâye yoksa gizlenir.
- 2026-12-18: Büyük organizasyonlar yarış adında küçük harf + kesme işaretsiz alt metin aramasıyla tanınır; Saratoga sezonu hipodrom kodu `SAR` + Temmuz–Eylül ile.
- 2026-12-18: İlk gün özeti: iskelet, ortak modeller, sahte örnek veri, database (fetch_log ile tekrar çekim önleme), sahte fetcher + `sync.py`, filtering ve Streamlit arayüzü (`streamlit run ui/app.py`) tamamlandı; 96 test geçiyor. Repo: github.com/FurricaneTH/racing-tracker, dal `main`.
- 2026-12-18: Bugün ve sonrası `fetch_log`'a işaretlenmez (sonuçlar eksik olabilir). Başarısız Apify çalıştırması (`FetchError`) hiçbir günü işaretlemez (2026-12-19 çözüldü).
- 2026-12-18: Apify actor adayı: `jungle_synthesizer/equibase-us-horse-racing-scraper` (en ucuz, tarih aralığı, entries var; ama ayrı grade alanı yok, geçmiş derinliği belirsiz). Yedek: `parseforge/equibase-scraper` (grade alanı var, daha pahalı, free planda 50 satır/çalıştırma).
- 2026-12-19: Actor kesinleşti: `jungle_synthesizer/equibase-us-horse-racing-scraper` (sadece results, sadece Stakes). Grade ayrı alan değil, yarış adında "(Grade II)" gibi geçiyor; `common/parsing.py` bunu ayıklıyor ve "S."/"H." kısaltmalarını "Stakes"/"Handicap" yapıyor.
- 2026-12-19: Maliyet (ölçüldü, ücretsiz plan): çalıştırma başına ~$0.20 sabit başlatma ücreti (2048 MB bellek; actor min 1024 MB ama 2 günlük çekim 1,24 GB kullandı) + yarış başına ~$0.001. Bu yüzden günlük değil, aralıklı (ör. haftalık) toplu çekim tercih edilir. Her çalıştırmada harcama tavanı var.
- 2026-12-19: Sadece Thoroughbred yarışları (kazananın `horse_registry` = "T"); Quarter Horse vb. elenir.
- 2026-12-19: Arayüz sade: kartta yarış adı + grade, tarih, hipodrom, öne çıkma nedeni (etiket), kazanan, diğer atlar, Google Görseller'e "Fotoğraflara bak" linki. Jokey, antrenör, ganyan, oran gösterilmez (kullanıcı isteği). Fotoğraf indirilmez/barındırılmaz; telif nedeniyle tasarımda kullanılmamalı.
- 2026-12-19: Apify token'ı `.env`'de, 2027-12-20'de süresi doluyor; yenilenmeli.
- 2026-12-19: Eksik listesi: yaklaşan büyük yarışlar, otomatik çekim, geçmiş veri (DB'de sadece 28–29 Kasım; seri galibiyet ve G1 "(Grade I)" formatı doğrulanmadı), BloodHorse katmanı, kullanılmayan jokey/antrenör/oran alanları, README.
- 2026-12-19: Actor'da at adıyla arama yok. `includeHorseHistory` sadece çekilen yarışlarda koşan atların kariyerini verir (sonuçlar ~45 gün geriye, entries ~10 gün).
- 2026-12-19: Kullanıcı takip listesi istiyor: Golden Tempo, Sovereignty, The Puma, Forever Young. Son yarışları ve yeni sonuçları sitede görünecek (henüz yazılmadı; arama/geçmiş çekimi şimdilik yapılmayacak). Plan: `watchlist.txt`, takip edilen atın yarışı her zaman gösterilir ("Takip ettiğin at"), sitede "Takip ettiğim atlar" bölümü.
- 2026-12-19: Araştırma: Sovereignty BC Classic sonrası emekli; Forever Young 29 Aralık'ta Japonya'da son yarışı (Equibase'de görünmez); Golden Tempo'nun sıradaki yarışı belli değil; The Puma 2027'ye Pegasus (30 Ocak, Gulfstream) veya Suudi Kupası ile başlayacak. Bu seviyedeki atlar 4–8 haftada bir koşuyor, bu yüzden haftalık çekim yeterli.
- 2026-12-20: Ücretsiz Apify planında bu actor'dan **ömür boyu toplam 1000 yarış (satır)** alınabiliyor (veri içindeki `free_tier_notice`); ücretli plan sınırı kaldırır. 2026-12-20 itibarıyla 42 kullanıldı. Asıl darboğaz dolar değil satır sayısı.
- 2026-12-20: Ücret ayrılan belleğe göre ($0.10/GB, actor min 1 GB). Test (5 Aralık, 15 büyük hipodrom `trackCodes`, 1 GB): başarılı, $0.108, ama bellek tam 1024 MB'a dayandı. Çok günlük aralıklar için 2 GB'ta kalınacak. Test yarışları DB'ye kaydedildi ama gün `fetch_log`'a işaretlenmedi (sadece büyük hipodromlar çekildi).
- 2026-12-20: Öneri (kullanıcı henüz onaylamadı): haftada 2 kez çok günlük çekim, ~15 büyük hipodrom, 2 GB (~$2/ay). Bedeli küçük hipodromlardaki sürpriz hikâyelerinin kaçması.
- 2026-12-20: Cigar Mile 2026'da G2; G1 "(Grade I)" formatı hâlâ gerçek veride görülmedi.
- 2026-12-20: Kullanıcı kararları: filtre = G1 + G2 her zaman, G3 sadece sürprizse, grade'siz gizli, takip listesi her zaman. Çekim haftada 3 kez, 15 büyük hipodrom (`trackCodes`), 2 GB: Cumartesi 10:00 TR (Pzt–Cuma), Pazar 10:00 (Cumartesi), Pazartesi 10:00 (Pazar); tahmini ~$2.6/ay. GitHub Actions'ta çalışacak. Her çekimden sonra filtrelenmiş yarışlar kullanıcının ablasına mail olarak gidecek (Gmail, adresler `.env`/GitHub secret'ta). 29 Aralık Tokyo Daishoten (Forever Young, Japonya; Equibase'de yok) sonucu elle eklenecek.
- 2026-12-20: Takip listesi yazıldı: `watchlist.txt` + `common/watchlist.py`; sitede "Takip ettiğim atlar" bölümü (son yarış veya "Henüz yarış verisi yok").
- 2026-12-20: `sync.py --auto` son 7 günün eksik günlerini (dün dahil) tek çalıştırmada çeker; Cmt/Paz/Pzt takvimiyle her gün bir kez çekilir. Ücretsiz satır sınırı dolarsa veya Cumartesi içeren aralıktan hiç yarış gelmezse `FetchError` (gün işaretlenmez).
- 2026-12-20: Mail: `notify/` (Gmail SMTP + uygulama şifresi, yeni bağımlılık yok). `sync.py --mail` çekilen günlerin öne çıkan yarışlarını `MAIL_TO`'ya ve kopyasını `MAIL_FROM`'a gönderir (2026-12-21); hata ve düşük satır uyarısı sadece `MAIL_FROM`'a. `python -m notify --start --end [--send-to-me|--send]` önizleme/test. Test maili kullanıcıya ve ablasına gönderildi.
- 2026-12-20: GitHub Actions: `.github/workflows/fetch.yml`, cron `0 7 * * 6,0,1` (UTC) + elle "Run workflow". Secret'lar: `APIFY_TOKEN`, `MAIL_FROM`, `GMAIL_APP_PASSWORD`, `MAIL_TO` (kullanıcı girdi). `racing.db` artık repoda (workflow her çalışmada geri commit'ler; yerel site için `git pull`). Repo herkese açık. 6–18 Aralık hiç çekilmedi.
- 2026-12-21: İlk gerçek deneme = 21 Aralık Pazartesi 10:00 normal çekimi (14–20 Aralık; 6–18 Aralık hiç çekilmediği için `--auto` 7 günü birden alır).
- 2026-12-21: GitHub secret'ları ilk girişte yanlış yere girilmişti; Actions → Repository secrets'a yeniden girildi. Pazartesi cron'u ~7 saat gecikmeli çalıştı.
- 2026-12-21: 14–20 Aralık çekimi iki kez aynı yerde düştü: 17 Aralık'ta TAM/PIM/LRL/MTH için actor ağ hatası (Equibase bot koruması), tüm çalışma FAILED, $0.20 boşa (toplam $0.40). Tekrar denemek çözmüyor (deterministik). Hafta sonu (19–20) ayrı çekildi: başarılı, $0.20, sadece FG'de 4 grade'siz stakes. 14–16 (log'a göre stakes yok) ve 17 (atlandı) `fetch_log`'a elle işaretlendi. Açık sorun: tek günlük hata tüm çok günlük çalışmayı yakıyor; Cumartesi çekiminden sonra karar (daha küçük parçalar veya yedek actor).
- **Sıradaki adım:** İlk otomatik çekim 26 Aralık Cumartesi (19–25 Aralık); sonucu kontrol etmek. 29 Aralık Tokyo Daishoten sonucunu elle eklemek (elle sonuç ekleme mekanizması). Sonra yaklaşan büyük yarışlar ve BloodHorse katmanı.

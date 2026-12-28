# Tarımsal Ürünlerde Yaprak Hastalığı ve Zararlı Tespiti

Yaprak fotoğrafından hastalığı veya zararlıyı tahmin eden, sonucu konum ve ilaçlama önerisiyle birlikte
ilişkisel bir veritabanına kaydeden bir sistem. Model tarafında CNN tabanlı transfer learning
(MobileNetV3 ve ResNet50) kullanıldı. Veritabanı SQLite ile çalışıyor, aynı şemanın PostgreSQL sürümü de var.

![Web arayüzü](docs/gorseller/arayuz.jpg)

*Arayüzde bir saha fotoğrafının analizi (PlantDoc test kümesinden bir biber yaprağı). Model %94,7 güvenle
bakteriyel leke diyor. Sağdaki ısı haritası modelin karar verirken yaprağın hangi bölgesine baktığını gösteriyor.*

**Öne çıkanlar**

- 14 bitki, 38 sınıf (26 hastalık/zararlı, 12 sağlıklı)
- Laboratuvar fotoğraflarında %99'un üzerinde, saha fotoğraflarında %67 doğruluk
- Veri yaprak bazında bölündü, aynı yaprak hem eğitimde hem testte yer almıyor
- Her tahmin; kullanıcı, tarla, konum, model sürümü ve ilk 3 olasılıkla birlikte saklanıyor
- Grad-CAM ile modelin nereye baktığı görülebiliyor

## İçindekiler

1. [Sistem nasıl çalışıyor?](#sistem-nasıl-çalışıyor)
2. [Veri setleri](#veri-setleri)
3. [Model ve eğitim](#model-ve-eğitim)
4. [Sonuçlar](#sonuçlar)
5. [Model nereye bakıyor? (Grad-CAM)](#model-nereye-bakıyor-grad-cam)
6. [Dayanıklılık testleri](#dayanıklılık-testleri)
7. [Veritabanı](#veritabanı)
8. [Kurulum ve çalıştırma](#kurulum-ve-çalıştırma)
9. [Sınırlılıklar](#sınırlılıklar)
10. [Klasörler](#klasörler)

## Sistem nasıl çalışıyor?

![Bir fotoğrafın sistemdeki yolu](docs/gorseller/akis.png)

1. Kullanıcı arayüzden bir yaprak fotoğrafı yükler, isterse tarla ve konum seçer.
2. Sunucu dosyanın gerçekten bir görüntü olduğunu, kullanıcının ve tarlanın var olduğunu, konumun geçerli
   olduğunu kontrol eder. Aynı fotoğraf SHA-256 özetinden tanınır ve ikinci kez kaydedilmez.
3. Fotoğraf 224x224 boyutuna getirilip aktif modele verilir.
4. En olası 3 sınıf veritabanındaki hastalık kayıtlarına eşlenir.
5. Görüntü, tespit ve olasılıklar tek bir işlem (transaction) içinde kaydedilir; biri başarısız olursa
   hiçbiri yazılmaz.
6. Arayüz teşhisi, belirtileri, kültürel önlemleri, etken madde düzeyinde ilaç önerisini ve ısı haritasını
   gösterir. Güven %60'ın altındaysa "uzmana danışın" uyarısı çıkar.

Geçmiş sekmesi tüm tespitleri listeler. Harita sekmesi konumu olan tespitleri haritada ve il/ilçe bazında
özet tabloda gösterir.

## Veri setleri

![PlantVillage ve PlantDoc örnekleri](docs/gorseller/veri_ornekleri.jpg)

- **PlantVillage** (Kaggle: `abdallahalidev/plantvillage-dataset`): 14 bitki, 38 sınıf, 54.305 görüntü.
  Fotoğraflar laboratuvarda, tek yaprak ve düz arka planla çekilmiş.
- **PlantDoc** (github.com/pratikkayal/PlantDoc-Dataset): internetten toplanmış saha fotoğrafları.
  Sınıfları PlantVillage sınıflarına eşlendi (`data/plantdoc.py`). Modelin sahadaki başarısını ölçmek ve
  saha ince ayarı için kullanıldı: 1.998 eğitim, 338 doğrulama, 236 test görüntüsü.

**Neden yaprak bazlı bölme?** PlantVillage'da aynı yaprağın farklı açılardan çekilmiş birden çok fotoğrafı
var. Veri rastgele bölününce aynı yaprak hem eğitimde hem testte bulunabiliyor ve model test sırasında
"tanıdığı" bir yaprağı görmüş oluyor. Bu yüzden veri, `leaf-map.json` dosyasıyla her fotoğraf kendi
yaprağına eşlenerek bölündü: %70 eğitim (38.116), %15 doğrulama (8.137), %15 test (8.052). Rastgele bölmede
MobileNetV3 %99,77 almıştı, yaprak bazlı bölmede %99,55 aldı. Aradaki fark küçük olsa da raporlanan sonuçlar
yaprak bazlı bölmeye göre.

## Model ve eğitim

İki mimari karşılaştırıldı: telefonda bile çalışabilecek kadar küçük **MobileNetV3-Large** (4,3 milyon
parametre, 17 MB) ve daha büyük **ResNet50** (23,6 milyon parametre, 95 MB). İkisi de ImageNet ağırlıklarıyla
başlatılıp iki aşamada eğitildi:

1. Omurga dondurulup sadece son sınıflandırma katmanı eğitilir (3 epoch, öğrenme oranı 1e-3).
2. Son bloklar açılıp düşük öğrenme oranıyla ince ayar yapılır (7 epoch, öğrenme oranı 1e-4).

Eğitimde rastgele kırpma, yatay/dikey çevirme, döndürme ve renk değişimi kullanıldı. Kayıp fonksiyonu
label smoothing (0,1) ile cross entropy, optimizer AdamW, öğrenme oranı cosine ile azaltıldı.

![MobileNetV3 eğitim eğrisi](docs/gorseller/egitim_egrisi.png)

Eğitim ve doğrulama doğruluğu birbirine yakın ilerliyor (son epoch'ta %99,8 ve %99,3), yani model ezber
yapmıyor. Son 2-3 epoch'ta doğrulama doğruluğu sabitlendiği için daha uzun eğitim gerekmedi.

### Saha ince ayarı

Sadece PlantVillage ile eğitilen model, saha fotoğraflarında %31-35 doğruluğa düştü. Laboratuvar
fotoğraflarında arka plan hep düz olduğu için model yaprağı arka plandan ayırmayı öğrenmek zorunda kalmıyor.
Bunu düzeltmek için model, PlantDoc eğitim görüntüleri ve arka planı değiştirilmiş PlantVillage
görüntüleriyle birkaç epoch daha eğitildi (`ml/ince_ayar.py`).

![Arka plan değiştirme](docs/gorseller/arka_plan.jpg)

Arka plan değiştirmede PlantVillage'ın segmentli (arka planı silinmiş) sürümündeki yaprak, bulanıklaştırılmış
bir saha fotoğrafının üzerine yerleştiriliyor (`ml/veri.py`, `ArkaPlanDegistir`). Böylece aynı yaprak her
epoch'ta farklı bir arka planla görülüyor.

## Sonuçlar

Laboratuvar: PlantVillage test kümesi (yaprak bazlı bölme, 8.052 görüntü). Saha: PlantDoc test kümesi
(236 görüntü). İkisini de modeller eğitimde hiç görmedi.

![Laboratuvar ve saha doğruluğu](docs/gorseller/lab_saha.png)

| Model | Lab doğruluk | Lab F1 | Saha doğruluk | Saha F1 | Parametre | Dosya | CPU süresi |
|---|---|---|---|---|---|---|---|
| MobileNetV3 (sadece PlantVillage) | %99,55 | 0,995 | %30,9 | 0,225 | 4,3 M | 17 MB | 38,6 ms |
| ResNet50 (sadece PlantVillage) | %99,29 | 0,991 | %35,2 | 0,233 | 23,6 M | 95 MB | 15,7 ms |
| MobileNetV3 + saha ince ayarı | %98,97 | 0,986 | %64,0 | 0,579 | 4,3 M | 17 MB | 38,4 ms |
| **ResNet50 + saha ince ayarı** | %98,51 | 0,980 | **%67,4** | **0,649** | 23,6 M | 95 MB | 12,9 ms |

- Saha ince ayarı saha doğruluğunu yaklaşık iki katına çıkardı, laboratuvar doğruluğu %99 civarında kaldı.
- Arayüzde varsayılan model, sahada en iyi sonucu veren ResNet50 + saha ince ayarı.
- Laboratuvardan sahaya bu büyüklükte bir düşüş literatürle uyumlu: Mohanty vd. (2016) PlantVillage'da
  %99 alan modelin farklı koşullarda çekilmiş fotoğraflarda yaklaşık %31'e düştüğünü bildirmiş.
- Ayrıntılı tablo `rapor/karsilastirma.md` dosyasında, `python -m ml.degerlendir` ile yeniden üretilir.

## Model nereye bakıyor? (Grad-CAM)

Yüksek doğruluk, modelin doğru şeye baktığını garanti etmez; arka plandaki bir ipucunu da ezberlemiş olabilir.
Bunu görmek için Grad-CAM (Selvaraju vd., 2017) kullanıldı: son evrişim katmanının çıktısı, tahmin edilen
sınıfın bu çıktıya göre gradyanıyla ağırlıklandırılır ve görüntünün üzerine ısı haritası olarak bindirilir.
Kırmızı bölgeler karara en çok katkı veren alanlardır (`ml/gradcam.py`).

![Grad-CAM karşılaştırması](docs/gorseller/gradcam.jpg)

*Soldan sağa: fotoğraf, sadece PlantVillage ile eğitilen ResNet50, saha ince ayarlı ResNet50. Üstteki iki
satır laboratuvar, alttaki üç satır saha fotoğrafı.*

- Laboratuvar fotoğraflarında iki model de lekelere ve yaprağın üzerine bakıyor; arka plandan ezber yok.
- Mısır ve kiraz fotoğraflarında sadece PlantVillage ile eğitilen modelin dikkati yaprak kenarına ve arka
  plana dağılıyor ve iki tahmini de yanlış. İnce ayarlı model aynı fotoğraflarda pas lekelerine ve yaprağın
  içine odaklanıyor ve ikisini de doğru biliyor.
- Son satırda toprak üzerinde birkaç yapraklı bir domates fidesi var. Burada eski model doğru, ince ayarlı
  model yanlış (biber diyor). Birden çok yapraklı karmaşık sahnelerde model hâlâ zorlanıyor.

Isı haritası arayüzde her tespitin yanında gösteriliyor. Tam karşılaştırma tablosu
`python scripts/gradcam_ornekleri.py` ile `rapor/gradcam_ornekler.png` olarak üretilir.

## Dayanıklılık testleri

Aktif modelin fotoğraf kalitesindeki bozulmalara tepkisi 300 laboratuvar test görüntüsünde ölçüldü
(`python scripts/model_testleri.py`, sonuçlar `rapor/model_testleri.md`).

| Durum | Doğruluk | Güven %60'ın altında kalan |
|---|---|---|
| Orijinal | %99,3 | %2,0 |
| Karanlık (%50) / aydınlık (%150) | %98,0 / %98,7 | %2,7 / %2,0 |
| 90° döndürülmüş | %98,0 | %2,7 |
| Düşük kaliteli JPEG (kalite 15) | %91,0 | %13,3 |
| Yakın çekim (görüntünün %60'ı) | %92,7 | %20,7 |
| Bulanık | %63,0 | %45,7 |

Model ışığa ve döndürmeye karşı dayanıklı, en zayıf olduğu durum bulanık fotoğraf. Bulanık fotoğraflarda
güven de düştüğü için arayüz bu durumların yaklaşık yarısında uyarı veriyor. Düz renkli ve rastgele gürültü
görüntülerinde güven her zaman %60'ın altında kaldı. Tek görüntünün tahmini Apple M serisi GPU'da
yaklaşık 9 ms sürüyor.

Birim testleri `tests/` klasöründe: `python tests/test_gradcam.py`.

## Veritabanı

![Veritabanı ilişki diyagramı](docs/gorseller/er_diyagrami.png)

12 tablo, üçüncü normal formda (3NF). Tespit kaydı merkezde; görüntü, model sürümü ve hastalık tablolarına
bağlı. Hastalık bilgisi (belirtiler, önlemler) her tespitte tekrar yazılmıyor, sadece kimliği tutuluyor.

| Tablo | İçerik |
|---|---|
| `bitki_turleri`, `hastaliklar` | 14 bitki ve 38 sınıf (etmen, belirtiler, kültürel önlemler, risk) |
| `ilaclar`, `ilaclama_onerileri` | Etken maddeler ve hangi hastalığa hangi öncelikle önerildiği |
| `kullanicilar`, `tarlalar` | Çiftçi/uzman ve tarla konumları |
| `goruntuler` | Yüklenen fotoğraflar (aynı fotoğraf SHA-256 ile tekrar kaydedilmez) |
| `model_surumleri` | Eğitilen modeller ve ölçümleri |
| `tespitler`, `tespit_olasiliklari` | Her tahmin ve ilk 3 olasılık |
| `geri_bildirimler` | Uzman düzeltmeleri (ileride yeniden eğitimde kullanılabilir) |
| `ilaclama_kayitlari` | Tarlada yapılan ilaçlamalar |

Veri bütünlüğü kısıtlarla korunuyor: yabancı anahtarlar, `CHECK` (güven 0-1 arasında, enlem -90 ile 90
arasında gibi) ve `UNIQUE` (aynı fotoğraf iki kez kaydedilmez). Raporlama için üç görünüm var:
`v_tespit_gecmisi`, `v_tespit_onerileri`, `v_bolgesel_ozet`.

**İlaç önerileri hakkında:** Öneriler etken madde düzeyinde ve eğitim amaçlıdır. Bir ürünün ilgili bitki
ve hastalık için Türkiye'de ruhsatlı olup olmadığı Tarım ve Orman Bakanlığı BKÜ veritabanından kontrol
edilmeli, doz ve hasat aralığı ürün etiketine göre uygulanmalıdır. Virüs hastalıkları ve turunçgil
yeşillenmesi (HLB) için kimyasal tedavi olmadığından sadece vektör kontrolü ve kültürel önlemler önerilir.

## Kurulum ve çalıştırma

Python 3.10 veya üstü gerekir. Eğitim Apple M serisi GPU'da (MPS) yapıldı; CUDA veya sadece CPU ile de çalışır.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

VS Code kullanıyorsanız `kurulum.py` dosyasını açıp Run düğmesine basmak da aynı işi yapar
(ortam, veritabanı, veri indirme ve kısa bir deneme eğitimi).

```bash
python -m database.init_db        # tabloları ve referans verisini oluşturur
python calistir.py                # veri indirme, bölme, eğitim, saha ince ayarı, karşılaştırma
python arayuz.py                  # web arayüzü: http://127.0.0.1:8000
```

`calistir.py` adımları sırayla çalıştırır ve biten adımları tekrar etmez; çıktılar `veri/loglar/`
altına yazılır. Tek bir adım da çalıştırılabilir, örneğin `python calistir.py egit_resnet`.
Adımları elle çalıştırmak için:

```bash
python -m data.indir_kaggle                     # PlantVillage
python -m data.indir_ek                         # leaf-map.json ve PlantDoc
python -m data.hazirla                          # yaprak bazlı bölme -> veri/bolme.csv
python -m data.plantdoc                         # PlantDoc eşlemesi -> veri/plantdoc.csv
python -m ml.egit --mimari mobilenet_v3_large
python -m ml.egit --mimari resnet50
python -m ml.ince_ayar --mimari resnet50
python -m ml.degerlendir --aktif-sec            # rapor/karsilastirma.md
python -m ml.tahmin yaprak.jpg --kullanici 1 --enlem 36.88 --boylam 30.70
```

API belgeleri arayüz çalışırken `http://127.0.0.1:8000/docs` adresinde. PostgreSQL için
`DB_URL=postgresql://kullanici:sifre@localhost:5432/tarim` ortam değişkenini ayarlayıp
`pip install "psycopg[binary]"` kurmak yeterli.

Veri seti (3,3 GB) ve eğitilmiş model dosyaları boyutları nedeniyle depoda yok; yukarıdaki adımlarla
indirilip yeniden üretilebilir.

## Sınırlılıklar

- **Saha doğruluğu %67.** Laboratuvar sonuçları yüksek olsa da gerçek tarla fotoğraflarında her üç tahminden
  biri yanlış. Bu yüzden sistem uzman kararının yerine değil, ön tarama aracı olarak düşünülmeli.
- **Tanımadığı bitkiyi reddetmiyor.** Model her fotoğrafı 38 sınıftan birine atıyor. Örneğin bir salatalık
  yaprağına %80 güvenle domates hastalığı diyebiliyor.
- **Tek zararlı sınıfı var.** Zararlı olarak sadece kırmızı örümcek tanınıyor; böcek zararları için ek veri
  seti (örneğin IP102) gerekir.
- **Bulanık fotoğraflarda zayıf.** Doğruluk %63'e düşüyor.
- **Birden çok yapraklı sahneler.** Model fotoğrafta tek yaprak olduğunu varsayıyor. Önce yaprağı bulan bir
  nesne tespit adımı (PlantDoc'taki kutu etiketleriyle eğitilebilir) bu sorunu ve saha doğruluğunu
  iyileştirebilir.

## Klasörler

```
config.py         ayarlar (yollar, veritabanı adresi, model ayarları)
calistir.py       tüm adımları sırayla çalıştırır
arayuz.py         web arayüzünü başlatır
kurulum.py        tek tıkla kurulum
database/         SQLite ve PostgreSQL şemaları, referans verisi, veritabanı sınıfı
data/             veri indirme, yaprak bazlı bölme, PlantDoc eşlemesi
ml/               model, eğitim, saha ince ayarı, değerlendirme, tahmin, Grad-CAM
app/              FastAPI servisi ve arayüz dosyaları (HTML, CSS, JS)
scripts/          demo, Grad-CAM karşılaştırma tablosu, dayanıklılık testleri
tests/            birim testleri
rapor/            karşılaştırma tablosu, Grad-CAM örnekleri, test sonuçları
docs/gorseller/   README görselleri
```

## Kaynaklar

- Hughes, D. P., Salathé, M. (2015). An open access repository of images on plant health to enable the
  development of mobile disease diagnostics. arXiv:1511.08060.
- Mohanty, S. P., Hughes, D. P., Salathé, M. (2016). Using deep learning for image-based plant disease
  detection. Frontiers in Plant Science, 7, 1419.
- Singh, D. vd. (2020). PlantDoc: A dataset for visual plant disease detection. CoDS-COMAD 2020.
- Selvaraju, R. R. vd. (2017). Grad-CAM: Visual explanations from deep networks via gradient-based
  localization. ICCV 2017.
- He, K. vd. (2016). Deep residual learning for image recognition. CVPR 2016.
- Howard, A. vd. (2019). Searching for MobileNetV3. ICCV 2019.

---

Aylin Manav (210709031) · Prof. Dr. Köksal Erentürk

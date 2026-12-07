# Tarımsal Ürünlerde Yaprak Hastalığı ve Zararlı Tespiti

Yaprak fotoğrafından hastalık veya zararlıyı tahmin eden, sonucu konum ve ilaçlama önerisiyle birlikte
ilişkisel bir veritabanına kaydeden bir sistem. Model tarafında CNN tabanlı transfer learning
(MobileNetV3 ve ResNet50) kullanıldı. Veritabanı SQLite ile çalışıyor, PostgreSQL şeması da var.

## Veri setleri

- **PlantVillage** (Kaggle: `abdallahalidev/plantvillage-dataset`): 14 bitki, 38 sınıf, yaklaşık 54 bin
  görüntü. 26 sınıf hastalık/zararlı, 12 sınıf sağlıklı yaprak. Fotoğraflar laboratuvarda, düz arka planla çekilmiş.
- **PlantDoc** (github.com/pratikkayal/PlantDoc-Dataset): internetten toplanmış saha fotoğrafları.
  Sınıfları PlantVillage sınıflarına eşlenerek (`data/plantdoc.py`) modelin sahadaki başarısını ölçmek
  ve saha ince ayarı için kullanıldı.

PlantVillage'da aynı yaprağın birden fazla fotoğrafı var. Rastgele bölünce aynı yaprak hem eğitimde hem
testte olabildiği için sonuç olduğundan iyi çıkıyor. Bu yüzden veri, `leaf-map.json` kullanılarak
yaprak bazında bölündü (%70 eğitim, %15 doğrulama, %15 test).

## Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

VS Code kullanıyorsanız `kurulum.py` dosyasını açıp Run düğmesine basmak da aynı işi yapar
(ortam, veritabanı, veri indirme ve kısa bir deneme eğitimi).

## Çalıştırma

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
python -m ml.ince_ayar --mimari mobilenet_v3_large
python -m ml.degerlendir --aktif-sec            # rapor/karsilastirma.md
python -m ml.tahmin yaprak.jpg --kullanici 1 --enlem 36.88 --boylam 30.70
```

PostgreSQL için `DB_URL=postgresql://kullanici:sifre@localhost:5432/tarim` ortam değişkenini ayarlayıp
`pip install "psycopg[binary]"` kurmak yeterli.

## Model

Her iki mimari de ImageNet ağırlıklarıyla başlatılıp iki aşamada eğitildi:

1. Omurga dondurulup sadece son sınıflandırma katmanı eğitilir (3 epoch, lr=1e-3).
2. Son bloklar açılıp düşük öğrenme oranıyla ince ayar yapılır (7 epoch, lr=1e-4).

Eğitimde rastgele kırpma, çevirme, döndürme ve renk değişimi kullanıldı. Kayıp fonksiyonu
label smoothing (0.1) ile cross entropy.

**Saha ince ayarı** (`ml/ince_ayar.py`): PlantVillage ile eğitilen model, PlantDoc eğitim
görüntüleri ve arka planı değiştirilmiş PlantVillage görüntüleriyle birkaç epoch daha eğitildi.
Arka plan değiştirmede PlantVillage'ın segmentli (arka planı silinmiş) sürümündeki yaprak,
bulanıklaştırılmış bir saha fotoğrafının üzerine yerleştiriliyor (`ml/veri.py`, `ArkaPlanDegistir`).

## Sonuçlar

Laboratuvar: PlantVillage test kümesi (yaprak bazlı bölme, 8.052 görüntü). Saha: PlantDoc test kümesi (236 görüntü).

| Model | Lab doğruluk | Lab F1 | Saha doğruluk | Parametre | Dosya |
|---|---|---|---|---|---|
| MobileNetV3 (sadece PlantVillage) | %99,55 | 0,995 | %30,9 | 4,3 M | 17 MB |
| ResNet50 (sadece PlantVillage) | %99,29 | 0,991 | %35,2 | 23,6 M | 95 MB |
| MobileNetV3 + saha ince ayarı | %98,97 | 0,986 | %64,0 | 4,3 M | 17 MB |
| ResNet50 + saha ince ayarı | %98,51 | 0,980 | %67,4 | 23,6 M | 95 MB |

Rastgele bölmeyle MobileNetV3 %99,77 almıştı; yaprak bazlı bölmede %99,55. Tahmin süresi ölçümleri için:
`python -m ml.degerlendir`.

## Veritabanı

| Tablo | İçerik |
|---|---|
| `bitki_turleri`, `hastaliklar` | 14 bitki ve 38 sınıf (etmen, belirtiler, kültürel önlemler, risk) |
| `ilaclar`, `ilaclama_onerileri` | Etken maddeler ve hangi hastalığa hangi öncelikle önerildiği |
| `kullanicilar`, `tarlalar` | Çiftçi/uzman ve tarla konumları |
| `goruntuler` | Yüklenen fotoğraflar (aynı fotoğraf SHA-256 ile tekrar kaydedilmez) |
| `model_surumleri` | Eğitilen modeller ve ölçümleri |
| `tespitler`, `tespit_olasiliklari` | Her tahmin ve ilk 3 olasılık |
| `geri_bildirimler` | Uzman düzeltmeleri |
| `ilaclama_kayitlari` | Tarlada yapılan ilaçlamalar |

Raporlama için üç görünüm var: `v_tespit_gecmisi`, `v_tespit_onerileri`, `v_bolgesel_ozet`.

## İlaç önerileri hakkında

Öneriler etken madde düzeyinde ve eğitim amaçlıdır. Bir ürünün ilgili bitki ve hastalık için
Türkiye'de ruhsatlı olup olmadığı Tarım ve Orman Bakanlığı BKÜ veritabanından kontrol edilmeli, doz ve
hasat aralığı ürün etiketine göre uygulanmalıdır. Virüs hastalıkları ve turunçgil yeşillenmesi (HLB)
için kimyasal tedavi olmadığından sadece vektör kontrolü ve kültürel önlemler önerilir.

## Klasörler

```
config.py         ayarlar
calistir.py       tüm adımları sırayla çalıştırır
arayuz.py         web arayüzünü başlatır
database/         şemalar, referans verisi, veritabanı sınıfı
data/             veri indirme, bölme, PlantDoc eşlemesi
ml/               model, eğitim, saha ince ayarı, değerlendirme, tahmin
app/              FastAPI servisi ve arayüz dosyaları
scripts/          demo ve deneme betikleri
```

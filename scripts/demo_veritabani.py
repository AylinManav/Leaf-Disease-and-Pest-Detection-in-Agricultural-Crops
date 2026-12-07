"""
Model eğitilmeden önce veritabanı akışını uçtan uca dener:
şema, referans verisi, kullanıcı/tarla, sahte model, tespitler, öneriler, geri bildirim ve raporlar.

Kullanım:  python -m scripts.demo_veritabani      (geçici bellek içi SQLite kullanır)
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from database.db import Veritabani
from database.seed_data import HASTALIKLAR


def main(url="sqlite:///:memory:"):
    db = Veritabani(url)
    db.semayi_olustur()
    db.referans_verisini_yukle()
    db.referans_verisini_yukle()          # tekrar çalıştırılabilir (idempotent) olmalı

    ahmet = db.kullanici_ekle("Ahmet Yılmaz", "ahmet@ornek.com", rol="ciftci")
    uzman = db.kullanici_ekle("Dr. Ayşe Kaya", "ayse@ornek.com", rol="uzman")
    sera = db.tarla_ekle(ahmet, "Kumluca Sera-1", "Antalya", "Kumluca", 36.37, 30.29, 2.5, "Tomato")
    patates = db.tarla_ekle(ahmet, "Ödemiş Parsel-7", "İzmir", "Ödemiş", 38.23, 27.97, 12, "Potato")

    # Kaggle klasör adlarıyla (farklı yazım) eşleme testi
    siniflar = [h["sinif_kodu"] for h in HASTALIKLAR]
    siniflar[siniflar.index("Corn_(maize)___Common_rust_")] = "Corn___Common_rust"
    harita = db.sinif_haritasi(siniflar)
    assert len(harita) == 38
    mid = db.model_kaydet("mobilenet_v3_large", "demo", "modeller/demo.pt", 38, 0.97, 0.96)

    def hid(kod):
        return db.tek("SELECT hastalik_id FROM hastaliklar WHERE sinif_kodu = ?", (kod,))["hastalik_id"]

    ornekler = [
        (sera, "Tomato___Late_blight", 0.91, "Tomato___Early_blight", 0.05, "Tomato___healthy", 0.02),
        (sera, "Tomato___Spider_mites Two-spotted_spider_mite", 0.84, "Tomato___Target_Spot", 0.09, "Tomato___healthy", 0.04),
        (sera, "Tomato___Tomato_Yellow_Leaf_Curl_Virus", 0.52, "Tomato___Tomato_mosaic_virus", 0.31, "Tomato___healthy", 0.10),
        (patates, "Potato___Late_blight", 0.95, "Potato___Early_blight", 0.03, "Potato___healthy", 0.01),
    ]
    tespitler = []
    for i, (tarla, k1, p1, k2, p2, k3, p3) in enumerate(ornekler):
        tespitler.append(db.tespit_kaydet(
            kullanici_id=ahmet, dosya_yolu=f"veri/yuklemeler/ornek{i}.jpg",
            sha256=hashlib.sha256(f"ornek{i}".encode()).hexdigest(), model_id=mid, tarla_id=tarla,
            olasiliklar=[(hid(k1), p1), (hid(k2), p2), (hid(k3), p3)], sure_ms=42.0))

    # Uzman, düşük güvenli TYLCV tespitini düzeltir
    print("Geri bildirim durumu:", db.geri_bildirim(tespitler[2], uzman, "Tomato___Tomato_mosaic_virus", "Mozaik deseni belirgin"))
    db.ilaclama_kaydet(sera, "Simoksanil", "2026-12-08", tespit_id=tespitler[0], doz="Etiket dozu")

    d = db.tespit_detayi(tespitler[0])
    print(f"\nTespit #{tespitler[0]}: {d['ozet']['teshis']} (%{d['ozet']['guven_yuzde']}), {d['ozet']['il']}/{d['ozet']['ilce']}")
    print("Önerilen ilaçlama:")
    for r in d["ilaclama_onerileri"]:
        print(f"  {r['oncelik']}. {r['etken_madde']:<22} {r['etki_kodu']:<9} {r['uygulama_zamani']}")
    print("Kültürel önlem:", d["hastalik"]["kulturel_onlemler"])

    print("\nTespit geçmişi:")
    for r in db.gecmis("Ahmet Yılmaz"):
        print(f"  #{r['tespit_id']} {r['tarla_adi']:<16} {r['teshis']:<42} %{r['guven_yuzde']:<5} {r['durum']}")

    print("\nBölgesel özet:")
    for r in db.bolgesel_ozet():
        print(f"  {r['il']}/{r['ilce']:<9} {r['teshis']:<42} {r['tespit_sayisi']} tespit")

    # Bütünlük kontrolleri
    for sql, params in [("INSERT INTO tespitler(goruntu_id, model_id, hastalik_id, guven) VALUES (?,?,?,?)", (1, mid, hid("Tomato___healthy"), 1.5)),
                        ("INSERT INTO tespitler(goruntu_id, model_id, hastalik_id, guven) VALUES (?,?,?,?)", (999, mid, 1, 0.5))]:
        try:
            db.calistir(sql, params)
            raise AssertionError("Kısıt çalışmadı!")
        except AssertionError:
            raise
        except Exception as e:
            db._conn.rollback()
            print(f"Kısıt engelledi: {type(e).__name__}")
    print("\nTüm demo adımları başarılı.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sqlite:///:memory:")

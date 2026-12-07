"""Test bölümünden rastgele birkaç görüntüyü aktif modelle tahmin edip veritabanına kaydeder."""
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C
from database.db import Veritabani
from ml.tahmin import Tahminci, yazdir

db = Veritabani()
k = db.tek("SELECT kullanici_id FROM kullanicilar WHERE eposta = ?", ("demo@tarim.local",))
kid = k["kullanici_id"] if k else db.kullanici_ekle("Demo Çiftçi", "demo@tarim.local")
t = db.tek("SELECT tarla_id FROM tarlalar WHERE kullanici_id = ? AND tarla_adi = ?", (kid, "Demo Tarla"))
tid = t["tarla_id"] if t else db.tarla_ekle(kid, "Demo Tarla", "Antalya", "Kumluca", 36.37, 30.29, 5, "Tomato")

with open(C.BOLME_DOSYASI, encoding="utf-8") as fh:
    test = [r for r in csv.DictReader(fh) if r["bolum"] == "test"]
tahminci = Tahminci(db)
for r in random.Random(0).sample(test, 3):
    print(f"\nGerçek sınıf: {r['etiket']}")
    yazdir(tahminci.tespit(C.KOK / r["yol"], kid, tid))
print(f"\nVeritabanındaki toplam tespit: {db.tek('SELECT COUNT(*) AS n FROM tespitler')['n']}")

"""
Veri setini tarar ve train / val / test bölmesini veri/bolme.csv dosyasına yazar.
Görüntüler kopyalanmaz, yollar proje köküne göre göreli tutulur.

PlantVillage'da aynı yaprağın birden fazla fotoğrafı var. Rastgele bölünce aynı yaprak
hem eğitimde hem testte olabiliyor ve test skoru şişiyor. Bu yüzden varsayılan olarak
leaf-map.json kullanılıp yaprak bazında bölünür (python -m data.indir_ek ile iner).
Eşlemesi olmayan görüntüler tek başına bir grup sayılır.

Kullanım:
  python -m data.hazirla               # yaprak bazlı (önerilen)
  python -m data.hazirla --rastgele    # eski yöntem, karşılaştırma için
"""
import argparse
import csv
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from config import BOLME_DOSYASI, HAM_VERI_DIZINI, KAGGLE_VERI_SETLERI, KOK, VARSAYILAN_VERI_SETI

UZANTILAR = {".jpg", ".jpeg", ".png", ".bmp"}
TOHUM = 42
ORANLAR = (0.70, 0.15, 0.15)


def sinif_klasorleri(kok: Path):
    return sorted(d for d in kok.rglob("*") if d.is_dir() and "___" in d.name
                  and any(f.suffix.lower() in UZANTILAR for f in d.iterdir()))


def goruntuler(d: Path):
    return sorted(f for f in d.iterdir() if f.suffix.lower() in UZANTILAR)


def yaprak_haritasi():
    yol = HAM_VERI_DIZINI / "leaf-map.json"
    if not yol.exists():
        return None
    harita = {}
    for anahtar, degerler in json.loads(yol.read_text()).items():
        for d in degerler:
            sinif, yaprak = d.split(":::")
            harita[(sinif, anahtar.lower())] = yaprak
    return harita


def grup_anahtari(f: Path, sinif: str, harita):
    # dosya adı: <uuid>___<kod>.JPG  ->  leaf-map anahtarı: <kod> (küçük harf)
    kod = f.stem.split("___")[-1].lower()
    yaprak = harita.get((sinif, kod)) if harita else None
    return f"{sinif}/{yaprak}" if yaprak else f"tek/{f.name}"


def bol(klasorler, harita, rastgele: bool):
    rng = random.Random(TOHUM)
    eslesen = toplam = 0
    for d in klasorler:
        gruplar = defaultdict(list)
        for f in goruntuler(d):
            g = f"tek/{f.name}" if rastgele else grup_anahtari(f, d.name, harita)
            eslesen += not g.startswith("tek/")
            gruplar[g].append(f)
        anahtarlar = sorted(gruplar)
        rng.shuffle(anahtarlar)
        n = sum(len(v) for v in gruplar.values())
        toplam += n
        sayac = 0
        for g in anahtarlar:
            oran = sayac / n
            bolum = "train" if oran < ORANLAR[0] else "val" if oran < ORANLAR[0] + ORANLAR[1] else "test"
            for f in gruplar[g]:
                yield f, d.name, bolum
            sayac += len(gruplar[g])
    print(f"Yaprak eşlemesi bulunan görüntü: {eslesen}/{toplam}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--veri-seti", default=VARSAYILAN_VERI_SETI, choices=KAGGLE_VERI_SETLERI)
    ap.add_argument("--rastgele", action="store_true", help="yaprak gruplamasını kullanma")
    a = ap.parse_args()

    kok = HAM_VERI_DIZINI / a.veri_seti
    if not kok.exists():
        sys.exit(f"Önce: python -m data.indir_kaggle --veri-seti {a.veri_seti}")
    klasorler = [d for d in sinif_klasorleri(kok) if "color" in d.parts] or sinif_klasorleri(kok)

    harita = None if a.rastgele else yaprak_haritasi()
    if not a.rastgele and harita is None:
        sys.exit("leaf-map.json yok. Önce: python -m data.indir_ek  (ya da --rastgele)")

    satirlar = list(bol(klasorler, harita, a.rastgele))
    BOLME_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    with open(BOLME_DOSYASI, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["yol", "etiket", "bolum"])
        w.writerows((os.path.relpath(f, KOK), e, b) for f, e, b in satirlar)
    print(f"{len(satirlar)} görüntü, {len({e for _, e, _ in satirlar})} sınıf -> {BOLME_DOSYASI}")
    print("Bölümler:", dict(Counter(b for _, _, b in satirlar)))
    yontem = "rastgele" if a.rastgele else "yaprak"
    (BOLME_DOSYASI.parent / "bolme_bilgi.json").write_text(json.dumps({"yontem": yontem}))
    print("Yöntem:", yontem)


if __name__ == "__main__":
    main()

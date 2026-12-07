"""
PlantDoc (saha fotoğrafları) sınıflarını PlantVillage sınıflarına eşler ve veri/plantdoc.csv yazar.
PlantDoc'un kendi train/test ayrımı korunur; train'in %15'i ince ayar sırasında doğrulama için ayrılır.
Karşılığı olmayan sınıflar atlanır.

Kullanım: python -m data.plantdoc
"""
import csv
import os
import random
import re
import sys
from collections import Counter

from config import HAM_VERI_DIZINI, KOK

PLANTDOC_CSV = KOK / "veri" / "plantdoc.csv"

# PlantDoc klasör adı (küçük harf, tek boşluk) -> PlantVillage sınıfı
ESLEME = {
    "apple scab leaf": "Apple___Apple_scab",
    "apple leaf": "Apple___healthy",
    "apple rust leaf": "Apple___Cedar_apple_rust",
    "bell_pepper leaf": "Pepper,_bell___healthy",
    "bell_pepper leaf spot": "Pepper,_bell___Bacterial_spot",
    "blueberry leaf": "Blueberry___healthy",
    "cherry leaf": "Cherry_(including_sour)___healthy",
    "corn gray leaf spot": "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "corn leaf blight": "Corn_(maize)___Northern_Leaf_Blight",
    "corn rust leaf": "Corn_(maize)___Common_rust_",
    "peach leaf": "Peach___healthy",
    "potato leaf": "Potato___healthy",
    "potato leaf early blight": "Potato___Early_blight",
    "potato leaf late blight": "Potato___Late_blight",
    "raspberry leaf": "Raspberry___healthy",
    "soyabean leaf": "Soybean___healthy",
    "soybean leaf": "Soybean___healthy",
    "squash powdery mildew leaf": "Squash___Powdery_mildew",
    "strawberry leaf": "Strawberry___healthy",
    "tomato early blight leaf": "Tomato___Early_blight",
    "tomato septoria leaf spot": "Tomato___Septoria_leaf_spot",
    "tomato leaf": "Tomato___healthy",
    "tomato leaf bacterial spot": "Tomato___Bacterial_spot",
    "tomato leaf late blight": "Tomato___Late_blight",
    "tomato leaf mosaic virus": "Tomato___Tomato_mosaic_virus",
    "tomato leaf yellow virus": "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "tomato mold leaf": "Tomato___Leaf_Mold",
    "tomato two spotted spider mites leaf": "Tomato___Spider_mites Two-spotted_spider_mite",
    "grape leaf": "Grape___healthy",
    "grape leaf black rot": "Grape___Black_rot",
}
UZANTILAR = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def anahtar(ad: str) -> str:
    return re.sub(r"\s+", " ", ad.strip().lower())


def main():
    kok = HAM_VERI_DIZINI / "plantdoc"
    if not kok.exists():
        sys.exit("Önce: python -m data.indir_ek")
    rng = random.Random(42)
    satirlar, atlanan = [], Counter()
    for bolum in ("train", "test"):
        for d in sorted(p for p in (kok / bolum).iterdir() if p.is_dir()):
            hedef = ESLEME.get(anahtar(d.name))
            dosyalar = sorted(f for f in d.iterdir() if f.suffix.lower() in UZANTILAR)
            if not hedef:
                atlanan[d.name] += len(dosyalar)
                continue
            if bolum == "train":
                rng.shuffle(dosyalar)
                n_val = max(1, int(len(dosyalar) * 0.15))
                satirlar += [(f, hedef, "val" if i < n_val else "train") for i, f in enumerate(dosyalar)]
            else:
                satirlar += [(f, hedef, "test") for f in dosyalar]

    with open(PLANTDOC_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["yol", "etiket", "bolum"])
        w.writerows((os.path.relpath(f, KOK), e, b) for f, e, b in satirlar)
    print(f"{len(satirlar)} görüntü, {len({e for _, e, _ in satirlar})} sınıf -> {PLANTDOC_CSV}")
    print("Bölümler:", dict(Counter(b for _, _, b in satirlar)))
    if atlanan:
        print("Eşlenmeyen klasörler:", dict(atlanan))


if __name__ == "__main__":
    main()

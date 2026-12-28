"""
Grad-CAM örnek tablosu: laboratuvar (PlantVillage) ve saha (PlantDoc) test görüntülerinde,
yalnızca PlantVillage ile eğitilen model ile saha ince ayarlı modelin nereye baktığını karşılaştırır.

Kullanım:  python scripts/gradcam_ornekleri.py [--mimari resnet50] [--adet 4]
Çıktı:     rapor/gradcam_ornekler.png
"""
import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import torch
from PIL import Image, ImageDraw, ImageFont

import config as C
from ml.gradcam import GradCAM, modelin_gordugu, ust_uste
from ml.model import donusumler, model_olustur

KARE = 224
BASLIK = 34
YAZI = 40


def yukle(dosya: Path):
    paket = torch.load(dosya, map_location="cpu")
    m = model_olustur(paket["mimari"], len(paket["siniflar"]), onegitimli=False)
    m.load_state_dict(paket["durum"])
    m.eval()
    return m, paket["siniflar"], paket["mimari"]


def ornek_sec(csv_yolu: Path, adet: int, tohum: int = 7):
    with open(csv_yolu, newline="", encoding="utf-8") as f:
        satirlar = [r for r in csv.DictReader(f) if r["bolum"] == "test"]
    random.Random(tohum).shuffle(satirlar)
    secilen, gorulen = [], set()
    for r in satirlar:                       # her sınıftan en fazla bir görüntü
        if r["etiket"] not in gorulen and (C.KOK / r["yol"]).exists():
            secilen.append(r)
            gorulen.add(r["etiket"])
        if len(secilen) == adet:
            break
    return secilen


def kisa(kod: str) -> str:
    bitki, _, hastalik = kod.partition("___")
    bitki = bitki.split("_")[0].rstrip(",")
    hastalik = hastalik.replace("_", " ")
    if hastalik.lower().startswith(bitki.lower() + " "):
        hastalik = hastalik[len(bitki) + 1:]
    return f"{bitki}: {hastalik}"[:32]


def yazi_tipi(boyut: int):
    """Türkçe harfleri gösterebilen bir TrueType yazı tipi arar, bulamazsa varsayılanı kullanır."""
    for yol in ["/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
                "/System/Library/Fonts/Helvetica.ttc", "C:/Windows/Fonts/arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(yol, boyut)
        except OSError:
            continue
    return ImageFont.load_default(size=boyut)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mimari", default="resnet50")
    ap.add_argument("--adet", type=int, default=4)
    a = ap.parse_args()

    taban_dosya = sorted(C.MODEL_DIZINI.glob(f"{a.mimari}_*_yaprak.pt"))[-1]
    saha_dosya = sorted(C.MODEL_DIZINI.glob(f"{a.mimari}_*_yaprak_saha.pt"))[-1]
    modeller = []
    for ad, dosya in [("Sadece PlantVillage", taban_dosya), ("Saha ince ayarlı", saha_dosya)]:
        m, siniflar, mimari = yukle(dosya)
        modeller.append((ad, m, siniflar, GradCAM(m, mimari)))
    _, tf = donusumler(KARE)

    ornekler = [("Lab", r) for r in ornek_sec(C.BOLME_DOSYASI, a.adet)] + \
               [("Saha", r) for r in ornek_sec(C.KOK / "veri" / "plantdoc.csv", a.adet)]

    font = yazi_tipi(14)
    kalin = yazi_tipi(16)
    sutunlar = ["Görüntü"] + [m[0] for m in modeller]
    tuval = Image.new("RGB", (KARE * len(sutunlar), BASLIK + len(ornekler) * (KARE + YAZI)), "white")
    ciz = ImageDraw.Draw(tuval)
    for j, s in enumerate(sutunlar):
        ciz.text((j * KARE + KARE / 2, BASLIK / 2), s, fill="black", font=kalin, anchor="mm")

    for i, (tur, r) in enumerate(ornekler):
        y = BASLIK + i * (KARE + YAZI)
        img = Image.open(C.KOK / r["yol"]).convert("RGB")
        kirpik = modelin_gordugu(img, KARE)
        tuval.paste(kirpik, (0, y))
        ciz.text((6, y + KARE + 4), f"{tur} · gerçek:", fill="#555", font=font)
        ciz.text((6, y + KARE + 21), kisa(r["etiket"]), fill="black", font=font)
        x = tf(img).unsqueeze(0)
        for j, (_, m, siniflar, cam) in enumerate(modeller, start=1):
            harita, sinif = cam.harita(x)
            tuval.paste(ust_uste(kirpik, harita), (j * KARE, y))
            dogru = siniflar[sinif] == r["etiket"]
            ciz.text((j * KARE + 6, y + KARE + 4), "doğru" if dogru else "yanlış",
                     fill="#1a7f37" if dogru else "#b00020", font=font)
            ciz.text((j * KARE + 6, y + KARE + 21), kisa(siniflar[sinif]), fill="black", font=font)

    cikti = C.KOK / "rapor" / "gradcam_ornekler.png"
    cikti.parent.mkdir(exist_ok=True)
    tuval.save(cikti)
    print("Kaydedildi:", cikti)


if __name__ == "__main__":
    main()

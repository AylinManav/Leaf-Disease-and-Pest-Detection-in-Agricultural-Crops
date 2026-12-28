"""
Aktif modelin dayanıklılık testleri.

1. Laboratuvar (PlantVillage test) ve saha (PlantDoc test) doğruluğu
2. Bozulmalar: karanlık/aydınlık, döndürme, bulanıklık, düşük kaliteli JPEG, yakın çekim
3. Alakasız görüntüler (düz renk, gürültü): model ne kadar emin davranıyor?
4. Tek görüntü tahmin süresi

Kullanım:  python scripts/model_testleri.py [--lab 300]
Çıktı:     rapor/model_testleri.md
"""
import argparse
import csv
import io
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import torch
from PIL import Image, ImageEnhance, ImageFilter

import config as C
from database.db import Veritabani
from ml.model import donusumler, model_olustur


def jpeg(img, kalite):
    b = io.BytesIO()
    img.save(b, "JPEG", quality=kalite)
    return Image.open(io.BytesIO(b.getvalue())).convert("RGB")


def yakin(img, oran=0.6):
    w, h = img.size
    dw, dh = int(w * oran), int(h * oran)
    return img.crop(((w - dw) // 2, (h - dh) // 2, (w + dw) // 2, (h + dh) // 2))


BOZULMALAR = {
    "Orijinal": lambda im: im,
    "Karanlık (%50)": lambda im: ImageEnhance.Brightness(im).enhance(0.5),
    "Aydınlık (%150)": lambda im: ImageEnhance.Brightness(im).enhance(1.5),
    "90° döndürülmüş": lambda im: im.rotate(90, expand=True),
    "Bulanık": lambda im: im.filter(ImageFilter.GaussianBlur(3)),
    "JPEG kalite 15": lambda im: jpeg(im, 15),
    "Yakın çekim (%60)": yakin,
}


def oku(yol, bolum="test"):
    with open(yol, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["bolum"] == bolum and (C.KOK / r["yol"]).exists()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", type=int, default=300, help="denenecek PlantVillage test görüntüsü sayısı")
    a = ap.parse_args()

    db = Veritabani()
    kayit = db.aktif_model()
    paket = torch.load(C.KOK / kayit["dosya_yolu"], map_location="cpu")
    siniflar = paket["siniflar"]
    cihaz = "mps" if torch.backends.mps.is_available() else "cpu"
    model = model_olustur(paket["mimari"], len(siniflar), onegitimli=False)
    model.load_state_dict(paket["durum"])
    model.eval().to(cihaz)
    _, tf = donusumler(paket.get("goruntu_boyutu", C.GORUNTU_BOYUTU))
    indeks = {s: i for i, s in enumerate(siniflar)}

    @torch.no_grad()
    def tahmin(goruntuler):
        x = torch.stack([tf(g) for g in goruntuler]).to(cihaz)
        p = torch.softmax(model(x), 1).cpu()
        guven, sinif = p.max(1)
        return sinif.numpy(), guven.numpy()

    def degerlendir(ornekler, bozulma=lambda im: im, parti=32):
        dogru, guvenler, dusuk = 0, [], 0
        for i in range(0, len(ornekler), parti):
            grup = ornekler[i:i + parti]
            imgs = [bozulma(Image.open(C.KOK / r["yol"]).convert("RGB")) for r in grup]
            s, g = tahmin(imgs)
            for r, ss, gg in zip(grup, s, g):
                dogru += int(ss == indeks[r["etiket"]])
                guvenler.append(gg)
                dusuk += int(gg < C.GUVEN_ESIGI)
        n = len(ornekler)
        return dogru / n, float(np.mean(guvenler)), dusuk / n

    rnd = random.Random(1)
    lab = oku(C.BOLME_DOSYASI)
    rnd.shuffle(lab)
    lab = lab[:a.lab]
    saha = oku(C.KOK / "veri" / "plantdoc.csv")
    t0 = time.time()

    satirlar = [f"# Model testleri\n",
                f"- Model: {kayit['mimari']} ({kayit['surum']}), cihaz: {cihaz}",
                f"- Laboratuvar örneği: {len(lab)} PlantVillage test görüntüsü (rastgele, tohum 1)",
                f"- Saha: {len(saha)} PlantDoc test görüntüsü",
                f"- Güven eşiği: %{C.GUVEN_ESIGI * 100:.0f} (altında arayüz \"uzmana danışın\" uyarısı verir)\n",
                "## 1. Laboratuvar ve saha\n",
                "| Küme | Doğruluk | Ortalama güven | Eşik altı oranı |", "|---|---|---|---|"]
    for ad, ornek in [("Laboratuvar", lab), ("Saha", saha)]:
        d, g, du = degerlendir(ornek)
        satirlar.append(f"| {ad} | %{d * 100:.1f} | %{g * 100:.1f} | %{du * 100:.1f} |")
        print(ad, f"{d:.3f}")

    satirlar += ["\n## 2. Bozulmalara dayanıklılık (laboratuvar örneği)\n",
                 "| Bozulma | Doğruluk | Ortalama güven | Eşik altı oranı |", "|---|---|---|---|"]
    for ad, f in BOZULMALAR.items():
        d, g, du = degerlendir(lab, f)
        satirlar.append(f"| {ad} | %{d * 100:.1f} | %{g * 100:.1f} | %{du * 100:.1f} |")
        print(ad, f"{d:.3f}")

    # Alakasız görüntüler: bunlara düşük güven vermesi beklenir
    np_rnd = np.random.default_rng(0)
    alakasiz = {
        "Düz beyaz": [Image.new("RGB", (256, 256), "white")],
        "Düz siyah": [Image.new("RGB", (256, 256), "black")],
        "Düz yeşil": [Image.new("RGB", (256, 256), (60, 140, 60))],
        "Rastgele gürültü (10 adet)": [Image.fromarray(np_rnd.integers(0, 256, (256, 256, 3), dtype=np.uint8))
                                       for _ in range(10)],
    }
    satirlar += ["\n## 3. Alakasız görüntüler\n",
                 "Model her girdiyi 38 sınıftan birine atar. Burada istenen, güvenin eşiğin altında kalmasıdır.\n",
                 "| Görüntü | En olası sınıf | Güven | Eşiğin altında mı? |", "|---|---|---|---|"]
    for ad, imgs in alakasiz.items():
        s, g = tahmin(imgs)
        en = int(np.argmax(g))
        altta = (g < C.GUVEN_ESIGI).mean()
        satirlar.append(f"| {ad} | {siniflar[s[en]]} | %{g.max() * 100:.1f} (en yüksek) | "
                        f"{'evet' if altta == 1 else f'%{altta * 100:.0f} evet'} |")

    # Süre
    img = Image.open(C.KOK / lab[0]["yol"]).convert("RGB")
    for _ in range(5):
        tahmin([img])
    sureler = []
    for _ in range(30):
        t = time.perf_counter()
        tahmin([img])
        sureler.append((time.perf_counter() - t) * 1000)
    satirlar += ["\n## 4. Süre\n",
                 f"Tek görüntü (ön işleme dahil, {cihaz}): ortanca {np.median(sureler):.1f} ms, "
                 f"en kötü {max(sureler):.1f} ms (30 deneme)\n",
                 f"_Testlerin toplam süresi: {time.time() - t0:.0f} sn_"]

    cikti = C.KOK / "rapor" / "model_testleri.md"
    cikti.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    print("Kaydedildi:", cikti)


if __name__ == "__main__":
    main()

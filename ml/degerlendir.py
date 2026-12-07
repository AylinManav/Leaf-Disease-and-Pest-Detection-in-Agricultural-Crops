"""
Yaprak bazlı bölmeyle eğitilmiş tüm modelleri aynı koşullarda karşılaştırır:
  - PlantVillage test (laboratuvar) doğruluk / makro F1
  - PlantDoc test (saha) doğruluk / makro F1
  - parametre sayısı, dosya boyutu, tek görüntü tahmin süresi (CPU ve varsa MPS/GPU)
Sonuç: rapor/karsilastirma.md, rapor/karsilastirma.csv ve model_surumleri tablosu.

python -m ml.degerlendir             # sadece ölç
python -m ml.degerlendir --aktif-sec # sahada en iyi modeli aktif yap
"""
import argparse
import csv
import sys
import time

import torch
import torch.nn as nn
from sklearn.metrics import f1_score

import config as C
from data.plantdoc import PLANTDOC_CSV
from database.db import Veritabani
from ml.egit import bir_epoch, cihaz_sec
from ml.model import donusumler, model_olustur
from ml.veri import csv_oku, yukleyici

RAPOR_DIZINI = C.KOK / "rapor"


@torch.no_grad()
def sure_olc(model, cihaz, tekrar=50):
    model.eval().to(cihaz)
    x = torch.randn(1, 3, C.GORUNTU_BOYUTU, C.GORUNTU_BOYUTU, device=cihaz)
    for _ in range(10):
        model(x)
    if cihaz.type == "mps":
        torch.mps.synchronize()
    t0 = time.perf_counter()
    for _ in range(tekrar):
        model(x)
    if cihaz.type == "mps":
        torch.mps.synchronize()
    elif cihaz.type == "cuda":
        torch.cuda.synchronize()
    return (time.perf_counter() - t0) / tekrar * 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aktif-sec", action="store_true")
    a = ap.parse_args()

    db = Veritabani()
    cihaz = cihaz_sec()
    _, deg_tf = donusumler(C.GORUNTU_BOYUTU)
    pv = csv_oku(C.BOLME_DOSYASI)
    pd = csv_oku(PLANTDOC_CSV) if PLANTDOC_CSV.exists() else None
    kayip_fn = nn.CrossEntropyLoss()

    sonuclar = []
    for m in db.sorgu("SELECT * FROM model_surumleri ORDER BY model_id"):
        yol = C.KOK / m["dosya_yolu"]
        if not yol.exists():
            continue
        paket = torch.load(yol, map_location="cpu")
        if paket.get("bolme") != "yaprak":
            continue          # rastgele bölmeyle eğitilenler bu test setinde adil ölçülemez
        siniflar = paket["siniflar"]
        idx = {s: i for i, s in enumerate(siniflar)}
        model = model_olustur(paket["mimari"], len(siniflar), onegitimli=False)
        model.load_state_dict(paket["durum"])
        model.to(cihaz)

        _, lab, y, t = bir_epoch(model, yukleyici(pv["test"], idx, deg_tf, 64, 4), kayip_fn, cihaz)
        lab_f1 = f1_score(y, t, average="macro")
        saha = saha_f1 = None
        if pd:
            _, saha, y, t = bir_epoch(model, yukleyici(pd["test"], idx, deg_tf, 32, 2), kayip_fn, cihaz)
            saha_f1 = f1_score(y, t, average="macro")
        cpu_ms = sure_olc(model, torch.device("cpu"), tekrar=20)
        hiz_ms = sure_olc(model, cihaz) if cihaz.type != "cpu" else None

        s = dict(model_id=m["model_id"], model=f"{paket['mimari']} ({'saha ince ayarlı' if paket.get('saha') else 'PlantVillage'})",
                 surum=m["surum"], lab_dogruluk=lab, lab_f1=lab_f1, saha_dogruluk=saha, saha_f1=saha_f1,
                 parametre_m=sum(p.numel() for p in model.parameters()) / 1e6,
                 boyut_mb=yol.stat().st_size / 1e6, cpu_ms=cpu_ms, gpu_ms=hiz_ms)
        sonuclar.append(s)
        db.calistir("UPDATE model_surumleri SET dogruluk = ?, f1_makro = ?, saha_dogruluk = ?, saha_f1 = ?, "
                    "boyut_mb = ?, cikarim_ms = ? WHERE model_id = ?",
                    (lab, lab_f1, saha, saha_f1, s["boyut_mb"], cpu_ms, m["model_id"]))
        db._conn.commit()
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()})

    if not sonuclar:
        sys.exit("Karşılaştırılacak model yok.")

    RAPOR_DIZINI.mkdir(exist_ok=True)
    with open(RAPOR_DIZINI / "karsilastirma.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sonuclar[0]))
        w.writeheader()
        w.writerows(sonuclar)

    def yuzde(v):
        return "-" if v is None else f"%{v * 100:.2f}"

    def sayi(v, bicim, birim=""):
        return "-" if v is None else format(v, bicim) + birim

    satirlar = ["| Model | Lab doğruluk | Lab F1 | Saha doğruluk | Saha F1 | Parametre | Boyut | CPU süresi | GPU (MPS) süresi |",
                "|---|---|---|---|---|---|---|---|---|"]
    for s in sonuclar:
        satirlar.append(" | ".join([
            f"| {s['model']}", yuzde(s["lab_dogruluk"]), sayi(s["lab_f1"], ".3f"), yuzde(s["saha_dogruluk"]),
            sayi(s["saha_f1"], ".3f"), sayi(s["parametre_m"], ".1f", " M"), sayi(s["boyut_mb"], ".1f", " MB"),
            sayi(s["cpu_ms"], ".1f", " ms"), sayi(s["gpu_ms"], ".1f", " ms") + " |"]))
    metin = "\n".join([
        "# Model karşılaştırması", "",
        f"- Laboratuvar: PlantVillage test kümesi, yaprak bazlı bölme ({len(pv['test'])} görüntü)",
        f"- Saha: PlantDoc test kümesi ({len(pd['test']) if pd else 0} görüntü, PlantVillage sınıflarına eşlenmiş)",
        "- Süreler: tek görüntü (batch=1), 224x224", "",
        *satirlar, ""])
    (RAPOR_DIZINI / "karsilastirma.md").write_text(metin, encoding="utf-8")
    print("\n" + metin)

    if a.aktif_sec:
        uygun = [s for s in sonuclar if s["lab_dogruluk"] >= 0.95 and s["saha_dogruluk"] is not None] or sonuclar
        en_iyi = max(uygun, key=lambda s: (s["saha_dogruluk"] or 0, s["lab_dogruluk"]))
        db.calistir("UPDATE model_surumleri SET aktif = 0 WHERE aktif = 1")
        db.calistir("UPDATE model_surumleri SET aktif = 1 WHERE model_id = ?", (en_iyi["model_id"],))
        db._conn.commit()
        print(f"Aktif model: {en_iyi['model']} {en_iyi['surum']}")


if __name__ == "__main__":
    main()

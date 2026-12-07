"""
Saha uyarlaması: PlantVillage ile eğitilmiş modeli PlantDoc saha fotoğraflarıyla ince ayarlar.

Eğitim verisi iki parçadan oluşur:
  - PlantDoc train (azınlıkta olduğu için 3 kez tekrarlanır)
  - PlantVillage train'den rastgele bir alt küme; bu görüntülerin arka planı %70 olasılıkla
    PlantDoc fotoğraflarından alınan bulanık bir arka planla değiştirilir
Model seçimi PlantDoc doğrulama doğruluğuna göre yapılır. Sonuç yeni bir model sürümü olarak kaydedilir.

python -m ml.ince_ayar --mimari mobilenet_v3_large
"""
import argparse
import json
import random
import sys
import time

import torch
import torch.nn as nn
from sklearn.metrics import f1_score
from torch.utils.data import ConcatDataset, DataLoader

import config as C
from data.plantdoc import PLANTDOC_CSV
from database.db import Veritabani
from ml.egit import bir_epoch, cihaz_sec
from ml.model import donusumler, model_olustur, omurgayi_dondur
from ml.veri import ArkaPlanDegistir, YaprakVeriSeti, csv_oku, yukleyici


def taban_model(db, mimari):
    adaylar = db.sorgu("SELECT * FROM model_surumleri WHERE mimari = ? AND surum LIKE ? ORDER BY model_id DESC",
                       (mimari, "%_yaprak"))
    if not adaylar:
        sys.exit(f"Önce yaprak bazlı bölmeyle eğitilmiş bir {mimari} modeli gerekli (python -m ml.egit).")
    return adaylar[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mimari", default=C.MIMARI)
    ap.add_argument("--epoch", type=int, default=8)
    ap.add_argument("--pv-orneklem", type=int, default=6000)
    ap.add_argument("--batch", type=int, default=C.BATCH)
    ap.add_argument("--isci", type=int, default=4)
    a = ap.parse_args()

    db = Veritabani()
    taban = taban_model(db, a.mimari)
    paket = torch.load(C.KOK / taban["dosya_yolu"], map_location="cpu")
    siniflar = paket["siniflar"]
    idx = {s: i for i, s in enumerate(siniflar)}
    cihaz = cihaz_sec()
    print(f"Taban model: {taban['mimari']} {taban['surum']} | cihaz: {cihaz}")

    model = model_olustur(a.mimari, len(siniflar), onegitimli=False)
    model.load_state_dict(paket["durum"])
    model.to(cihaz)

    pd = csv_oku(PLANTDOC_CSV)
    pv = csv_oku(C.BOLME_DOSYASI)
    egitim_tf, deg_tf = donusumler(C.GORUNTU_BOYUTU)
    arka = ArkaPlanDegistir([y for y, _ in pd["train"]], olasilik=0.7)
    pv_alt = random.Random(0).sample(pv["train"], min(a.pv_orneklem, len(pv["train"])))

    egitim = ConcatDataset([YaprakVeriSeti(pd["train"] * 3, idx, egitim_tf),
                            YaprakVeriSeti(pv_alt, idx, egitim_tf, arka_plan=arka)])
    tr = DataLoader(egitim, batch_size=a.batch, shuffle=True, num_workers=a.isci, persistent_workers=a.isci > 0)
    pd_val = yukleyici(pd["val"], idx, deg_tf, a.batch, 2)
    pd_test = yukleyici(pd["test"], idx, deg_tf, a.batch, 2)
    pv_test = yukleyici(pv["test"], idx, deg_tf, a.batch, a.isci)
    print(f"Eğitim: PlantDoc {len(pd['train'])}x3 + PlantVillage {len(pv_alt)} | "
          f"PlantDoc val {len(pd['val'])} | PlantDoc test {len(pd['test'])}")

    kayip_fn = nn.CrossEntropyLoss(label_smoothing=0.1)
    _, onceki_saha, _, _ = bir_epoch(model, pd_test, kayip_fn, cihaz)
    print(f"İnce ayar öncesi PlantDoc test doğruluğu: {onceki_saha:.4f}")

    omurgayi_dondur(model, a.mimari, dondur=True, acik_son_blok=2 if a.mimari == "resnet50" else 10)
    optim = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4, weight_decay=1e-4)
    zamanlayici = torch.optim.lr_scheduler.CosineAnnealingLR(optim, T_max=a.epoch)

    surum = taban["surum"] + "_saha"
    agirlik_yolu = C.MODEL_DIZINI / f"{a.mimari}_{surum}.pt"
    en_iyi = -1.0
    for ep in range(1, a.epoch + 1):
        t0 = time.time()
        tk, td, _, _ = bir_epoch(model, tr, kayip_fn, cihaz, optim)
        _, vd, _, _ = bir_epoch(model, pd_val, kayip_fn, cihaz)
        zamanlayici.step()
        print(f"[saha] {ep}/{a.epoch}  train {tk:.4f}/{td:.3f}  plantdoc-val {vd:.3f}  ({time.time()-t0:.0f}s)")
        if vd > en_iyi:
            en_iyi = vd
            torch.save({**paket, "durum": model.state_dict(), "saha": True}, agirlik_yolu)

    model.load_state_dict(torch.load(agirlik_yolu, map_location=cihaz)["durum"])
    _, saha_dog, y, t = bir_epoch(model, pd_test, kayip_fn, cihaz)
    saha_f1 = f1_score(y, t, average="macro")
    _, lab_dog, y2, t2 = bir_epoch(model, pv_test, kayip_fn, cihaz)
    lab_f1 = f1_score(y2, t2, average="macro")
    print(f"PlantDoc test: {onceki_saha:.4f} -> {saha_dog:.4f} (F1 {saha_f1:.4f})")
    print(f"PlantVillage test: {lab_dog:.4f} (F1 {lab_f1:.4f})")

    (C.MODEL_DIZINI / f"{a.mimari}_{surum}_rapor.json").write_text(json.dumps(
        {"taban": taban["surum"], "saha_once": onceki_saha, "saha_dogruluk": saha_dog, "saha_f1": saha_f1,
         "lab_dogruluk": lab_dog, "lab_f1": lab_f1}, indent=2), encoding="utf-8")
    mid = db.model_kaydet(a.mimari, surum, agirlik_yolu.relative_to(C.KOK), len(siniflar), lab_dog, lab_f1, aktif=False)
    print(f"Model kaydedildi (model_id={mid}): {agirlik_yolu}")


if __name__ == "__main__":
    main()

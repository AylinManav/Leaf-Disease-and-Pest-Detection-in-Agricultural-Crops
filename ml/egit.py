"""
Transfer learning ile eğitim. İki aşama:
  1) omurga dondurulmuş, sadece sınıflandırıcı katman eğitilir
  2) son bloklar açılır, düşük öğrenme oranıyla ince ayar
Doğrulamada en iyi epoch'un ağırlıkları saklanır, test edilir ve model_surumleri tablosuna yazılır.

python -m ml.egit --mimari mobilenet_v3_large
python -m ml.egit --mimari resnet50
python -m ml.egit --hizli        # her epoch'ta 20 batch, kurulum testi
"""
import argparse
import json
import sys
import time
from datetime import datetime

import torch
import torch.nn as nn
from sklearn.metrics import classification_report, f1_score

import config as C
from ml.model import donusumler, model_olustur, omurgayi_dondur
from ml.veri import yukleyiciler


def cihaz_sec():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def bir_epoch(model, yukleyici, kayip_fn, cihaz, optim=None, sinir=None):
    egitim = optim is not None
    model.train(egitim)
    toplam_kayip, dogru, n = 0.0, 0, 0
    tum_y, tum_t = [], []
    with torch.set_grad_enabled(egitim):
        for i, (x, y) in enumerate(yukleyici):
            if sinir and i >= sinir:
                break
            x, y = x.to(cihaz), y.to(cihaz)
            cikti = model(x)
            kayip = kayip_fn(cikti, y)
            if egitim:
                optim.zero_grad()
                kayip.backward()
                optim.step()
            tahmin = cikti.argmax(1)
            toplam_kayip += kayip.item() * x.size(0)
            dogru += (tahmin == y).sum().item()
            n += x.size(0)
            tum_y += y.tolist()
            tum_t += tahmin.tolist()
    return toplam_kayip / max(n, 1), dogru / max(n, 1), tum_y, tum_t


def bolme_yontemi():
    bilgi = C.BOLME_DOSYASI.parent / "bolme_bilgi.json"
    return json.loads(bilgi.read_text())["yontem"] if bilgi.exists() else "rastgele"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mimari", default=C.MIMARI, choices=["resnet50", "mobilenet_v3_large", "mobilenet_v3_small"])
    ap.add_argument("--batch", type=int, default=C.BATCH)
    ap.add_argument("--epoch1", type=int, default=C.EPOCH_DONDURULMUS)
    ap.add_argument("--epoch2", type=int, default=C.EPOCH_INCE_AYAR)
    ap.add_argument("--isci", type=int, default=4)
    ap.add_argument("--hizli", action="store_true")
    a = ap.parse_args()

    if not C.BOLME_DOSYASI.exists():
        sys.exit("Önce: python -m data.indir_kaggle && python -m data.hazirla")

    cihaz = cihaz_sec()
    yontem = bolme_yontemi()
    print(f"Cihaz: {cihaz} | Mimari: {a.mimari} | Bölme: {yontem}")
    egitim_tf, deg_tf = donusumler(C.GORUNTU_BOYUTU)
    tr, val, test, siniflar = yukleyiciler(C.BOLME_DOSYASI, egitim_tf, deg_tf, a.batch, a.isci)
    print(f"{len(siniflar)} sınıf | train {len(tr.dataset)} | val {len(val.dataset)} | test {len(test.dataset)}")

    model = model_olustur(a.mimari, len(siniflar)).to(cihaz)
    kayip_fn = nn.CrossEntropyLoss(label_smoothing=0.1)
    sinir = 20 if a.hizli else None

    surum = datetime.now().strftime("%Y%m%d_%H%M") + ("_hizli" if a.hizli else f"_{yontem}")
    C.MODEL_DIZINI.mkdir(parents=True, exist_ok=True)
    agirlik_yolu = C.MODEL_DIZINI / f"{a.mimari}_{surum}.pt"
    en_iyi, gecmis = 0.0, []

    asamalar = [
        ("1-dondurulmus", a.epoch1, dict(dondur=True), C.OGRENME_ORANI),
        ("2-ince-ayar", a.epoch2, dict(dondur=True, acik_son_blok=2 if a.mimari == "resnet50" else 6), C.INCE_AYAR_ORANI),
    ]
    for ad, epochs, dondurma, lr in asamalar:
        omurgayi_dondur(model, a.mimari, **dondurma)
        optim = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=1e-4)
        zamanlayici = torch.optim.lr_scheduler.CosineAnnealingLR(optim, T_max=max(epochs, 1))
        for ep in range(1, epochs + 1):
            t0 = time.time()
            tk, td, _, _ = bir_epoch(model, tr, kayip_fn, cihaz, optim, sinir)
            vk, vd, _, _ = bir_epoch(model, val, kayip_fn, cihaz, None, sinir)
            zamanlayici.step()
            gecmis.append(dict(asama=ad, epoch=ep, egitim_kayip=tk, egitim_dogruluk=td, val_kayip=vk, val_dogruluk=vd))
            print(f"[{ad}] {ep}/{epochs}  train {tk:.4f}/{td:.3f}  val {vk:.4f}/{vd:.3f}  ({time.time()-t0:.0f}s)")
            if vd > en_iyi:
                en_iyi = vd
                torch.save({"mimari": a.mimari, "siniflar": siniflar, "durum": model.state_dict(),
                            "goruntu_boyutu": C.GORUNTU_BOYUTU, "bolme": yontem}, agirlik_yolu)

    model.load_state_dict(torch.load(agirlik_yolu, map_location=cihaz)["durum"])
    _, test_dog, y, t = bir_epoch(model, test, kayip_fn, cihaz, None, sinir)
    f1 = f1_score(y, t, average="macro")
    print(classification_report(y, t, labels=list(range(len(siniflar))), target_names=siniflar, zero_division=0))
    print(f"TEST doğruluk: {test_dog:.4f} | makro F1: {f1:.4f}")

    (C.MODEL_DIZINI / f"{a.mimari}_{surum}_rapor.json").write_text(json.dumps(
        {"test_dogruluk": test_dog, "f1_makro": f1, "bolme": yontem, "gecmis": gecmis, "siniflar": siniflar},
        ensure_ascii=False, indent=2), encoding="utf-8")

    from database.db import Veritabani
    db = Veritabani()
    db.sinif_haritasi(siniflar)
    mid = db.model_kaydet(a.mimari, surum, agirlik_yolu.relative_to(C.KOK), len(siniflar), test_dog, f1, aktif=True)
    print(f"Model kaydedildi (model_id={mid}): {agirlik_yolu}")


if __name__ == "__main__":
    main()

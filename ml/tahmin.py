"""
Tek görüntü için hastalık tahmini yapar ve sonucu veritabanına kaydeder.

Kullanım:
  python -m ml.tahmin yaprak.jpg --kullanici 1 --tarla 1 --enlem 36.88 --boylam 30.70
"""
import argparse
import hashlib
import shutil
import time
from pathlib import Path

import torch
from PIL import Image

import config as C
from database.db import Veritabani
from ml.model import donusumler, model_olustur


class Tahminci:
    def __init__(self, db: Veritabani):
        self.db = db
        kayit = db.aktif_model()
        if not kayit:
            raise RuntimeError("Aktif model yok. Önce: python -m ml.egit")
        self.model_id = kayit["model_id"]
        paket = torch.load(C.KOK / kayit["dosya_yolu"], map_location="cpu")
        self.siniflar = paket["siniflar"]
        self.harita = db.sinif_haritasi(self.siniflar)
        self.model = model_olustur(paket["mimari"], len(self.siniflar), onegitimli=False)
        self.model.load_state_dict(paket["durum"])
        self.model.eval()
        self.mimari = paket["mimari"]
        self.boyut = paket.get("goruntu_boyutu", C.GORUNTU_BOYUTU)
        _, self.tf = donusumler(self.boyut)
        self._cam = None

    @torch.no_grad()
    def tahmin_et(self, goruntu: Image.Image, k: int = C.TOPK):
        t0 = time.perf_counter()
        olas = torch.softmax(self.model(self.tf(goruntu.convert("RGB")).unsqueeze(0)), dim=1)[0]
        p, i = olas.topk(k)
        sure = (time.perf_counter() - t0) * 1000
        return [(self.harita[int(ii)], float(pp)) for pp, ii in zip(p, i)], sure

    def isi_haritasi(self, goruntu: Image.Image):
        """Grad-CAM: en olası sınıf için modelin baktığı bölgeleri gösteren görüntü."""
        from ml.gradcam import GradCAM, modelin_gordugu, ust_uste
        if self._cam is None:
            self._cam = GradCAM(self.model, self.mimari)
        img = goruntu.convert("RGB")
        harita, sinif = self._cam.harita(self.tf(img).unsqueeze(0))
        return ust_uste(modelin_gordugu(img, self.boyut), harita), self.harita[sinif]

    def tespit(self, dosya: Path, kullanici_id: int, tarla_id=None, enlem=None, boylam=None) -> dict:
        veri = Path(dosya).read_bytes()
        sha = hashlib.sha256(veri).hexdigest()
        C.YUKLEME_DIZINI.mkdir(parents=True, exist_ok=True)
        kalici = C.YUKLEME_DIZINI / f"{sha[:16]}{Path(dosya).suffix.lower()}"
        if not kalici.exists():
            shutil.copy(dosya, kalici)
        img = Image.open(kalici)
        olasiliklar, sure = self.tahmin_et(img)
        tid = self.db.tespit_kaydet(kullanici_id=kullanici_id, dosya_yolu=str(kalici), sha256=sha,
                                    model_id=self.model_id, olasiliklar=olasiliklar, tarla_id=tarla_id,
                                    enlem=enlem, boylam=boylam, genislik=img.width, yukseklik=img.height,
                                    sure_ms=sure)
        detay = self.db.tespit_detayi(tid)
        detay["uzman_kontrolu_gerekli"] = olasiliklar[0][1] < C.GUVEN_ESIGI
        detay["tespit_id"] = tid
        return detay


def yazdir(d: dict):
    o = d["ozet"]
    print(f"\nTespit #{d['tespit_id']}: {o['teshis']}  (%{o['guven_yuzde']} güven)  [{o['bitki']}]")
    if d["uzman_kontrolu_gerekli"]:
        print("  Güven düşük, uzman kontrolü önerilir.")
    print("  Alternatifler:", ", ".join(f"{a['ad_tr']} %{a['olasilik']*100:.1f}" for a in d["alternatifler"]))
    if d["hastalik"]["belirtiler"]:
        print("  Belirtiler:", d["hastalik"]["belirtiler"])
    print("  Kültürel önlemler:", d["hastalik"]["kulturel_onlemler"])
    for r in d["ilaclama_onerileri"]:
        print(f"  {r['oncelik']}. {r['etken_madde']} ({r['ilac_grubu']}, {r['etki_kodu']}): {r['uygulama_zamani']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("goruntu")
    ap.add_argument("--kullanici", type=int, required=True)
    ap.add_argument("--tarla", type=int)
    ap.add_argument("--enlem", type=float)
    ap.add_argument("--boylam", type=float)
    a = ap.parse_args()
    db = Veritabani()
    yazdir(Tahminci(db).tespit(Path(a.goruntu), a.kullanici, a.tarla, a.enlem, a.boylam))

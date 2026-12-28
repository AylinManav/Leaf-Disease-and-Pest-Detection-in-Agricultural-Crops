"""
Grad-CAM testleri. Çalıştırma:  python -m pytest tests   (veya doğrudan: python tests/test_gradcam.py)
Kayıtlı model ve en az bir tespit gerektirir.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import torch
from PIL import Image

from database.db import Veritabani
from ml.gradcam import GradCAM, modelin_gordugu, ust_uste
from ml.model import model_olustur


def test_harita_boyutu_ve_araligi():
    torch.manual_seed(0)
    for mimari in ["mobilenet_v3_large", "resnet50"]:
        m = model_olustur(mimari, 38, onegitimli=False).eval()
        harita, sinif = GradCAM(m, mimari).harita(torch.randn(1, 3, 224, 224))
        assert harita.shape == (224, 224)
        assert 0.0 <= harita.min() and harita.max() <= 1.0
        assert 0 <= sinif < 38


def test_ust_uste_ve_kirpma():
    img = Image.new("RGB", (640, 480), (40, 120, 40))
    kirpik = modelin_gordugu(img, 224)
    assert kirpik.size == (224, 224)
    sonuc = ust_uste(kirpik, np.linspace(0, 1, 224 * 224).reshape(224, 224))
    assert sonuc.size == (224, 224) and sonuc.mode == "RGB"


def test_api_isi_haritasi():
    db = Veritabani()
    son = db.tek("SELECT MAX(tespit_id) AS id FROM tespitler")
    if not son or not son["id"]:
        print("  (tespit yok, API testi atlandı)")
        return
    from app.api import isi_haritasi
    yanit = isi_haritasi(son["id"])
    dosya = Path(yanit.path)
    assert dosya.exists() and Image.open(dosya).size == (224, 224)


if __name__ == "__main__":
    for ad, f in list(globals().items()):
        if ad.startswith("test_"):
            f()
            print("OK", ad)
    print("Tüm testler geçti.")

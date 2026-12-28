"""
Grad-CAM: modelin karar verirken görüntünün hangi bölgesine baktığını gösteren ısı haritası.

Son evrişim katmanının çıktısı (aktivasyon) ile seçilen sınıfın bu çıktıya göre gradyanı
çarpılır, kanallar boyunca toplanır. Sonuç 7x7'lik bir harita olur, görüntü boyutuna büyütülür.
Kaynak: Selvaraju vd., "Grad-CAM", ICCV 2017.
"""
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image


def hedef_katman(model, mimari: str):
    if mimari == "resnet50":
        return model.layer4
    return model.features[-1]          # MobileNetV3: son 1x1 evrişim bloğu (7x7 çıktı)


class GradCAM:
    def __init__(self, model, mimari: str):
        self.model = model
        self._akt = None
        self._grad = None
        hedef_katman(model, mimari).register_forward_hook(self._kaydet)

    def _kaydet(self, modul, girdi, cikti):
        self._akt = cikti
        if cikti.requires_grad:
            cikti.register_hook(lambda g: setattr(self, "_grad", g))

    def harita(self, x: torch.Tensor, sinif: int | None = None) -> tuple[np.ndarray, int]:
        """x: (1, 3, H, W) normalize edilmiş tensör. Dönüş: 0-1 arası (H, W) harita ve sınıf."""
        with torch.enable_grad():
            self.model.zero_grad(set_to_none=True)
            cikti = self.model(x)
            if sinif is None:
                sinif = int(cikti.argmax(1))
            cikti[0, sinif].backward()
        agirlik = self._grad.mean(dim=(2, 3), keepdim=True)          # kanal başına önem
        cam = F.relu((agirlik * self._akt).sum(1, keepdim=True))
        cam = F.interpolate(cam, size=x.shape[-2:], mode="bilinear", align_corners=False)[0, 0]
        cam = cam - cam.min()
        cam = cam / (cam.max() + 1e-8)
        return cam.detach().cpu().numpy(), sinif


def _jet(h: np.ndarray) -> np.ndarray:
    """0-1 değerleri maviden kırmızıya renklere çevirir (matplotlib'siz)."""
    r = np.clip(1.5 - np.abs(4 * h - 3), 0, 1)
    g = np.clip(1.5 - np.abs(4 * h - 2), 0, 1)
    b = np.clip(1.5 - np.abs(4 * h - 1), 0, 1)
    return (np.stack([r, g, b], -1) * 255).astype(np.uint8)


def ust_uste(goruntu: Image.Image, harita: np.ndarray, saydamlik: float = 0.45) -> Image.Image:
    """Isı haritasını, modelin gördüğü kırpılmış görüntünün üzerine bindirir."""
    taban = np.asarray(goruntu.convert("RGB").resize(harita.shape[::-1]), dtype=np.float32)
    renk = _jet(harita).astype(np.float32)
    a = saydamlik * harita[..., None] ** 0.5 + 0.1                     # zayıf bölgeler daha az boyanır
    return Image.fromarray((taban * (1 - a) + renk * a).clip(0, 255).astype(np.uint8))


def modelin_gordugu(goruntu: Image.Image, boyut: int = 224) -> Image.Image:
    """Değerlendirme dönüşümüyle aynı yeniden boyutlandırma ve ortadan kırpma."""
    img = goruntu.convert("RGB")
    k = int(boyut * 1.14)
    w, h = img.size
    o = k / min(w, h)
    img = img.resize((max(k, round(w * o)), max(k, round(h * o))), Image.BILINEAR)
    w, h = img.size
    sol, ust = (w - boyut) // 2, (h - boyut) // 2
    return img.crop((sol, ust, sol + boyut, ust + boyut))

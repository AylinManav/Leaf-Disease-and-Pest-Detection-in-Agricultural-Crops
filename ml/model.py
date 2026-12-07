"""Transfer learning modelleri: ImageNet ön-eğitimli ResNet50 / MobileNetV3 + yeni sınıflandırıcı başı."""
import os

# python.org macOS kurulumlarında sistem sertifikaları tanımlı değildir; ön-eğitimli
# ağırlıkları indirirken CERTIFICATE_VERIFY_FAILED hatasını önlemek için certifi kullanılır.
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    import ssl
    ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=certifi.where())
except ImportError:
    pass

import torch.nn as nn
from torchvision import models, transforms

IMAGENET_ORT = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def model_olustur(mimari: str, sinif_sayisi: int, onegitimli: bool = True) -> nn.Module:
    if mimari == "resnet50":
        m = models.resnet50(weights=models.ResNet50_Weights.IMAGENET1K_V2 if onegitimli else None)
        m.fc = nn.Sequential(nn.Dropout(0.3), nn.Linear(m.fc.in_features, sinif_sayisi))
    elif mimari == "mobilenet_v3_large":
        m = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.IMAGENET1K_V2 if onegitimli else None)
        m.classifier[-1] = nn.Linear(m.classifier[-1].in_features, sinif_sayisi)
    elif mimari == "mobilenet_v3_small":
        m = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if onegitimli else None)
        m.classifier[-1] = nn.Linear(m.classifier[-1].in_features, sinif_sayisi)
    else:
        raise ValueError(f"Desteklenmeyen mimari: {mimari}")
    return m


def bas_parametreleri(m: nn.Module, mimari: str):
    return m.fc.parameters() if mimari == "resnet50" else m.classifier.parameters()


def omurgayi_dondur(m: nn.Module, mimari: str, dondur: bool = True, acik_son_blok: int = 0):
    """dondur=True: yalnızca baş eğitilir (acik_son_blok>0 ise son N blok da açılır).
    dondur=False: tüm ağ eğitilir."""
    for p in m.parameters():
        p.requires_grad = not dondur
    for p in bas_parametreleri(m, mimari):
        p.requires_grad = True
    if dondur and acik_son_blok:
        bloklar = [m.layer4, m.layer3] if mimari == "resnet50" else list(m.features)[::-1]
        for b in bloklar[:acik_son_blok]:
            for p in b.parameters():
                p.requires_grad = True


def donusumler(boyut: int = 224):
    egitim = transforms.Compose([
        transforms.RandomResizedCrop(boyut, scale=(0.7, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(20),
        transforms.ColorJitter(0.25, 0.25, 0.25, 0.03),   # saha ışık koşullarına dayanıklılık
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_ORT, IMAGENET_STD),
    ])
    degerlendirme = transforms.Compose([
        transforms.Resize(int(boyut * 1.14)),
        transforms.CenterCrop(boyut),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_ORT, IMAGENET_STD),
    ])
    return egitim, degerlendirme

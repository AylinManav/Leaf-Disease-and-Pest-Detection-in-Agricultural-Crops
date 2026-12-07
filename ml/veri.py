"""CSV bölme dosyalarından PyTorch Dataset / DataLoader üretir."""
import csv
import random
from pathlib import Path

from PIL import Image, ImageFilter
from torch.utils.data import DataLoader, Dataset

KOK = Path(__file__).resolve().parent.parent


def csv_oku(yol: Path) -> dict[str, list[tuple[str, str]]]:
    bolumler = {"train": [], "val": [], "test": []}
    with open(yol, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            bolumler[r["bolum"]].append((str(KOK / r["yol"]), r["etiket"]))
    return bolumler


def segmentli_yol(renkli: str) -> Path:
    """.../color/<sinif>/<ad>.JPG -> .../segmented/<sinif>/<ad>_final_masked.jpg"""
    p = Path(renkli)
    parcalar = list(p.parts)
    parcalar[parcalar.index("color")] = "segmented"
    return Path(*parcalar[:-1]) / f"{p.stem}_final_masked.jpg"


class ArkaPlanDegistir:
    """PlantVillage'ın düz arka planını saha fotoğrafından alınmış bulanık bir arka planla değiştirir.
    Segmentli görüntüdeki siyah olmayan pikseller yaprak maskesi olarak kullanılır."""

    def __init__(self, arka_planlar: list[str], olasilik: float = 0.6):
        self.arka_planlar = arka_planlar
        self.olasilik = olasilik

    def __call__(self, renkli_yol: str, img: Image.Image) -> Image.Image:
        if not self.arka_planlar or random.random() > self.olasilik:
            return img
        seg = segmentli_yol(renkli_yol)
        if not seg.exists():
            return img
        seg_img = Image.open(seg).convert("RGB").resize(img.size)
        maske = seg_img.convert("L").point(lambda v: 255 if v > 12 else 0).filter(ImageFilter.GaussianBlur(1.5))
        ap = Image.open(random.choice(self.arka_planlar)).convert("RGB")
        w, h = ap.size
        olcek = random.uniform(0.3, 0.8)
        cw, ch = max(32, int(w * olcek)), max(32, int(h * olcek))
        x, y = random.randint(0, w - cw), random.randint(0, h - ch)
        ap = ap.crop((x, y, x + cw, y + ch)).resize(img.size)
        ap = ap.filter(ImageFilter.GaussianBlur(random.uniform(2, 6)))
        return Image.composite(seg_img, ap, maske)


class YaprakVeriSeti(Dataset):
    def __init__(self, ornekler, sinif_idx, donusum, arka_plan: ArkaPlanDegistir | None = None):
        self.ornekler, self.sinif_idx, self.donusum, self.arka_plan = ornekler, sinif_idx, donusum, arka_plan

    def __len__(self):
        return len(self.ornekler)

    def __getitem__(self, i):
        yol, etiket = self.ornekler[i]
        img = Image.open(yol).convert("RGB")
        if self.arka_plan and "/color/" in yol.replace("\\", "/"):
            img = self.arka_plan(yol, img)
        return self.donusum(img), self.sinif_idx[etiket]


def yukleyici(ornekler, sinif_idx, donusum, batch, isci, karistir=False, arka_plan=None):
    import torch
    return DataLoader(YaprakVeriSeti(ornekler, sinif_idx, donusum, arka_plan), batch_size=batch,
                      shuffle=karistir, num_workers=isci, pin_memory=torch.cuda.is_available(),
                      persistent_workers=isci > 0)


def yukleyiciler(bolme_csv: Path, egitim_tf, deg_tf, batch: int, isci: int = 4):
    b = csv_oku(bolme_csv)
    siniflar = sorted({e for v in b.values() for _, e in v})
    idx = {s: i for i, s in enumerate(siniflar)}
    return (yukleyici(b["train"], idx, egitim_tf, batch, isci, karistir=True),
            yukleyici(b["val"], idx, deg_tf, batch, isci),
            yukleyici(b["test"], idx, deg_tf, batch, isci),
            siniflar)

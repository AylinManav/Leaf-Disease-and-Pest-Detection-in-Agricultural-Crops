"""
Kaggle'dan yaprak hastalığı veri setini indirir.

Herkese açık veri setleri için Kaggle hesabı/API anahtarı gerekmez.
(Gerekirse: ~/.kaggle/kaggle.json veya KAGGLE_USERNAME / KAGGLE_KEY ortam değişkenleri.)

Kullanım:
  python -m data.indir_kaggle                         # orijinal PlantVillage (~2 GB, önerilen)
  python -m data.indir_kaggle --veri-seti new-plant-diseases   # artırılmış 87K sürüm
"""
import argparse
import shutil
import sys
from pathlib import Path

from config import HAM_VERI_DIZINI, KAGGLE_VERI_SETLERI, VARSAYILAN_VERI_SETI


def indir(anahtar: str) -> Path:
    slug = KAGGLE_VERI_SETLERI[anahtar]
    hedef = HAM_VERI_DIZINI / anahtar
    if hedef.exists() and any(hedef.iterdir()):
        print(f"Zaten indirilmiş: {hedef}")
        return hedef
    try:
        import kagglehub
    except ImportError:
        sys.exit("kagglehub kurulu değil:  pip install kagglehub")
    print(f"İndiriliyor: kaggle.com/datasets/{slug}  (herkese açık veri setleri için API anahtarı gerekmez)")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    try:
        # Yeni kagglehub sürümleri doğrudan proje klasörüne indirebilir
        kagglehub.dataset_download(slug, output_dir=str(hedef))
    except TypeError:
        onbellek = Path(kagglehub.dataset_download(slug))
        try:
            hedef.symlink_to(onbellek, target_is_directory=True)
        except OSError:
            shutil.copytree(onbellek, hedef)
    print(f"Hazır: {hedef}")
    return hedef


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--veri-seti", default=VARSAYILAN_VERI_SETI, choices=KAGGLE_VERI_SETLERI)
    indir(ap.parse_args().veri_seti)

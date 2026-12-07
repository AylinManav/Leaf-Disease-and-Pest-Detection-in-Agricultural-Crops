"""
Ek veriler:
  - PlantVillage leaf-map.json  (hangi fotoğrafın hangi fiziksel yaprağa ait olduğu)
  - PlantDoc (saha görüntüleri, train/test)  github.com/pratikkayal/PlantDoc-Dataset
Kullanım: python -m data.indir_ek
"""
import json
import shutil
import ssl
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import HAM_VERI_DIZINI  # noqa: E402

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = None

LEAF_MAP_URL = "https://raw.githubusercontent.com/spMohanty/PlantVillage-Dataset/master/leaf-map.json"
PLANTDOC_URL = "https://codeload.github.com/pratikkayal/PlantDoc-Dataset/zip/refs/heads/master"


def indir(url, hedef: Path):
    print(f"İndiriliyor: {url}")
    with urllib.request.urlopen(url, context=CTX) as r, open(hedef, "wb") as f:
        toplam = 0
        while blok := r.read(1 << 20):
            f.write(blok)
            toplam += len(blok)
            print(f"\r  {toplam / 1e6:.0f} MB", end="", flush=True)
    print()


def main():
    HAM_VERI_DIZINI.mkdir(parents=True, exist_ok=True)

    lm = HAM_VERI_DIZINI / "leaf-map.json"
    if not lm.exists():
        indir(LEAF_MAP_URL, lm)
    veri = json.loads(lm.read_text())
    print("leaf-map türü:", type(veri).__name__, "| eleman sayısı:", len(veri))
    ornekler = list(veri.items())[:3] if isinstance(veri, dict) else veri[:3]
    print("örnek:", json.dumps(ornekler, ensure_ascii=False)[:600])

    pd_dizin = HAM_VERI_DIZINI / "plantdoc"
    if not pd_dizin.exists():
        zip_yolu = HAM_VERI_DIZINI / "plantdoc.zip"
        indir(PLANTDOC_URL, zip_yolu)
        with zipfile.ZipFile(zip_yolu) as z:
            z.extractall(HAM_VERI_DIZINI / "_plantdoc_tmp")
        ic = next((HAM_VERI_DIZINI / "_plantdoc_tmp").iterdir())
        shutil.move(str(ic), pd_dizin)
        shutil.rmtree(HAM_VERI_DIZINI / "_plantdoc_tmp")
        zip_yolu.unlink()
    for bolum in ("train", "test"):
        siniflar = sorted(d.name for d in (pd_dizin / bolum).iterdir() if d.is_dir())
        n = sum(1 for d in (pd_dizin / bolum).iterdir() if d.is_dir() for _ in d.iterdir())
        print(f"PlantDoc {bolum}: {len(siniflar)} sınıf, {n} görüntü")
        print("  ", siniflar)


if __name__ == "__main__":
    main()

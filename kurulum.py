"""
Tek tıkla kurulum ve ilk çalıştırma.
VS Code'da bu dosyayı açıp sağ üstteki ▶ (Run Python File) düğmesine basın
veya terminalde:  python3 kurulum.py

Adımlar:
  1. .venv sanal ortamı            2. pip install -r requirements.txt
  3. Veritabanı (init_db)          4. Veritabanı demo testi
  5. PlantVillage, PlantDoc indirme 6. train/val/test bölmesi
  7. Hızlı eğitim testi (--hizli)  8. Örnek görüntüyle tahmin
Çıktının tamamı veri/kurulum.log dosyasına da yazılır.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent
VENV = KOK / ".venv"
VPY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOG = KOK / "veri" / "kurulum.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
log = open(LOG, "w", encoding="utf-8", buffering=1)


def yaz(metin: str):
    print(metin, flush=True)
    log.write(metin + "\n")


def calistir(no: int, baslik: str, komut: list[str]):
    yaz(f"\n### ADIM {no}: {baslik}\n$ {' '.join(komut)}")
    t0 = time.time()
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    p = subprocess.Popen(komut, cwd=KOK, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    for satir in p.stdout:
        print(satir, end="", flush=True)
        log.write(satir)
    p.wait()
    sure = time.time() - t0
    if p.returncode != 0:
        yaz(f"### ADIM {no} HATA (kod {p.returncode}, {sure:.0f} sn)")
        yaz("### KURULUM DURDU")
        sys.exit(p.returncode)
    yaz(f"### ADIM {no} TAMAM ({sure:.0f} sn)")


def main():
    yaz(f"Python: {sys.version.split()[0]}  ({sys.executable})")
    if sys.version_info < (3, 10):
        yaz("### HATA: Python 3.10 veya üstü gerekli.\n### KURULUM DURDU")
        sys.exit(1)

    if not VPY.exists():
        calistir(1, "Sanal ortam (.venv)", [sys.executable, "-m", "venv", str(VENV)])
    else:
        yaz("\n### ADIM 1 TAMAM (.venv zaten var)")
    calistir(2, "Bağımlılıklar", [str(VPY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
    calistir(2, "Bağımlılıklar", [str(VPY), "-m", "pip", "install", "-r", "requirements.txt"])
    calistir(3, "Veritabanı", [str(VPY), "-m", "database.init_db"])
    calistir(4, "Veritabanı demo testi", [str(VPY), "-m", "scripts.demo_veritabani"])
    calistir(5, "Kaggle veri seti indirme (~2 GB)", [str(VPY), "-m", "data.indir_kaggle"])
    calistir(5, "Yaprak eşlemesi ve PlantDoc indirme", [str(VPY), "-m", "data.indir_ek"])
    calistir(6, "train/val/test bölmesi", [str(VPY), "-m", "data.hazirla"])
    calistir(7, "Hızlı eğitim testi", [str(VPY), "-m", "ml.egit", "--hizli", "--isci", "2"])
    calistir(8, "Örnek tahmin", [str(VPY), "-m", "scripts.ornek_tahmin"])
    yaz("\n### KURULUM TAMAMLANDI")
    yaz("Asıl eğitim ve karşılaştırma için:  python calistir.py")


if __name__ == "__main__":
    main()

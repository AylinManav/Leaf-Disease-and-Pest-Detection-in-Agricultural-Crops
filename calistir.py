"""
Proje komutlarını .venv içinde çalıştırır ve çıktıyı veri/loglar/ altına yazar.
VS Code'da ▶ ile çalıştırınca GOREV listesindeki adımları sırayla yapar;
biten adımlar (veri/loglar/<ad>.tamam) tekrar çalıştırılmaz.

Terminalden tek adım:  python calistir.py egit_resnet
"""
import os
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent
VPY = KOK / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOG_DIZIN = KOK / "veri" / "loglar"

GOREVLER = {
    "ek_veri":        ["-m", "data.indir_ek"],
    "bolme":          ["-m", "data.hazirla"],
    "plantdoc":       ["-m", "data.plantdoc"],
    "egit_mobilenet": ["-m", "ml.egit", "--mimari", "mobilenet_v3_large"],
    "egit_resnet":    ["-m", "ml.egit", "--mimari", "resnet50"],
    "saha_mobilenet": ["-m", "ml.ince_ayar", "--mimari", "mobilenet_v3_large"],
    "saha_resnet":    ["-m", "ml.ince_ayar", "--mimari", "resnet50"],
    "degerlendir":    ["-m", "ml.degerlendir", "--aktif-sec"],
}
SIRA = list(GOREVLER)


def calistir(ad):
    LOG_DIZIN.mkdir(parents=True, exist_ok=True)
    tamam = LOG_DIZIN / f"{ad}.tamam"
    if tamam.exists():
        print(f"[{ad}] daha önce tamamlanmış, atlanıyor")
        return
    print(f"\n=== {ad} ===", flush=True)
    t0 = time.time()
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    with open(LOG_DIZIN / f"{ad}.log", "w", encoding="utf-8", buffering=1) as log:
        p = subprocess.Popen([str(VPY), *GOREVLER[ad]], cwd=KOK, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for satir in p.stdout:
            print(satir, end="", flush=True)
            log.write(satir)
        p.wait()
    if p.returncode != 0:
        (LOG_DIZIN / "DURUM").write_text(f"HATA {ad}\n")
        sys.exit(f"[{ad}] hata ile bitti (kod {p.returncode})")
    tamam.write_text(f"{time.time() - t0:.0f} sn\n")


if __name__ == "__main__":
    adimlar = sys.argv[1:] or SIRA
    (LOG_DIZIN).mkdir(parents=True, exist_ok=True)
    (LOG_DIZIN / "DURUM").write_text("CALISIYOR\n")
    for a in adimlar:
        (LOG_DIZIN / "DURUM").write_text(f"CALISIYOR {a}\n")
        calistir(a)
    (LOG_DIZIN / "DURUM").write_text("BITTI\n")
    print("\nTüm adımlar bitti.")

"""Proje genel ayarları. Ortam değişkenleriyle geçersiz kılınabilir."""
import os
from pathlib import Path

KOK = Path(__file__).resolve().parent

# --- Veritabanı ---
# SQLite (varsayılan):   sqlite:///veri/tarim.db
# PostgreSQL:            postgresql://kullanici:sifre@localhost:5432/tarim
DB_URL = os.getenv("DB_URL", f"sqlite:///{KOK / 'veri' / 'tarim.db'}")

# --- Veri seti (Kaggle) ---
KAGGLE_VERI_SETLERI = {
    # Orijinal PlantVillage: 54 bin görüntü, 38 sınıf, color/grayscale/segmented klasörleri
    "plantvillage": "abdallahalidev/plantvillage-dataset",
    # Artırılmış sürüm: ~87 bin görüntü, 38 sınıf, hazır train/valid ayrımı
    "new-plant-diseases": "vipoooool/new-plant-diseases-dataset",
}
VARSAYILAN_VERI_SETI = os.getenv("VERI_SETI", "plantvillage")
HAM_VERI_DIZINI = KOK / "veri" / "ham"
BOLME_DOSYASI = KOK / "veri" / "bolme.csv"     # yol, etiket, bolum (train/val/test)

# --- Model ---
MIMARI = os.getenv("MIMARI", "mobilenet_v3_large")   # veya resnet50
GORUNTU_BOYUTU = 224
BATCH = int(os.getenv("BATCH", 32))
EPOCH_DONDURULMUS = 3      # 1. aşama: yalnızca sınıflandırıcı başı
EPOCH_INCE_AYAR = 7        # 2. aşama: son bloklar açılarak ince ayar
OGRENME_ORANI = 1e-3
INCE_AYAR_ORANI = 1e-4
MODEL_DIZINI = KOK / "modeller"
GUVEN_ESIGI = 0.60          # altındaki tahminler "uzman kontrolü gerekli" olarak işaretlenir
TOPK = 3

YUKLEME_DIZINI = KOK / "veri" / "yuklemeler"

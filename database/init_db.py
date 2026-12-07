"""Veritabanını oluşturur ve referans verisini yükler.

Kullanım:
    python -m database.init_db                       # SQLite (veri/tarim.db)
    DB_URL=postgresql://u:p@localhost/tarim python -m database.init_db
"""
from database.db import Veritabani

if __name__ == "__main__":
    db = Veritabani()
    db.semayi_olustur()
    db.referans_verisini_yukle()
    for tablo in ("bitki_turleri", "hastaliklar", "ilaclar", "ilaclama_onerileri"):
        n = db.tek(f"SELECT COUNT(*) AS n FROM {tablo}")["n"]
        print(f"{tablo:<20} {n:>4} kayıt")
    print(f"Veritabanı hazır: {db.url}")
    db.kapat()

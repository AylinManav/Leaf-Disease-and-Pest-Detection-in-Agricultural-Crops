"""
Veritabanı erişim katmanı: SQLite ve PostgreSQL için ortak arayüz.
Ek bağımlılık gerektirmez (SQLite); PostgreSQL için `psycopg` (v3) veya `psycopg2` kurulmalıdır.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Sequence

from config import DB_URL

SEMA_DIZINI = Path(__file__).resolve().parent


def normalize_sinif(ad: str) -> str:
    """'Corn_(maize)___Common_rust_' ile 'Corn___Common_rust' gibi yazımları eşleştirir."""
    ad = re.sub(r"\([^)]*\)", "", ad)        # parantez içlerini at
    return re.sub(r"[^a-z0-9]", "", ad.lower())


class Veritabani:
    def __init__(self, url: str = DB_URL):
        self.url = url
        self.postgres = url.startswith(("postgresql://", "postgres://"))
        if self.postgres:
            try:
                import psycopg  # type: ignore
                self._conn = psycopg.connect(url)
            except ImportError:
                import psycopg2  # type: ignore
                self._conn = psycopg2.connect(url)
        else:
            yol = url.removeprefix("sqlite:///")
            if yol != ":memory:":
                Path(yol).parent.mkdir(parents=True, exist_ok=True)
            # check_same_thread=False: FastAPI istekleri farklı thread'lerden gelir
            self._conn = sqlite3.connect(yol, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
        self._eksik_kolonlari_ekle()

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.postgres else sql

    def calistir(self, sql: str, params: Sequence[Any] = ()):
        cur = self._conn.cursor()
        cur.execute(self._sql(sql), tuple(params))
        return cur

    def sorgu(self, sql: str, params: Sequence[Any] = ()) -> list[dict]:
        cur = self.calistir(sql, params)
        kolonlar = [d[0] for d in cur.description]
        return [dict(zip(kolonlar, satir)) for satir in cur.fetchall()]

    def tek(self, sql: str, params: Sequence[Any] = ()) -> dict | None:
        r = self.sorgu(sql, params)
        return r[0] if r else None

    def ekle(self, sql: str, params: Sequence[Any] = ()) -> int:
        """INSERT ... RETURNING <id> çalıştırır ve yeni kimliği döndürür (SQLite ≥3.35 ve PostgreSQL)."""
        return self.calistir(sql, params).fetchone()[0]

    @contextmanager
    def islem(self):
        try:
            yield self
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def kapat(self):
        self._conn.close()

    def semayi_olustur(self):
        dosya = SEMA_DIZINI / ("schema_postgresql.sql" if self.postgres else "schema_sqlite.sql")
        metin = dosya.read_text(encoding="utf-8")
        if self.postgres:
            self.calistir(metin)
        else:
            self._conn.executescript(metin)
        self._conn.commit()
        self._eksik_kolonlari_ekle()

    def _eksik_kolonlari_ekle(self):
        # Şema sonradan genişletildiyse eski veritabanlarına yeni kolonları ekler
        yeni = {"saha_dogruluk": "REAL", "saha_f1": "REAL", "boyut_mb": "REAL", "cikarim_ms": "REAL"}
        try:
            self.calistir("SELECT 1 FROM model_surumleri LIMIT 1")
        except Exception:
            self._conn.rollback()
            return                      # tablo henüz yok
        if self.postgres:
            for ad, tip in yeni.items():
                self.calistir(f"ALTER TABLE model_surumleri ADD COLUMN IF NOT EXISTS {ad} {tip}")
        else:
            mevcut = {r["name"] for r in self.sorgu("PRAGMA table_info(model_surumleri)")}
            for ad, tip in yeni.items():
                if ad not in mevcut:
                    self.calistir(f"ALTER TABLE model_surumleri ADD COLUMN {ad} {tip}")
        self._conn.commit()

    def referans_verisini_yukle(self):
        from database.seed_data import BITKILER, ILACLAR, HASTALIKLAR
        with self.islem():
            bitki_id = {}
            for anahtar, (tr, en, lat) in BITKILER.items():
                r = self.tek("SELECT bitki_id FROM bitki_turleri WHERE ad_en = ?", (en,))
                bitki_id[anahtar] = r["bitki_id"] if r else self.ekle(
                    "INSERT INTO bitki_turleri(ad_tr, ad_en, latince_ad) VALUES (?,?,?) RETURNING bitki_id",
                    (tr, en, lat))
            ilac_id = {}
            for madde, (grup, kod, organik, aciklama) in ILACLAR.items():
                r = self.tek("SELECT ilac_id FROM ilaclar WHERE etken_madde = ?", (madde,))
                ilac_id[madde] = r["ilac_id"] if r else self.ekle(
                    "INSERT INTO ilaclar(etken_madde, ilac_grubu, etki_kodu, organik_uygun, aciklama) "
                    "VALUES (?,?,?,?,?) RETURNING ilac_id", (madde, grup, kod, organik, aciklama))
            for hs in HASTALIKLAR:
                r = self.tek("SELECT hastalik_id FROM hastaliklar WHERE sinif_kodu = ?", (hs["sinif_kodu"],))
                if r:
                    continue
                hid = self.ekle(
                    "INSERT INTO hastaliklar(bitki_id, sinif_kodu, ad_tr, ad_en, etmen_turu, etmen_adi, "
                    "belirtiler, kulturel_onlemler, risk_seviyesi) VALUES (?,?,?,?,?,?,?,?,?) RETURNING hastalik_id",
                    (bitki_id[hs["bitki"]], hs["sinif_kodu"], hs["ad_tr"], hs["ad_en"], hs["etmen_turu"],
                     hs["etmen_adi"], hs["belirtiler"], hs["kulturel_onlemler"], hs["risk_seviyesi"]))
                for madde, oncelik, zaman in hs["oneriler"]:
                    self.calistir(
                        "INSERT INTO ilaclama_onerileri(hastalik_id, ilac_id, oncelik, uygulama_zamani) VALUES (?,?,?,?)",
                        (hid, ilac_id[madde], oncelik, zaman))

    def sinif_haritasi(self, model_siniflari: Iterable[str]) -> dict[int, int]:
        """Model çıktı indeksi -> hastalik_id. Eşleşmeyen sınıf varsa hata verir."""
        tablo = {normalize_sinif(r["sinif_kodu"]): r["hastalik_id"]
                 for r in self.sorgu("SELECT hastalik_id, sinif_kodu FROM hastaliklar")}
        harita, eksik = {}, []
        for i, ad in enumerate(model_siniflari):
            hid = tablo.get(normalize_sinif(ad))
            (harita.__setitem__(i, hid) if hid else eksik.append(ad))
        if eksik:
            raise ValueError(f"Veritabanında karşılığı olmayan sınıflar: {eksik}")
        return harita

    def kullanici_ekle(self, ad_soyad, eposta=None, telefon=None, rol="ciftci") -> int:
        with self.islem():
            return self.ekle("INSERT INTO kullanicilar(ad_soyad, eposta, telefon, rol) VALUES (?,?,?,?) "
                             "RETURNING kullanici_id", (ad_soyad, eposta, telefon, rol))

    def tarla_ekle(self, kullanici_id, tarla_adi, il=None, ilce=None, enlem=None, boylam=None,
                   alan_dekar=None, bitki_en=None) -> int:
        bitki = self.tek("SELECT bitki_id FROM bitki_turleri WHERE ad_en = ?", (bitki_en,)) if bitki_en else None
        with self.islem():
            return self.ekle(
                "INSERT INTO tarlalar(kullanici_id, bitki_id, tarla_adi, il, ilce, enlem, boylam, alan_dekar) "
                "VALUES (?,?,?,?,?,?,?,?) RETURNING tarla_id",
                (kullanici_id, bitki["bitki_id"] if bitki else None, tarla_adi, il, ilce, enlem, boylam, alan_dekar))

    def model_kaydet(self, mimari, surum, dosya_yolu, sinif_sayisi, dogruluk=None, f1_makro=None,
                     aktif=True) -> int:
        with self.islem():
            if aktif:
                self.calistir("UPDATE model_surumleri SET aktif = 0 WHERE aktif = 1")
            return self.ekle(
                "INSERT INTO model_surumleri(mimari, surum, dosya_yolu, sinif_sayisi, dogruluk, f1_makro, aktif) "
                "VALUES (?,?,?,?,?,?,?) RETURNING model_id",
                (mimari, surum, str(dosya_yolu), sinif_sayisi, dogruluk, f1_makro, int(aktif)))

    def aktif_model(self) -> dict | None:
        return self.tek("SELECT * FROM model_surumleri WHERE aktif = 1")

    def tespit_kaydet(self, *, kullanici_id: int, dosya_yolu: str, sha256: str, model_id: int,
                      olasiliklar: list[tuple[int, float]], tarla_id: int | None = None,
                      enlem: float | None = None, boylam: float | None = None,
                      genislik: int | None = None, yukseklik: int | None = None,
                      cekim_zamani: str | None = None, sure_ms: float | None = None) -> int:
        """
        Görüntü + tespit + ilk-k olasılıkları tek işlemde kaydeder.
        olasiliklar: [(hastalik_id, olasilik), ...] büyükten küçüğe sıralı.
        Aynı görüntü (sha256) daha önce yüklendiyse mevcut görüntü kaydı yeniden kullanılır.
        """
        with self.islem():
            g = self.tek("SELECT goruntu_id FROM goruntuler WHERE sha256 = ?", (sha256,))
            goruntu_id = g["goruntu_id"] if g else self.ekle(
                "INSERT INTO goruntuler(kullanici_id, tarla_id, dosya_yolu, sha256, genislik, yukseklik, "
                "enlem, boylam, cekim_zamani) VALUES (?,?,?,?,?,?,?,?,?) RETURNING goruntu_id",
                (kullanici_id, tarla_id, dosya_yolu, sha256, genislik, yukseklik, enlem, boylam, cekim_zamani))
            en_iyi_hid, en_iyi_p = olasiliklar[0]
            tespit_id = self.ekle(
                "INSERT INTO tespitler(goruntu_id, model_id, hastalik_id, guven, sure_ms) "
                "VALUES (?,?,?,?,?) RETURNING tespit_id",
                (goruntu_id, model_id, en_iyi_hid, float(en_iyi_p), sure_ms))
            for sira, (hid, p) in enumerate(olasiliklar, start=1):
                self.calistir("INSERT INTO tespit_olasiliklari(tespit_id, sira, hastalik_id, olasilik) "
                              "VALUES (?,?,?,?)", (tespit_id, sira, hid, float(p)))
            return tespit_id

    def geri_bildirim(self, tespit_id: int, kullanici_id: int, dogru_sinif_kodu: str, yorum: str | None = None):
        h = self.tek("SELECT hastalik_id FROM hastaliklar WHERE sinif_kodu = ?", (dogru_sinif_kodu,))
        if not h:
            raise ValueError(f"Bilinmeyen sınıf: {dogru_sinif_kodu}")
        t = self.tek("SELECT hastalik_id FROM tespitler WHERE tespit_id = ?", (tespit_id,))
        durum = "dogrulandi" if t and t["hastalik_id"] == h["hastalik_id"] else "duzeltildi"
        with self.islem():
            self.calistir("INSERT INTO geri_bildirimler(tespit_id, kullanici_id, dogru_hastalik_id, yorum) "
                          "VALUES (?,?,?,?)", (tespit_id, kullanici_id, h["hastalik_id"], yorum))
            self.calistir("UPDATE tespitler SET durum = ? WHERE tespit_id = ?", (durum, tespit_id))
        return durum

    def ilaclama_kaydet(self, tarla_id, ilac_etken_madde, uygulama_tarihi, tespit_id=None, doz=None, notlar=None):
        i = self.tek("SELECT ilac_id FROM ilaclar WHERE etken_madde = ?", (ilac_etken_madde,))
        if not i:
            raise ValueError(f"Bilinmeyen etken madde: {ilac_etken_madde}")
        with self.islem():
            return self.ekle("INSERT INTO ilaclama_kayitlari(tarla_id, tespit_id, ilac_id, uygulama_tarihi, "
                             "uygulanan_doz, notlar) VALUES (?,?,?,?,?,?) RETURNING uygulama_id",
                             (tarla_id, tespit_id, i["ilac_id"], uygulama_tarihi, doz, notlar))

    def tespit_detayi(self, tespit_id: int) -> dict:
        ozet = self.tek("SELECT * FROM v_tespit_gecmisi WHERE tespit_id = ?", (tespit_id,))
        alternatifler = self.sorgu(
            "SELECT o.sira, h.ad_tr, o.olasilik FROM tespit_olasiliklari o "
            "JOIN hastaliklar h ON h.hastalik_id = o.hastalik_id WHERE o.tespit_id = ? ORDER BY o.sira",
            (tespit_id,))
        oneriler = self.sorgu("SELECT * FROM v_tespit_onerileri WHERE tespit_id = ? ORDER BY oncelik", (tespit_id,))
        hastalik = self.tek(
            "SELECT h.belirtiler, h.kulturel_onlemler, h.etmen_adi, h.risk_seviyesi FROM tespitler t "
            "JOIN hastaliklar h ON h.hastalik_id = t.hastalik_id WHERE t.tespit_id = ?", (tespit_id,))
        return {"ozet": ozet, "alternatifler": alternatifler, "hastalik": hastalik, "ilaclama_onerileri": oneriler}

    def gecmis(self, kullanici_adi: str | None = None, limit: int = 50) -> list[dict]:
        if kullanici_adi:
            return self.sorgu("SELECT * FROM v_tespit_gecmisi WHERE kullanici = ? "
                              "ORDER BY tespit_zamani DESC LIMIT ?", (kullanici_adi, limit))
        return self.sorgu("SELECT * FROM v_tespit_gecmisi ORDER BY tespit_zamani DESC LIMIT ?", (limit,))

    def bolgesel_ozet(self) -> list[dict]:
        return self.sorgu("SELECT * FROM v_bolgesel_ozet ORDER BY tespit_sayisi DESC")

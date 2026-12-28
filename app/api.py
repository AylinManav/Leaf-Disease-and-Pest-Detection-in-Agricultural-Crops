"""
REST API ve web arayüzü.
Çalıştırma:  python arayuz.py   (veya: uvicorn app.api:app --reload)
Arayüz: http://127.0.0.1:8000     API belgeleri: http://127.0.0.1:8000/docs
"""
import hashlib
import io
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from starlette.concurrency import run_in_threadpool

from database.db import Veritabani

STATIK = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Yaprak Hastalığı ve Zararlı Tespit API")
app.mount("/static", StaticFiles(directory=STATIK), name="static")
db = Veritabani()
_tahminci = None


@app.middleware("http")
async def onbellek_kontrolu(request, call_next):
    """Tarayıcı arayüz dosyalarının eski sürümünü önbellekten kullanmasın, her açılışta kontrol etsin."""
    yanit = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static"):
        yanit.headers["Cache-Control"] = "no-cache"
    return yanit


def tahminci():
    global _tahminci
    if _tahminci is None:
        from ml.tahmin import Tahminci
        _tahminci = Tahminci(db)
    return _tahminci


@app.get("/", include_in_schema=False)
def ana_sayfa():
    # JS ve CSS adreslerine dosyanın değişme zamanı eklenir; dosya değişince tarayıcı yenisini indirir.
    html = (STATIK / "index.html").read_text(encoding="utf-8")
    for ad in ("uygulama.js", "stil.css"):
        surum = int((STATIK / ad).stat().st_mtime)
        html = html.replace(f"/static/{ad}", f"/static/{ad}?v={surum}")
    return HTMLResponse(html)


@app.post("/tespit")
async def tespit(goruntu: UploadFile = File(...), kullanici_id: int = Form(...),
                 tarla_id: int | None = Form(None), enlem: float | None = Form(None),
                 boylam: float | None = Form(None)):
    if not (goruntu.content_type or "").startswith("image/"):
        raise HTTPException(400, "Görüntü dosyası yükleyin.")
    if not db.tek("SELECT 1 AS v FROM kullanicilar WHERE kullanici_id = ?", (kullanici_id,)):
        raise HTTPException(404, "Kullanıcı bulunamadı.")
    if tarla_id is not None and not db.tek("SELECT 1 AS v FROM tarlalar WHERE tarla_id = ? AND kullanici_id = ?",
                                           (tarla_id, kullanici_id)):
        raise HTTPException(400, "Bu tarla seçili kullanıcıya ait değil.")
    if (enlem is None) != (boylam is None):
        raise HTTPException(400, "Enlem ve boylamı birlikte girin ya da ikisini de boş bırakın.")
    if enlem is not None and not (-90 <= enlem <= 90 and -180 <= boylam <= 180):
        raise HTTPException(400, "Konum geçersiz: enlem -90 ile 90, boylam -180 ile 180 arasında olmalı.")

    veri = await goruntu.read()
    try:
        Image.open(io.BytesIO(veri)).verify()
    except Exception:
        raise HTTPException(400, "Dosya okunamadı, geçerli bir görüntü değil.")

    # Aynı fotoğraf başka bir kullanıcı ya da tarla adına daha önce yüklendiyse, kaydı karıştırmamak için reddet
    sha = hashlib.sha256(veri).hexdigest()
    onceki = db.tek("SELECT g.kullanici_id, g.tarla_id, MAX(t.tespit_id) AS tespit_id FROM goruntuler g "
                    "LEFT JOIN tespitler t ON t.goruntu_id = g.goruntu_id WHERE g.sha256 = ? "
                    "GROUP BY g.goruntu_id", (sha,))
    if onceki and (onceki["kullanici_id"] != kullanici_id or onceki["tarla_id"] != tarla_id):
        raise HTTPException(409, f"Bu fotoğraf daha önce başka bir kullanıcı ya da tarla için yüklenmiş "
                                 f"(tespit #{onceki['tespit_id']}).")

    with tempfile.NamedTemporaryFile(suffix=Path(goruntu.filename or "x.jpg").suffix, delete=False) as tmp:
        tmp.write(veri)
    try:
        # Model çalışırken sunucu diğer istekleri bekletmesin
        return await run_in_threadpool(tahminci().tespit, Path(tmp.name), kullanici_id, tarla_id, enlem, boylam)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


@app.get("/tespit/{tespit_id}")
def tespit_getir(tespit_id: int):
    d = db.tespit_detayi(tespit_id)
    if not d["ozet"]:
        raise HTTPException(404, "Tespit bulunamadı.")
    return d


@app.get("/tespit/{tespit_id}/goruntu", include_in_schema=False)
def tespit_goruntusu(tespit_id: int):
    r = db.tek("SELECT g.dosya_yolu FROM tespitler t JOIN goruntuler g ON g.goruntu_id = t.goruntu_id "
               "WHERE t.tespit_id = ?", (tespit_id,))
    if not r or not Path(r["dosya_yolu"]).exists():
        raise HTTPException(404)
    return FileResponse(r["dosya_yolu"])


@app.get("/tespit/{tespit_id}/isi-haritasi", include_in_schema=False)
def isi_haritasi(tespit_id: int):
    """Grad-CAM görüntüsü. Bir kez üretilir, sonra diskten verilir."""
    r = db.tek("SELECT g.dosya_yolu FROM tespitler t JOIN goruntuler g ON g.goruntu_id = t.goruntu_id "
               "WHERE t.tespit_id = ?", (tespit_id,))
    if not r or not Path(r["dosya_yolu"]).exists():
        raise HTTPException(404)
    t = tahminci()
    kaynak = Path(r["dosya_yolu"])
    hedef = kaynak.with_name(f"{kaynak.stem}_cam_m{t.model_id}.jpg")
    if not hedef.exists():
        img, _ = t.isi_haritasi(Image.open(kaynak))
        img.save(hedef, quality=90)
    return FileResponse(hedef)


@app.post("/tespit/{tespit_id}/geri-bildirim")
def geri_bildirim(tespit_id: int, kullanici_id: int = Form(...), dogru_sinif_kodu: str = Form(...),
                  yorum: str | None = Form(None)):
    if not db.tek("SELECT 1 AS v FROM tespitler WHERE tespit_id = ?", (tespit_id,)):
        raise HTTPException(404, "Tespit bulunamadı.")
    if not db.tek("SELECT 1 AS v FROM kullanicilar WHERE kullanici_id = ?", (kullanici_id,)):
        raise HTTPException(404, "Kullanıcı bulunamadı.")
    try:
        return {"durum": db.geri_bildirim(tespit_id, kullanici_id, dogru_sinif_kodu, yorum)}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/gecmis")
def gecmis(kullanici: str | None = None, limit: int = 100):
    return db.gecmis(kullanici, max(1, min(limit, 500)))


@app.get("/bolgesel-ozet")
def bolgesel_ozet():
    return db.bolgesel_ozet()


@app.get("/kullanicilar")
def kullanicilar():
    return db.sorgu("SELECT kullanici_id, ad_soyad, rol FROM kullanicilar ORDER BY ad_soyad")


@app.post("/kullanicilar")
def kullanici_ekle(ad_soyad: str = Form(...), eposta: str | None = Form(None)):
    return {"kullanici_id": db.kullanici_ekle(ad_soyad, eposta or None)}


@app.get("/kullanicilar/{kullanici_id}/tarlalar")
def tarlalar(kullanici_id: int):
    return db.sorgu("SELECT t.tarla_id, t.tarla_adi, t.il, t.ilce, t.enlem, t.boylam, b.ad_tr AS bitki "
                    "FROM tarlalar t LEFT JOIN bitki_turleri b ON b.bitki_id = t.bitki_id "
                    "WHERE t.kullanici_id = ? ORDER BY t.tarla_adi", (kullanici_id,))


@app.post("/kullanicilar/{kullanici_id}/tarlalar")
def tarla_ekle(kullanici_id: int, tarla_adi: str = Form(...), il: str | None = Form(None),
               ilce: str | None = Form(None), enlem: float | None = Form(None), boylam: float | None = Form(None),
               alan_dekar: float | None = Form(None), bitki_en: str | None = Form(None)):
    return {"tarla_id": db.tarla_ekle(kullanici_id, tarla_adi, il, ilce, enlem, boylam, alan_dekar, bitki_en)}


@app.get("/bitkiler")
def bitkiler():
    return db.sorgu("SELECT ad_en, ad_tr FROM bitki_turleri ORDER BY ad_tr")


@app.get("/hastaliklar")
def hastaliklar():
    return db.sorgu("SELECT h.sinif_kodu, h.ad_tr, b.ad_tr AS bitki, h.etmen_turu, h.risk_seviyesi "
                    "FROM hastaliklar h JOIN bitki_turleri b ON b.bitki_id = h.bitki_id ORDER BY b.ad_tr, h.ad_tr")


@app.get("/model")
def model_bilgisi():
    return {"aktif": db.aktif_model(),
            "tum": db.sorgu("SELECT model_id, mimari, surum, dogruluk, f1_makro, saha_dogruluk, boyut_mb, "
                            "cikarim_ms, aktif FROM model_surumleri ORDER BY model_id")}

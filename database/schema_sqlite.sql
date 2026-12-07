-- Yaprak hastalığı ve zararlı tespit sistemi - veritabanı şeması (SQLite)
PRAGMA foreign_keys = ON;

-- Referans tabloları

-- Bitki / ürün türleri (Domates, Patates, Elma ...)
CREATE TABLE IF NOT EXISTS bitki_turleri (
    bitki_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ad_tr         TEXT NOT NULL UNIQUE,
    ad_en         TEXT NOT NULL UNIQUE,
    latince_ad    TEXT
);

-- Hastalık / zararlı / sağlıklı sınıfları.
-- Modelin her çıktı sınıfı bu tablodaki bir satıra karşılık gelir.
CREATE TABLE IF NOT EXISTS hastaliklar (
    hastalik_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    bitki_id      INTEGER NOT NULL REFERENCES bitki_turleri(bitki_id) ON DELETE RESTRICT,
    sinif_kodu    TEXT NOT NULL UNIQUE,          -- veri setindeki klasör adı (ör. Tomato___Late_blight)
    ad_tr         TEXT NOT NULL,
    ad_en         TEXT NOT NULL,
    etmen_turu    TEXT NOT NULL CHECK (etmen_turu IN
                    ('mantar','bakteri','virus','zararli','oomiset','fizyolojik','saglikli')),
    etmen_adi     TEXT,                          -- ör. Phytophthora infestans
    belirtiler    TEXT,
    kulturel_onlemler TEXT,
    risk_seviyesi INTEGER NOT NULL DEFAULT 0 CHECK (risk_seviyesi BETWEEN 0 AND 5)
);
CREATE INDEX IF NOT EXISTS ix_hastalik_bitki ON hastaliklar(bitki_id);

-- Bitki koruma ürünleri (etken madde bazında)
CREATE TABLE IF NOT EXISTS ilaclar (
    ilac_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    etken_madde       TEXT NOT NULL UNIQUE,
    ilac_grubu        TEXT NOT NULL CHECK (ilac_grubu IN
                        ('fungisit','bakterisit','insektisit','akarisit','biyolojik','diger')),
    etki_kodu         TEXT,                      -- FRAC / IRAC kodu
    hasat_araligi_gun INTEGER,                   -- son ilaçlama ile hasat arası gün
    organik_uygun     INTEGER NOT NULL DEFAULT 0 CHECK (organik_uygun IN (0,1)),
    aciklama          TEXT
);

-- Hastalık - ilaç önerileri (çoka çok)
CREATE TABLE IF NOT EXISTS ilaclama_onerileri (
    oneri_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    hastalik_id       INTEGER NOT NULL REFERENCES hastaliklar(hastalik_id) ON DELETE CASCADE,
    ilac_id           INTEGER NOT NULL REFERENCES ilaclar(ilac_id) ON DELETE RESTRICT,
    oncelik           INTEGER NOT NULL DEFAULT 1,  -- 1 = ilk tercih
    uygulama_zamani   TEXT,                        -- ör. "İlk belirtide, 7-10 gün arayla"
    doz_notu          TEXT NOT NULL DEFAULT 'Ruhsatlı ürün etiketindeki doza uyunuz.',
    UNIQUE (hastalik_id, ilac_id)
);

-- Kullanıcı ve konum tabloları

CREATE TABLE IF NOT EXISTS kullanicilar (
    kullanici_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    ad_soyad      TEXT NOT NULL,
    eposta        TEXT UNIQUE,
    telefon       TEXT,
    rol           TEXT NOT NULL DEFAULT 'ciftci' CHECK (rol IN ('ciftci','uzman','yonetici')),
    kayit_tarihi  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Tarla / parsel bilgileri ve konumu
CREATE TABLE IF NOT EXISTS tarlalar (
    tarla_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_id  INTEGER NOT NULL REFERENCES kullanicilar(kullanici_id) ON DELETE CASCADE,
    bitki_id      INTEGER REFERENCES bitki_turleri(bitki_id),
    tarla_adi     TEXT NOT NULL,
    il            TEXT,
    ilce          TEXT,
    enlem         REAL CHECK (enlem  BETWEEN -90  AND 90),
    boylam        REAL CHECK (boylam BETWEEN -180 AND 180),
    alan_dekar    REAL CHECK (alan_dekar > 0),
    UNIQUE (kullanici_id, tarla_adi)
);
CREATE INDEX IF NOT EXISTS ix_tarla_konum ON tarlalar(il, ilce);

-- Model, görüntü ve tespit tabloları

-- Eğitilmiş model sürümleri (ResNet50, MobileNetV3 ...)
CREATE TABLE IF NOT EXISTS model_surumleri (
    model_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    mimari        TEXT NOT NULL,                 -- resnet50 / mobilenet_v3_large ...
    surum         TEXT NOT NULL,
    dosya_yolu    TEXT NOT NULL,
    sinif_sayisi  INTEGER NOT NULL,
    dogruluk      REAL,                          -- test accuracy
    f1_makro      REAL,
    saha_dogruluk REAL,                          -- PlantDoc (saha fotoğrafları) test doğruluğu
    saha_f1       REAL,
    boyut_mb      REAL,
    cikarim_ms    REAL,                          -- tek görüntü, CPU
    egitim_tarihi TEXT NOT NULL DEFAULT (datetime('now')),
    aktif         INTEGER NOT NULL DEFAULT 0 CHECK (aktif IN (0,1)),
    UNIQUE (mimari, surum)
);

-- Yüklenen yaprak görüntüleri
CREATE TABLE IF NOT EXISTS goruntuler (
    goruntu_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_id  INTEGER NOT NULL REFERENCES kullanicilar(kullanici_id) ON DELETE CASCADE,
    tarla_id      INTEGER REFERENCES tarlalar(tarla_id) ON DELETE SET NULL,
    dosya_yolu    TEXT NOT NULL,
    sha256        TEXT NOT NULL UNIQUE,          -- aynı görüntü iki kez kaydedilmesin
    genislik      INTEGER,
    yukseklik     INTEGER,
    enlem         REAL CHECK (enlem  BETWEEN -90  AND 90),   -- fotoğrafın GPS konumu
    boylam        REAL CHECK (boylam BETWEEN -180 AND 180),
    cekim_zamani  TEXT,
    yukleme_zamani TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_goruntu_tarla ON goruntuler(tarla_id);

-- Modelin her tahmini bir tespit kaydıdır
CREATE TABLE IF NOT EXISTS tespitler (
    tespit_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    goruntu_id    INTEGER NOT NULL REFERENCES goruntuler(goruntu_id) ON DELETE CASCADE,
    model_id      INTEGER NOT NULL REFERENCES model_surumleri(model_id),
    hastalik_id   INTEGER NOT NULL REFERENCES hastaliklar(hastalik_id),  -- en olası sınıf
    guven         REAL NOT NULL CHECK (guven BETWEEN 0 AND 1),
    siddet        INTEGER CHECK (siddet BETWEEN 0 AND 5),
    sure_ms       REAL,
    durum         TEXT NOT NULL DEFAULT 'beklemede'
                    CHECK (durum IN ('beklemede','dogrulandi','duzeltildi','reddedildi')),
    tespit_zamani TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_tespit_zaman    ON tespitler(tespit_zamani);
CREATE INDEX IF NOT EXISTS ix_tespit_hastalik ON tespitler(hastalik_id);

-- Tespitteki ilk 3 olasılık
CREATE TABLE IF NOT EXISTS tespit_olasiliklari (
    tespit_id     INTEGER NOT NULL REFERENCES tespitler(tespit_id) ON DELETE CASCADE,
    sira          INTEGER NOT NULL CHECK (sira >= 1),
    hastalik_id   INTEGER NOT NULL REFERENCES hastaliklar(hastalik_id),
    olasilik      REAL NOT NULL CHECK (olasilik BETWEEN 0 AND 1),
    PRIMARY KEY (tespit_id, sira)
);

-- Uzman/çiftçi düzeltmeleri (sonradan yeniden eğitimde kullanılabilir)
CREATE TABLE IF NOT EXISTS geri_bildirimler (
    geri_bildirim_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tespit_id     INTEGER NOT NULL REFERENCES tespitler(tespit_id) ON DELETE CASCADE,
    kullanici_id  INTEGER NOT NULL REFERENCES kullanicilar(kullanici_id),
    dogru_hastalik_id INTEGER NOT NULL REFERENCES hastaliklar(hastalik_id),
    yorum         TEXT,
    zaman         TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Tarlada fiilen yapılan ilaçlamalar
CREATE TABLE IF NOT EXISTS ilaclama_kayitlari (
    uygulama_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    tarla_id      INTEGER NOT NULL REFERENCES tarlalar(tarla_id) ON DELETE CASCADE,
    tespit_id     INTEGER REFERENCES tespitler(tespit_id) ON DELETE SET NULL,
    ilac_id       INTEGER NOT NULL REFERENCES ilaclar(ilac_id),
    uygulama_tarihi TEXT NOT NULL,
    uygulanan_doz TEXT,
    notlar        TEXT
);

-- Görünümler

-- Tespit geçmişi
CREATE VIEW IF NOT EXISTS v_tespit_gecmisi AS
SELECT  t.tespit_id,
        t.tespit_zamani,
        k.ad_soyad                         AS kullanici,
        tr.tarla_adi, tr.il, tr.ilce,
        COALESCE(g.enlem,  tr.enlem)       AS enlem,
        COALESCE(g.boylam, tr.boylam)      AS boylam,
        b.ad_tr                            AS bitki,
        h.ad_tr                            AS teshis,
        h.etmen_turu,
        ROUND(t.guven * 100, 1)            AS guven_yuzde,
        t.durum,
        m.mimari || ' ' || m.surum         AS model
FROM tespitler t
JOIN goruntuler       g  ON g.goruntu_id  = t.goruntu_id
JOIN kullanicilar     k  ON k.kullanici_id = g.kullanici_id
LEFT JOIN tarlalar    tr ON tr.tarla_id   = g.tarla_id
JOIN hastaliklar      h  ON h.hastalik_id = t.hastalik_id
JOIN bitki_turleri    b  ON b.bitki_id    = h.bitki_id
JOIN model_surumleri  m  ON m.model_id    = t.model_id;

-- Tespit + önerilen ilaçlama
CREATE VIEW IF NOT EXISTS v_tespit_onerileri AS
SELECT  t.tespit_id, h.ad_tr AS teshis, o.oncelik,
        i.etken_madde, i.ilac_grubu, i.etki_kodu, i.hasat_araligi_gun,
        o.uygulama_zamani, o.doz_notu, h.kulturel_onlemler
FROM tespitler t
JOIN hastaliklar        h ON h.hastalik_id = t.hastalik_id
JOIN ilaclama_onerileri o ON o.hastalik_id = h.hastalik_id
JOIN ilaclar            i ON i.ilac_id     = o.ilac_id;

-- İl/ilçe bazında hastalık sayıları
CREATE VIEW IF NOT EXISTS v_bolgesel_ozet AS
SELECT  tr.il, tr.ilce, h.ad_tr AS teshis,
        COUNT(*)                 AS tespit_sayisi,
        ROUND(AVG(t.guven),3)    AS ort_guven,
        MAX(t.tespit_zamani)     AS son_tespit
FROM tespitler t
JOIN goruntuler  g  ON g.goruntu_id  = t.goruntu_id
JOIN tarlalar    tr ON tr.tarla_id   = g.tarla_id
JOIN hastaliklar h  ON h.hastalik_id = t.hastalik_id
WHERE h.etmen_turu <> 'saglikli' AND t.durum <> 'reddedildi'
GROUP BY tr.il, tr.ilce, h.ad_tr;

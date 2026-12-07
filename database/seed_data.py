"""
Referans verisi: PlantVillage veri setindeki 38 sınıf -> bitki, hastalık/zararlı,
etken madde bazlı ilaçlama önerileri.

ÖNEMLİ: İlaç önerileri eğitim/prototip amaçlıdır. Sahada kullanmadan önce her etken
maddenin ilgili ürün + hastalık için Türkiye'de ruhsatlı olup olmadığı Tarım ve Orman
Bakanlığı Bitki Koruma Ürünleri (BKÜ) Veritabanından ve ürün etiketinden kontrol
edilmeli; doz ve hasat aralığı etikete göre uygulanmalıdır. Bu nedenle tabloda sabit
doz ve hasat aralığı (PHI) değeri tutulmamıştır.
"""

# (ad_tr, ad_en, latince_ad)
BITKILER = {
    "Apple":      ("Elma", "Apple", "Malus domestica"),
    "Blueberry":  ("Yaban mersini", "Blueberry", "Vaccinium corymbosum"),
    "Cherry":     ("Kiraz / Vişne", "Cherry", "Prunus avium / P. cerasus"),
    "Corn":       ("Mısır", "Corn (maize)", "Zea mays"),
    "Grape":      ("Üzüm (Asma)", "Grape", "Vitis vinifera"),
    "Orange":     ("Portakal", "Orange", "Citrus sinensis"),
    "Peach":      ("Şeftali", "Peach", "Prunus persica"),
    "Pepper":     ("Biber (dolmalık)", "Bell pepper", "Capsicum annuum"),
    "Potato":     ("Patates", "Potato", "Solanum tuberosum"),
    "Raspberry":  ("Ahududu", "Raspberry", "Rubus idaeus"),
    "Soybean":    ("Soya", "Soybean", "Glycine max"),
    "Squash":     ("Kabak", "Squash", "Cucurbita pepo"),
    "Strawberry": ("Çilek", "Strawberry", "Fragaria × ananassa"),
    "Tomato":     ("Domates", "Tomato", "Solanum lycopersicum"),
}

# etken_madde: (grup, FRAC/IRAC kodu, organik_uygun, açıklama)
ILACLAR = {
    "Bakır hidroksit":          ("fungisit",  "FRAC M01", 1, "Koruyucu; mantar ve bakteri etmenlerine karşı geniş etkili."),
    "Bakır oksiklorür":         ("bakterisit","FRAC M01", 1, "Koruyucu bakırlı preparat; bakteriyel lekelerde kullanılır."),
    "Kükürt":                   ("fungisit",  "FRAC M02", 1, "Külleme etmenlerine karşı; yüksek sıcaklıkta yanıklık yapabilir."),
    "Kaptan":                   ("fungisit",  "FRAC M04", 0, "Koruyucu, çok yönlü etkili."),
    "Azoksistrobin":            ("fungisit",  "FRAC 11",  0, "Strobilurin; direnç riski yüksek, sezonda sınırlı kullanım."),
    "Piraklostrobin + Boskalid":("fungisit",  "FRAC 11+7",0, "Karışım; direnç yönetiminde rotasyonla kullanılır."),
    "Difenokonazol":            ("fungisit",  "FRAC 3",   0, "Triazol (DMI); sistemik, koruyucu ve tedavi edici."),
    "Tebukonazol":              ("fungisit",  "FRAC 3",   0, "Triazol (DMI); pas ve yaprak lekelerinde."),
    "Simoksanil":               ("fungisit",  "FRAC 27",  0, "Mildiyö/geç yanıklık; kısa kalıcı, partnerle kullanılır."),
    "Metalaksil-M":             ("fungisit",  "FRAC 4",   0, "Oomiset etmenlerine sistemik; tek başına kullanılmamalı."),
    "Bacillus subtilis":        ("biyolojik", "FRAC BM02",1, "Biyolojik fungisit/bakterisit."),
    "Potasyum bikarbonat":      ("fungisit",  "FRAC NC",  1, "Külleme için temas etkili, organik tarıma uygun."),
    "Abamektin":                ("akarisit",  "IRAC 6",   0, "Akar ve bazı böceklere; arıya toksik, çiçeklenmede dikkat."),
    "Spiromesifen":             ("akarisit",  "IRAC 23",  0, "Akar ve beyazsineğe; yumurta ve nimf dönemine etkili."),
    "Phytoseiulus persimilis":  ("biyolojik", "-",        1, "Avcı akar; kırmızı örümceğe karşı biyolojik mücadele."),
    "Asetamiprid":              ("insektisit","IRAC 4A",  0, "Neonikotinoid; virüs vektörü beyazsinek/psillid kontrolü."),
    "Azadiraktin (Neem)":       ("insektisit","IRAC UN",  1, "Bitkisel kökenli; beyazsinek ve psillide karşı."),
}

# sinif_kodu -> (bitki_anahtari, ad_tr, ad_en, etmen_turu, etmen_adi, risk, belirtiler, kulturel, [(ilac, oncelik, zaman)])
H = []
def h(kod, bitki, ad_tr, ad_en, tur, etmen, risk, belirti, kulturel, oneriler=()):
    H.append(dict(sinif_kodu=kod, bitki=bitki, ad_tr=ad_tr, ad_en=ad_en, etmen_turu=tur,
                  etmen_adi=etmen, risk_seviyesi=risk, belirtiler=belirti,
                  kulturel_onlemler=kulturel, oneriler=list(oneriler)))

SAGLIKLI_NOT = "Bitki sağlıklı görünüyor. Düzenli gözlem ve dengeli gübrelemeye devam edin."

# --- Elma ---
h("Apple___Apple_scab", "Apple", "Elma karalekesi", "Apple scab", "mantar", "Venturia inaequalis", 4,
  "Yapraklarda zeytin yeşili-kahverengi, kadifemsi lekeler; meyvede çatlak kabuklu lekeler.",
  "Dökülen yaprakları toplayıp imha edin, taç havalanmasını budamayla artırın, dayanıklı çeşit tercih edin.",
  [("Kaptan", 1, "Pembe çiçek tomurcuğundan itibaren, tahmin-uyarı sistemine göre"),
   ("Difenokonazol", 2, "Enfeksiyon sonrası tedavi edici uygulama"),
   ("Bakır hidroksit", 3, "Uyanma döneminde (tomurcuk patlaması)")])
h("Apple___Black_rot", "Apple", "Elma siyah çürüklüğü", "Apple black rot", "mantar", "Botryosphaeria obtusa", 3,
  "Yapraklarda mor kenarlı 'kurbağa gözü' lekeleri, meyvede siyah çürüklük, dallarda kanser.",
  "Kanserli dalları ve mumyalaşmış meyveleri budayıp uzaklaştırın.",
  [("Kaptan", 1, "Çiçeklenmeden itibaren koruyucu"), ("Bakır hidroksit", 2, "Kış/erken ilkbahar")])
h("Apple___Cedar_apple_rust", "Apple", "Elma ardıç pası", "Cedar apple rust", "mantar", "Gymnosporangium juniperi-virginianae", 3,
  "Yaprak üst yüzünde parlak turuncu-sarı lekeler, alt yüzde püstüller.",
  "Yakındaki ardıç (Juniperus) konukçularını uzaklaştırın, dayanıklı çeşit kullanın.",
  [("Tebukonazol", 1, "Pembe tomurcuk–petal dökümü"), ("Difenokonazol", 2, "Rotasyon için")])
h("Apple___healthy", "Apple", "Elma - sağlıklı", "Apple healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Tek sınıflı sağlıklılar ---
h("Blueberry___healthy", "Blueberry", "Yaban mersini - sağlıklı", "Blueberry healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)
h("Raspberry___healthy", "Raspberry", "Ahududu - sağlıklı", "Raspberry healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)
h("Soybean___healthy", "Soybean", "Soya - sağlıklı", "Soybean healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Kiraz ---
h("Cherry_(including_sour)___Powdery_mildew", "Cherry", "Kiraz küllemesi", "Cherry powdery mildew", "mantar", "Podosphaera clandestina", 3,
  "Genç yapraklarda beyaz, unumsu misel tabakası; yapraklarda kıvrılma.",
  "Aşırı azotlu gübrelemeden kaçının, taç içini havalandırın.",
  [("Kükürt", 1, "İlk belirtide, sıcaklık 30°C altındayken"), ("Potasyum bikarbonat", 2, "Organik alternatif"),
   ("Difenokonazol", 3, "Yoğun enfeksiyonda")])
h("Cherry_(including_sour)___healthy", "Cherry", "Kiraz - sağlıklı", "Cherry healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Mısır ---
h("Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot", "Corn", "Mısır gri yaprak lekesi", "Gray leaf spot", "mantar", "Cercospora zeae-maydis", 3,
  "Damarlarla sınırlı, dikdörtgen, gri-kahverengi lekeler.",
  "Ekim nöbeti, anız yönetimi, dayanıklı hibrit.",
  [("Azoksistrobin", 1, "Tepe püskülü döneminde, hastalık eşiği aşıldığında"), ("Tebukonazol", 2, "Rotasyon için")])
h("Corn_(maize)___Common_rust_", "Corn", "Mısır pası", "Common rust", "mantar", "Puccinia sorghi", 2,
  "Yaprağın her iki yüzünde kiremit kırmızısı, tozlu püstüller.",
  "Dayanıklı hibrit kullanın; çoğu durumda ekonomik eşik aşılmaz.",
  [("Tebukonazol", 1, "Erken dönemde yoğun enfeksiyonda"), ("Azoksistrobin", 2, "Rotasyon için")])
h("Corn_(maize)___Northern_Leaf_Blight", "Corn", "Mısır kuzey yaprak yanıklığı", "Northern leaf blight", "mantar", "Exserohilum turcicum", 3,
  "Uzun (2,5–15 cm), puro şeklinde gri-yeşil lezyonlar.",
  "Ekim nöbeti, anızın toprağa gömülmesi, dayanıklı hibrit.",
  [("Azoksistrobin", 1, "Püskül çıkarma öncesi-sonrası"), ("Piraklostrobin + Boskalid", 2, "Rotasyon için")])
h("Corn_(maize)___healthy", "Corn", "Mısır - sağlıklı", "Corn healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Üzüm ---
h("Grape___Black_rot", "Grape", "Asma siyah çürüklüğü", "Grape black rot", "mantar", "Guignardia bidwellii", 4,
  "Yapraklarda kahverengi, siyah noktalı lekeler; tanelerde buruşup mumyalaşma.",
  "Mumyalaşmış taneleri ve hastalıklı sürgünleri temizleyin.",
  [("Kaptan", 1, "Sürgünler 10-15 cm iken başlayarak koruyucu"), ("Difenokonazol", 2, "Çiçeklenme–tane tutumu")])
h("Grape___Esca_(Black_Measles)", "Grape", "Asma esca hastalığı", "Esca (black measles)", "mantar",
  "Phaeomoniella chlamydospora, Phaeoacremonium spp.", 4,
  "Yapraklarda damar araları sararıp kuruyan 'kaplan çizgisi' deseni; tanelerde koyu noktalar.",
  "Kimyasal tedavisi yoktur. Budama yaralarını koruyun, kuru yılda budayın, hastalıklı omcaları işaretleyip söküp imha edin.")
h("Grape___Leaf_blight_(Isariopsis_Leaf_Spot)", "Grape", "Asma yaprak yanıklığı (Isariopsis)", "Isariopsis leaf spot", "mantar",
  "Pseudocercospora vitis", 2,
  "Yaşlı yapraklarda düzensiz koyu kahverengi lekeler, erken yaprak dökümü.",
  "Bağ içi havalandırma, dökülen yaprakların temizlenmesi.",
  [("Bakır hidroksit", 1, "Belirtiler görüldüğünde"), ("Kaptan", 2, "Rotasyon için")])
h("Grape___healthy", "Grape", "Asma - sağlıklı", "Grape healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Portakal ---
h("Orange___Haunglongbing_(Citrus_greening)", "Orange", "Turunçgil yeşillenme hastalığı (HLB)", "Huanglongbing (citrus greening)",
  "bakteri", "Candidatus Liberibacter spp. (vektör: Diaphorina citri)", 5,
  "Yapraklarda asimetrik benekli sararma, küçük ve şekilsiz, acı meyveler.",
  "KARANTİNA ETMENİ: Tedavisi yoktur. Şüphede İl/İlçe Tarım Müdürlüğüne bildirin; hastalıklı ağaçlar sökülür, vektör psillid kontrol edilir.",
  [("Asetamiprid", 1, "Vektör psillid (Diaphorina citri) kontrolü için – yalnızca yetkili önerisiyle"),
   ("Azadiraktin (Neem)", 2, "Organik vektör baskılama")])

# --- Şeftali ---
h("Peach___Bacterial_spot", "Peach", "Şeftali bakteriyel leke", "Peach bacterial spot", "bakteri", "Xanthomonas arboricola pv. pruni", 3,
  "Yapraklarda köşeli, mor-kahverengi lekeler, delik delik görünüm (saçma deliği).",
  "Dayanıklı çeşit, dengeli azot, rüzgâr kıran.",
  [("Bakır oksiklorür", 1, "Yaprak dökümü ve uyanma döneminde"), ("Bacillus subtilis", 2, "Vejetasyon döneminde biyolojik destek")])
h("Peach___healthy", "Peach", "Şeftali - sağlıklı", "Peach healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Biber ---
h("Pepper,_bell___Bacterial_spot", "Pepper", "Biber bakteriyel leke", "Pepper bacterial spot", "bakteri", "Xanthomonas euvesicatoria", 3,
  "Yapraklarda suyla ıslanmış görünümlü, sonra kahverengileşen küçük lekeler.",
  "Sertifikalı tohum/fide, yağmurlama sulamadan kaçının, ekim nöbeti.",
  [("Bakır hidroksit", 1, "İlk belirtide, 7-10 gün arayla"), ("Bacillus subtilis", 2, "Koruyucu biyolojik")])
h("Pepper,_bell___healthy", "Pepper", "Biber - sağlıklı", "Pepper healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Patates ---
h("Potato___Early_blight", "Potato", "Patates erken yanıklığı", "Potato early blight", "mantar", "Alternaria solani", 3,
  "Yaşlı yapraklarda iç içe halkalı (hedef tahtası) kahverengi lekeler.",
  "Ekim nöbeti, dengeli gübreleme, hasat artıklarının imhası.",
  [("Azoksistrobin", 1, "İlk lekeler görüldüğünde"), ("Difenokonazol", 2, "Rotasyon için")])
h("Potato___Late_blight", "Potato", "Patates mildiyösü (geç yanıklık)", "Potato late blight", "oomiset", "Phytophthora infestans", 5,
  "Yaprak kenarlarında su emmiş görünümlü, hızla genişleyen koyu lekeler; alt yüzde beyaz küf.",
  "Sertifikalı tohumluk, boğaz doldurma, hastalıklı bitki artıklarını imha edin; nemli-serin havada hızla yayılır.",
  [("Simoksanil", 1, "Tahmin-uyarıya göre, ilk belirtide"), ("Metalaksil-M", 2, "Koruyucu partnerle karışım halinde"),
   ("Bakır hidroksit", 3, "Koruyucu")])
h("Potato___healthy", "Potato", "Patates - sağlıklı", "Potato healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Kabak ---
h("Squash___Powdery_mildew", "Squash", "Kabak küllemesi", "Squash powdery mildew", "mantar", "Podosphaera xanthii", 3,
  "Yaprak yüzeyinde beyaz, unumsu lekeler.",
  "Dayanıklı çeşit, sık ekimden kaçınma.",
  [("Kükürt", 1, "İlk belirtide"), ("Potasyum bikarbonat", 2, "Organik alternatif"), ("Azoksistrobin", 3, "Yoğun enfeksiyonda")])

# --- Çilek ---
h("Strawberry___Leaf_scorch", "Strawberry", "Çilek yaprak yanıklığı", "Strawberry leaf scorch", "mantar", "Diplocarpon earlianum", 2,
  "Yapraklarda çok sayıda küçük mor lekeler, sonra yaprak kenarlarında yanık görünüm.",
  "Hastalıklı yaprakları temizleyin, damla sulama kullanın.",
  [("Kaptan", 1, "Çiçeklenme öncesi"), ("Bakır hidroksit", 2, "Hasat sonrası")])
h("Strawberry___healthy", "Strawberry", "Çilek - sağlıklı", "Strawberry healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

# --- Domates ---
h("Tomato___Bacterial_spot", "Tomato", "Domates bakteriyel leke", "Tomato bacterial spot", "bakteri", "Xanthomonas spp.", 3,
  "Yaprak ve meyvede küçük, koyu, yağlı görünümlü lekeler.",
  "Sertifikalı tohum/fide, yağmurlama sulamadan kaçının.",
  [("Bakır hidroksit", 1, "İlk belirtide, 7-10 gün arayla"), ("Bacillus subtilis", 2, "Koruyucu biyolojik")])
h("Tomato___Early_blight", "Tomato", "Domates erken yanıklığı", "Tomato early blight", "mantar", "Alternaria solani", 3,
  "Alt yapraklarda halkalı kahverengi lekeler, sararma.",
  "Alt yaprakları alın, malçlama, ekim nöbeti.",
  [("Azoksistrobin", 1, "İlk lekeler görüldüğünde"), ("Difenokonazol", 2, "Rotasyon için")])
h("Tomato___Late_blight", "Tomato", "Domates mildiyösü (geç yanıklık)", "Tomato late blight", "oomiset", "Phytophthora infestans", 5,
  "Yapraklarda düzensiz, yağlı görünümlü koyu lekeler; alt yüzde beyaz küf; meyvede kahverengi sert çürüklük.",
  "Sera havalandırması, yaprak ıslaklığını azaltın, hastalıklı bitkileri hemen uzaklaştırın.",
  [("Simoksanil", 1, "Tahmin-uyarıya göre, ilk belirtide"), ("Metalaksil-M", 2, "Koruyucu partnerle karışım halinde"),
   ("Bakır hidroksit", 3, "Koruyucu")])
h("Tomato___Leaf_Mold", "Tomato", "Domates yaprak küfü", "Tomato leaf mold", "mantar", "Passalora fulva (Cladosporium fulvum)", 3,
  "Yaprak üstünde soluk sarı lekeler, alt yüzde zeytin yeşili-kahverengi kadifemsi küf.",
  "Serada nemi %85 altında tutun, havalandırın, dayanıklı çeşit.",
  [("Difenokonazol", 1, "İlk belirtide"), ("Bakır hidroksit", 2, "Koruyucu")])
h("Tomato___Septoria_leaf_spot", "Tomato", "Domates septorya yaprak lekesi", "Septoria leaf spot", "mantar", "Septoria lycopersici", 3,
  "Gri merkezli, koyu kenarlı, ortası siyah noktalı çok sayıda küçük yuvarlak leke.",
  "Bitki artıklarını imha edin, ekim nöbeti, alttan sulama.",
  [("Azoksistrobin", 1, "İlk belirtide"), ("Bakır hidroksit", 2, "Koruyucu")])
h("Tomato___Spider_mites Two-spotted_spider_mite", "Tomato", "Kırmızı örümcek (iki noktalı)", "Two-spotted spider mite", "zararli",
  "Tetranychus urticae", 4,
  "Yaprakta sarı-beyaz noktacıklar (beneklenme), alt yüzde ince ağ, yaprak bronzlaşması.",
  "Toz kalkmasını önleyin, yabancı otları temizleyin; avcı akar salımı ile biyolojik mücadele.",
  [("Phytoseiulus persimilis", 1, "Popülasyon düşükken salım"), ("Abamektin", 2, "Ekonomik zarar eşiği aşıldığında"),
   ("Spiromesifen", 3, "Rotasyon için")])
h("Tomato___Target_Spot", "Tomato", "Domates hedef leke", "Tomato target spot", "mantar", "Corynespora cassiicola", 3,
  "Açık kahverengi merkezli, halkalı lekeler; yaprak, gövde ve meyvede.",
  "Havalandırma, alt yaprakların alınması, bitki artıklarının imhası.",
  [("Azoksistrobin", 1, "İlk belirtide"), ("Difenokonazol", 2, "Rotasyon için")])
h("Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato", "Domates sarı yaprak kıvırcıklık virüsü (TYLCV)", "Tomato yellow leaf curl virus",
  "virus", "TYLCV (vektör: Bemisia tabaci – tütün beyazsineği)", 5,
  "Yapraklarda yukarı kıvrılma, kenarlarda sararma, bodurlaşma, çiçek dökümü.",
  "Virüsün tedavisi yoktur. Hastalıklı bitkileri söküp imha edin, sera girişlerine tül, sarı yapışkan tuzak, dayanıklı çeşit.",
  [("Asetamiprid", 1, "Vektör beyazsinek kontrolü"), ("Spiromesifen", 2, "Beyazsinek nimflerine"),
   ("Azadiraktin (Neem)", 3, "Organik vektör baskılama")])
h("Tomato___Tomato_mosaic_virus", "Tomato", "Domates mozaik virüsü (ToMV)", "Tomato mosaic virus", "virus", "ToMV (Tobamovirus)", 4,
  "Yapraklarda açık-koyu yeşil mozaik, şekil bozukluğu, meyvede olgunlaşma düzensizliği.",
  "Kimyasal tedavisi yoktur. Mekanik bulaşır: el/alet dezenfeksiyonu, sertifikalı tohum, hastalıklı bitkilerin imhası, dayanıklı (Tm-2²) çeşit.")
h("Tomato___healthy", "Tomato", "Domates - sağlıklı", "Tomato healthy", "saglikli", None, 0, None, SAGLIKLI_NOT)

HASTALIKLAR = H
assert len(HASTALIKLAR) == 38, len(HASTALIKLAR)


def normalize_sinif(ad: str) -> str:
    """Farklı kaynaklardaki (Kaggle, HF, GitHub) sınıf adı yazımlarını eşleştirmek için."""
    import re
    return re.sub(r"[^a-z0-9]", "", ad.lower())

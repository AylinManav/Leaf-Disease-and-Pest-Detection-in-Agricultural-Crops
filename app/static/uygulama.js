const $ = (s) => document.querySelector(s);
const yuzde = (v) => (v * 100).toFixed(1) + "%";
// Veritabanı zamanları UTC tutar; kullanıcıya kendi saatiyle gösterilir.
const yerel = (s, saatli = true) => s ? new Date(s.replace(" ", "T") + "Z").toLocaleString("tr-TR",
  saatli ? { dateStyle: "short", timeStyle: "short" } : { dateStyle: "short" }) : "";

async function getir(url, secenek) {
  const r = await fetch(url, secenek);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
}

// ---- sekmeler ----
document.querySelectorAll(".sekme").forEach((b) =>
  b.addEventListener("click", () => {
    document.querySelectorAll(".sekme, .panel").forEach((e) => e.classList.remove("aktif"));
    b.classList.add("aktif");
    $("#" + b.dataset.hedef).classList.add("aktif");
    if (b.dataset.hedef === "gecmis") gecmisYukle();
    if (b.dataset.hedef === "harita") haritaYukle();
  })
);

// ---- model, kullanıcı, tarla ----
async function modelYukle() {
  const m = (await getir("/model")).aktif;
  $("#model-bilgi").textContent = m
    ? `Model: ${m.mimari} (${m.surum})` + (m.saha_dogruluk ? ` · saha doğruluğu ${yuzde(m.saha_dogruluk)}` : "")
    : "Aktif model yok";
}

let tarlaListesi = [];
async function kullanicilariYukle() {
  const k = await getir("/kullanicilar");
  $("#kullanici").innerHTML = k.map((x) => `<option value="${x.kullanici_id}">${x.ad_soyad}</option>`).join("");
  await tarlalariYukle();
}
async function tarlalariYukle() {
  tarlaListesi = await getir(`/kullanicilar/${$("#kullanici").value}/tarlalar`);
  $("#tarla").innerHTML = '<option value="">(seçilmedi)</option>' +
    tarlaListesi.map((t) => `<option value="${t.tarla_id}">${t.tarla_adi} – ${t.il || ""}</option>`).join("");
}
$("#kullanici").addEventListener("change", tarlalariYukle);
$("#tarla").addEventListener("change", () => {
  const t = tarlaListesi.find((x) => String(x.tarla_id) === $("#tarla").value);
  if (t && t.enlem != null) { $("#enlem").value = t.enlem; $("#boylam").value = t.boylam; }
});
$("#konum-al").addEventListener("click", () => {
  navigator.geolocation?.getCurrentPosition(
    (p) => { $("#enlem").value = p.coords.latitude.toFixed(5); $("#boylam").value = p.coords.longitude.toFixed(5); },
    () => ($("#hata").textContent = "Konum alınamadı.")
  );
});

// ---- görüntü seçimi ----
const alan = $("#yukle-alani");
function onizle(dosya) {
  const img = $("#onizleme");
  img.src = URL.createObjectURL(dosya);
  img.style.display = "block";
  $("#yukle-yazi").textContent = dosya.name;
}
$("#goruntu").addEventListener("change", (e) => e.target.files[0] && onizle(e.target.files[0]));
alan.addEventListener("dragover", (e) => { e.preventDefault(); alan.classList.add("ustunde"); });
alan.addEventListener("dragleave", () => alan.classList.remove("ustunde"));
alan.addEventListener("drop", (e) => {
  e.preventDefault();
  alan.classList.remove("ustunde");
  if (e.dataTransfer.files[0]) { $("#goruntu").files = e.dataTransfer.files; onizle(e.dataTransfer.files[0]); }
});

// ---- tespit ----
$("#tespit-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("#hata").textContent = "";
  const veri = new FormData(e.target);
  for (const k of ["tarla_id", "enlem", "boylam"]) if (!veri.get(k)) veri.delete(k);
  $("#gonder").disabled = true;
  $("#gonder").textContent = "Analiz ediliyor...";
  try {
    sonucGoster(await getir("/tespit", { method: "POST", body: veri }));
  } catch (err) {
    $("#hata").textContent = err.message;
  } finally {
    $("#gonder").disabled = false;
    $("#gonder").textContent = "Analiz et";
  }
});

function sonucGoster(d) {
  $("#sonuc").classList.remove("gizli");
  $("#s-bitki").textContent = d.ozet.bitki + " · tespit #" + d.ozet.tespit_id;
  $("#s-teshis").textContent = d.ozet.teshis;
  $("#s-uyari").classList.toggle("gizli", !d.uzman_kontrolu_gerekli);
  $("#s-olasiliklar").innerHTML = d.alternatifler.map((a) =>
    `<div class="olasilik"><span>${a.ad_tr}</span><span>${yuzde(a.olasilik)}</span>
     <div class="cubuk"><div style="width:${a.olasilik * 100}%"></div></div></div>`).join("");
  const id = d.ozet.tespit_id;
  $("#s-orijinal").src = `/tespit/${id}/goruntu`;
  $("#s-cam").removeAttribute("src");
  $("#s-cam-yazi").textContent = "Isı haritası hazırlanıyor...";
  $("#s-cam").onload = () => ($("#s-cam-yazi").textContent = "Grad-CAM");
  $("#s-cam").onerror = () => ($("#s-cam-yazi").textContent = "Isı haritası üretilemedi");
  $("#s-cam").src = `/tespit/${id}/isi-haritasi`;
  $("#s-belirti").textContent = d.hastalik.belirtiler || "-";
  $("#s-onlem").textContent = d.hastalik.kulturel_onlemler || "-";
  const ilac = d.ilaclama_onerileri;
  $("#s-ilac").style.display = ilac.length ? "" : "none";
  $("#s-ilac tbody").innerHTML = ilac.map((r) =>
    `<tr><td>${r.oncelik}</td><td>${r.etken_madde}</td><td>${r.ilac_grubu}</td><td>${r.etki_kodu || ""}</td><td>${r.uygulama_zamani || ""}</td></tr>`
  ).join("");
}

// ---- geçmiş ----
async function gecmisYukle() {
  const g = await getir("/gecmis");
  $("#gecmis-tablo tbody").innerHTML = g.map((r) => `
    <tr class="tik" data-id="${r.tespit_id}">
      <td>${r.tespit_id}</td><td>${yerel(r.tespit_zamani)}</td><td>${r.kullanici}</td>
      <td>${r.tarla_adi || "-"}</td><td>${[r.il, r.ilce].filter(Boolean).join("/") || "-"}</td>
      <td>${r.teshis}</td><td>${r.guven_yuzde}%</td><td>${r.durum}</td>
    </tr>`).join("");
  document.querySelectorAll("#gecmis-tablo tr.tik").forEach((tr) =>
    tr.addEventListener("click", async () => {
      const d = await getir("/tespit/" + tr.dataset.id);
      d.uzman_kontrolu_gerekli = d.ozet.guven_yuzde < 60;
      document.querySelector('[data-hedef="tespit"]').click();
      sonucGoster(d);
    })
  );
}

// ---- harita ----
let harita;
async function haritaYukle() {
  if (!harita) {
    harita = L.map("harita-alani").setView([39.0, 35.0], 6);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap", maxZoom: 18,
    }).addTo(harita);
  }
  setTimeout(() => harita.invalidateSize(), 50);
  const g = await getir("/gecmis?limit=500");
  harita.eachLayer((l) => l instanceof L.CircleMarker && harita.removeLayer(l));
  const noktalar = g.filter((r) => r.enlem != null && r.boylam != null && r.etmen_turu !== "saglikli");
  noktalar.forEach((r) =>
    L.circleMarker([r.enlem, r.boylam], { radius: 7, color: "#a15c00", fillOpacity: 0.6 })
      .bindPopup(`<b>${r.teshis}</b><br>${r.tarla_adi || ""} ${r.il || ""}<br>${yerel(r.tespit_zamani, false)}`)
      .addTo(harita)
  );
  if (noktalar.length) harita.fitBounds(noktalar.map((r) => [r.enlem, r.boylam]), { padding: [30, 30], maxZoom: 9 });
  const b = await getir("/bolgesel-ozet");
  $("#bolge-tablo tbody").innerHTML = b.map((r) =>
    `<tr><td>${r.il}</td><td>${r.ilce || ""}</td><td>${r.teshis}</td><td>${r.tespit_sayisi}</td><td>${yerel(r.son_tespit, false)}</td></tr>`
  ).join("");
}

modelYukle();
kullanicilariYukle();

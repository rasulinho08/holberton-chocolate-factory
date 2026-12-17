/* BAS_MUH · İstehsalat analitikası JS (read-only).
 * Məlumatı /api/production/stats endpointindən yükləyir.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/production/stats", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    period: "daily",
    brigade: "",
    date_from: "",
    date_to: "",
  };

  async function loadStats() {
    const prm = { period: state.period };
    if (state.brigade) prm.brigade = state.brigade;
    if (state.date_from) prm.date_from = state.date_from;
    if (state.date_to) prm.date_to = state.date_to;

    try {
      const d = await api("GET", "/api/production/stats?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderTable(d.by_brigade || []);
      renderChart(d.series || []);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    const o = d.overall || {};
    document.getElementById("stat-total-kg").textContent = (o.total_kg || 0).toFixed(2);
    document.getElementById("stat-tund").textContent = (o.tund_kg || 0).toFixed(2);
    document.getElementById("stat-sudlu").textContent = (o.sudlu_kg || 0).toFixed(2);
    document.getElementById("stat-ag").textContent = (o.ag_kg || 0).toFixed(2);
    document.getElementById("stat-shift-count").textContent = o.shift_count || 0;
  }

  function renderTable(brigades) {
    const body = document.getElementById("brigade-table-body");
    body.replaceChildren(
      ...brigades.map((b) => el("tr", null,
        el("td", null, el("b", null, b.brigade)),
        el("td", { class: "n" }, String(b.shift_count || 0)),
        el("td", { class: "n" }, (b.tund_kg || 0).toFixed(2)),
        el("td", { class: "n" }, (b.sudlu_kg || 0).toFixed(2)),
        el("td", { class: "n" }, (b.ag_kg || 0).toFixed(2)),
        el("td", { class: "n" }, (b.total_kg || 0).toFixed(2))
      ))
    );
    if (brigades.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 6 }, mut("Məlumat yoxdur."))));
    }
  }

  // Yığılmış sütun qrafiki: tünd / südlü / ağ şokolad (SVG, kitabxanasız)
  function renderChart(series) {
    const box = document.getElementById("production-chart");
    if (!box) return;
    if (!series.length) { box.textContent = "Seçilmiş dövr üçün məlumat yoxdur."; return; }
    series = series.slice().sort((a, b) => String(a.period).localeCompare(String(b.period)));
    const R = [["tund_kg", "Tünd", "#5a2a14"], ["sudlu_kg", "Südlü", "#b8763a"], ["ag_kg", "Ağ", "#f1d9b5"]];
    const W = 900, H = 260, L = 46, B = 30, T = 12;
    const max = Math.max(...series.map((x) => x.total_kg || 0), 1);
    const nice = Math.pow(10, Math.floor(Math.log10(max)));
    const top = Math.ceil(max / nice) * nice;
    const bw = (W - L - 10) / series.length;
    const y = (v) => T + (H - T - B) * (1 - v / top);
    let svg = `<svg class="ks-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="İstehsal qrafiki">`;
    for (let i = 0; i <= 4; i++) {
      const v = (top / 4) * i, yy = y(v);
      svg += `<line x1="${L}" x2="${W - 6}" y1="${yy}" y2="${yy}" stroke="var(--xett)" stroke-dasharray="${i ? "3 4" : ""}"/>`;
      svg += `<text x="${L - 8}" y="${yy + 4}" text-anchor="end">${v >= 1000 ? (v / 1000).toFixed(v % 1000 ? 1 : 0) + "k" : Math.round(v)}</text>`;
    }
    const step = Math.ceil(series.length / 14);
    series.forEach((x, i) => {
      let acc = 0;
      const x0 = L + i * bw + bw * 0.18, w = bw * 0.64;
      R.forEach(([key, ad, col], j) => {
        const v = x[key] || 0; if (!v) return;
        const y1 = y(acc + v), y0 = y(acc); acc += v;
        svg += `<rect x="${x0}" y="${y1}" width="${w}" height="${Math.max(0, y0 - y1)}" fill="${col}" rx="${j === 2 ? 3 : 0}">` +
          `<title>${x.period} · ${ad}: ${v.toFixed(0)} kq (cəmi ${(x.total_kg || 0).toFixed(0)} kq)</title>` +
          `<animate attributeName="height" from="0" to="${Math.max(0, y0 - y1)}" dur=".6s" fill="freeze"/>` +
          `<animate attributeName="y" from="${y0}" to="${y1}" dur=".6s" fill="freeze"/></rect>`;
      });
      if (i % step === 0) svg += `<text x="${x0 + w / 2}" y="${H - 10}" text-anchor="middle">${String(x.period).slice(-5)}</text>`;
    });
    svg += "</svg>";
    box.innerHTML = `<div class="ks-leg">${R.map(([, ad, c]) => `<span><i style="background:${c}"></i>${ad} şokolad</span>`).join("")}</div>` + svg;
    box.style.textAlign = "left";
  }

  function bindFilters() {
    const selPeriod = document.getElementById("sel-period");
    const selBrigade = document.getElementById("sel-brigade");
    const inpFrom = document.getElementById("inp-date-from");
    const inpTo = document.getElementById("inp-date-to");
    const btnYukle = document.getElementById("btn-yukle");

    if (selPeriod) selPeriod.addEventListener("change", (e) => { state.period = e.target.value; loadStats(); });
    if (selBrigade) selBrigade.addEventListener("change", (e) => { state.brigade = e.target.value; loadStats(); });
    if (inpFrom) inpFrom.addEventListener("change", (e) => { state.date_from = e.target.value; loadStats(); });
    if (inpTo) inpTo.addEventListener("change", (e) => { state.date_to = e.target.value; loadStats(); });
    if (btnYukle) btnYukle.addEventListener("click", loadStats);
  }

  window.production_stats = {};

  loadStats();
  bindFilters();
})();

/* BAS_MUH · Nasazlıq və qurğu analitikası JS (read-only).
 * Məlumatı /api/faults/analytics endpointindən yükləyir.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/faults/analytics", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    zone_code: "",
    date_from: "",
    date_to: "",
  };

  async function loadAnalytics() {
    const prm = {};
    if (state.zone_code) prm.zone_code = state.zone_code;
    if (state.date_from) prm.date_from = state.date_from;
    if (state.date_to) prm.date_to = state.date_to;

    try {
      const d = await api("GET", "/api/faults/analytics?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderTables(d);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    document.getElementById("stat-total").textContent = d.total_faults || 0;
    document.getElementById("stat-open").textContent = (d.by_status || []).reduce((s, x) => x.status !== "baglandi" ? s + x.count : s, 0);
    document.getElementById("stat-closed").textContent = (d.by_status || []).reduce((s, x) => x.status === "baglandi" ? s + x.count : s, 0);

    const mttr = d.mttr || {};
    const mttrEl = document.getElementById("mttr-value");
    if (mttrEl) {
      mttrEl.textContent = mttr.closed_count > 0 ? (mttr.mttr_minutes || 0).toFixed(1) : "–";
    }
  }

  function renderTables(d) {
    renderEquipmentTable(d.by_equipment || []);
    renderStatusTable(d.by_status || []);
    renderCriticalityTable(d.by_criticality || []);
    renderRepeatingTable(d.repeating_equipment || []);
    renderTechnicianTable(d.by_technician || []);
    renderZoneTable(d.zone_downtime || []);
  }

  function renderEquipmentTable(items) {
    const body = document.getElementById("equipment-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, el("b", null, i.equipment_tag)),
        el("td", null, i.equipment_name || "–"),
        el("td", null, i.zone_code || "–"),
        el("td", null, chip(i.kritiklik || "C", i.kritiklik === "A" ? "chip-krit-a" : i.kritiklik === "B" ? "chip-krit-b" : "chip-krit-c")),
        el("td", { class: "n" }, String(i.fault_count || 0)),
        el("td", { class: "n" }, String(i.total_downtime_min || 0))
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 6 }, mut("Məlumat yoxdur."))));
    }
  }

  // Donut qrafiklər (ks-anim.js → window.ksDonut); yoxdursa sadə siyahı
  const STATUS_AD = { aciq: ["Açıq", "#E5484D"], icrada: ["İcrada", "#E39B2B"], qebul: ["Qəbul edilib", "#3B82F6"], baglandi: ["Bağlandı", "#22A05A"] };
  const KRIT_AD = { A: ["A — kritik", "#8C3B0F"], B: ["B — orta", "#D4913A"], C: ["C — aşağı", "#E9C9A0"] };

  function donutVe(containerId, items, xerite, merkez) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const data = items.map((i) => {
      const [label, color] = xerite[i.key] || [i.key, "#a8907f"];
      return { label, color, value: i.count };
    });
    if (window.ksDonut) { window.ksDonut(container, data, merkez); return; }
    container.replaceChildren(...data.map((d) => el("div", { style: "display:flex;justify-content:space-between;padding:4px 0;" },
      el("span", null, d.label), el("span", { class: "n" }, String(d.value)))));
    if (!data.length) container.replaceChildren(mut("Məlumat yoxdur."));
  }

  function renderStatusTable(items) {
    donutVe("status-chart", items.map((i) => ({ key: i.status, count: i.count })), STATUS_AD, "nasazlıq");
  }

  function renderCriticalityTable(items) {
    donutVe("criticality-chart", items.map((i) => ({ key: i.kritiklik || "C", count: i.count })), KRIT_AD, "nasazlıq");
  }

  function renderRepeatingTable(items) {
    const body = document.getElementById("repeating-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, el("b", null, i.equipment_tag)),
        el("td", null, i.equipment_name || "–"),
        el("td", { class: "n" }, String(i.fault_count || 0))
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 3 }, mut("Təkrarlanan qurğu yoxdur."))));
    }
  }

  function renderTechnicianTable(items) {
    const body = document.getElementById("technician-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, i.tech_name || "–"),
        el("td", null, i.tech_login || "–"),
        el("td", { class: "n" }, String(i.closed_count || 0))
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 3 }, mut("Məlumat yoxdur."))));
    }
  }

  function renderZoneTable(items) {
    const body = document.getElementById("zone-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, i.zone_code || "–"),
        el("td", null, i.zone_name || "–"),
        el("td", { class: "n" }, String(i.open_fault_count || 0)),
        el("td", { class: "n" }, String(i.total_downtime_min || 0))
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 4 }, mut("Məlumat yoxdur."))));
    }
  }

  function bindFilters() {
    const inpZone = document.getElementById("inp-zone");
    const inpFrom = document.getElementById("inp-date-from");
    const inpTo = document.getElementById("inp-date-to");
    const btnYukle = document.getElementById("btn-yukle");

    if (inpZone) inpZone.addEventListener("input", (e) => { state.zone_code = e.target.value.trim(); loadAnalytics(); });
    if (inpFrom) inpFrom.addEventListener("change", (e) => { state.date_from = e.target.value; loadAnalytics(); });
    if (inpTo) inpTo.addEventListener("change", (e) => { state.date_to = e.target.value; loadAnalytics(); });
    if (btnYukle) btnYukle.addEventListener("click", loadAnalytics);
  }

  window.fault_analytics = {};

  loadAnalytics();
  bindFilters();
})();

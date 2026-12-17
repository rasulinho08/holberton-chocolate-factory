/* BAS_MUH · Anbar analitika JS (read-only).
 * Məlumatı /api/stock/analytics endpointindən yükləyir.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/stock/analytics", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    date_from: "",
    date_to: "",
  };

  async function loadAnalytics() {
    const prm = {};
    if (state.date_from) prm.date_from = state.date_from;
    if (state.date_to) prm.date_to = state.date_to;

    try {
      const d = await api("GET", "/api/stock/analytics?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderTables(d);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    document.getElementById("stat-low-stock").textContent = d.low_stock_count || 0;
    document.getElementById("stat-reorder").textContent = d.reorder_count || 0;
    document.getElementById("stat-total-in").textContent = (d.in_out && d.in_out.total_in !== undefined) ? d.in_out.total_in : "–";
    document.getElementById("stat-total-out").textContent = (d.in_out && d.in_out.total_out !== undefined) ? d.in_out.total_out : "–";
  }

  function renderTables(d) {
    renderLowStockTable(d.low_stock || []);
    renderReorderTable(d.reorder || []);
    renderTopUsageTable(d.top_usage || []);
    renderMovesTable(d.moves || []);
  }

  function renderLowStockTable(items) {
    const body = document.getElementById("low-stock-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", { class: "low-stock-row" }, null,
        el("td", null, el("b", null, i.part_code)),
        el("td", null, i.part_name || "–"),
        el("td", null, i.category || "–"),
        el("td", { class: "n" }, String(i.balance || 0)),
        el("td", { class: "n" }, String(i.min || 0)),
        el("td", null, i.unit || "–"),
        el("td", null, i.shelf || "–")
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 7 }, mut("Minimumdan aşağı hissə yoxdur."))));
    }
  }

  function renderReorderTable(items) {
    const body = document.getElementById("reorder-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, el("b", null, i.part_code)),
        el("td", null, i.part_name || "–"),
        el("td", null, i.category || "–"),
        el("td", { class: "n" }, String(i.balance || 0)),
        el("td", { class: "n" }, String(i.min || 0)),
        el("td", { class: "n" }, String(i.max || 0)),
        el("td", { class: "n" }, String(i.suggested_order || 0))
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 7 }, mut("Sifariş ehtiyacı olan hissə yoxdur."))));
    }
  }

  function renderTopUsageTable(items) {
    const body = document.getElementById("top-usage-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, el("b", null, i.part_code)),
        el("td", null, i.part_name || "–"),
        el("td", null, i.unit || "–"),
        el("td", { class: "n" }, String(i.total_issued || 0)),
        el("td", { class: "n" }, String(i.issue_count || 0))
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 5 }, mut("Məlumat yoxdur."))));
    }
  }

  function renderMovesTable(items) {
    const body = document.getElementById("moves-table-body");
    body.replaceChildren(
      ...items.map((i) => el("tr", null,
        el("td", null, i.timestamp ? i.timestamp.substring(0, 16) : "–"),
        el("td", null, el("b", null, i.part_code)),
        el("td", null, i.part_name || "–"),
        el("td", null, i.type || "–"),
        el("td", { class: "n" }, String(i.quantity || 0)),
        el("td", null, `${qisaAd(i.user_name || "")}`),
        el("td", null, i.note || "–")
      ))
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 7 }, mut("Hərəkət yoxdur."))));
    }
  }

  function bindFilters() {
    const inpFrom = document.getElementById("inp-date-from");
    const inpTo = document.getElementById("inp-date-to");
    const btnYukle = document.getElementById("btn-yukle");

    if (inpFrom) inpFrom.addEventListener("change", (e) => { state.date_from = e.target.value; loadAnalytics(); });
    if (inpTo) inpTo.addEventListener("change", (e) => { state.date_to = e.target.value; loadAnalytics(); });
    if (btnYukle) btnYukle.addEventListener("click", loadAnalytics);
  }

  window.stock_analytics = {};

  loadAnalytics();
  bindFilters();
})();

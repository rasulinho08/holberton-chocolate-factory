/* BAS_MUH · Xəbərdarlıq mərkəzi JS (read-only).
 * Məlumatı /api/alerts/center endpointindən yükləyir.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/alerts/center", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    type: "",
    severity: "",
  };

  async function loadAlerts() {
    const prm = {};
    if (state.type) prm.type = state.type;
    if (state.severity) prm.severity = state.severity;

    try {
      const d = await api("GET", "/api/alerts/center?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderAlerts(d.alerts || []);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    const s = d.summary || {};
    document.getElementById("stat-total").textContent = s.total || 0;
    document.getElementById("stat-high").textContent = (s.by_type && s.by_type.repeating_fault !== undefined) ? s.by_type.repeating_fault + (s.by_type.overdue_handover || 0) : 0;
    document.getElementById("stat-medium").textContent = (s.by_type && s.by_type.low_stock !== undefined) ? s.by_type.low_stock : 0;
  }

  function severityChip(s) {
    return s === "high" ? chip("Yüksək", "c-r") : s === "medium" ? chip("Orta", "c-o") : chip("–", "c-g");
  }

  function renderAlerts(alerts) {
    const container = document.getElementById("alerts-container");
    container.replaceChildren(
      ...alerts.map((a) => el("div", { class: "alert-card", className: `alert-card ${a.severity === 'high' ? 'high' : 'medium'}` }, null,
        el("div", null,
          el("div", { class: "alert-title" }, el("b", null, a.title || "Xəbərdarlıq")),
          el("div", { class: "alert-msg" }, a.message || "–"),
          el("div", { class: "alert-meta" },
            el("span", null, el("b", null, "Mövcud:"), el("span", null, String(a.current_value ?? 0))),
            el("span", null, el("b", null, "Hədd:"), el("span", null, String(a.threshold ?? 0))),
            a.entity_id ? el("span", null, el("b", null, "Objekt:"), el("span", null, a.entity_id)) : null
          )
        )
      ))
    );
    if (alerts.length === 0) {
      container.replaceChildren(el("div", { class: "empty-state" },
        el("div", { class: "k" }, "Xəbərdarlıq yoxdur"),
        el("div", { class: "mut" }, "Seçilmiş kriteriyalara uyğun heç bir xəbərdarlıq tapılmadı.")
      ));
    }
  }

  function bindFilters() {
    const selType = document.getElementById("sel-type");
    const selSeverity = document.getElementById("sel-severity");
    const btnYukle = document.getElementById("btn-yukle");

    if (selType) selType.addEventListener("change", (e) => { state.type = e.target.value; loadAlerts(); });
    if (selSeverity) selSeverity.addEventListener("change", (e) => { state.severity = e.target.value; loadAlerts(); });
    if (btnYukle) btnYukle.addEventListener("click", loadAlerts);
  }

  window.alert_center = {};

  loadAlerts();
  bindFilters();
})();

// F4 · İdarə paneli skripti (T5).
// Real DB məlumatlarını /api/dashboard endpointsindən alır.
// 30 saniyəlik polling, gizlədilmədə dayandırma, üst-üstə düşmə qarşısı.

(function () {
  const API_URL = "/api/dashboard";
  const POLL_MS = 30000;
  const STATUS_LABELS = {
    qebulda: "Qəbuldə",
    aciq: "Açıq",
    tehvilde: "Təhvildə",
  };
  const CRIT_LABELS = { A: "A", B: "B", C: "C" };

  let timer = null;
  let fetching = false;
  let lastData = null;

  const els = {
    error: document.getElementById("idare-xeta"),
    loading: document.getElementById("idare-yuklenir"),
    configInfo: document.getElementById("idare-config-info"),
    kpiStaff: document.getElementById("kpi-staff"),
    kpiFaults: document.getElementById("kpi-faults"),
    kpiCritical: document.getElementById("kpi-critical"),
    kpiLowStock: document.getElementById("kpi-lowstock"),
    kpiAlerts: document.getElementById("kpi-alerts"),
    faultBody: document.getElementById("cedvel-nasazliq-body"),
    shiftContent: document.getElementById("panel-novbe-content"),
    shiftSync: document.getElementById("panel-novbe-sync"),
    zoneContent: document.getElementById("panel-dayanma-content"),
    zoneSync: document.getElementById("panel-dayanma-sañ"),
    alertContent: document.getElementById("panel-xebedarliglar-content"),
  };

  function setError(msg) {
    if (!els.error) return;
    els.error.style.display = msg ? "block" : "none";
    els.error.textContent = msg || "";
  }

  function setLoading(loading) {
    if (!els.loading) return;
    els.loading.style.display = loading ? "block" : "none";
  }

  function escapeHtml(unsafe) {
    if (unsafe === null || unsafe === undefined) return "";
    return String(unsafe)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function fmtDateTime(iso) {
    if (!iso) return "–";
    try {
      const d = new Date(iso);
      return d.toLocaleString("az-AZ", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      });
    } catch {
      return String(iso);
    }
  }

  function fmtMinutes(min) {
    if (min === null || min === undefined) return "–";
    return min + " dəq";
  }

  function critClass(crit) {
    return "crit-" + (crit || "C");
  }

  function renderKpi(data) {
    const s = data.summary || {};
    setText(els.kpiStaff, s.on_duty_staff_count ?? 0);
    setText(els.kpiFaults, s.open_fault_count ?? 0);
    setText(els.kpiCritical, s.critical_fault_count ?? 0);
    setText(els.kpiLowStock, s.low_stock_count ?? 0);
    setText(els.kpiAlerts, s.active_alert_count ?? 0);
  }

  function setText(el, val) {
    if (!el) return;
    const empty = val === 0 || val === null || val === undefined;
    el.textContent = empty ? "–" : String(val);
    el.className = empty ? "mz empty" : "mz";
  }

  function renderShift(data) {
    const shift = data.active_shift;
    if (!shift) {
      els.shiftContent.innerHTML = '<p class="mut">Aktiv növbə yoxdur.</p>';
      els.shiftSync.textContent = "–";
      return;
    }
    const staff = data.on_duty_staff || [];
    const started = fmtDateTime(shift.started_at);
    const html =
      '<div class="shift-card">' +
      '<div class="shift-info">' +
      '<div class="lbl">Briqada</div><p class="val">' +
      escapeHtml(shift.brigade) +
      "</p>" +
      '<div class="lbl">Növbə rəisi</div><p class="val">' +
      escapeHtml(shift.supervisor_name || "–") +
      "</p>" +
      '<div class="lbl">Status</div><p class="val">' +
      escapeHtml(shift.status_label || shift.status) +
      "</p>" +
      '<div class="lbl">Başlama vaxtı</div><p class="val">' +
      escapeHtml(started) +
      "</p>" +
      '<div class="lbl">Faktiki heyət (' +
      staff.length +
      ")</div>" +
      staff
        .map(
          (u) =>
            '<p class="val" style="margin:0 0 4px">' +
            escapeHtml(u.name) +
            " · " +
            escapeHtml(u.role) +
            "</p>"
        )
        .join("") +
      "</div>" +
      '<div class="shift-actions">' +
      '<span class="chip c-d">Aktiv</span>' +
      "</div>" +
      "</div>";
    els.shiftContent.innerHTML = html;
    els.shiftSync.textContent =
      "Yeniləndi · " + new Date().toLocaleTimeString("az-AZ");
  }

  function renderFaults(data) {
    const faults = data.open_faults || [];
    const tbody = els.faultBody;
    tbody.innerHTML = "";
    if (faults.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="8" style="text-align:center;color:var(--zeif)">Açıq nasazlıq yoxdur.</td></tr>';
      return;
    }
    for (const f of faults) {
      const tr = document.createElement("tr");
      const crit = f.criticality || "C";
      tr.innerHTML =
        '<td><span class="chip c-k">' +
        escapeHtml(CRIT_LABELS[crit] || crit) +
        '</span></td>' +
        '<td><a href="' +
        escapeHtml(f.source_url || "#") +
        '" style="text-decoration:none;color:inherit">' +
        escapeHtml(f.equipment_tag) +
        "</a></td>" +
        "<td>" +
        escapeHtml(f.zone_code || "–") +
        "</td>" +
        "<td title='" +
        escapeHtml(f.equipment_name || "") +
        "'>" +
        escapeHtml(f.equipment_name || "–") +
        "</td>" +
        '<td>' +
        '<span class="chip ' +
        (f.status === "aciq" ? "c-o" : f.status === "qebul" ? "c-b" : "c-b") +
        '">' +
        escapeHtml(f.status_label || f.status) +
        "</span>" +
        "</td>" +
        "<td>" +
        escapeHtml(f.assigned_to || "–") +
        "</td>" +
        "<td>" +
        fmtDateTime(f.opened_at) +
        "</td>" +
        '<td><a href="' +
        escapeHtml(f.source_url || "#") +
        '" class="btn s" style="font-size:12px">Aç</a></td>';
      tbody.appendChild(tr);
    }
  }

  function renderZones(data) {
    const zones = data.zone_downtime || [];
    const container = els.zoneContent;
    container.innerHTML = "";
    if (zones.length === 0) {
      container.innerHTML = '<div class="zone-empty">Zona məlumatı yoxdur.</div>';
      return;
    }
    const maxMin = Math.max(...zones.map((z) => z.recorded_downtime_minutes || 0), 1);
    for (const z of zones) {
      const pct = maxMin > 0 ? ((z.recorded_downtime_minutes || 0) / maxMin) * 100 : 0;
      const div = document.createElement("div");
      div.className = "zone-bar";
      div.innerHTML =
        '<div class="lbl">' +
        escapeHtml(z.zone_code) +
        " · " +
        escapeHtml(z.zone_name) +
        "</div>" +
        '<div class="bar-row">' +
        '<span class="zone-name">' +
        escapeHtml(z.zone_code) +
        "</span>" +
        '<div class="bar-track"><div class="bar-fill" style="width:' +
        pct +
        '%"></div></div>' +
        '<span class="bar-val">' +
        (z.recorded_downtime_minutes || 0) +
        " dəq</span>" +
        "</div>" +
        '<div class="mut" style="font-size:11px">' +
        "Aktiv dayanma: " +
        (z.active_downtime_faults || 0) +
        ", açıq: " +
        (z.open_fault_count || 0) +
        "</div>";
      container.appendChild(div);
    }
    els.zoneSync.textContent =
      "Interval: " +
      escapeHtml(data.downtime_period?.type || "son 24 saat") +
      " · " +
      fmtDateTime(data.downtime_period?.start) +
      " – " +
      fmtDateTime(data.downtime_period?.end);
  }

  function renderAlerts(data) {
    const alerts = data.alerts || [];
    const container = els.alertContent;
    container.innerHTML = "";
    if (alerts.length === 0) {
      container.innerHTML =
        '<div class="empty-state"><div class="k">Xəbərdarlıq yoxdur</div></div>';
      return;
    }
    for (const a of alerts) {
      const cls = a.severity === "high" ? "alert-high" : "alert-medium";
      const div = document.createElement("div");
      div.className = "alert-card " + cls;
      div.innerHTML =
        '<span class="chip ' +
        (a.severity === "high" ? "c-r" : "c-o") +
        '">' +
        escapeHtml(a.severity) +
        "</span>" +
        '<div class="alert-body">' +
        '<div class="alert-title">' +
        escapeHtml(a.title) +
        "</div>" +
        '<div class="alert-msg">' +
        escapeHtml(a.message) +
        "</div>" +
        '<div class="alert-meta">' +
        '<span><b>Mövcud:</b> ' +
        escapeHtml(a.current_value ?? 0) +
        "</span>" +
        '<span><b>Hədd:</b> ' +
        escapeHtml(a.threshold ?? 0) +
        "</span>" +
        (a.entity_id ? '<span><b>Obiekt:</b> ' + escapeHtml(a.entity_id) + "</span>" : "") +
        "</div>" +
        "</div>";
      container.appendChild(div);
    }
  }

  function render(data) {
    lastData = data;
    setError("");
    setLoading(false);
    renderKpi(data);
    renderShift(data);
    renderFaults(data);
    renderZones(data);
    renderAlerts(data);

    if (data.checked_at) {
      const nowEl = document.getElementById("idare-checked-at");
      if (nowEl) nowEl.textContent = fmtDateTime(data.checked_at);
    }
  }

  async function fetchData() {
    if (fetching) return;
    fetching = true;
    setLoading(true);
    try {
      const response = await fetch(API_URL, {
        cache: "no-store",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (response.status === 401) {
        setError("Sessiyanınz bitib. Yenidən daxil olun.");
        window.location.href = "/login";
        return;
      }
      if (response.status === 403) {
        setError("Bu səhifəyə giriş hüququnuz yoxdur.");
        return;
      }
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      const json = await response.json();
      if (!json.success) {
        setError(json.error?.message || "Məlumat yüklənmədi.");
        return;
      }
      render(json.data);
    } catch (err) {
      setError("Məlumat yenilənə bilmədi. Son məlumat göstərilir.");
      console.error("Dashboard fetch error:", err);
    } finally {
      fetching = false;
      setLoading(false);
    }
  }

  function schedule() {
    if (timer) clearTimeout(timer);
    timer = setTimeout(function () {
      if (!document.hidden) {
        fetchData();
      }
      schedule();
    }, POLL_MS);
  }

  // Manual refresh button (inline in HTML via onclick on a button we add)
  function addRefreshButton() {
    const header = document.querySelector(".idare-ust");
    if (!header) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn s";
    btn.textContent = "Yenilə";
    btn.title = "Məlumatları yenidən yükləyin";
    btn.addEventListener("click", function () {
      fetchData();
    });
    header.appendChild(btn);
  }

  // Visibility handling
  function onVisibilityChange() {
    if (!document.hidden) {
      schedule();
    } else {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
    }
  }

  document.addEventListener("visibilitychange", onVisibilityChange);

  // Konfiqurasiya hədlərinin proposed statusunu göstər (biliyirik ki config/alerts.jsondə _status: "proposed").
  if (els.configInfo) {
    els.configInfo.style.display = "block";
  }

  // Start
  addRefreshButton();
  fetchData();
  schedule();
})();

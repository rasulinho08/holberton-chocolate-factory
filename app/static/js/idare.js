// F4 · İdarə paneli skripti — Lumora Minimalist Analytics (Sparklines + Crosshair Chart + Ranked Bars).

(function () {
  const API_URL = "/api/dashboard";
  const POLL_MS = 30000;

  let timer = null;
  let fetching = false;
  let lastData = null;
  let activeRange = "7";
  let activeRankMode = "zones";

  const PROD_COLORS = {
    tund: "#27272a",
    sudlu: "#a16207",
    ag: "#d4d4d8",
  };

  const els = {
    error: document.getElementById("idare-xeta"),
    loading: document.getElementById("idare-yuklenir"),
    checkedAt: document.getElementById("idare-checked-at"),
    refreshBtn: document.getElementById("btn-idare-refresh"),
    healthPill: document.getElementById("health-pill"),
    healthPillText: document.getElementById("health-pill-text"),
    kpiStaff: document.getElementById("kpi-staff"),
    kpiStaffBadge: document.getElementById("kpi-staff-badge"),
    kpiStaffSub: document.getElementById("kpi-staff-sub"),
    kpiFaults: document.getElementById("kpi-faults"),
    kpiCritical: document.getElementById("kpi-critical"),
    kpiCritPill: document.getElementById("kpi-crit-pill"),
    kpiLowStock: document.getElementById("kpi-lowstock"),
    kpiStockPill: document.getElementById("kpi-stock-pill"),
    kpiAlerts: document.getElementById("kpi-alerts"),
    kpiDownPill: document.getElementById("kpi-down-pill"),
    chartSummary: document.getElementById("chart-summary"),
    chartRange: document.getElementById("chart-range"),
    trendPlot: document.getElementById("trend-plot"),
    trendYaxis: document.getElementById("trend-yaxis"),
    trendSvg: document.getElementById("trend-svg"),
    trendXaxis: document.getElementById("trend-xaxis"),
    trendCross: document.getElementById("trend-cross"),
    trendDotNow: document.getElementById("trend-dot-now"),
    trendDotPrev: document.getElementById("trend-dot-prev"),
    trendTip: document.getElementById("trend-tip"),
    tipDate: document.getElementById("tip-date"),
    tipNow: document.getElementById("tip-now"),
    tipPrev: document.getElementById("tip-prev"),
    tipFaults: document.getElementById("tip-faults"),
    rankMode: document.getElementById("rank-mode"),
    zoneContent: document.getElementById("panel-dayanma-content"),
    zoneSync: document.getElementById("panel-dayanma-sañ"),
    shiftContent: document.getElementById("panel-novbe-content"),
    shiftSync: document.getElementById("panel-novbe-sync"),
    alertContent: document.getElementById("panel-xebedarliglar-content"),
    faultBody: document.getElementById("cedvel-nasazliq-body"),
    aiHeadline: document.getElementById("ai-exec-headline"),
    aiBullets: document.getElementById("ai-exec-bullets"),
    aiRecs: document.getElementById("ai-exec-recs"),
    aiRefreshBtn: document.getElementById("btn-ai-refresh"),
  };

  function setError(msg) {
    if (!els.error) return;
    els.error.style.display = msg ? "flex" : "none";
    els.error.textContent = msg || "";
  }

  function setLoading(loading) {
    if (!els.loading) return;
    els.loading.style.display = loading ? "flex" : "none";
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
      return new Date(iso).toLocaleString("az-AZ", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
    } catch {
      return String(iso);
    }
  }

  function fmtTimeOnly(iso) {
    if (!iso) return "–";
    try {
      return new Date(iso).toLocaleTimeString("az-AZ", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      });
    } catch {
      return String(iso);
    }
  }

  function setNum(el, val) {
    if (!el) return;
    const n = Number(val ?? 0);
    el.textContent = n.toLocaleString("az-AZ");
    el.className = n === 0 ? "kpi-box-num empty" : "kpi-box-num";
  }

  function renderHeaderAndKpi(data) {
    const h = data.health_score || { score: 100, status: "optimal", label: "Stabil işləyir", downtime_minutes_24h: 0 };
    if (els.healthPill) els.healthPill.setAttribute("data-status", h.status || "optimal");
    if (els.healthPillText) {
      els.healthPillText.textContent = "Sağlamlıq: " + (h.score ?? 100) + "/100 · " + (h.label || "Stabil");
    }

    const s = data.summary || {};
    setNum(els.kpiStaff, s.on_duty_staff_count ?? 0);
    const sched = Number(s.scheduled_staff_count ?? 0);
    if (els.kpiStaffBadge) els.kpiStaffBadge.textContent = sched > 0 ? "Plan: " + sched : "Aktiv";
    if (els.kpiStaffSub) els.kpiStaffSub.textContent = sched > 0 ? "briqada üzrə qeydə alınıb" : "qeydə alınmış işçi";

    setNum(els.kpiFaults, s.open_fault_count ?? 0);
    const crit = Number(s.critical_fault_count ?? 0);
    if (els.kpiCritical) els.kpiCritical.textContent = String(crit);
    if (els.kpiCritPill) {
      els.kpiCritPill.className = "delta-pill " + (crit > 0 ? "delta-pill--danger" : "delta-pill--ok");
    }

    const low = Number(s.low_stock_count ?? 0);
    setNum(els.kpiLowStock, low);
    if (els.kpiStockPill) {
      els.kpiStockPill.className = "delta-pill " + (low > 0 ? "delta-pill--warn" : "delta-pill--ok");
      els.kpiStockPill.textContent = low > 0 ? "Sifariş lazımdır" : "Normal qalıq";
    }

    setNum(els.kpiAlerts, s.active_alert_count ?? 0);
    if (els.kpiDownPill) {
      const dm = Number(h.downtime_minutes_24h ?? 0);
      els.kpiDownPill.textContent = "24s dayanma: " + dm + " dəq";
      els.kpiDownPill.className = "delta-pill " + (dm > 0 ? "delta-pill--warn" : "delta-pill--neutral");
    }
  }

  /* ---------- İnteraktiv SVG Area/Line Trend Qrafiki ---------- */
  let currentSeries = null;

  function niceMax(val) {
    if (val <= 0) return 100;
    const mag = Math.pow(10, Math.floor(Math.log10(val)));
    const norm = val / mag;
    if (norm <= 1.2) return Math.ceil(1.2 * mag);
    if (norm <= 2) return 2 * mag;
    if (norm <= 5) return 5 * mag;
    return 10 * mag;
  }

  function renderTrendChart(data) {
    const allSeries = data.trend_series || {};
    const series = allSeries[activeRange] || allSeries["7"];
    currentSeries = series || null;
    if (!series || !els.trendSvg) return;

    const vals = series.production_kg || [];
    const prev = series.previous_kg || [];
    const labels = series.labels || [];
    const faults = series.fault_counts || [];
    const n = vals.length;

    if (els.chartSummary) {
      els.chartSummary.innerHTML =
        '<strong style="color:var(--metn);font-variant-numeric:tabular-nums">' +
        Number(series.total_production_kg || 0).toLocaleString("az-AZ") +
        " kq</strong> son " + series.days + " gündə · " +
        '<strong style="color:var(--metn);font-variant-numeric:tabular-nums">' +
        (series.total_faults || 0) +
        "</strong> nasazlıq · " +
        (series.total_downtime_minutes || 0) + " dəq dayanma";
    }

    const rawMax = Math.max(...vals, ...prev, 10);
    const maxVal = niceMax(rawMax);
    series._maxVal = maxVal;

    // Y-axis ticks (5 addım)
    if (els.trendYaxis) {
      const ticks = [1, 0.8, 0.6, 0.4, 0.2, 0].map((f) => {
        const v = Math.round(maxVal * f);
        return v >= 1000 ? (v / 1000).toFixed(1).replace(/\.0$/, "") + "k" : String(v);
      });
      els.trendYaxis.innerHTML = ticks.map((t) => "<span>" + t + "</span>").join("");
    }

    if (n === 0) {
      els.trendSvg.innerHTML = "";
      return;
    }

    const step = n > 1 ? 600 / (n - 1) : 600;
    const ptsNow = vals.map((v, i) => [+(i * step).toFixed(1), +(200 - (v / maxVal) * 192).toFixed(1)]);
    const ptsPrev = prev.map((v, i) => [+(i * step).toFixed(1), +(200 - (v / maxVal) * 192).toFixed(1)]);

    const pathNow = ptsNow.map((p, i) => (i === 0 ? "M" : "L") + p[0] + " " + p[1]).join(" ");
    const areaNow = pathNow + " L600 200 L0 200 Z";
    const pathPrev = ptsPrev.map((p, i) => (i === 0 ? "M" : "L") + p[0] + " " + p[1]).join(" ");

    els.trendSvg.innerHTML =
      '<path d="' + areaNow + '" fill="rgba(9,9,11,0.055)"/>' +
      '<path d="' + pathPrev + '" fill="none" stroke="#737373" stroke-width="1.5" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>' +
      '<path d="' + pathNow + '" fill="none" stroke="var(--karamel)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>';

    // X-axis etiketləri (maksimum 5-7 etiket)
    if (els.trendXaxis) {
      const maxTicks = n <= 7 ? n : 5;
      let html = "";
      for (let t = 0; t < maxTicks; t++) {
        const idx = Math.round((t / Math.max(1, maxTicks - 1)) * (n - 1));
        const pct = (idx / Math.max(1, n - 1)) * 100;
        const align = t === 0 ? "left:0" : t === maxTicks - 1 ? "right:0" : "left:" + pct.toFixed(1) + "%;transform:translateX(-50%)";
        html += '<span style="' + align + '">' + escapeHtml(labels[idx] || "") + "</span>";
      }
      els.trendXaxis.innerHTML = html;
    }

    // Nasazlıq sparkline-ını canlı data ilə yenilə
    const sparkFaults = document.getElementById("spark-faults");
    if (sparkFaults && faults.length > 1) {
      const fMax = Math.max(...faults, 1);
      const fStep = 100 / (faults.length - 1);
      const d = faults
        .map((v, i) => (i === 0 ? "M" : "L") + (i * fStep).toFixed(1) + " " + (28 - (v / fMax) * 22).toFixed(1))
        .join(" ");
      sparkFaults.innerHTML =
        '<path d="' + d + '" fill="none" stroke="var(--karamel)" stroke-width="1.6" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>';
    }
  }

  function bindChartHover() {
    if (!els.trendPlot) return;
    els.trendPlot.addEventListener("mousemove", function (e) {
      if (!currentSeries || !currentSeries.production_kg || currentSeries.production_kg.length < 2) return;
      const rect = els.trendPlot.getBoundingClientRect();
      const relX = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const n = currentSeries.production_kg.length;
      const idx = Math.round(relX * (n - 1));
      const pctX = (idx / (n - 1)) * 100;

      const vNow = currentSeries.production_kg[idx] || 0;
      const vPrev = currentSeries.previous_kg[idx] || 0;
      const fCnt = currentSeries.fault_counts[idx] || 0;
      const maxVal = currentSeries._maxVal || 100;

      const pctYNow = (1 - (vNow / maxVal) * 0.96) * 100;
      const pctYPrev = (1 - (vPrev / maxVal) * 0.96) * 100;

      els.trendCross.hidden = false;
      els.trendCross.style.left = pctX + "%";
      els.trendDotNow.hidden = false;
      els.trendDotNow.style.left = pctX + "%";
      els.trendDotNow.style.top = pctYNow + "%";
      els.trendDotPrev.hidden = false;
      els.trendDotPrev.style.left = pctX + "%";
      els.trendDotPrev.style.top = pctYPrev + "%";

      els.trendTip.hidden = false;
      const tipOnLeft = pctX > 62;
      els.trendTip.style.left = tipOnLeft ? "auto" : Math.min(pctX + 3, 72) + "%";
      els.trendTip.style.right = tipOnLeft ? (100 - pctX + 3) + "%" : "auto";

      els.tipDate.textContent = currentSeries.labels[idx] || currentSeries.dates[idx] || "–";
      els.tipNow.textContent = Number(vNow).toLocaleString("az-AZ") + " kq";
      els.tipPrev.textContent = Number(vPrev).toLocaleString("az-AZ") + " kq";
      els.tipFaults.textContent = "Nasazlıq: " + fCnt + " · Dayanma: " + (currentSeries.downtime_minutes[idx] || 0) + " dəq";
    });

    els.trendPlot.addEventListener("mouseleave", function () {
      if (els.trendCross) els.trendCross.hidden = true;
      if (els.trendDotNow) els.trendDotNow.hidden = true;
      if (els.trendDotPrev) els.trendDotPrev.hidden = true;
      if (els.trendTip) els.trendTip.hidden = true;
    });
  }

  /* ---------- Ranked Bars (Zonalar / Şokolad) ---------- */
  function renderRankedCard(data) {
    if (!els.zoneContent) return;
    els.zoneContent.innerHTML = "";

    if (activeRankMode === "products") {
      const prod = data.production_summary || { total_kg: 0, by_product: [] };
      const items = prod.by_product || [];
      const maxKg = Math.max(...items.map((x) => x.kg || 0), 1);
      if (els.zoneSync) {
        els.zoneSync.textContent = "Ümumi istehsal: " + Number(prod.total_kg || 0).toLocaleString("az-AZ") + " kq";
      }
      for (const it of items) {
        const w = it.kg > 0 ? Math.max(8, Math.round((it.kg / maxKg) * 100)) : 4;
        const li = document.createElement("li");
        li.className = "rank-item";
        li.innerHTML =
          '<span class="rank-fill" style="width:' + w + '%"></span>' +
          '<span class="rank-left">' +
          '<span class="rank-dot" style="background:' + (PROD_COLORS[it.code] || "#09090b") + '"></span>' +
          '<span class="rank-name">' + escapeHtml(it.label) + "</span>" +
          "</span>" +
          '<span class="rank-val">' + Number(it.kg || 0).toLocaleString("az-AZ") + " kq (" + (it.share_pct || 0) + "%)</span>";
        els.zoneContent.appendChild(li);
      }
      return;
    }

    const zones = data.zone_downtime || [];
    if (els.zoneSync) els.zoneSync.textContent = "Son 24 saat üzrə dayanma və açıq nasazlıq";
    if (zones.length === 0) {
      els.zoneContent.innerHTML = '<li class="empty-box">Zona məlumatı yoxdur.</li>';
      return;
    }

    const sorted = [...zones].sort((a, b) => {
      const sa = (a.active_downtime_faults || 0) * 1000 + (a.recorded_downtime_minutes || 0) + (a.open_fault_count || 0) * 10;
      const sb = (b.active_downtime_faults || 0) * 1000 + (b.recorded_downtime_minutes || 0) + (b.open_fault_count || 0) * 10;
      return sb - sa || String(a.zone_code).localeCompare(String(b.zone_code));
    });
    const top = sorted.slice(0, 6);
    const maxMin = Math.max(...top.map((z) => z.recorded_downtime_minutes || 0), 1);

    for (const z of top) {
      const mins = Number(z.recorded_downtime_minutes || 0);
      const act = Number(z.active_downtime_faults || 0);
      const op = Number(z.open_fault_count || 0);
      const w = mins > 0 ? Math.max(12, Math.round((mins / maxMin) * 100)) : op > 0 ? 18 : 6;
      const dotColor = act > 0 ? "#dc2626" : op > 0 ? "#f59e0b" : "#22c55e";

      const li = document.createElement("li");
      li.className = "rank-item";
      li.innerHTML =
        '<span class="rank-fill' + (act > 0 ? " rank-fill--danger" : "") + '" style="width:' + w + '%"></span>' +
        '<span class="rank-left">' +
        '<span class="rank-dot" style="background:' + dotColor + '"></span>' +
        '<span class="rank-name" title="' + escapeHtml(z.zone_name || z.zone_code) + '">' +
        escapeHtml(z.zone_code) + " · " + escapeHtml(z.zone_name || "") +
        "</span>" +
        "</span>" +
        '<span class="rank-val">' + (mins > 0 ? mins + " dəq" : op > 0 ? op + " açıq" : "Normal") + "</span>";
      els.zoneContent.appendChild(li);
    }
  }

  /* ---------- Növbə, Xəbərdarlıqlar & Nasazlıqlar Cədvəli ---------- */
  function renderShift(data) {
    const shift = data.active_shift;
    if (!els.shiftContent) return;
    if (!shift) {
      els.shiftContent.innerHTML = '<div class="empty-box">Aktiv növbə yoxdur. Növbə açıldıqda burada görünəcək.</div>';
      if (els.shiftSync) els.shiftSync.textContent = "Açıq növbə yoxdur";
      return;
    }
    const staff = data.on_duty_staff || [];
    const staffHtml = staff.length
      ? '<div class="staff-pills">' +
        staff.map((u) => '<span class="staff-pill">' + escapeHtml(u.name) + " <small>" + escapeHtml(u.role) + "</small></span>").join("") +
        "</div>"
      : '<p class="mut sm">Hələ çeklist təsdiqləyən işçi yoxdur.</p>';

    els.shiftContent.innerHTML =
      '<div class="shift-card">' +
      '<div class="shift-top">' +
      '<div class="shift-id">' +
      '<span class="shift-badge">' + escapeHtml(shift.brigade) + "</span>" +
      '<div><div style="font-weight:600;font-size:14.5px">Briqada ' + escapeHtml(shift.brigade) + "</div>" +
      '<div class="mut sm">Rəis: ' + escapeHtml(shift.supervisor_name || "–") + "</div></div>" +
      "</div>" +
      '<span class="chip c-ok">' + escapeHtml(shift.status_label || shift.status) + "</span>" +
      "</div>" +
      '<div class="shift-grid">' +
      '<div class="shift-cell"><div class="shift-cell-k">Başlama vaxtı</div><div class="shift-cell-v">' + escapeHtml(fmtDateTime(shift.started_at)) + "</div></div>" +
      '<div class="shift-cell"><div class="shift-cell-k">Faktiki heyət</div><div class="shift-cell-v">' + staff.length + " nəfər</div></div>" +
      "</div>" +
      staffHtml +
      "</div>";

    if (els.shiftSync) els.shiftSync.textContent = "Yeniləndi · " + fmtTimeOnly(new Date().toISOString());
  }

  function renderAlerts(data) {
    const alerts = data.alerts || [];
    if (!els.alertContent) return;
    els.alertContent.innerHTML = "";
    if (alerts.length === 0) {
      els.alertContent.innerHTML = '<div class="empty-box">Aktiv xəbərdarlıq yoxdur — bütün hədlər normadadır.</div>';
      return;
    }
    for (const a of alerts) {
      const high = a.severity === "high";
      const div = document.createElement("div");
      div.className = "alert-row " + (high ? "alert-row--high" : "alert-row--medium");
      div.innerHTML =
        '<span class="chip ' + (high ? "c-r" : "c-o") + '">' + (high ? "Yüksək" : "Orta") + "</span>" +
        '<div class="alert-row-body">' +
        '<div class="alert-row-title">' + escapeHtml(a.title) + "</div>" +
        '<div class="alert-row-msg">' + escapeHtml(a.message) + "</div>" +
        '<div class="alert-row-meta">' +
        "<span>Mövcud: <b>" + escapeHtml(a.current_value ?? 0) + "</b></span>" +
        "<span>Hədd: <b>" + escapeHtml(a.threshold ?? 0) + "</b></span>" +
        (a.entity_id ? '<span class="mono-code">' + escapeHtml(a.entity_id) + "</span>" : "") +
        "</div>" +
        "</div>";
      els.alertContent.appendChild(div);
    }
  }

  function renderFaults(data) {
    const faults = data.open_faults || [];
    if (!els.faultBody) return;
    els.faultBody.innerHTML = "";
    if (faults.length === 0) {
      els.faultBody.innerHTML =
        '<tr><td colspan="8" style="text-align:center;color:var(--zeif);padding:24px">Hazırda açıq nasazlıq yoxdur.</td></tr>';
      return;
    }
    for (const f of faults) {
      const tr = document.createElement("tr");
      const crit = f.criticality || "C";
      const critCls = crit === "A" ? "c-r" : crit === "B" ? "c-o" : "c-g";
      const statusCls = f.status === "aciq" ? "c-o" : "c-b";

      tr.innerHTML =
        '<td><a class="mono-link" href="' + escapeHtml(f.source_url || "#") + '">' + escapeHtml(f.equipment_tag) + "</a></td>" +
        '<td><span class="mono-code">' + escapeHtml(f.zone_code || "–") + "</span></td>" +
        "<td>" +
        '<div style="font-weight:500;color:var(--metn)">' + escapeHtml(f.equipment_name || "–") + "</div>" +
        (f.fault_type_name ? '<div class="mut sm">' + escapeHtml(f.fault_type_name) + "</div>" : "") +
        "</td>" +
        '<td><span class="chip ' + critCls + '">' + escapeHtml(crit) + "</span></td>" +
        '<td><span class="chip ' + statusCls + '">' + escapeHtml(f.status_label || f.status) + "</span></td>" +
        "<td>" + escapeHtml(f.assigned_to || "Təyin edilməyib") + "</td>" +
        '<td class="r sm mut">' + fmtDateTime(f.opened_at) + "</td>" +
        '<td class="r"><a href="' + escapeHtml(f.source_url || "#") + '" class="btn s">Aç</a></td>';
      els.faultBody.appendChild(tr);
    }
  }

  function render(data) {
    lastData = data;
    setError("");
    setLoading(false);
    renderHeaderAndKpi(data);
    renderTrendChart(data);
    renderRankedCard(data);
    renderShift(data);
    renderAlerts(data);
    renderFaults(data);
    if (els.checkedAt) {
      els.checkedAt.textContent = "Yeniləndi " + fmtTimeOnly(data.checked_at || new Date().toISOString());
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
        window.location.href = "/login";
        return;
      }
      if (response.status === 403) {
        setError("Bu səhifəyə giriş hüququnuz yoxdur.");
        return;
      }
      if (!response.ok) throw new Error("HTTP " + response.status);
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
      if (!document.hidden) fetchData();
      schedule();
    }, POLL_MS);
  }

  // Range switcher (7 / 14 / 30 gün)
  if (els.chartRange) {
    els.chartRange.addEventListener("click", function (e) {
      const btn = e.target.closest("button[data-range]");
      if (!btn) return;
      activeRange = btn.getAttribute("data-range");
      els.chartRange.querySelectorAll("button").forEach((b) => {
        b.setAttribute("aria-checked", String(b === btn));
      });
      if (lastData) renderTrendChart(lastData);
    });
  }

  // Ranked card switcher (Zonalar / Şokolad)
  if (els.rankMode) {
    els.rankMode.addEventListener("click", function (e) {
      const btn = e.target.closest("button[data-mode]");
      if (!btn) return;
      activeRankMode = btn.getAttribute("data-mode");
      els.rankMode.querySelectorAll("button").forEach((b) => {
        b.setAttribute("aria-selected", String(b === btn));
      });
      if (lastData) renderRankedCard(lastData);
    });
  }

  async function fetchAiSummary() {
    if (!els.aiHeadline) return;
    try {
      const r = await fetch("/api/ai/executive-summary", {
        cache: "no-store",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!r.ok) return;
      const json = await r.json();
      if (!json.success || !json.data) return;
      const d = json.data;
      els.aiHeadline.textContent = d.headline || "";
      if (els.aiBullets) {
        els.aiBullets.innerHTML = (d.bullets || [])
          .map(
            (b) =>
              '<div class="ai-bullet"><strong><span class="ai-b-dot ai-b-dot--' +
              escapeHtml(b.level || "info") +
              '"></span>' +
              escapeHtml(b.title) +
              "</strong><span>" +
              escapeHtml(b.text) +
              "</span></div>"
          )
          .join("");
      }
      if (els.aiRecs) {
        els.aiRecs.innerHTML = (d.recommendations || [])
          .map((rec) => '<span class="ai-rec-pill">→ ' + escapeHtml(rec) + "</span>")
          .join("");
      }
    } catch (e) {
      console.error("AI summary error:", e);
    }
  }

  if (els.refreshBtn) {
    els.refreshBtn.addEventListener("click", function () {
      fetchData();
      fetchAiSummary();
    });
  }
  if (els.aiRefreshBtn) {
    els.aiRefreshBtn.addEventListener("click", fetchAiSummary);
  }

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) schedule();
    else if (timer) {
      clearTimeout(timer);
      timer = null;
    }
  });

  bindChartHover();
  fetchData();
  fetchAiSummary();
  schedule();
})();

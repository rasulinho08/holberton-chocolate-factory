/* BAS_MUH · Növbə monitorinqi JS (read-only).
 * Məlumatı /api/shifts/all və /api/shifts/<id> endpointlərindən yükləyir.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/shifts/all", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    brigade: "",
    status: "",
    date_from: "",
    date_to: "",
    limit: 50,
    offset: 0,
  };

  async function loadShifts() {
    const prm = { limit: String(state.limit), offset: String(state.offset) };
    if (state.brigade) prm.brigade = state.brigade;
    if (state.status) prm.status = state.status;
    if (state.date_from) prm.date_from = state.date_from;
    if (state.date_to) prm.date_to = state.date_to;

    try {
      const d = await api("GET", "/api/shifts/all?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderTable(d.shifts);
      renderPagination(d.total);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    const shifts = d.shifts || [];
    const total = d.total || 0;
    const activeCount = shifts.filter((s) => s.status === "aciq").length;
    const pendingCount = shifts.filter((s) => s.status === "qebulda" || s.status === "tehvilde").length;

    const statTotal = document.getElementById("stat-total");
    const statActive = document.getElementById("stat-active");
    const statPending = document.getElementById("stat-pending");
    if (statTotal) statTotal.textContent = total;
    if (statActive) statActive.textContent = activeCount;
    if (statPending) statPending.textContent = pendingCount;
  }

  function briqadaAd(b) {
    if (!b) return "–";
    return b === "gunduz" ? "Gündüz" : "Briqada " + String(b).toUpperCase();
  }

  // "2026-12-17T03:29:10+04:00" → "17.12 · 03:29"
  function vaxt(t) {
    if (!t) return "–";
    const m = String(t).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    return m ? `${m[3]}.${m[2]} · ${m[4]}:${m[5]}` : String(t);
  }

  function statusChip(s) {
    const map = {
      qebulda: ["Qəbuldə", "c-o"],
      aciq: ["Açıq", "c-o"],
      tehvilde: ["Təhvildə", "c-b"],
      bagli: ["Bağlı", "c-g"],
    };
    const [ad, sinif] = map[s] || [s, "c-g"];
    return chip(ad, sinif);
  }

  function renderTable(shifts) {
    const body = document.getElementById("shifts-table-body");
    body.replaceChildren(
      ...shifts.map((s) => {
        const tr = el("tr", null,
          el("td", null, String(s.id)),
          el("td", null, el("b", null, briqadaAd(s.brigade))),
          el("td", null, vaxt(s.started_at)),
          el("td", null, vaxt(s.ended_at)),
          el("td", null, statusChip(s.status)),
          el("td", null, `${qisaAd(s.supervisor_name || "")} (${s.supervisor_login || "–"})`),
          el("td", null, actionButtons(s))
        );
        return tr;
      })
    );
    if (shifts.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 7 }, mut("Tapılmadı."))));
    }
  }

  function actionButtons(s) {
    const grup = el("div", { class: "setir", style: "gap:4px;" });

    const btnDetail = el("button", { type: "button", class: "btn s" }, "Detalı");
    btnDetail.addEventListener("click", () => openDetail(s.id));
    grup.append(btnDetail);

    return grup;
  }

  function renderPagination(total) {
    const info = document.getElementById("shifts-pagination-info");
    const btnPrev = document.getElementById("btn-prev");
    const btnNext = document.getElementById("btn-next");
    if (info) {
      const start = state.offset + 1;
      const end = Math.min(state.offset + state.limit, total);
      info.textContent = total === 0 ? "–" : `Nş ${start}–${end} / ${total}`;
    }
    if (btnPrev) btnPrev.disabled = state.offset === 0;
    if (btnNext) btnNext.disabled = state.offset + state.limit >= total;
  }

  function bindFilters() {
    const selBrigade = document.getElementById("sel-brigade");
    const selStatus = document.getElementById("sel-status");
    const inpFrom = document.getElementById("inp-date-from");
    const inpTo = document.getElementById("inp-date-to");
    const btnTemizle = document.getElementById("btn-temizle");

    if (selBrigade) selBrigade.addEventListener("change", (e) => { state.brigade = e.target.value; state.offset = 0; loadShifts(); });
    if (selStatus) selStatus.addEventListener("change", (e) => { state.status = e.target.value; state.offset = 0; loadShifts(); });
    if (inpFrom) inpFrom.addEventListener("change", (e) => { state.date_from = e.target.value; state.offset = 0; loadShifts(); });
    if (inpTo) inpTo.addEventListener("change", (e) => { state.date_to = e.target.value; state.offset = 0; loadShifts(); });
    if (btnTemizle) {
      btnTemizle.addEventListener("click", () => {
        state.brigade = ""; state.status = ""; state.date_from = ""; state.date_to = ""; state.offset = 0;
        if (selBrigade) selBrigade.value = "";
        if (selStatus) selStatus.value = "";
        if (inpFrom) inpFrom.value = "";
        if (inpTo) inpTo.value = "";
        loadShifts();
      });
    }

    const btnPrev = document.getElementById("btn-prev");
    const btnNext = document.getElementById("btn-next");
    if (btnPrev) btnPrev.addEventListener("click", () => { state.offset = Math.max(0, state.offset - state.limit); loadShifts(); });
    if (btnNext) btnNext.addEventListener("click", () => { state.offset += state.limit; loadShifts(); });
  }

  async function openDetail(shiftId) {
    try {
      const d = await api("GET", `/api/shift-monitor/${shiftId}`);
      const data = d.data;
      const content = document.getElementById("detail-content");

      const handover = data.handover || {};
      const production = data.production || [];
      const stops = data.stops || [];
      const checklists = data.checklists || [];
      const faults = data.faults || [];

      content.replaceChildren(
        el("h3", null, `Növbə #${data.shift.id} · Briqada ${data.shift.brigade}`),
        fv("Status", chip(data.shift.status, data.shift.status === "bagli" ? "c-g" : data.shift.status === "tehvilde" ? "c-b" : "c-o")),
        fv("Başlama", data.shift.started_at || "–"),
        fv("Bitmə", data.shift.ended_at || "–"),
        fv("Növbə rəisi", `${data.shift.supervisor_name || "–"} (${data.shift.supervisor_login || "–"})`),

        k("Təhvil", "h4"),
        handover
          ? el("div", null,
            fv("Veren", `${handover.veren_name || "–"} (${handover.veren_login || "–"})`),
            fv("Qəbul edən", `${handover.qebul_eden_name || "–"} (${handover.qebul_eden_login || "–"})`),
            fv("Son məhsul", handover.son_mehsul || "–"),
            fv("Qeyd", handover.qeyd || "–"),
            fv("Vaxt", handover.vaxt || "–")
          )
          : mut("Təhvil yoxdur."),

        k("İstehsal", "h4"),
        production && production.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["Məhsul", "Miqdar (kq)"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, production.map((p) => el("tr", null,
              el("td", null, p.product),
              el("td", { class: "n" }, String(p.quantity_kg))
            ))))
          : mut("İstehsal məlumatı yoxdur."),

        k("Dayanmalar", "h4"),
        stops && stops.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["Səbəb", "Başlama", "Bitmə"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, stops.map((st) => el("tr", null,
              el("td", null, st.reason),
              el("td", null, st.started_at || "–"),
              el("td", null, st.ended_at || "–")
            ))))
          : mut("Dayanma yoxdur."),

        k("Çeklist cavabları", "h4"),
        checklists && checklists.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["Post", "Bənd", "Cavab", "Operator", "Vaxt"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, checklists.map((c) => el("tr", null,
              el("td", null, c.post_code),
              el("td", null, c.item),
              el("td", null, c.is_negative ? chip("Mənfi", "c-o") : chip("Müsbət", "c-ok")),
              el("td", null, `${c.operator_name || "–"}`),
              el("td", null, c.timestamp)
            ))))
          : mut("Çeklist cavabı yoxdur."),

        k("Nasazlıqlar", "h4"),
        faults && faults.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["#", "Qurğu", "Növ", "Status", "Açılma"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, faults.map((f) => el("tr", null,
              el("td", null, f.id),
              el("td", null, f.equipment_tag),
              el("td", null, f.fault_code),
              el("td", null, chip(f.status, f.status === "baglandi" ? "c-g" : "c-o")),
              el("td", null, f.opened_at)
            ))))
          : mut("Nasazlıq yoxdur.")
      );

      document.getElementById("detail-title").textContent = `Növbə #${data.shift.id} detalı`;
      openModal("modal-detail");
    } catch (x) {
      xetaGoster(x);
    }
  }

  function openModal(id) {
    document.getElementById(id).classList.add("open");
  }

  function closeModal(id) {
    document.getElementById(id).classList.remove("open");
  }

  document.getElementById("btn-detail-close").addEventListener("click", () => closeModal("modal-detail"));

  window.shift_monitor = {};

  loadShifts();
  bindFilters();
})();

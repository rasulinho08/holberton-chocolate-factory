/* BAS_MUH · Çeklist monitorinqi JS (read-only).
 * Məlumatı /api/checklist/all endpointindən yükləyir.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/checklist/all", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    post_code: "",
    shift_id: "",
    date_from: "",
    date_to: "",
    negative_only: false,
    limit: 50,
    offset: 0,
  };

  async function loadChecklists() {
    const prm = { limit: String(state.limit), offset: String(state.offset) };
    if (state.post_code) prm.post_code = state.post_code;
    if (state.shift_id) prm.shift_id = state.shift_id;
    if (state.date_from) prm.date_from = state.date_from;
    if (state.date_to) prm.date_to = state.date_to;
    if (state.negative_only) prm.negative_only = "true";

    try {
      const d = await api("GET", "/api/checklist/all?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderTable(d.items);
      renderPagination(d.total);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    const items = d.items || [];
    const total = d.total || 0;
    const negativeCount = items.filter((i) => i.is_negative).length;

    const statTotal = document.getElementById("stat-total");
    const statNegative = document.getElementById("stat-negative");
    const statComplete = document.getElementById("stat-complete");
    if (statTotal) statTotal.textContent = total;
    if (statNegative) statNegative.textContent = negativeCount;
    if (statComplete) statComplete.textContent = total - negativeCount;
  }

  function vaxt(t) {
    if (!t) return "–";
    const m = String(t).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    return m ? `${m[3]}.${m[2]} · ${m[4]}:${m[5]}` : String(t);
  }

  function renderTable(items) {
    const body = document.getElementById("checklist-table-body");
    body.replaceChildren(
      ...items.map((i) => {
        const tr = el("tr", null,
          el("td", null, String(i.id)),
          el("td", null, el("b", null, i.post_code || "–"), el("div", { class: "sm mut" }, i.post_name || "")),
          el("td", { style: "max-width:420px" }, i.item_text || "–"),
          el("td", null, i.is_negative ? chip("Mənfi", "c-o") : chip("Müsbət", "c-ok")),
          el("td", null, i.operator_name ? qisaAd(i.operator_name) : "–"),
          el("td", null, vaxt(i.timestamp)),
          el("td", null, i.action || "–"),
          el("td", null, actionButtons(i))
        );
        return tr;
      })
    );
    if (items.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 8 }, mut("Tapılmadı."))));
    }
  }

  function actionButtons(i) {
    const grup = el("div", { class: "setir", style: "gap:4px;" });

    if (i.is_negative) {
      const btnNote = el("button", { type: "button", class: "btn s" }, "Qeyd");
      btnNote.title = i.note || "Qeyd yoxdur";
      btnNote.addEventListener("click", () => {
        alert(i.note || "Qeyd yoxdur.");
      });
      grup.append(btnNote);
    }

    return grup;
  }

  function renderPagination(total) {
    const info = document.getElementById("checklist-pagination-info");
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
    const inpPost = document.getElementById("inp-post");
    const inpShift = document.getElementById("inp-shift");
    const inpFrom = document.getElementById("inp-date-from");
    const inpTo = document.getElementById("inp-date-to");
    const selNeg = document.getElementById("sel-negative-only");
    const btnTemizle = document.getElementById("btn-temizle");

    if (inpPost) inpPost.addEventListener("input", (e) => { state.post_code = e.target.value.trim(); state.offset = 0; loadChecklists(); });
    if (inpShift) inpShift.addEventListener("input", (e) => { state.shift_id = e.target.value.trim(); state.offset = 0; loadChecklists(); });
    if (inpFrom) inpFrom.addEventListener("change", (e) => { state.date_from = e.target.value; state.offset = 0; loadChecklists(); });
    if (inpTo) inpTo.addEventListener("change", (e) => { state.date_to = e.target.value; state.offset = 0; loadChecklists(); });
    if (selNeg) selNeg.addEventListener("change", (e) => { state.negative_only = e.target.value === "true"; state.offset = 0; loadChecklists(); });
    if (btnTemizle) {
      btnTemizle.addEventListener("click", () => {
        state.post_code = ""; state.shift_id = ""; state.date_from = ""; state.date_to = ""; state.negative_only = false; state.offset = 0;
        if (inpPost) inpPost.value = "";
        if (inpShift) inpShift.value = "";
        if (inpFrom) inpFrom.value = "";
        if (inpTo) inpTo.value = "";
        if (selNeg) selNeg.value = "";
        loadChecklists();
      });
    }

    const btnPrev = document.getElementById("btn-prev");
    const btnNext = document.getElementById("btn-next");
    if (btnPrev) btnPrev.addEventListener("click", () => { state.offset = Math.max(0, state.offset - state.limit); loadChecklists(); });
    if (btnNext) btnNext.addEventListener("click", () => { state.offset += state.limit; loadChecklists(); });
  }

  window.checklist_monitor = {};

  loadChecklists();
  bindFilters();
})();

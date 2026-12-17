/* BAS_MUH · İşçi heyəti monitorinqi JS (read-only).
 * Məlumatı /api/directory endpointindən yükləyir; static/js/ortaq.js Helperları istifadə olunur.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/directory/csrf", "/login");
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(
    document.getElementById("mezmun") || document.body,
    null
  );

  let state = {
    q: "",
    role: "",
    brigade: "",
    active: "",
    limit: 50,
    offset: 0,
  };

  let rolesCache = [];
  let brigadesCache = [];

  async function loadOptions() {
    try {
      const d = await api("GET", "/api/directory/options");
      rolesCache = d.roles || [];
      brigadesCache = d.brigades || [];
      renderSelect("sel-role", rolesCache, "Vəzifə: hamısı");
      renderSelect("sel-brigade", brigadesCache.map((b) => ({ code: b, name: b })), "Briqada: hamısı");
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderSelect(id, items, placeholder) {
    const sel = document.getElementById(id);
    if (!sel) return;
    sel.innerHTML = `<option value="">${placeholder}</option>`;
    for (const it of items) {
      sel.append(el("option", { value: it.code }, `${it.name} (${it.code})`));
    }
  }

  async function loadUsers() {
    const prm = { limit: String(state.limit), offset: String(state.offset) };
    if (state.q) prm.q = state.q;
    if (state.role) prm.role = state.role;
    if (state.brigade) prm.brigade = state.brigade;
    if (state.active !== "") prm.active = state.active;

    try {
      const d = await api("GET", "/api/directory?" + new URLSearchParams(prm).toString());
      renderStats(d);
      renderTable(d.users);
      renderPagination(d.total);
    } catch (x) {
      xetaGoster(x);
    }
  }

  function renderStats(d) {
    const total = d.total || 0;
    const users = d.users || [];
    const activeCount = users.filter((u) => u.active).length;
    const inactiveCount = total - activeCount;

    const statTotal = document.getElementById("stat-total");
    const statActive = document.getElementById("stat-active");
    const statInactive = document.getElementById("stat-inactive");
    if (statTotal) statTotal.textContent = total;
    if (statActive) statActive.textContent = activeCount;
    if (statInactive) statInactive.textContent = inactiveCount;
  }

  function statusChip(u) {
    return u.active ? chip("Aktiv", "c-ok") : chip("Deaktiv", "c-g");
  }

  function renderTable(users) {
    const body = document.getElementById("staff-table-body");
    body.replaceChildren(
      ...users.map((u) => {
        const tr = el("tr", null,
          el("td", null, String(u.id)),
          el("td", null, el("b", null, u.login)),
          el("td", null, u.name),
          el("td", null, u.role_code),
          el("td", null, u.brigade),
          el("td", null, statusChip(u)),
          el("td", null, actionButtons(u))
        );
        if (!u.active) tr.classList.add("user-row-inactive");
        return tr;
      })
    );
    if (users.length === 0) {
      body.replaceChildren(el("tr", null, el("td", { colspan: 7 }, mut("Tapılmadı."))));
    }
  }

  function actionButtons(u) {
    const grup = el("div", { class: "setir", style: "gap:4px;" });

    const btnDetail = el("button", { type: "button", class: "btn s" }, "Detalı");
    btnDetail.addEventListener("click", () => openDetail(u));
    grup.append(btnDetail);

    return grup;
  }

  function renderPagination(total) {
    const info = document.getElementById("staff-pagination-info");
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
    const inpQ = document.getElementById("inp-q");
    const selRole = document.getElementById("sel-role");
    const selBrigade = document.getElementById("sel-brigade");
    const selActive = document.getElementById("sel-active");
    const btnTemizle = document.getElementById("btn-temizle");

    if (inpQ) inpQ.addEventListener("input", (e) => { state.q = e.target.value.trim(); state.offset = 0; loadUsers(); });
    if (selRole) selRole.addEventListener("change", (e) => { state.role = e.target.value; state.offset = 0; loadUsers(); });
    if (selBrigade) selBrigade.addEventListener("change", (e) => { state.brigade = e.target.value; state.offset = 0; loadUsers(); });
    if (selActive) selActive.addEventListener("change", (e) => { state.active = e.target.value; state.offset = 0; loadUsers(); });
    if (btnTemizle) {
      btnTemizle.addEventListener("click", () => {
        state.q = ""; state.role = ""; state.brigade = ""; state.active = ""; state.offset = 0;
        if (inpQ) inpQ.value = "";
        if (selRole) selRole.value = "";
        if (selBrigade) selBrigade.value = "";
        if (selActive) selActive.value = "";
        loadUsers();
      });
    }

    const btnPrev = document.getElementById("btn-prev");
    const btnNext = document.getElementById("btn-next");
    if (btnPrev) btnPrev.addEventListener("click", () => { state.offset = Math.max(0, state.offset - state.limit); loadUsers(); });
    if (btnNext) btnNext.addEventListener("click", () => { state.offset += state.limit; loadUsers(); });
  }

  async function openDetail(u) {
    try {
      const d = await api("GET", `/api/directory/${u.id}`);
      const data = d.data;
      const content = document.getElementById("detail-content");
      content.replaceChildren(
        el("h3", null, data.user.name),
        fv("İstifadəçi adı", el("b", null, data.user.login)),
        fv("Vəzifə", data.user.role_code),
        fv("Briqada", data.user.brigade),
        fv("Status", data.user.active ? chip("Aktiv", "c-ok") : chip("Deaktiv", "c-g")),
        k("Son shiftlər (maks. 10)", "h4"),
        data.shifts && data.shifts.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["#", "Briqada", "Başlama", "Bitmə", "Status"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, data.shifts.map((s) => el("tr", null,
              el("td", null, s.id),
              el("td", null, s.brigade),
              el("td", null, s.baslama),
              el("td", null, s.bitme || "–"),
              el("td", null, chip(s.status, s.status === "bagli" ? "c-g" : "c-o"))
            ))))
          : mut("Shift tapılmadı."),
        k("Son çeklist cavabları (maks. 10)", "h4"),
        data.checks && data.checks.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["#", "Post", "Bənd", "Cavab", "Vaxt"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, data.checks.map((c) => el("tr", null,
              el("td", null, c.id),
              el("td", null, c.post_kodu),
              el("td", null, c.bend),
              el("td", null, c.cavab === "no" || c.cavab === "xeyr" || c.cavab === "yox" ? chip("Mənfi", "c-o") : chip("Müsbət", "c-ok")),
              el("td", null, c.vaxt)
            ))))
          : mut("Çeklist cavabı tapılmadı."),
        k("Nasazlıqlar (maks. 10)", "h4"),
        data.faults && data.faults.length
          ? el("table", { class: "t" },
            el("thead", null, el("tr", null, ["#", "Qurğu", "Növ", "Status", "Açılma"].map((t) => el("th", { scope: "col" }, t)))),
            el("tbody", null, data.faults.map((f) => el("tr", null,
              el("td", null, f.id),
              el("td", null, f.qurgu_tag),
              el("td", null, f.nov_kodu),
              el("td", null, chip(f.status, f.status === "baglandi" ? "c-g" : "c-o")),
              el("td", null, f.acilma)
            ))))
          : mut("Nasazlıq tapılmadı.")
      );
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

  window.users_directory = {};

  loadOptions();
  loadUsers();
  bindFilters();
})();

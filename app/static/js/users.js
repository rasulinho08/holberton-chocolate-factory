/* Admin · İstifadəçi idarəetmə paneli (T5).
 *
 * Bütün məlumat /api/users endpointindən (app/users.py) yüklənir; bazaya
 * toxunmur. static/js/ortaq.js Helperları (el, chip, k, mut, fv, bildiris,
 * ekranYarat, apiYarat) istifadə olunur. DOM yalnız element və mətn düyünləri
 * ilə qurulur.
 */
(function () {
  "use strict";

  const Z = window.Zavod;
  if (!Z) return;

  const kok = document.getElementById("users-stats");
  if (!kok) return; // bu səhifə deyilsə işləmə

  const { el, chip, k, mut, fv, bildiris, saat, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/users/csrf", "/login");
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

  /* ---------- 1. Seçimləri yükləmək ---------- */

  async function loadOptions() {
    try {
      const d = await api("GET", "/api/users/options");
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
      sel.append(el("option", { value: it.code }, `${it.name}`));
    }
  }

  /* ---------- 2. Siyahı ---------- */

  async function loadUsers() {
    const prm = { limit: String(state.limit), offset: String(state.offset) };
    if (state.q) prm.q = state.q;
    if (state.role) prm.role = state.role;
    if (state.brigade) prm.brigade = state.brigade;
    if (state.active !== "") prm.active = state.active;

    try {
      const d = await api("GET", "/api/users?" + new URLSearchParams(prm).toString());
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
    const body = document.getElementById("users-table-body");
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

    // Redaktə
    const btnEdit = el("button", { type: "button", class: "btn s" }, "Redaktə");
    btnEdit.addEventListener("click", () => openEdit(u));
    grup.append(btnEdit);

    // Parol sıfırla
    const btnReset = el("button", { type: "button", class: "btn s" }, "Sıfırla");
    btnReset.addEventListener("click", () => openReset(u));
    grup.append(btnReset);

    // Aktiv / Deaktiv
    if (u.active) {
      const btnDeact = el("button", { type: "button", class: "btn s" }, "Deaktiv");
      btnDeact.addEventListener("click", () => openConfirm(u, "deactivate"));
      grup.append(btnDeact);
    } else {
      const btnAct = el("button", { type: "button", class: "btn s" }, "Aktivləşdir");
      btnAct.addEventListener("click", () => openConfirm(u, "activate"));
      grup.append(btnAct);
    }

    return grup;
  }

  function renderPagination(total) {
    const info = document.getElementById("users-pagination-info");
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

  /* ---------- 3. Axtarış və filtr ---------- */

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

  /* ---------- 4. Modallar ---------- */

  function openCreate() {
    const form = document.getElementById("form-create");
    form.reset();
    document.getElementById("cr-active").checked = true;
    fillRoleSelect("cr-role", rolesCache);
    fillBrigadeSelect("cr-brigade", brigadesCache);
    openModal("modal-create");
  }

  function openEdit(u) {
    document.getElementById("ed-user-id").value = u.id;
    document.getElementById("ed-login").value = u.login;
    document.getElementById("ed-name").value = u.name;
    document.getElementById("ed-role").value = u.role_code;
    document.getElementById("ed-brigade").value = u.brigade;
    document.getElementById("ed-active").checked = u.active;
    fillRoleSelect("ed-role", rolesCache);
    fillBrigadeSelect("ed-brigade", brigadesCache);
    openModal("modal-edit");
  }

  function openReset(u) {
    document.getElementById("rs-user-id").value = u.id;
    document.getElementById("reset-login-info").textContent = `İstifadəçi: ${u.login} (${u.name})`;
    document.getElementById("rs-password").value = "";
    openModal("modal-reset");
  }

  function openConfirm(u, action) {
    const title = document.getElementById("confirm-title");
    const body = document.getElementById("confirm-body");
    const btnOk = document.getElementById("btn-confirm-ok");

    document.getElementById("cf-user-id").value = u.id;
    document.getElementById("cf-action").value = action;

    if (action === "deactivate") {
      title.textContent = "Hesabı deaktivlaşdır";
      body.innerHTML = `<b>${u.login}</b> hesabını deaktivlaşdırmak istədiyinizdən əminsiniz?<br>İstifadəçi sistemdən çıxdırılacaq və aktiv işlərə giriş imkanı itiləcək.`;
      btnOk.textContent = "Deaktivlaşdır";
    } else {
      title.textContent = "Hesabı aktivləşdir";
      body.innerHTML = `<b>${u.login}</b> hesabını aktivləşdırmak istədiyinizdən əminsiniz?`;
      btnOk.textContent = "Aktivləşdir";
    }
    openModal("modal-confirm");
  }

  function openModal(id) {
    document.getElementById(id).classList.add("open");
  }

  function closeModal(id) {
    document.getElementById(id).classList.remove("open");
  }

  function fillRoleSelect(id, roles) {
    const sel = document.getElementById(id);
    if (!sel) return;
    sel.innerHTML = "";
    for (const r of roles) {
      sel.append(el("option", { value: r.code }, `${r.name} (${r.code})`));
    }
  }

  function fillBrigadeSelect(id, brigades) {
    const sel = document.getElementById(id);
    if (!sel) return;
    sel.innerHTML = "";
    for (const b of brigades) {
      sel.append(el("option", { value: b }, b));
    }
  }

  /* Modal bəndinə klikləyəndə bağlama */
  document.querySelectorAll(".modal").forEach((m) => {
    m.addEventListener("click", (e) => {
      if (e.target === m) closeModal(m.id);
    });
  });

  /* ---------- 5. Əməliyyatlar ---------- */

  // Yeni istifadəçi
  document.getElementById("form-create").addEventListener("submit", (e) => {
    e.preventDefault();
    isle(e.submitter || document.getElementById("btn-create-cancel"), async () => {
      const name = document.getElementById("cr-name").value.trim();
      const login = document.getElementById("cr-login").value.trim();
      const password = document.getElementById("cr-password").value;
      const role = document.getElementById("cr-role").value;
      const brigade = document.getElementById("cr-brigade").value;
      const active = document.getElementById("cr-active").checked;

      const body = { login, name, password, role_code: role, brigade, active };
      await api("POST", "/api/users", body);
      mesaj("ugur", `İstifadəçi "${login}" yaradıldı.`);
      closeModal("modal-create");
      loadUsers();
    });
  });

  // Redaktə
  document.getElementById("form-edit").addEventListener("submit", (e) => {
    e.preventDefault();
    isle(e.submitter || document.getElementById("btn-edit-cancel"), async () => {
      const id = Number(document.getElementById("ed-user-id").value);
      const body = {};
      const name = document.getElementById("ed-name").value.trim();
      const role = document.getElementById("ed-role").value;
      const brigade = document.getElementById("ed-brigade").value;
      const active = document.getElementById("ed-active").checked;
      if (name) body.name = name;
      if (role) body.role_code = role;
      if (brigade) body.brigade = brigade;
      body.active = active;

      await api("PATCH", `/api/users/${id}`, body);
      mesaj("ugur", `İstifadəçi yeniləndi.`);
      closeModal("modal-edit");
      loadUsers();
    });
  });

  // Parol sıfırla
  document.getElementById("form-reset").addEventListener("submit", (e) => {
    e.preventDefault();
    isle(e.submitter || document.getElementById("btn-reset-cancel"), async () => {
      const id = Number(document.getElementById("rs-user-id").value);
      const password = document.getElementById("rs-password").value;
      await api("POST", `/api/users/${id}/reset-password`, { password });
      mesaj("ugur", "Parol sıfırlandı. İstifadəçinin əvvəlki aktiv sessiyaları server tərəsinə wechsel olacaq (yeni giriş tələb olunur).");
      closeModal("modal-reset");
    });
  });

  // Deaktiv / Aktiv təsdiq
  document.getElementById("btn-confirm-ok").addEventListener("click", async () => {
    const id = Number(document.getElementById("cf-user-id").value);
    const action = document.getElementById("cf-action").value;
    try {
      if (action === "deactivate") {
        await api("POST", `/api/users/${id}/deactivate`, { csrf_token: "" });
        mesaj("ugur", "Hesab deaktivləşdirildi.");
      } else {
        await api("POST", `/api/users/${id}/activate`, { csrf_token: "" });
        mesaj("ugur", "Hesab aktivləşdirildi.");
      }
      closeModal("modal-confirm");
      loadUsers();
    } catch (x) {
      xetaGoster(x);
    }
  });

  // Yeni istifadəçi düyməsi
  document.getElementById("btn-yeni").addEventListener("click", (e) => {
    e.preventDefault();
    openCreate();
  });

  /* ---------- 6. Başlanğıc ---------- */

  document.getElementById("btn-create-cancel").addEventListener("click", () => closeModal("modal-create"));
  document.getElementById("btn-edit-cancel").addEventListener("click", () => closeModal("modal-edit"));
  document.getElementById("btn-reset-cancel").addEventListener("click", () => closeModal("modal-reset"));
  document.getElementById("btn-confirm-cancel").addEventListener("click", () => closeModal("modal-confirm"));

  window.users = { togglePw: (inpId, btnId) => {
    const inp = document.getElementById(inpId);
    const btn = document.getElementById(btnId);
    if (inp.type === "password") { inp.type = "text"; btn.textContent = "Gizlət"; }
    else { inp.type = "password"; btn.textContent = "Göster"; }
  }};

  loadOptions();
  loadUsers();
  bindFilters();
})();

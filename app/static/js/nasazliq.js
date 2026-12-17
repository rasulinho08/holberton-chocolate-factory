/* E4 · Nasazlıq ekranları (T5)
 *
 * Hər əməliyyat T4-ün E4 API-si ilədir (app/faults.py, docs/openapi/e4.yaml); bu fayl bazaya toxunmur.
 * Ekranı templates/nasazliq/ekran.html-dəki #nasazliq-melumat seçir (nasazliq.py doldurur):
 *   siyahi  EK05    rola görə sekmələr, filtrlər; sıra: dayanma → kritiklik → açılma vaxtı, bağlananlar sonda
 *   yeni    EK06-A  qurğu → komponent (və ya “Bilmirəm”) → növ → təsvir → “Xətt dayanıb?” → Göndər
 *   kart    EK06-B  status xətti; texnik: Qəbul et, İşə başla, Bağla; növbə rəisi: Ötür, komponenti müəyyənləşdir;
 *                   F1: “Oxşar keçmiş nasazlıqlar” (GET /api/faults/<id>/similar, app/f1.py + ai/oxsar.py)
 * API, DOM və vaxt köməkçiləri static/js/ortaq.js-dədir. DOM yalnız element və mətn düyünləri ilə qurulur.
 */
(function () {
  "use strict";

  const kok = document.getElementById("nasazliq");
  const melumatEl = document.getElementById("nasazliq-melumat");
  if (!kok || !melumatEl || !window.Zavod) return;

  const M = JSON.parse(melumatEl.textContent);
  const ROL = M.rol;
  const MEN = M.istifadeci_id;
  const Z = window.Zavod;
  const { el, chip, k, mut, fv, saat, gun, isoGun, indi, vaxtMs, deqiqe, qisaAd } = Z;
  const api = Z.apiYarat("/api/faults/csrf", M.login_url);
  const { mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(kok, document.getElementById("nasazliq-meta"));
  const S = M.struktur;

  /* ---------- 1. Adlar ---------- */

  const TEXNIKLER = ["ELEKTRIK", "AVTOMAT", "MEXANIK"];
  const TEXNIKDIR = TEXNIKLER.includes(ROL);
  const STATUS = { open: ["Açıq", "c-o"], accepted: ["Qəbul edildi", "c-b"], in_progress: ["İcrada", "c-b"], closed: ["Bağlandı", "c-g"] };
  const ADDIMLAR = ["open", "accepted", "in_progress", "closed"];
  const KIME = { ELEKTRIK: "Elektrik", AVTOMAT: "Avtomatika", MEXANIK: "Mexanik" };
  const KIMEYE = { ELEKTRIK: "elektrikə", AVTOMAT: "avtomatika mühəndisinə", MEXANIK: "mexanikə" };
  const KRITIK_SIRA = { A: 0, B: 1, C: 2 };

  const statusChip = (s) => { const [ad, sinif] = STATUS[s] || [s || "—", "c-g"]; return chip(ad, sinif); };
  const qurgu = (tag) => S.qurgular[tag] || ["", "", ""]; // [ad, zona, kritiklik]
  const komponent = (tag) => S.komponentler[tag] || ["", ""]; // [ad, kateqoriya]
  const zonaAdi = (kod) => S.zonalar[kod] || "";
  const kartUrl = (id) => "/nasazliq/" + id;
  const qisaKod = (tag) => String(tag || "").split("-").pop(); // Z05-KON-01-GB01 → GB01
  const kicik = (s) => String(s || "").toLocaleLowerCase("az");
  const qurgusuOlanZonalar = () => Object.keys(S.zonalar).filter((z) => Object.values(S.qurgular).some((q) => q[1] === z));

  function vaxtYaz(v) {
    return isoGun(v) === isoGun(indi()) ? saat(v) : `${gun(v)} ${saat(v)}`;
  }

  function kecid(url, metn) {
    return url ? el("a", { href: url }, metn) : metn;
  }

  const strukturUrl = (ad, tag) => (M.struktur_url ? `${M.struktur_url}?${ad}=${encodeURIComponent(tag)}` : null);

  /* ---------- 2. Dayanma ---------- */

  /** Dayanma dəqiqəsi: açıq nasazlıqda açılmadan indiyə qədər, bağlıda texnikin yazdığı. Dayanma yoxdursa null. */
  function dayanmaDeq(f) {
    if (!f.has_downtime) return null;
    if (f.status === "closed") return f.downtime_minutes == null ? 0 : f.downtime_minutes;
    return deqiqe(f.opened_at, indi());
  }

  function dayanmaNisani(f) {
    const d = dayanmaDeq(f);
    if (d == null) return null;
    if (f.status === "closed") return chip(`Dayanma · ${d} dəq`, "c-r");
    return el("span", { class: "chip c-r", "data-acilma": f.opened_at }, `Dayanma · ${d} dəq`);
  }

  // Açıq dayanmanın dəqiqəsi səhifə açıq qaldıqca artır
  setInterval(() => {
    for (const e of document.querySelectorAll("[data-acilma]")) {
      e.textContent = `Dayanma · ${deqiqe(e.dataset.acilma, indi())} dəq`;
    }
  }, 30000);

  /* ---------- 3. EK05 · Siyahı ---------- */

  function sekmeler() {
    if (TEXNIKDIR) {
      return [
        { ad: "Mənim işlərim", sorgu: { assigned_to_me: "true", status: "accepted,in_progress" } },
        { ad: "Mənə ötürülən", sorgu: { status: "open", target_role: ROL }, suzgec: (f) => !f.assigned_to || f.assigned_to.id === MEN },
        { ad: "Hamısı", sorgu: {} },
      ];
    }
    if (ROL === "OPER") {
      const postQurgulari = new Set(M.postlar.flatMap((p) => p.qurgular));
      const tablar = [{ ad: "Bildirdiklərim", sorgu: { reported_by_me: "true" } }];
      if (postQurgulari.size) tablar.push({ ad: "Postumda", sorgu: {}, suzgec: (f) => postQurgulari.has(f.equipment_tag) });
      return tablar;
    }
    if (ROL === "LABORANT") return [{ ad: "Bildirdiklərim", sorgu: { reported_by_me: "true" } }];
    return [
      { ad: "Açıq", sorgu: { status: "open,accepted,in_progress" } },
      { ad: "Hamısı", sorgu: {} },
    ];
  }

  /** Sıra (B5, EK05): açıq olanlarda əvvəl dayanma, sonra qurğunun kritikliyi (A → C), sonra köhnədən yeniyə; bağlananlar sonda. */
  function sirala(siyahi) {
    const aktiv = siyahi.filter((f) => f.status !== "closed");
    const bagli = siyahi.filter((f) => f.status === "closed");
    aktiv.sort((a, b) =>
      (b.has_downtime ? 1 : 0) - (a.has_downtime ? 1 : 0) ||
      (KRITIK_SIRA[qurgu(a.equipment_tag)[2]] ?? 9) - (KRITIK_SIRA[qurgu(b.equipment_tag)[2]] ?? 9) ||
      (vaxtMs(a.opened_at) || 0) - (vaxtMs(b.opened_at) || 0));
    bagli.sort((a, b) => (vaxtMs(b.closed_at) || 0) - (vaxtMs(a.closed_at) || 0));
    return aktiv.concat(bagli);
  }

  async function siyahiEkrani() {
    meta(mut(`${gun(indi())} · ${saat(indi())}`),
      ROL === "OPER" && M.postlar.length ? mut("Postunuz: " + M.postlar.map((p) => p.kod).join(", ")) : null);
    const tablar = sekmeler();
    const cavablar = await Promise.all(tablar.map((t) =>
      api("GET", "/api/faults?" + new URLSearchParams(Object.assign({ limit: "200" }, t.sorgu)).toString())));
    tablar.forEach((t, i) => {
      t.siyahi = cavablar[i].faults.filter(t.suzgec || (() => true));
      t.kesilib = cavablar[i].total > cavablar[i].faults.length;
    });
    // Texnik: “Mənim işlərim” boşdursa, ötürülən işlər açılır
    let aktiv = TEXNIKDIR && !tablar[0].siyahi.length && tablar[1].siyahi.length ? tablar[1] : tablar[0];
    const s = { status: "", zona: "", kime: "", kritiklik: "", tarix: "", novbe: "", axtar: "" };

    const tabYeri = el("div", { class: "nz-tablar", role: "tablist", "aria-label": "Siyahılar" });
    const cedvelYeri = el("div");
    const alt = el("div", { class: "nz-alt-setir" });

    function tablariQur() {
      tabYeri.replaceChildren(...tablar.map((t) => el("button", {
        type: "button", role: "tab", class: "tab" + (t === aktiv ? " on" : ""), "aria-selected": String(t === aktiv),
        onclick: () => { aktiv = t; tablariQur(); cedvel(); },
      }, `${t.ad} (${t.siyahi.length})`)));
    }

    function secim(etiket, acar, secimler) {
      const sel = el("select", { class: "sel", "aria-label": etiket }, secimler.map(([d, ad]) => el("option", { value: d }, ad)));
      sel.addEventListener("change", () => { s[acar] = sel.value; cedvel(); });
      return sel;
    }
    const axtar = el("input", { class: "inp nz-axtar", type: "search", "aria-label": "Axtarış", placeholder: "Tag, № və ya təsvir ilə axtar" });
    axtar.addEventListener("input", () => { s.axtar = kicik(axtar.value.trim()); cedvel(); });
    const suzgecler = el("div", { class: "nz-suzgec" },
      axtar,
      secim("Status", "status", [["", "Status: hamısı"], ...Object.entries(STATUS).map(([d, [ad]]) => [d, ad])]),
      secim("Zona", "zona", [["", "Zona: hamısı"], ...qurgusuOlanZonalar().map((z) => [z, `${z} ${zonaAdi(z)}`])]),
      secim("Kimə", "kime", [["", "Kimə: hamısı"], ...TEXNIKLER.map((r) => [r, KIME[r]])]),
      secim("Kritiklik", "kritiklik", [["", "Kritiklik: hamısı"], ["A", "A"], ["B", "B"], ["C", "C"]]),
      secim("Tarix", "tarix", [["", "Tarix: hamısı"], ["gun", "Bu gün"], ["hefte", "Son 7 gün"], ["ay", "Son 30 gün"]]),
      M.novbe ? secim("Növbə", "novbe", [["", "Növbə: hamısı"], ["cari", `Cari növbə (Briqada ${M.novbe.briqada})`]]) : null);

    function uygundur(f) {
      if (s.status && f.status !== s.status) return false;
      if (s.zona && f.zone_code !== s.zona) return false;
      if (s.kime && f.target_role !== s.kime) return false;
      if (s.kritiklik && qurgu(f.equipment_tag)[2] !== s.kritiklik) return false;
      const yas = vaxtMs(indi()) - vaxtMs(f.opened_at);
      if (s.tarix === "gun" && isoGun(f.opened_at) !== isoGun(indi())) return false;
      if (s.tarix === "hefte" && yas > 7 * 864e5) return false;
      if (s.tarix === "ay" && yas > 30 * 864e5) return false;
      if (s.novbe === "cari" && vaxtMs(f.opened_at) < vaxtMs(M.novbe.baslama)) return false;
      if (s.axtar) {
        const metn = kicik([f.id, "#" + f.id, f.equipment_tag, f.component_tag, qurgu(f.equipment_tag)[0],
          komponent(f.component_tag)[0], f.fault_type_name, f.description].join(" "));
        if (!metn.includes(s.axtar)) return false;
      }
      return true;
    }

    function setir(f) {
      const [qAd, , kr] = qurgu(f.equipment_tag);
      const sinif = f.status === "closed" ? "nz-bagli" : f.has_downtime ? "nz-dayanan" : null;
      const tr = el("tr", { class: sinif },
        el("td", null, el("a", { class: "nz-no", href: kartUrl(f.id) }, "#" + f.id)),
        el("td", null, `${f.equipment_tag} ${qAd}`, kr ? [el("br"), chip(kr, "c-k")] : null),
        el("td", null, f.component_tag ? komponent(f.component_tag)[0] || f.component_tag : chip("bilinmir", "c-g")),
        el("td", null, f.fault_type_name || f.fault_code),
        el("td", null, KIME[f.target_role] || "—"),
        el("td", null, statusChip(f.status)),
        el("td", null, f.status === "closed" ? (f.has_downtime ? `${dayanmaDeq(f)} dəq` : "—") : dayanmaNisani(f) || "—"),
        el("td", null, vaxtYaz(f.opened_at), el("br"), mut(qisaAd(f.opened_by && f.opened_by.name), "sm")),
        el("td", null, f.assigned_to ? qisaAd(f.assigned_to.name) : "—"));
      tr.addEventListener("click", (e) => { if (!e.target.closest("a")) location.assign(kartUrl(f.id)); });
      return tr;
    }

    function cedvel() {
      const siyahi = sirala(aktiv.siyahi.filter(uygundur));
      const dayanan = siyahi.filter((f) => f.status !== "closed" && f.has_downtime).length;
      cedvelYeri.replaceChildren(siyahi.length
        ? el("div", { class: "card nz-cedvel cedvel-qutu" }, el("table", { class: "t" },
          el("thead", null, el("tr", null,
            ["№", "Qurğu", "Komponent", "Növ", "Kimə", "Status", "Dayanma", "Açılıb", "Texnik"].map((t) => el("th", { scope: "col" }, t)))),
          el("tbody", null, siyahi.map(setir))))
        : bosKart(aktiv.siyahi.length ? "Filtrə uyğun nasazlıq yoxdur" : "Bu siyahıda nasazlıq yoxdur", ""));
      alt.replaceChildren(
        mut(`${siyahi.length} nasazlıq` + (dayanan ? ` · ${dayanan} dayanma davam edir` : "") +
          (aktiv.kesilib ? " · ən son 200 göstərilir" : "")),
        mut("Sıra: dayanma → kritiklik → açılma vaxtı; bağlananlar sonda"));
    }

    tablariQur();
    goster(tabYeri, suzgecler, cedvelYeri, alt);
    cedvel();
  }

  /* ---------- 4. EK06-A · Nasazlıq bildir ---------- */

  async function yeniEkrani() {
    const ilkin = M.ilkin || {};
    let cek = M.cek;
    if (cek && cek.novbe_bagli) cek = null; // bağlı növbənin bəndinə nasazlıq bağlanmır (E4)
    if (cek && cek.nasazliq_id) {
      meta();
      return goster(bosKart(`Bu bəndə artıq nasazlıq açılıb: №${cek.nasazliq_id}`, `${cek.post.kod} · ${cek.sira}. ${cek.bend}`,
        el("p", { class: "setir" }, el("a", { class: "btn p", href: kartUrl(cek.nasazliq_id) }, "Nasazlıq kartına keç"),
          el("a", { class: "btn", href: "/nasazliq/yeni" }, "Ayrıca nasazlıq bildir"))));
    }
    if (ilkin.qebul) mesaj("ugur", `${ilkin.qebul} qəbul edildi. İndi “Nasazlıq açıram” dediyiniz bəndə nasazlığı bildirin.`);

    const s = {
      zona: ilkin.zona || "",
      qurgu: ilkin.qurgu || "",
      komponent: ilkin.komponent, // undefined: seçilməyib · null: “Bilmirəm” · tag
      nov: ilkin.nov || "",
      dayanma: typeof ilkin.dayanma === "boolean" ? ilkin.dayanma : null,
    };
    if (ilkin.ai) mesaj("ugur", "✦ AI formu sizin üçün doldurdu. Yoxlayın, lazım olsa düzəldin və “Göndər”-ə basın.");
    // Operatorun postunun zonası əvvəlcədən seçilir (EK06-A)
    const zonalar = qurgusuOlanZonalar();
    if (!s.zona && !cek && ROL === "OPER" && M.postlar.length) {
      s.zona = M.postlar[0].zonalar.find((z) => zonalar.includes(z)) || "";
    }
    const postdan = Boolean(s.zona && !ilkin.zona && !cek);

    const [secimler, novlerCavab] = await Promise.all([api("GET", "/api/faults/options"), api("GET", "/api/faults/types")]);
    const NOVLER = novlerCavab.fault_types;
    const zonaSiyahisi = secimler.zones.filter((z) => zonalar.includes(z.code));
    const yaddas = { qurgular: {}, komponentler: {} };

    async function qurgular(zona) {
      if (!yaddas.qurgular[zona]) {
        yaddas.qurgular[zona] = (await api("GET", "/api/faults/options?" + new URLSearchParams({ zone_code: zona }))).equipment;
      }
      return yaddas.qurgular[zona];
    }

    async function komponentler(tag) {
      if (!yaddas.komponentler[tag]) {
        yaddas.komponentler[tag] = (await api("GET", "/api/faults/options?" + new URLSearchParams({ equipment_tag: tag }))).components;
      }
      return yaddas.komponentler[tag];
    }

    /** Çeklist bəndindən açılırsa yalnız həmin postun qurğuları (E4 başqasını qəbul etmir). */
    async function secilenQurgular() {
      if (!cek) return s.zona ? qurgular(s.zona) : [];
      const hamisi = [];
      for (const z of cek.post.zonalar.filter((x) => zonalar.includes(x))) hamisi.push(...await qurgular(z));
      return hamisi.filter((q) => cek.post.qurgular.includes(q.tag));
    }

    const kritikSira = (siyahi) => siyahi.slice().sort((a, b) =>
      (KRITIK_SIRA[a.criticality] ?? 9) - (KRITIK_SIRA[b.criticality] ?? 9) || a.tag.localeCompare(b.tag));

    const tesvir = el("textarea", { class: "inp", id: "nz-tesvir", rows: "3", maxlength: "1000",
      placeholder: "məs. konş işləyəndə reduktordan güclü səs gəlir, korpus titrəyir" });
    tesvir.value = ilkin.qeyd || (cek && cek.qeyd) || "";
    const sebeb = el("span", { class: "sm nz-sebeb" });
    const gonder = el("button", { type: "button", class: "btn p lg" }, "Göndər");
    const kime = el("p", { class: "mut nz-kime" });
    const forma = el("div", { class: "nz-forma sutun" });
    const sag = el("aside", { class: "nz-sag sutun" });
    const dayanmaDuymeleri = [[true, "Hə"], [false, "Yox"]].map(([d, ad]) =>
      el("button", { type: "button", class: "yn", "aria-pressed": "false", onclick: () => { s.dayanma = d; yoxla(); } }, ad));
    tesvir.addEventListener("input", yoxla);

    function tile(secili, acar, onclick, ...metn) {
      return el("button", { type: "button", class: "tile" + (secili ? " on" : ""), "aria-pressed": String(secili), "data-acar": acar, onclick }, metn);
    }

    function basliqMeta() {
      if (cek) {
        meta(mut(`Post: ${cek.post.kod} ${cek.post.ad.replace(/\s+postu$/i, "")} · çeklist bəndindən`));
      } else if (s.zona) {
        meta(el("span", { class: "mut" }, "Zona: ", el("b", { class: "nz-qara" }, `${s.zona} ${zonaAdi(s.zona)}`),
          postdan ? " (postunuzdan)" : "", " · ",
          el("button", { type: "button", class: "nz-link", onclick: () => { s.zona = ""; s.qurgu = ""; s.komponent = undefined; s.nov = ""; yenile("zona"); } }, "Dəyiş")));
      } else {
        meta();
      }
    }

    const yenile = (fokus) => qur(fokus).catch(xetaGoster);

    async function qur(fokus) {
      basliqMeta();
      const bolmeler = [];
      if (cek) {
        bolmeler.push(el("div", { class: "nz-cek" }, k("Çeklist bəndi"),
          el("span", null, el("b", null, cek.post.kod), ` · ${cek.sira}. ${cek.bend}`),
          cek.qeyd ? mut(`“${cek.qeyd}” — ${cek.muellif}`, "sm") : null));
      }
      if (!cek && !s.zona) {
        bolmeler.push(el("div", { class: "sutun nz-bolme" }, el("h2", { class: "k" }, "Zona"),
          el("div", { class: "nz-izgara-4" }, zonaSiyahisi.map((z) => tile(false, "zona-" + z.code,
            () => { s.zona = z.code; yenile("qurgu"); }, el("span", null, z.code), el("span", { class: "nz-alt" }, z.name))))));
      } else {
        const qlar = kritikSira(await secilenQurgular());
        bolmeler.push(el("div", { class: "sutun nz-bolme" }, el("h2", { class: "k" }, "1 · Qurğu"),
          el("div", { class: "nz-izgara-3" },
            qlar.map((q) => tile(q.tag === s.qurgu, "qurgu", () => {
              if (s.qurgu !== q.tag) { s.qurgu = q.tag; s.komponent = undefined; s.nov = ""; }
              yenile("komponent");
            }, el("span", null, q.tag), el("span", { class: "nz-alt" }, `${q.name} · ${q.criticality === "A" ? "kritiklik A" : q.criticality}`))),
            cek ? null : tile(false, "zona", () => { s.zona = ""; s.qurgu = ""; s.komponent = undefined; s.nov = ""; yenile("zona"); },
              el("span", null, "Başqa zona"), el("span", { class: "nz-alt" }, "siyahıdan seç")))));
      }
      if (s.qurgu) {
        const klar = await komponentler(s.qurgu);
        bolmeler.push(el("div", { class: "sutun nz-bolme" }, el("h2", { class: "k" }, "2 · Komponent"),
          el("div", { class: "nz-izgara-4" },
            klar.map((c) => tile(c.tag === s.komponent, "komponent", () => {
              if (s.komponent !== c.tag) { s.komponent = c.tag; s.nov = ""; }
              yenile("nov");
            }, el("span", null, c.name), el("span", { class: "nz-alt" }, qisaKod(c.tag)))),
            el("button", { type: "button", class: "tile nz-bilmirem" + (s.komponent === null ? " on" : ""),
              "aria-pressed": String(s.komponent === null), "data-acar": "komponent",
              onclick: () => { if (s.komponent !== null) { s.komponent = null; s.nov = ""; } yenile("nov"); } },
            el("span", null, "Bilmirəm"), el("span", { class: "nz-alt" }, "növbə rəisi müəyyən edəcək")))));
        if (s.komponent !== undefined) {
          const kateqoriyalar = s.komponent ? [komponent(s.komponent)[1] || klar.find((c) => c.tag === s.komponent).category]
            : [...new Set(klar.map((c) => c.category))];
          const basliq = s.komponent ? `3 · Nasazlıq növü (${kicik(komponent(s.komponent)[0] || kateqoriyalar[0])} üçün kataloq)` : "3 · Nasazlıq növü (qurğunun kataloqu)";
          bolmeler.push(el("div", { class: "sutun nz-bolme" }, el("h2", { class: "k" }, basliq),
            kateqoriyalar.map((kat) => [
              s.komponent ? null : el("h3", { class: "nz-kat" }, kat),
              el("div", { class: "nz-izgara-4" }, NOVLER.filter((n) => n.category === kat).map((n) =>
                el("button", { type: "button", class: "tile nz-nov" + (n.code === s.nov ? " on" : ""), "aria-pressed": String(n.code === s.nov),
                  "data-acar": "nov", title: n.symptom || null, onclick: () => { s.nov = n.code; yenile("nov"); } }, n.name))),
            ])));
        }
      }
      bolmeler.push(el("div", { class: "sutun nz-bolme" }, el("label", { class: "k", for: "nz-tesvir" }, "4 · Təsvir"), tesvir));
      bolmeler.push(el("div", { class: "nz-gonder" },
        el("span", { class: "k" }, "5 · Xətt dayanıb?"), dayanmaDuymeleri, el("span", { class: "nz-bosluq" }),
        el("a", { class: "btn lg", href: cek && M.novbe_url ? `${M.novbe_url}/${cek.post.kod}` : "/nasazliq" }, "Ləğv et"), gonder));
      bolmeler.push(sebeb, kime);
      forma.replaceChildren(...bolmeler.flat(Infinity).filter(Boolean));
      yoxla();
      tarixceYukle();
      if (fokus) {
        const hedef = forma.querySelector(`[data-acar="${fokus}"][aria-pressed="true"]`) || forma.querySelector(`[data-acar^="${fokus}"]`);
        if (hedef) hedef.focus({ preventScroll: true });
      }
    }

    function yoxla() {
      for (const d of dayanmaDuymeleri) d.setAttribute("aria-pressed", String((d.textContent === "Hə") === s.dayanma && s.dayanma !== null));
      const nov = NOVLER.find((n) => n.code === s.nov);
      kime.replaceChildren(...(nov ? ["Kimə gedəcək: ", el("b", { class: "nz-qara" }, KIME[nov.target_role] || nov.target_role),
        " — nasazlıq növünə görə avtomatik."] : []));
      let neden = "";
      if (!s.qurgu) neden = "Qurğunu seçin";
      else if (s.komponent === undefined) neden = "Komponenti seçin (bilmirsinizsə “Bilmirəm”)";
      else if (!s.nov) neden = "Nasazlıq növünü seçin";
      else if (!tesvir.value.trim()) neden = "Nə baş verdiyini qısa yazın";
      else if (s.dayanma === null) neden = "Xətt dayanıbmı? “Hə” və ya “Yox” seçin";
      sebeb.textContent = neden;
      gonder.disabled = Boolean(neden);
    }

    let sonTarixce = "";
    async function tarixceYukle() {
      if (!s.qurgu || s.qurgu === sonTarixce) {
        if (!s.qurgu) sag.replaceChildren();
        return;
      }
      sonTarixce = s.qurgu;
      const tag = s.qurgu;
      try {
        const d = await api("GET", "/api/faults?" + new URLSearchParams({ equipment_tag: tag, limit: "5" }));
        if (tag !== s.qurgu) return;
        sag.replaceChildren(tarixceKarti(`${tag} · son nasazlıqlar`, d.faults, null), aiIpucu());
      } catch (x) {
        sag.replaceChildren(aiIpucu());
      }
    }

    gonder.addEventListener("click", () => isle(gonder, async () => {
      const q = qurgu(s.qurgu);
      const body = {
        zone_code: q[1] || s.zona,
        equipment_tag: s.qurgu,
        component_tag: s.komponent || null,
        fault_code: s.nov,
        description: tesvir.value.trim(),
        has_downtime: s.dayanma,
      };
      if (cek) body.shift_check_id = cek.id;
      const d = await api("POST", "/api/faults", body);
      location.assign(kartUrl(d.fault.id) + "?yeni=1");
    }));

    goster(el("div", { class: "nz-iki" }, forma, sag));
    await qur();
  }

  /* ---------- 5. EK06-B · Nasazlıq kartı ---------- */

  function tarixceKarti(basliq, siyahi, istisna) {
    const diger = siyahi.filter((f) => f.id !== istisna);
    return el("section", { class: "card sutun nz-tarixce" }, el("h2", null, basliq),
      diger.length
        ? diger.map((f) => el("a", { class: "nz-tarixce-setir", href: kartUrl(f.id) },
          el("b", null, "#" + f.id), " · ", gun(f.opened_at), " · ",
          [komponent(f.component_tag)[0] || "komponent bilinmir", f.fault_type_name].filter(Boolean).join(", "), " · ",
          f.status === "closed" ? (f.has_downtime ? `${f.downtime_minutes || 0} dəq` : "dayanma yox") : STATUS[f.status][0],
          f.status === "closed" && f.work_performed ? el("span", { class: "mut sm nz-hell" }, "Həll: " + f.work_performed) : null))
        : mut("Başqa nasazlıq yoxdur."));
  }

  function addimlar(f) {
    const indiki = ADDIMLAR.indexOf(f.status);
    const texnik = f.assigned_to ? qisaAd(f.assigned_to.name) : "";
    const alt = [
      `${vaxtYaz(f.opened_at)} · ${qisaAd(f.opened_by && f.opened_by.name)}`,
      indiki >= 1 ? texnik : f.assigned_to ? `təyin edilib: ${texnik}` : `${KIME[f.target_role] || "texnik"} gözlənilir`,
      indiki >= 2 ? texnik : "—",
      f.closed_at ? `${vaxtYaz(f.closed_at)} · ${texnik}` : "—",
    ];
    return el("ol", { class: "nz-addimlar", "aria-label": "Status" }, ADDIMLAR.map((a, i) => el("li", { class: "st", "aria-current": i === indiki ? "step" : null },
      el("span", { class: "dot " + (i < indiki || f.status === "closed" ? "bitib" : i === indiki ? "indi" : "gelir") }, String(i + 1)),
      el("span", { class: "fv" }, el("b", null, STATUS[a][0]), mut(alt[i])))));
  }

  function melumatKarti(f) {
    const [qAd] = qurgu(f.equipment_tag);
    return el("section", { class: "card sutun" }, el("h2", null, "Məlumat"),
      el("div", { class: "nz-melumat" },
        fv("Zona", `${f.zone_code} ${zonaAdi(f.zone_code)}`),
        fv("Qurğu", kecid(strukturUrl("qurgu", f.equipment_tag), `${f.equipment_tag} ${qAd}`)),
        fv("Komponent", f.component_tag
          ? kecid(strukturUrl("komponent", f.component_tag), `${f.component_tag} ${komponent(f.component_tag)[0]}`)
          : "Bilinmir — növbə rəisi müəyyən edəcək"),
        fv("Növ → kimə", `${f.fault_type_name || f.fault_code} → ${KIME[f.target_role] || "—"}`),
        fv("Açan", `${qisaAd(f.opened_by && f.opened_by.name)} · ${vaxtYaz(f.opened_at)}`),
        fv("Texnik", f.assigned_to ? qisaAd(f.assigned_to.name) : "—")),
      fv("Təsvir", el("span", { class: "nz-metn" }, f.description)),
      f.status === "closed"
        ? [fv("Səbəb", el("span", { class: "nz-metn" }, f.cause || "—")),
          fv("Görülən iş", el("span", { class: "nz-metn" }, f.work_performed || "—")),
          fv("Dayanma", f.has_downtime ? `${f.downtime_minutes || 0} dəq` : "xətt dayanmayıb")]
        : null);
  }

  function menimdir(f) {
    return Boolean(f.assigned_to && f.assigned_to.id === MEN);
  }

  async function kartEkrani() {
    const geri = el("p", null, el("a", { href: "/nasazliq" }, "← Nasazlıqlar"));
    let f;
    try {
      f = (await api("GET", "/api/faults/" + Number(M.fault_id))).fault;
    } catch (x) {
      if (x.status !== 403 && x.status !== 404) throw x;
      meta();
      return goster(geri, bosKart(x.message, ""));
    }
    const params = new URLSearchParams(location.search);
    if (params.has("yeni")) {
      mesaj("ugur", `Nasazlıq №${f.id} açıldı və ${KIMEYE[f.target_role] || "texnikə"} ötürüldü.`);
      history.replaceState(null, "", location.pathname);
    }
    const [qAd, , kr] = qurgu(f.equipment_tag);
    const basliq = `#${f.id} · ${f.equipment_tag} ${qAd}` + (f.component_tag ? ` — ${kicik(komponent(f.component_tag)[0])}` : "");
    document.getElementById("nasazliq-basliq").textContent = basliq;
    document.title = `Nasazlıq №${f.id} · Şokolad zavodu`;
    meta(statusChip(f.status), kr ? chip(`Kritiklik ${kr}`, "c-k") : null, dayanmaNisani(f),
      mut(`${gun(indi())} · ${saat(indi())}`, "nz-saat"));

    const reis = ROL === "NOV_REIS" && f.status === "open";
    const [tarixce, novler] = await Promise.all([
      api("GET", "/api/faults?" + new URLSearchParams({ equipment_tag: f.equipment_tag, limit: "8" })).catch(() => ({ faults: [] })),
      reis ? api("GET", "/api/faults/types").then((d) => d.fault_types) : null,
    ]);
    const emeliyyat = await emeliyyatKartlari(f, novler);
    goster(geri, addimlar(f), el("div", { class: "nz-iki" },
      el("div", { class: "nz-sol-kart sutun" }, melumatKarti(f), ehtiyatKarti(f), aiKarti(f)),
      el("div", { class: "nz-sag sutun" }, emeliyyat, tarixceKarti("Bu qurğunun tarixçəsi", tarixce.faults, f.id))));
  }

  /** E6: nasazlığa götürülmüş ehtiyat hissələr (anbarı oxuya bilənlərə) və icradakı işin texnikinə
   *  “+ Ehtiyat hissə götür” (EK08, /anbar/hereket). Hissə yoxdursa və götürmək olmursa, kart görünmür. */
  function ehtiyatKarti(f) {
    const goture = Boolean(M.ehtiyat_url && f.status === "in_progress" && menimdir(f));
    if (!M.anbar_oxu && !goture) return null;
    const siyahi = el("div", { class: "sutun nz-ehtiyat-siyahi" }, M.anbar_oxu ? mut("Yüklənir…") : null);
    const kart = el("section", { class: "card sutun nz-ehtiyat" },
      el("div", { class: "nz-arali" }, el("h2", null, "İşlədilən ehtiyat hissələr"),
        goture ? el("a", { class: "btn", href: `${M.ehtiyat_url}?nasazliq=${f.id}` }, "+ Ehtiyat hissə götür") : null),
      siyahi);
    if (M.anbar_oxu) {
      api("GET", "/api/stock/moves?" + new URLSearchParams({ fault_id: f.id, type: "issue", limit: "50" })).then((d) => {
        if (!d.moves.length && !goture) return kart.remove();
        siyahi.replaceChildren(...(d.moves.length ? d.moves.map(ehtiyatSetri) : [mut("Hələ hissə götürülməyib.")]));
      }).catch(() => siyahi.replaceChildren(mut("Hissələri yükləmək alınmadı.")));
    }
    return kart;
  }

  function ehtiyatSetri(m) {
    const p = m.part;
    const sinif = p.state === "below_min" ? "c-r" : p.state === "at_min" ? "c-o" : "c-g";
    return el("div", { class: "nz-ehtiyat-setir" },
      el("span", null, el("b", null, p.code), ` ${p.name} · ${-m.quantity} ${p.unit} · ${gun(m.time)} ${saat(m.time)} · ${qisaAd(m.user && m.user.name)}`),
      p.balance == null ? null : chip(`Anbarda ${p.balance} qaldı, min ${p.min}`, sinif));
  }

  async function emeliyyatKartlari(f, novler) {
    const yenidenYukle = async (metn) => {
      mesaj("ugur", metn);
      await kartEkrani();
    };
    if (TEXNIKDIR) {
      if (f.status === "open" && f.target_role === ROL && (!f.assigned_to || menimdir(f))) {
        const d = el("button", { type: "button", class: "btn p lg" }, "Qəbul et");
        d.addEventListener("click", () => isle(d, async () => {
          await api("POST", `/api/faults/${f.id}/accept`, {});
          await yenidenYukle(`Nasazlıq №${f.id} qəbul edildi. O, başqa texniklərin siyahısından çıxdı.`);
        }));
        return el("section", { class: "card sutun nz-emeliyyat" }, el("h2", null, "Bu iş sizin ixtisasınızdadır"),
          el("p", { class: "mut" }, "Qəbul edəndən sonra nasazlıq sizə təyin olunur."), el("div", { class: "setir" }, d));
      }
      if (f.status === "open" && f.target_role === ROL) {
        return el("section", { class: "card" }, el("p", { class: "mut" }, `Növbə rəisi bu işi ${qisaAd(f.assigned_to.name)} adlı texnikə təyin edib.`));
      }
      if (f.status === "accepted" && menimdir(f)) {
        const d = el("button", { type: "button", class: "btn p lg" }, "İşə başla");
        d.addEventListener("click", () => isle(d, async () => {
          await api("POST", `/api/faults/${f.id}/start`, {});
          await yenidenYukle("İşə başladınız. Bitəndə səbəbi, görülən işi və dayanmanı yazıb bağlayın.");
        }));
        return el("section", { class: "card sutun nz-emeliyyat" }, el("h2", null, "İş sizdədir"), el("div", { class: "setir" }, d));
      }
      if (f.status === "in_progress" && menimdir(f)) return baglamaKarti(f, yenidenYukle);
    }
    if (ROL === "NOV_REIS" && f.status === "open" && novler) {
      return [oturmeKarti(f, novler, yenidenYukle), f.component_tag ? null : await komponentKarti(f, yenidenYukle)];
    }
    return null;
  }

  function baglamaKarti(f, yenidenYukle) {
    const sebeb = el("input", { class: "inp", id: "bagla-sebeb", maxlength: "300", placeholder: "məs. reduktor çıxış valının rulmanı aşınıb" });
    const is = el("textarea", { class: "inp", id: "bagla-is", rows: "3", maxlength: "1000",
      placeholder: "məs. rulman dəyişdirildi, yağ səviyyəsi yoxlandı, qurğu sınaqdan keçirildi" });
    const hesablanan = deqiqe(f.opened_at, indi());
    const deq = el("input", { class: "inp nz-deq", id: "bagla-deq", inputmode: "numeric", autocomplete: "off",
      value: f.has_downtime ? String(hesablanan) : "0", disabled: !f.has_downtime });
    const sebebYeri = el("span", { class: "sm nz-sebeb" });
    const bagla = el("button", { type: "button", class: "btn p lg" }, "Bağla");
    const imtina = el("button", { type: "button", class: "btn lg" }, "Ləğv et");

    function yoxla() {
      const n = deq.value.trim();
      let neden = "";
      if (!sebeb.value.trim()) neden = "Səbəbi yazın";
      else if (!is.value.trim()) neden = "Görülən işi yazın";
      else if (f.has_downtime && !/^\d{1,5}$/.test(n)) neden = "Dayanma müddətini dəqiqə ilə yazın";
      sebebYeri.textContent = neden;
      bagla.disabled = Boolean(neden);
    }
    for (const x of [sebeb, is, deq]) x.addEventListener("input", yoxla);
    imtina.addEventListener("click", () => {
      sebeb.value = "";
      is.value = "";
      deq.value = f.has_downtime ? String(hesablanan) : "0";
      yoxla();
    });
    bagla.addEventListener("click", () => isle(bagla, async () => {
      await api("POST", `/api/faults/${f.id}/close`, {
        cause: sebeb.value.trim(),
        work_performed: is.value.trim(),
        downtime_minutes: f.has_downtime ? Number(deq.value.trim()) : 0,
      });
      await yenidenYukle(`Nasazlıq №${f.id} bağlandı.`);
    }));
    yoxla();
    return el("section", { class: "card sutun nz-bagla" }, el("h2", null, "İşi bağla"),
      el("div", { class: "sutun nz-sahe" }, el("label", { class: "k", for: "bagla-sebeb" }, "Səbəb *"), sebeb),
      el("div", { class: "sutun nz-sahe" }, el("label", { class: "k", for: "bagla-is" }, "Görülən iş *"), is),
      el("div", { class: "sutun nz-sahe" }, el("label", { class: "k", for: "bagla-deq" }, f.has_downtime ? "Dayanma müddəti, dəq *" : "Dayanma müddəti, dəq"),
        deq, mut(f.has_downtime ? `${saat(f.opened_at)}–${saat(indi())}, avtomatik hesablandı; düzəltmək olar.` : "Xətt dayanmayıb, müddət 0-dır.", "sm")),
      el("div", { class: "setir" }, bagla, imtina), sebebYeri);
  }

  /** Növbə rəisi: açıq nasazlığın növünü və ya texnikini dəyişir (E4 assign; status dəyişmir). */
  function oturmeKarti(f, novler, yenidenYukle) {
    const uygun = f.component_tag ? novler.filter((n) => n.category === f.category) : novler;
    const kateqoriyalar = [...new Set(uygun.map((n) => n.category))];
    const novSec = el("select", { class: "sel", id: "otur-nov" }, kateqoriyalar.map((kat) =>
      el("optgroup", { label: kat }, uygun.filter((n) => n.category === kat).map((n) =>
        el("option", { value: n.code, selected: n.code === f.fault_code }, `${n.name} → ${KIME[n.target_role] || n.target_role}`)))));
    const texSec = el("select", { class: "sel", id: "otur-texnik" });
    const novbeBriqadasi = M.novbe ? M.novbe.briqada : "";

    function texnikler() {
      const rol = (novler.find((n) => n.code === novSec.value) || {}).target_role;
      const siyahi = M.texnikler.filter((t) => t.rol === rol)
        .sort((a, b) => (b.briqada === novbeBriqadasi) - (a.briqada === novbeBriqadasi) || a.briqada.localeCompare(b.briqada));
      const indiki = f.assigned_to && f.assigned_to.role_code === rol ? f.assigned_to.id : null;
      texSec.replaceChildren(el("option", { value: "" }, `Konkret texnik yoxdur (hər ${kicik(KIME[rol] || "texnik")} görür)`),
        ...siyahi.map((t) => el("option", { value: String(t.id), selected: t.id === indiki },
          `${t.ad} · Briqada ${t.briqada}` + (t.briqada === novbeBriqadasi ? " (növbədə)" : ""))));
    }
    novSec.addEventListener("change", texnikler);
    texnikler();

    const otur = el("button", { type: "button", class: "btn p" }, "Ötür");
    otur.addEventListener("click", () => isle(otur, async () => {
      const body = {};
      if (novSec.value !== f.fault_code) body.fault_code = novSec.value;
      const texnik = texSec.value ? Number(texSec.value) : null;
      if (texnik !== (f.assigned_to ? f.assigned_to.id : null)) body.technician_id = texnik;
      if (!Object.keys(body).length) return mesaj("info", "Dəyişiklik yoxdur: növü və ya texniki seçin.");
      const d = await api("POST", `/api/faults/${f.id}/assign`, body);
      const yeni = d.fault;
      await yenidenYukle(`Nasazlıq ötürüldü: ${KIME[yeni.target_role] || ""}` + (yeni.assigned_to ? ` · ${qisaAd(yeni.assigned_to.name)}` : "") + ".");
    }));
    return el("section", { class: "card sutun nz-emeliyyat" }, el("h2", null, "Başqasına ötür"),
      el("div", { class: "sutun nz-sahe" }, el("label", { class: "k", for: "otur-nov" }, "Nasazlıq növü → kimə"), novSec),
      el("div", { class: "sutun nz-sahe" }, el("label", { class: "k", for: "otur-texnik" }, "Texnik"), texSec),
      el("div", { class: "setir" }, otur),
      mut("Status dəyişmir: nasazlıq açıq qalır, seçilən texnik qəbul edir.", "sm"));
  }

  /** Növbə rəisi: “Bilmirəm” deyilən komponenti müəyyənləşdirir (E4: yalnız açıq nasazlıqda, növün kateqoriyasına uyğun). */
  async function komponentKarti(f, yenidenYukle) {
    const d = await api("GET", "/api/faults/options?" + new URLSearchParams({ equipment_tag: f.equipment_tag }));
    const uygun = d.components.filter((c) => c.category === f.category);
    if (!uygun.length) {
      return el("section", { class: "card sutun" }, el("h2", null, "Komponent bilinmir"),
        el("p", { class: "mut" }, `Bu qurğuda “${f.category}” kateqoriyalı komponent yoxdur. Əvvəlcə nasazlığın növünü dəyişin.`));
    }
    const sec = el("select", { class: "sel", id: "komponent-sec" }, uygun.map((c) => el("option", { value: c.tag }, `${c.tag} ${c.name}`)));
    const saxla = el("button", { type: "button", class: "btn p" }, "Saxla");
    saxla.addEventListener("click", () => isle(saxla, async () => {
      await api("PATCH", `/api/faults/${f.id}/component`, { component_tag: sec.value });
      await yenidenYukle("Komponent müəyyənləşdirildi.");
    }));
    return el("section", { class: "card sutun nz-emeliyyat" }, el("h2", null, "Komponenti müəyyənləşdir"),
      el("p", { class: "mut sm" }, `Bildirən komponenti bilməyib. “${f.category}” kateqoriyasından seçin.`),
      el("div", { class: "sutun nz-sahe" }, el("label", { class: "k", for: "komponent-sec" }, "Komponent"), sec),
      el("div", { class: "setir" }, saxla));
  }

  /* ---------- 6. F1 · AI: oxşar keçmiş nasazlıqlar ---------- */

  /** EK06-A: AI forma göndəriləndə işləyir (API nasazlığın id-si ilə axtarır), ona görə burada yalnız qeyd var. */
  const aiIpucu = () => el("p", { class: "mut sm nz-ai-ipucu" },
    "Göndərəndən sonra kartda AI keçmiş bağlı nasazlıqlardan ən oxşar 3-ünü həlli ilə göstərəcək.");

  const aiCavablari = new Map(); // nasazlıq id → Promise: kart əməliyyatdan sonra yenidən çəkiləndə API təkrar çağırılmır

  /** EK06-B: ən oxşar 3 bağlı nasazlıq (oxşarlıq faizi, təsvir, səbəb, həll, dayanma) və mənbə karta keçid. */
  function aiKarti(f) {
    const siyahi = el("div", { class: "nz-ai-siyahi", "aria-live": "polite" }, mut("Oxşar nasazlıqlar axtarılır…"));
    if (!aiCavablari.has(f.id)) aiCavablari.set(f.id, api("GET", `/api/faults/${f.id}/similar`));
    aiCavablari.get(f.id).then((d) => {
      const oxsarlar = d.similar_faults || [];
      siyahi.replaceChildren(...(oxsarlar.length
        ? oxsarlar.map((o) => aiSetir(o, f))
        : [mut("Keçmiş bağlı nasazlıqlar arasında oxşarı tapılmadı.")]));
    }).catch((x) => {
      aiCavablari.delete(f.id);
      siyahi.replaceChildren(mut(x.kod === "AI_DEPENDENCY_MISSING"
        ? "AI işləmir: serverdə scikit-learn quraşdırılmayıb (pip install -r requirements.txt)."
        : "Oxşar nasazlıqları yükləmək alınmadı: " + x.message));
    });
    return el("section", { class: "card sutun nz-ai", "aria-labelledby": "nz-ai-basliq" },
      el("div", { class: "nz-arali" }, el("h2", { id: "nz-ai-basliq" }, "Oxşar keçmiş nasazlıqlar"), chip("AI təklifi", "c-b")),
      siyahi,
      el("p", { class: "mut sm nz-ai-qeyd" }, "AI yalnız təklif edir, qərarı texnik verir."));
  }

  function aiSetir(o, f) {
    const faiz = Math.round((Number(o.similarity) || 0) * 100);
    const zeif = faiz < 15; // 10–14%: təsadüfi üst-üstə düşmə ola bilər (ai/oxsar.py 10%-dən aşağını qaytarmır)
    const dayanma = o.downtime_minutes ? `dayanma ${o.downtime_minutes} dəq` : "dayanma yox";
    return el("a", { class: "nz-ai-setir", href: kartUrl(o.id) },
      el("span", { class: "nz-ai-ust" },
        el("span", null,
          el("b", { class: "nz-ai-no" }, "#" + o.id), ` · ${gun(o.closed_at)} · ${o.equipment_tag} ${qurgu(o.equipment_tag)[0]}`,
          o.category ? ` · ${o.category}` : "",
          o.equipment_tag === f.equipment_tag ? [" ", chip("bu qurğu", "c-k")] : null),
        el("span", { class: "nz-ai-faiz" + (zeif ? " zeif" : ""), title: "Təsvirin və qurğu tipinin mətn oxşarlığı" },
          `${faiz}%`, zeif ? " · zəif" : "")),
      el("span", { class: "nz-ai-sitat" }, `“${o.description}”`),
      o.cause ? el("span", { class: "mut sm" }, "Səbəb: " + o.cause) : null,
      el("span", { class: "nz-ai-hell" }, el("b", null, "Həll: "), o.work_performed || "—", ` · ${dayanma}`));
  }

  /* ---------- 7. Başlanğıc ---------- */

  const EKRANLAR = { siyahi: siyahiEkrani, yeni: yeniEkrani, kart: kartEkrani };
  const ekran = EKRANLAR[M.ekran];
  if (ekran) {
    ekran().catch((x) => {
      goster(el("p", null, el("button", { type: "button", class: "btn", onclick: () => location.reload() }, "Yenidən yüklə")));
      xetaGoster(x);
    });
  }
})();

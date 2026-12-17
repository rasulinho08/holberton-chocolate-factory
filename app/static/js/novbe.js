/* E2 · Növbə ekranları (T5)
 *
 * Bütün məlumat E1-in JSON API-sindəndir (app/shifts.py, docs/openapi/e1.yaml); bu fayl bazaya toxunmur.
 * Ekranı templates/novbe/ekran.html-dəki #novbe-melumat seçir (novbe.py doldurur):
 *   ceklist  EK03-B  operator postunu seçir, çeklistə cavab verir, “Postu qəbul etdim”
 *   panel    EK03-A  növbə rəisi təhvili qəbul edib növbəni açır, postları izləyir, “Baxıldı” yazır
 *   tehvil   EK04    növbə rəisi istehsalı, son məhsulu, dayanmaları və qeydi yazıb “Təhvil ver”
 *   tarixce          növbələrin siyahısı
 *   detal            bir növbənin təhvili
 * DOM yalnız createElement və mətn düyünləri ilə qurulur: istifadəçinin yazdığı mətn HTML kimi işləmir.
 * API, DOM və vaxt köməkçiləri static/js/ortaq.js-dədir (E4 ekranları da onu işlədir).
 */
(function () {
  "use strict";

  const kok = document.getElementById("novbe");
  const melumatEl = document.getElementById("novbe-melumat");
  if (!kok || !melumatEl) return;

  const M = JSON.parse(melumatEl.textContent);
  const ROL = M.rol;
  const BRIQADA = M.briqada;
  const MEN = M.istifadeci_id;
  const Z = window.Zavod;
  const { el, chip, k, mut, fv, bildiris, hisseler, saat, gun, tarix, inputVaxti, indi, vaxtMs, deqiqe, qisaAd, reqemYaz, reqemOxu } = Z;
  const api = Z.apiYarat("/api/shifts/csrf", M.login_url);
  const { mesajEl, mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(kok, document.getElementById("novbe-meta"));
  let qebulEdilenTehvil = null; // rəisin bu səhifədə qəbul etdiyi təhvil (E1 sonra onu göstərmir)

  /* ---------- 1. Növbə qrafiki (B2, docs/03_novbe_rejimi.md) ---------- */

  const NOVBELER = [
    { no: 1, deq: 7 * 60, saat: "07:00–15:00" },
    { no: 2, deq: 15 * 60, saat: "15:00–23:00" },
    { no: 3, deq: 23 * 60, saat: "23:00–07:00" },
  ];

  /** Növbənin qrafikdəki yeri: başlama vaxtına ən yaxın növbə dəyişməsi (novbe.py-dakı novbe_pencere ilə eyni). */
  function pencere(baslama) {
    const p = hisseler(baslama);
    if (!p) return null;
    const d = Number(p.hour) * 60 + Number(p.minute);
    const ferq = (n) => Math.min(Math.abs(d - n.deq), 1440 - Math.abs(d - n.deq));
    const n = NOVBELER.reduce((a, b) => (ferq(b) < ferq(a) ? b : a));
    return { no: n.no, ad: "Növbə " + n.no, saat: n.saat };
  }

  /** Qrafikə görə növbəti növbə: Növbə 1 → 2 və 2 → 3 növbəti briqada, Növbə 3 → 1 iki briqada sonra (A, B, C, E, A, B, D…). */
  function novbeti(briqada, no) {
    const i = "ABCDE".indexOf(briqada);
    if (i < 0 || !no) return null;
    const n = NOVBELER[no % 3];
    return { briqada: "ABCDE"[(i + (no === 3 ? 2 : 1)) % 5], no: n.no, ad: "Növbə " + n.no, saat: n.saat };
  }

  /* ---------- 2. Adlar ---------- */

  const NOVBE_STATUSU = {
    receiving: ["qəbulda", "c-o"], open: ["açıq", "c-ok"], handover_pending: ["təhvildə", "c-b"], closed: ["bağlı", "c-g"],
  };
  const MEHSULLAR = [["dark", "Tünd"], ["milk", "Südlü"], ["white", "Ağ"]];
  const MEHSUL = { dark: "tünd", milk: "südlü", white: "ağ" };
  const SUDLU = new Set(["milk", "white"]); // A1 qərarı №4: süd allergeni
  const TEDBIRLER = [
    ["self_resolved", "Özüm düzəltdim"], ["fault_reported", "Nasazlıq açıram"], ["reported_to_supervisor", "Növbə rəisinə dedim"],
  ];
  const TEDBIR = {
    self_resolved: "özü düzəltdi", reported_to_supervisor: "rəisə dedi", fault_reported: "nasazlıq açır", reviewed: "baxıldı",
  };
  const TEDBIR_IZAHI = {
    self_resolved: "→ Yalnız yazılır, heç kimə iş düşmür.",
    reported_to_supervisor: "→ Rəisin “Baxılmalı” siyahısına düşür: o, nasazlıq açır və ya “Baxıldı” yazır.",
    fault_reported: M.nasazliq_url
      ? "→ “Postu qəbul etdim”dən sonra nasazlıq forması açılır; saxlanmasa, bənd rəisə düşür."
      : "→ Bənd rəisin “Baxılmalı” siyahısına düşür, nasazlıq kartı oradan açılır.",
  };
  const NASAZLIQ_STATUSU = {
    open: ["Açıq", "c-o"], accepted: ["Qəbul edilib", "c-b"], in_progress: ["İcrada", "c-b"], closed: ["Bağlandı", "c-g"],
  };

  function statusChip(s) {
    const [ad, sinif] = NOVBE_STATUSU[s] || [s || "—", "c-g"];
    return chip(ad, sinif);
  }
  const statusAdi = (s) => (NOVBE_STATUSU[s] || [s || "—"])[0];

  // Şəkilçilər: “Briqada A-nın”, “Briqada B-nin”; “Briqada A-ya”, “Briqada B-yə”
  const nin = (b) => b + (b === "A" ? "-nın" : "-nin");
  const ye = (b) => b + (b === "A" ? "-ya" : "-yə");
  const postAdi = (ad) => String(ad || "").replace(/\s+postu$/i, "");
  const zonaYazisi = (z) => String(z || "").split(/\s*[;,]\s*/).filter(Boolean).join(", ");

  /** E1 rəqəm cavabı 1-i “yes”, 0-ı “no” kimi qaytarır: rəqəm bəndində geri çeviririk. */
  const reqemCavabi = (a) => (a === "yes" ? "1" : a === "no" ? "0" : a == null ? "" : String(a));

  function problemCavabi(bend) {
    const ea = bend.existing_answer;
    if (!ea) return false;
    return bend.answer_type === "numeric" ? reqemOxu(reqemCavabi(ea.answer)) === 0 : ea.answer === "no";
  }

  /* ---------- 3. Ortaq bloklar ---------- */

  /** “Nasazlıq açıram” bəndi üçün doldurulmuş nasazlıq forması (E4, /nasazliq/yeni). */
  function nasazliqFormuUrl(cavab, postKodu, elave) {
    const q = new URLSearchParams({ cek: cavab.id, post: postKodu || cavab.post_code || "" });
    if (cavab.note) q.set("qeyd", cavab.note);
    for (const [a, d] of Object.entries(elave || {})) q.set(a, d);
    return M.nasazliq_url + "?" + q.toString();
  }

  /** Çeklist bəndinin nasazlığı: açılıbsa kartına, açılmayıbsa formaya keçid. Formanı bəndin müəllifi və rəis açır (E4). */
  function nasazliqKecidi(cavab, postKodu) {
    if (!cavab) return null;
    if (cavab.fault_id) {
      return M.nasazliq_kart_url
        ? el("a", { href: M.nasazliq_kart_url + cavab.fault_id }, `Nasazlıq №${cavab.fault_id} →`)
        : mut(`Nasazlıq №${cavab.fault_id}`, "sm");
    }
    if (cavab.action !== "fault_reported" || !M.nasazliq_url) return null;
    if (cavab.user_id !== MEN && ROL !== "NOV_REIS") return null;
    return el("a", { href: nasazliqFormuUrl(cavab, postKodu) }, "Nasazlıq kartını aç →");
  }

  function aktivBaskaBriqada() {
    const a = M.aktiv;
    if (!a) return "Aktiv növbə yoxdur";
    return `Hazırda Briqada ${a.briqada} növbədədir (${[a.novbe, a.saat].filter(Boolean).join(", ")} · ${statusAdi(a.status)})`;
  }

  /** C7 başlığındakı növbə nişanını yeniləyir (server onu səhifə açılanda yazır, əməliyyatdan sonra köhnəlir). */
  function nisanYenile(sh) {
    const nisan = document.querySelector("header .hd-novbe");
    if (!nisan) return;
    const aktiv = sh && sh.status !== "closed";
    const p = aktiv ? pencere(sh.started_at) : null;
    nisan.textContent = aktiv ? `Briqada ${sh.brigade} · ${p ? p.saat : ""} · ${statusAdi(sh.status)}` : "Açıq növbə yoxdur";
    nisan.classList.toggle("hd-novbe--yox", !aktiv);
  }

  function ardicilliq(...addimlar) {
    const parca = [];
    addimlar.filter(Boolean).forEach((a, i) => {
      if (i) parca.push(el("span", { class: "nv-ox", "aria-hidden": "true" }, "→"));
      parca.push(el("span", { class: "nv-ard-" + a.nov }, a.metn));
    });
    meta(el("div", { class: "nv-ard", role: "group", "aria-label": "Növbə ardıcıllığı" }, parca));
  }

  const addim = (briqada, saatAraligi, veziyyet, nov) => ({ metn: `Briqada ${briqada} · ${saatAraligi} · ${veziyyet}`, nov });

  function sonrakiAddim(briqada, no) {
    const n = novbeti(briqada, no);
    return n && addim(n.briqada, n.saat, "növbəti", "sonra");
  }

  function nasazliqSetri(f) {
    const [ad, sinif] = NASAZLIQ_STATUSU[f.status] || [f.status, "c-g"];
    const metn = [f.equipment_tag, f.description].filter(Boolean).join(" · ") +
      (f.opened_by_name ? " · " + qisaAd(f.opened_by_name) : "");
    const ic = [el("strong", { class: "nv-nomre" }, "#" + f.id), el("span", { class: "nv-genis" }, metn), chip(ad, sinif)];
    return M.nasazliq_kart_url
      ? el("a", { class: "nv-setir-qutu", href: M.nasazliq_kart_url + f.id }, ic)
      : el("div", { class: "nv-setir-qutu" }, ic);
  }

  function nasazliqBloku(siyahi) {
    return el("div", { class: "sutun nv-blok" }, k(`Açıq nasazlıqlar (${siyahi.length})`),
      siyahi.length ? siyahi.map(nasazliqSetri) : mut("yoxdur"));
  }

  function isBloku(siyahi) {
    return el("div", { class: "sutun nv-blok" }, k(`Davam edən işlər (${siyahi.length})`),
      siyahi.length
        ? siyahi.map((w) => el("div", { class: "nv-setir-qutu" },
          el("span", { class: "nv-genis" },
            `${w.equipment_tag || "—"} · ${w.work_description || ""} — ${qisaAd(w.user_name)}, başlayıb: ${saat(w.started_at)}`),
          chip("Davam edir", "c-b")))
        : mut("yoxdur"));
  }

  function problemBloku(siyahi) {
    return el("div", { class: "sutun nv-blok" }, k(`Baxılmamış çeklist problemləri (${siyahi.length})`),
      siyahi.length
        ? siyahi.map((g) => el("div", { class: "nv-setir-qutu" },
          el("strong", { class: "nv-nomre" }, g.post_code),
          el("span", { class: "nv-genis" }, `${g.item_text || ""}: “${g.note || "—"}” — ${qisaAd(g.user_name)}`),
          chip(TEDBIR[g.action] || "—", "c-o")))
        : mut("yoxdur"));
  }

  function istehsalYazisi(production) {
    const m = {};
    for (const p of production || []) m[p.product] = p.quantity_kg;
    return MEHSULLAR.map(([kod]) => `${MEHSUL[kod]} ${m[kod] == null ? "—" : reqemYaz(m[kod]) + " kq"}`).join(" · ");
  }

  /** Təhvilin özü: istehsal, son məhsul və allergen, dayanmalar (panel, təhvil və tarixçə üçün ortaq). */
  function tehvilEsas(h) {
    const dayanmalar = h.downtime_records || [];
    const cem = dayanmalar.reduce((s, d) => s + deqiqe(d.started_at, d.ended_at), 0);
    const sudlu = SUDLU.has(h.last_product);
    return [
      el("div", { class: "nv-cut" },
        fv("İstehsal", istehsalYazisi(h.production)),
        el("div", { class: "fv" }, k("Xəttdəki son məhsul"),
          el("span", { class: "nv-sira" }, MEHSUL[h.last_product] || "—", sudlu ? chip("Allergen: süd", "c-o") : null))),
      sudlu ? el("p", { class: "nv-xeberdar" }, "Tünd şokolada keçməzdən əvvəl allergen təmizləməsi lazımdır (A1 qərarı №4).") : null,
      el("div", { class: "sutun nv-blok" }, k(`Dayanmalar · cəmi ${cem} dəq`),
        dayanmalar.length
          ? dayanmalar.map((d) => el("div", { class: "li" },
            chip("əl ilə", "c-k"), el("span", { class: "nv-genis" }, d.reason),
            el("span", { class: "nv-vaxt" }, `${saat(d.started_at)}–${saat(d.ended_at)}`),
            el("strong", { class: "nv-muddet" }, deqiqe(d.started_at, d.ended_at) + " dəq")))
          : mut("yoxdur")),
    ];
  }

  const tehvilQeyd = (h) => fv("Növbəti növbəyə qeyd", el("span", { class: "nv-qeyd-metn" }, h.note || "—"));

  /* ---------- 4. EK03-B · Operator: post seçimi və çeklist ---------- */

  async function ceklistEkrani() {
    let cari;
    try {
      cari = await api("GET", "/api/shifts/current");
    } catch (x) {
      if (x.status !== 403) throw x;
      meta();
      return goster(bosKart(aktivBaskaBriqada(),
        "Briqadanızın növbəsi açılanda postunuzu burada seçəcəksiniz. Növbəni növbə rəisi açır."));
    }
    const sh = cari.shift;
    nisanYenile(sh);
    if (!sh) {
      meta();
      return goster(bosKart("Aktiv növbə yoxdur", "Növbə rəisi növbəni açandan sonra postunuzu burada seçəcəksiniz."));
    }
    const p = pencere(sh.started_at);
    meta(mut(`${gun(indi())} · ${saat(indi())} · Briqada ${sh.brigade}` + (p ? ` · ${p.ad} (${p.saat})` : "")),
      statusChip(sh.status));

    const { posts } = await api("GET", "/api/shifts/posts");
    const postlar = posts.filter((x) => x.role_code === "OPER" || x.code === M.post);

    let sag;
    if (M.post) {
      const cek = await api("GET", "/api/shifts/checklists/" + encodeURIComponent(M.post));
      let yazilir = M.yaza_biler && sh.brigade === BRIQADA && (sh.status === "receiving" || sh.status === "open") &&
        (ROL !== "OPER" || cek.post.role_code === "OPER");
      let qeyd = null;
      if (sh.status === "handover_pending") qeyd = bildiris("info", "Növbə təhvil verilib: çeklist yalnız oxunur.");
      else if (!M.yaza_biler) qeyd = bildiris("info", "Çeklisti yalnız oxuyursunuz.");
      const st = (posts.find((x) => x.code === M.post) || {}).status || {};
      const operatorlar = st.operators || [];
      if (yazilir && !operatorlar.some((o) => o.id === MEN) && (st.operator_count || 0) >= (cek.post.capacity || 1)) {
        yazilir = false;
        qeyd = bildiris("xeberdarliq", `Bu post tutulub (${operatorlar.map((o) => qisaAd(o.name)).join(", ")}). Başqa post seçin.`);
      }
      if (yazilir) {
        try {
          await api("POST", "/api/shifts/posts/select", { post_code: M.post }); // tutum və rol yoxlaması (E1)
        } catch (x) {
          if (x.status !== 403 && x.status !== 409) throw x;
          yazilir = false;
          qeyd = bildiris("xeberdarliq", x.message + " Başqa post seçin.");
        }
      }
      sag = ceklistKarti(cek, yazilir, qeyd);
    } else {
      sag = el("section", { class: "card nv-cek nv-bos" }, k("2 · Çeklist", "h2"),
        el("p", { class: "mut" },
          "Soldan postunuzu seçin. Bütün bəndlər bir ekrandadır: “Hə” və ya “Yox” deyin, rəqəmləri yazın, sonra “Postu qəbul etdim” basın."));
    }
    goster(el("div", { class: "nv-iki" },
      el("nav", { class: "nv-sol sutun nv-postlar", "aria-label": "Postlar" },
        k(ROL === "OPER" ? "1 · Postunuzu seçin" : "Postlar", "h2"), postlar.map(postDuymesi)),
      sag));
  }

  function postDuymesi(post) {
    const st = post.status || {};
    const operatorlar = st.operators || [];
    const adlar = operatorlar.map((o) => qisaAd(o.name)).join(", ");
    const secili = post.code === M.post;
    const mende = operatorlar.some((o) => o.id === MEN);
    const dolu = ROL === "OPER" && !mende && !secili && (st.operator_count || 0) >= (post.capacity || 1);
    let veziyyet = "qəbul gözləyir";
    if (secili) veziyyet = st.is_complete ? "seçildi · qəbul edilib" : "seçildi";
    else if (dolu) veziyyet = "tutulub: " + adlar;
    else if (st.is_complete) veziyyet = adlar + " qəbul edib";
    else if (st.answered) veziyyet = `${adlar} · ${st.answered}/${st.checklist_total} cavab`;
    if (st.pending_review && !secili) veziyyet += " · problem var";
    const ic = [`${post.code} ${postAdi(post.name)}`, el("span", { class: "nv-post-alt" }, `${zonaYazisi(post.zones)} · ${veziyyet}`)];
    if (dolu) return el("span", { class: "post", "aria-disabled": "true" }, ic);
    return el("a", { class: "post" + (secili ? " on" : ""), href: "/novbe/qebul/" + post.code, "aria-current": secili ? "page" : null }, ic);
  }

  function ceklistKarti(cek, yazilir, qeydBildirisi) {
    const post = cek.post;
    const bendler = cek.items.map((b) => {
      const ea = b.existing_answer;
      const reqemli = b.answer_type === "numeric";
      return {
        b, ea, reqemli,
        kilid: !yazilir || Boolean(ea && ea.user_id !== MEN), // başqasının cavabı dəyişdirilmir (E1)
        cavab: ea ? (reqemli ? reqemCavabi(ea.answer) : ea.answer) : "",
        qeyd: (ea && ea.note) || "",
        tedbir: (ea && ea.action) || "",
        panel: null,
      };
    });
    const problemdir = (v) => (v.reqemli ? reqemOxu(v.cavab) === 0 : v.cavab === "no");

    const say = el("span", { class: "nv-say" });
    const sebeb = el("span", { class: "sm nv-sebeb" });
    const duyme = el("button", { type: "button", class: "btn p lg" }, "Postu qəbul etdim");

    function setir(v) {
      const b = v.b;
      const metnId = "bend-" + b.id;
      const qutu = el("div", { class: "nv-bend-qutu", "data-bend": b.id });
      let cavabYeri;
      if (v.kilid) {
        cavabYeri = kilidliCavab(v);
      } else if (v.reqemli) {
        const inp = el("input", {
          class: "inp nv-reqem", id: "cavab-" + b.id, inputmode: "decimal", autocomplete: "off",
          value: v.cavab === "" ? "" : String(v.cavab).replace(".", ","),
        });
        inp.addEventListener("input", () => {
          v.cavab = inp.value;
          inp.setAttribute("aria-invalid", String(inp.value.trim() !== "" && isNaN(reqemOxu(inp.value))));
          panelYenile(v, qutu);
          yoxla();
        });
        cavabYeri = [inp, el("span", { class: "nv-vahid" }, b.unit || "")];
      } else {
        const ikili = [["yes", "Hə"], ["no", "Yox"]].map(([d, ad]) =>
          el("button", { type: "button", class: "yn", "aria-pressed": String(v.cavab === d), "data-cavab": d }, ad));
        for (const d of ikili) {
          d.addEventListener("click", () => {
            v.cavab = d.dataset.cavab;
            for (const x of ikili) x.setAttribute("aria-pressed", String(x === d));
            panelYenile(v, qutu);
            yoxla();
            if (v.panel && !v.qeyd) v.panel.querySelector("textarea").focus();
          });
        }
        cavabYeri = el("span", { class: "nv-yn", role: "group", "aria-labelledby": metnId }, ikili);
      }
      const metn = v.reqemli && !v.kilid
        ? el("label", { class: "nv-bend", id: metnId, for: "cavab-" + b.id }, b.item_text)
        : el("span", { class: "nv-bend", id: metnId }, b.item_text);
      qutu.append(el("div", { class: "ci" }, el("span", { class: "nv-no" }, b.order), metn, cavabYeri));
      if (v.kilid) {
        const q = kilidliQeyd(v);
        if (q) qutu.append(q);
      } else {
        panelYenile(v, qutu);
      }
      const kecid = nasazliqKecidi(v.ea, post.code);
      if (kecid) qutu.append(el("div", { class: "nv-nasazliq-kecid" }, kecid));
      return qutu;
    }

    function panelYenile(v, qutu) {
      const lazim = problemdir(v);
      if (lazim && !v.panel) {
        v.panel = problemPaneli(v);
        qutu.append(v.panel);
      } else if (!lazim && v.panel) {
        v.panel.remove();
        v.panel = null;
      }
    }

    /** “Yox” cavabı (qərar 2): qeyd ən azı 10 simvol və tədbir məcburidir. */
    function problemPaneli(v) {
      const id = "qeyd-" + v.b.id;
      const etiket = el("label", { class: "nv-yox-etiket", for: id });
      const ta = el("textarea", {
        class: "inp", id, rows: "2", maxlength: "500",
        placeholder: v.reqemli ? "məs. anbar boşdur, yeni partiya gözlənilir" : "məs. flanşda yağ izi var",
      });
      ta.value = v.qeyd;
      const sayac = el("span", { class: "nv-sayac", "aria-hidden": "true" });
      const izah = el("span", { class: "nv-ipucu" });
      let tedbirler = null;
      if (!v.reqemli) {
        const dd = TEDBIRLER.map(([d, ad]) =>
          el("button", { type: "button", class: "tb", "aria-pressed": String(v.tedbir === d), "data-tedbir": d }, ad));
        for (const d of dd) {
          d.addEventListener("click", () => {
            v.tedbir = d.dataset.tedbir;
            for (const x of dd) x.setAttribute("aria-pressed", String(x === d));
            yenile();
            yoxla();
          });
        }
        tedbirler = el("div", { class: "nv-tedbirler", role: "group", "aria-label": "Tədbir" },
          el("span", { class: "nv-yox-etiket" }, "Tədbir:"), dd);
      }
      function yenile() {
        const n = ta.value.trim().length;
        etiket.textContent = v.reqemli
          ? "0 yazdınız: səbəbini qısa yazın. Məcburi, ən azı 10 simvol"
          : (v.tedbir === "self_resolved" ? "Nə gördünüz, nə etdiniz?" : "Nə gördünüz?") + " Məcburi, ən azı 10 simvol";
        sayac.textContent = n < 10 ? `${n}/10` : "";
        ta.setAttribute("aria-invalid", String(n < 10));
        izah.textContent = v.reqemli ? "" : TEDBIR_IZAHI[v.tedbir] || "";
      }
      ta.addEventListener("input", () => {
        v.qeyd = ta.value;
        yenile();
        yoxla();
      });
      yenile();
      return el("div", { class: "nv-yox" }, el("div", { class: "nv-arali" }, etiket, sayac), ta, tedbirler, izah);
    }

    function kilidliCavab(v) {
      const ea = v.ea;
      if (!ea) return chip("cavab yoxdur", "c-g");
      let deyer;
      let sinif;
      if (v.reqemli) {
        deyer = `${reqemYaz(v.cavab)} ${v.b.unit || ""}`.trim();
        sinif = reqemOxu(v.cavab) === 0 ? "c-o" : "c-k";
      } else {
        deyer = ea.answer === "no" ? "Yox" : "Hə";
        sinif = ea.answer === "no" ? "c-o" : "c-ok";
      }
      return el("span", { class: "nv-kilid" }, chip(deyer, sinif), mut(`${qisaAd(ea.user_name)} · ${saat(ea.timestamp)}`, "sm"));
    }

    function kilidliQeyd(v) {
      const ea = v.ea;
      if (!ea || !ea.note) return null;
      return el("div", { class: "nv-kilid-qeyd" }, `“${ea.note}”`, ea.action && !v.reqemli ? " · " + (TEDBIR[ea.action] || ea.action) : "",
        ea.supervisor_note ? ` · rəis: “${ea.supervisor_note}”` : "");
    }

    function yoxla() {
      let cavabli = 0;
      let problem = 0;
      let bos = 0;
      let sehvReqem = 0;
      let qisaQeyd = 0;
      let tedbirsiz = 0;
      for (const v of bendler) {
        if (v.kilid) {
          if (!v.ea) { bos++; continue; }
          cavabli++;
          if (problemdir(v)) problem++;
          continue;
        }
        if (v.reqemli) {
          if (String(v.cavab).trim() === "") { bos++; continue; }
          if (isNaN(reqemOxu(v.cavab))) { sehvReqem++; continue; }
        } else if (!v.cavab) {
          bos++;
          continue;
        }
        cavabli++;
        if (problemdir(v)) {
          problem++;
          if (v.qeyd.trim().length < 10) qisaQeyd++;
          if (!v.reqemli && !v.tedbir) tedbirsiz++;
        }
      }
      say.replaceChildren(el("b", null, `${cavabli}/${bendler.length}`), " cavablandı");
      if (problem) say.append(" · ", el("span", { class: "nv-yox-say" }, `${problem} “yox”`));
      let neden = "";
      if (bos) neden = `${bos} bənd cavabsızdır`;
      else if (sehvReqem) neden = "Rəqəmi düzgün yazın, məs. 42,5";
      else if (qisaQeyd) neden = "“Yox” bəndində qeyd ən azı 10 simvol olmalıdır";
      else if (tedbirsiz) neden = "“Yox” bəndi üçün tədbir seçin";
      sebeb.textContent = neden;
      duyme.disabled = Boolean(neden);
    }

    duyme.addEventListener("click", () => isle(duyme, async () => {
      const answers = [];
      let nasazliqVar = false;
      for (const v of bendler) {
        if (v.kilid) continue;
        const a = { item_id: v.b.id };
        if (v.reqemli) {
          const r = reqemOxu(v.cavab);
          a.answer = String(r);
          // E1 rəqəm cavabında 0-ı “yox” sayır və qeyd ilə tədbir olmasa postu qəbul etmir
          // (docs/e2_novbe_ekranlari.md, “E1 üçün qeydlər”). Operator səbəbi yazır, tədbir “özü” olur.
          if (r === 0) {
            a.note = v.qeyd.trim();
            a.action = "self_resolved";
          }
        } else {
          a.answer = v.cavab;
          if (v.cavab === "no") {
            a.note = v.qeyd.trim();
            a.action = v.tedbir;
            nasazliqVar = nasazliqVar || v.tedbir === "fault_reported";
          }
        }
        answers.push(a);
      }
      const kod = encodeURIComponent(post.code);
      if (answers.length) await api("POST", `/api/shifts/checklists/${kod}`, { answers });
      await api("POST", `/api/shifts/posts/${kod}/accept`, {});
      if (nasazliqVar && M.nasazliq_url) {
        // Qərar 2: “Nasazlıq açıram” deyilibsə, post qəbul ediləndən sonra doldurulmuş nasazlıq forması açılır
        const teze = await api("GET", `/api/shifts/checklists/${kod}`);
        const ilk = teze.items.map((b) => b.existing_answer)
          .find((ea) => ea && ea.user_id === MEN && ea.action === "fault_reported" && !ea.fault_id);
        if (ilk) {
          location.assign(nasazliqFormuUrl(ilk, post.code, { qebul: post.code }));
          return;
        }
      }
      mesaj("ugur", `${post.code} qəbul edildi · ${saat(indi())}.`,
        nasazliqVar && !M.nasazliq_url ? " “Nasazlıq açıram” bəndi rəisin “Baxılmalı” siyahısına düşdü." : null);
      await ceklistEkrani();
    }));

    const kart = el("section", { class: "card nv-cek", "aria-labelledby": "cek-basliq" },
      el("div", { class: "nv-arali" },
        el("h2", { class: "k", id: "cek-basliq" }, `2 · ${post.code} çeklisti`), mut(postAdi(post.name), "sm")),
      qeydBildirisi,
      bendler.map(setir),
      yazilir
        ? el("div", { class: "nv-alt" }, el("div", { class: "sutun nv-alt-sol" }, say, sebeb), duyme)
        : el("div", { class: "nv-alt" }, say));
    yoxla();
    return kart;
  }

  /* ---------- 5. EK03-A · Növbə rəisi: təhvili qəbul, növbə paneli ---------- */

  async function panelEkrani() {
    let cari;
    try {
      cari = await api("GET", "/api/shifts/current");
    } catch (x) {
      if (x.status !== 403) throw x;
      meta();
      return goster(bosKart(aktivBaskaBriqada(),
        "O, növbəni təhvil verəndə təhvili burada oxuyub qəbul edəcəksiniz və öz növbənizi açacaqsınız."));
    }
    const sh = cari.shift;
    nisanYenile(sh);
    if (!sh) return goster(novbeYoxKarti());
    const p = pencere(sh.started_at);

    if (ROL === "NOV_REIS" && sh.brigade !== BRIQADA && sh.status === "handover_pending") {
      // Əvvəlki briqada təhvil verib: rəis oxuyur və qəbul edir
      const tv = await api("GET", "/api/shifts/handover");
      const menim = p ? novbeti(sh.brigade, p.no) : null;
      ardicilliq(p && addim(sh.brigade, p.saat, "təhvildə", "evvel"),
        menim && addim(BRIQADA, menim.saat, "qəbul gözləyir", "cari"),
        menim && sonrakiAddim(BRIQADA, menim.no));
      return goster(el("div", { class: "nv-iki" },
        tehvilKarti(tv, { qebulEt: M.tesdiq_ede_biler }),
        el("section", { class: "card nv-esas sutun" }, el("h2", null, `Növbə paneli · Briqada ${BRIQADA}`),
          el("p", { class: "mut" }, "Təhvili qəbul edəndən sonra postların qəbulu burada görünəcək."))));
    }

    const [postlar, gozleyen, tv] = await Promise.all([
      api("GET", "/api/shifts/posts"),
      api("GET", "/api/shifts/pending-review"),
      sh.status === "handover_pending" ? api("GET", "/api/shifts/handover") : null,
    ]);
    const operPostlari = postlar.posts.filter((x) => x.role_code === "OPER");
    const ceklistler = await Promise.all(operPostlari.map((x) =>
      (x.status && x.status.answered ? api("GET", "/api/shifts/checklists/" + x.code).catch(() => null) : null)));

    const evvel = qebulEdilenTehvil && sh.brigade === BRIQADA ? qebulEdilenTehvil.shift : null;
    const ep = evvel ? pencere(evvel.started_at) : null;
    ardicilliq(ep && addim(evvel.brigade, ep.saat, "bağlı", "evvel"),
      p && addim(sh.brigade, p.saat, statusAdi(sh.status), "cari"),
      p && sonrakiAddim(sh.brigade, p.no));

    let sol = null;
    if (tv) sol = tehvilKarti(tv, { basliq: "Növbənin təhvili" });
    else if (evvel) sol = tehvilKarti(qebulEdilenTehvil, { qebulEdildi: true });

    goster(
      sh.status === "handover_pending" && sh.brigade === BRIQADA
        ? bildiris("info", `Növbə təhvil verilib · ${saat(sh.handover && sh.handover.submitted_at)}. Növbəti briqadanın rəisi qəbul edəndə növbəniz bağlanacaq.`)
        : null,
      el("div", { class: "nv-iki" }, sol, panelKarti(sh, operPostlari, ceklistler, gozleyen.items || [])));
  }

  function novbeYoxKarti() {
    meta();
    const aca = ROL === "NOV_REIS" && M.tesdiq_ede_biler;
    const d = aca ? el("button", { type: "button", class: "btn p" }, `Briqada ${nin(BRIQADA)} növbəsini aç`) : null;
    if (d) {
      d.addEventListener("click", () => isle(d, async () => {
        await api("POST", "/api/shifts/open", { brigade: BRIQADA });
        mesaj("ugur", `Briqada ${nin(BRIQADA)} növbəsi açıldı (qəbulda). Operatorlar postlarını qəbul etdikcə panel dolacaq.`);
        await panelEkrani();
      }));
    }
    return bosKart("Aktiv növbə yoxdur",
      aca
        ? "Sistemdə açıq növbə yoxdur (ilk növbə və ya əvvəlki növbə bağlanıb). Növbəni açın, sonra operatorlar postlarını qəbul edəcək."
        : "Növbə rəisi növbəni açanda burada görünəcək.",
      d);
  }

  function tehvilKarti(tv, secim) {
    const s = secim || {};
    const sh = tv.shift;
    const h = tv.handover || sh.handover;
    const p = pencere(sh.started_at);
    const basliq = s.basliq || "Əvvəlki növbənin təhvili";
    const verdi = h && h.submitted_at ? ` · verdi: ${qisaAd(h.submitted_by && h.submitted_by.name)}, ${saat(h.submitted_at)}` : "";
    const kart = el("section", { class: "card nv-sol-genis sutun", "aria-label": basliq },
      el("div", { class: "nv-arali" },
        el("div", { class: "fv" }, el("h2", null, basliq),
          mut(`Briqada ${sh.brigade}` + (p ? ` · ${p.ad} · ${gun(sh.started_at)} · ${p.saat}` : "") + verdi)),
        s.qebulEdildi ? chip("Qəbul edildi", "c-ok") : null));
    if (!h) {
      kart.append(el("p", { class: "mut" }, "Təhvil hələ yazılmayıb."));
      return kart;
    }
    kart.append(...tehvilEsas(h).filter(Boolean));
    if (tv.open_faults) kart.append(nasazliqBloku(tv.open_faults));
    if (tv.ongoing_work) kart.append(isBloku(tv.ongoing_work));
    if (tv.pending_review_items && tv.pending_review_items.length) kart.append(problemBloku(tv.pending_review_items));
    kart.append(tehvilQeyd(h));
    if (s.qebulEt) {
      const d = el("button", { type: "button", class: "btn p" }, "Təhvili qəbul edirəm, növbəni aç");
      d.addEventListener("click", () => isle(d, async () => {
        const n = await api("POST", "/api/shifts/handover/accept", { shift_id: sh.id });
        qebulEdilenTehvil = Object.assign({}, tv, { shift: n.closed_shift, handover: n.closed_shift.handover });
        mesaj("ugur", `Təhvil qəbul edildi: Briqada ${nin(sh.brigade)} növbəsi bağlandı, Briqada ${nin(BRIQADA)} növbəsi açıldı.`);
        await panelEkrani();
      }));
      kart.append(el("div", { class: "setir" }, d,
        mut(`Briqada ${nin(sh.brigade)} növbəsi bağlanır, Briqada ${nin(BRIQADA)} növbəsi açılır.`, "sm")));
    }
    return kart;
  }

  function panelKarti(sh, postlar, ceklistler, gozleyen) {
    const menim = ROL === "NOV_REIS" && sh.brigade === BRIQADA;
    const baxa = menim && M.tesdiq_ede_biler;
    let qebul = 0;
    let problem = 0;
    let gozleyir = 0;
    const setirler = postlar.map((post, i) => {
      const st = post.status || {};
      const cek = ceklistler[i];
      let veziyyet;
      if (st.pending_review) { veziyyet = chip("Problem var", "c-o"); problem++; }
      else if (st.is_complete) { veziyyet = chip("Qəbul edildi", "c-ok"); qebul++; }
      else if (st.answered) { veziyyet = chip(`Doldurulur ${st.answered}/${st.checklist_total}`, "c-b"); gozleyir++; }
      else { veziyyet = chip("Gözləyir", "c-g"); gozleyir++; }
      const cavablar = cek ? cek.items.map((b) => b.existing_answer).filter(Boolean) : [];
      const yoxlar = cek ? cek.items.filter(problemCavabi) : [];
      const son = cavablar.reduce((a, c) => (a == null || vaxtMs(c.timestamp) > vaxtMs(a) ? c.timestamp : a), null);
      return el("tr", null,
        el("td", null, el("a", { class: "nv-post-link", href: "/novbe/qebul/" + post.code }, el("b", null, post.code), " " + postAdi(post.name)),
          el("br"), mut(zonaYazisi(post.zones), "sm")),
        el("td", null, (st.operators || []).map((o) => qisaAd(o.name)).join(", ") || "—"),
        el("td", null, veziyyet),
        el("td", null, yoxlar.length
          ? yoxlar.map((b) => el("div", { class: "nv-yox-qisa" }, b.existing_answer.note || "—", el("br"),
            mut(b.answer_type === "numeric" ? `${b.item_text}: 0 ${b.unit || ""}`.trim() : TEDBIR[b.existing_answer.action] || "", "sm"),
            b.existing_answer.fault_id ? [" · ", nasazliqKecidi(b.existing_answer, post.code)] : null))
          : "—"),
        el("td", null, st.is_complete && son ? saat(son) : "—"));
    });
    const heyet = (M.heyet || {})[sh.brigade] || {};
    return el("section", { class: "card nv-esas sutun nv-panel" },
      el("div", { class: "nv-arali" }, el("h2", null, `Növbə paneli · Briqada ${sh.brigade}`),
        el("span", null, el("b", null, `${qebul}/${postlar.length}`), " post qəbul edilib · ",
          el("span", { class: problem ? "nv-yox-say" : null }, `${problem} problem`), ` · ${gozleyir} gözləyir`)),
      el("div", { class: "cedvel-qutu" }, el("table", { class: "t" },
        el("thead", null, el("tr", null, ["Post", "Operator", "Çeklist", "“Yox” cavabı", "Vaxt"].map((t) => el("th", { scope: "col" }, t)))),
        el("tbody", null, setirler))),
      gozleyen.length
        ? el("div", { class: "nv-baxilmali sutun" },
          k(`Baxılmalı (${gozleyen.length}) · operator rəisə bildirib`),
          gozleyen.map((g) => baxilmaliSetri(g, baxa)),
          el("span", { class: "sm mut" }, "Baxıldı üçün qeyd məcburidir. Baxılmasa, təhvillə növbəti briqadaya keçir."))
        : null,
      heyet.texnikler && heyet.texnikler.length
        ? el("p", { class: "mut" }, `Briqada ${sh.brigade} texnikləri: ${heyet.texnikler.join(", ")}`) : null,
      el("div", { class: "setir" },
        menim && (sh.status === "receiving" || sh.status === "open") ? el("a", { class: "btn", href: "/novbe/tehvil" }, "Növbəni təhvil ver →") : null,
        el("button", { type: "button", class: "btn", onclick: (e) => isle(e.currentTarget, panelEkrani) }, "Yenilə")));
  }

  function baxilmaliSetri(g, aktiv) {
    const qutu = el("div", { class: "nv-baxilmali-setir sutun" },
      el("div", { class: "nv-arali" },
        el("span", null, el("b", null, g.post_code), ` · ${qisaAd(g.user_name)}: “${g.note || "—"}”`),
        mut(saat(g.timestamp), "sm")),
      mut(`${g.order}. ${g.item_text} · ${TEDBIR[g.action] || ""}`, "sm"));
    if (!aktiv) return qutu;
    const ac = el("button", { type: "button", class: "btn" }, "Baxıldı…");
    const duymeler = el("div", { class: "setir" },
      M.nasazliq_url ? el("a", { class: "btn p", href: nasazliqFormuUrl(g, g.post_code) }, "Nasazlıq aç") : null, ac);
    ac.addEventListener("click", () => {
      const id = "baxildi-" + g.id;
      const ta = el("textarea", { class: "inp", id, rows: "2", maxlength: "500", placeholder: "məs. ələk torunu dəyişdik, işləyir" });
      const sayac = el("span", { class: "nv-sayac", "aria-hidden": "true" }, "0/10");
      const tesdiq = el("button", { type: "button", class: "btn p", disabled: true }, "Baxıldı");
      const imtina = el("button", { type: "button", class: "btn" }, "Ləğv et");
      const forma = el("div", { class: "sutun nv-baxildi" },
        el("div", { class: "nv-arali" }, el("label", { class: "lbl", for: id }, "Rəisin qeydi · məcburi, ən azı 10 simvol"), sayac),
        ta, el("div", { class: "setir" }, tesdiq, imtina));
      ta.addEventListener("input", () => {
        const n = ta.value.trim().length;
        sayac.textContent = n < 10 ? `${n}/10` : "";
        tesdiq.disabled = n < 10;
      });
      imtina.addEventListener("click", () => {
        forma.replaceWith(duymeler);
        ac.focus();
      });
      tesdiq.addEventListener("click", () => isle(tesdiq, async () => {
        await api("POST", `/api/shifts/checklists/${g.id}/review`, { supervisor_note: ta.value.trim() });
        mesaj("ugur", `${g.post_code} · “${g.item_text}” bəndinə baxıldı.`);
        await panelEkrani();
      }));
      duymeler.replaceWith(forma);
      ta.focus();
    });
    qutu.append(duymeler);
    return qutu;
  }

  /* ---------- 6. EK04 · Növbə təhvili ---------- */

  async function tehvilEkrani(tezeVerildi) {
    let tv;
    try {
      tv = await api("GET", "/api/shifts/handover");
    } catch (x) {
      if (x.status !== 403 && x.status !== 404) throw x;
      meta();
      return goster(bosKart(x.status === 404 ? "Aktiv növbə yoxdur" : aktivBaskaBriqada(),
        "Təhvil öz briqadanızın açıq növbəsi üçün yazılır."));
    }
    const sh = tv.shift;
    nisanYenile(sh);
    if (ROL === "NOV_REIS" && sh.brigade !== BRIQADA) {
      meta();
      return goster(bosKart(`Briqada ${sh.brigade} növbəni təhvil verib`, "Təhvili “Qəbul” bölməsində oxuyub qəbul edin.",
        el("p", null, el("a", { class: "btn p", href: "/novbe/qebul" }, "Qəbul bölməsinə keç"))));
    }
    const veziyyet = await api("GET", "/api/shifts/status").catch(() => null);
    const yazilir = ROL === "NOV_REIS" && M.tesdiq_ede_biler && (sh.status === "receiving" || sh.status === "open");
    const p = pencere(sh.started_at);
    const sonra = p ? novbeti(sh.brigade, p.no) : null;
    const alanReis = sonra && (M.heyet || {})[sonra.briqada] ? M.heyet[sonra.briqada].reis : "";
    meta(el("div", { class: "nv-ard" },
      el("span", { class: "nv-ard-cari" }, "Verir: ", el("b", null, "Briqada " + sh.brigade),
        p ? ` · ${p.ad} · ${p.saat}` : "", " · " + qisaAd(sh.supervisor_name)),
      sonra ? el("span", { class: "nv-ox", "aria-hidden": "true" }, "→") : null,
      sonra ? el("span", { class: "nv-ard-alir", title: "Qrafikə görə (B2)" }, "Alır: ", el("b", null, "Briqada " + sonra.briqada),
        ` · ${sonra.ad} · ${sonra.saat}`, alanReis ? " · " + alanReis : "") : null,
      mut(`${gun(indi())} · ${saat(indi())}`)));
    const xulase = xulaseKarti(tv, veziyyet);
    const h = tv.handover;
    goster(
      sh.status === "handover_pending" && !tezeVerildi
        ? bildiris("info", `Növbə təhvil verilib · ${saat(h && h.submitted_at)}. Növbəti briqadanın rəisi “Qəbul” bölməsində qəbul edəcək.`)
        : null,
      ROL === "BAS_MUH" && sh.status !== "handover_pending" ? bildiris("info", "Təhvili yalnız oxuyursunuz: növbə rəisi yazır.") : null,
      el("div", { class: "nv-iki" },
        yazilir ? tehvilFormu(tv, xulase) : tehvilOxu(tv),
        el("div", { class: "nv-sag sutun" }, kecidKarti(tv, sonra), xulase.kart, xulase.ai)));
  }

  function xulaseKarti(tv, veziyyet) {
    const oper = veziyyet ? veziyyet.posts.filter((x) => x.role_code === "OPER") : [];
    const h = tv.handover;
    const dayanma = el("span", null, (h ? h.downtime_records.reduce((s, d) => s + deqiqe(d.started_at, d.ended_at), 0) : 0) + " dəq");
    const setir = (ad, ...d) => el("div", { class: "nv-xulase-setir" }, mut(ad), el("span", null, ...d));
    const kart = el("section", { class: "card sutun" }, el("h2", null, "Növbənin xülasəsi"),
      veziyyet ? setir("Postlar", `${oper.filter((x) => x.is_complete).length}/${oper.length} qəbul edilib`) : null,
      setir("Açıq nasazlıqlar", String(tv.open_faults.length)),
      setir("Dayanma", dayanma),
      setir("Baxılmamış problemlər", String(tv.pending_review_items.length)));
    return { kart, dayanma };
  }

  function kecidKarti(tv, sonra) {
    return el("section", { class: "card sutun" },
      el("div", { class: "nv-arali" },
        el("h2", null, (sonra ? `Briqada ${ye(sonra.briqada)}` : "Növbəti briqadaya") + " avtomatik keçir"),
        mut("kopyalanmır, dəyişdirilmir", "sm")),
      nasazliqBloku(tv.open_faults),
      isBloku(tv.ongoing_work),
      tv.ongoing_work.length
        ? el("p", { class: "sm mut" }, "“Təhvil ver” basılanda bu işlər bağlanır və “yarımçıq” olur. Bitmiş işi texnik təhvildən əvvəl “Bitir” ilə bağlamalıdır.")
        : null,
      problemBloku(tv.pending_review_items));
  }

  function tehvilOxu(tv) {
    const h = tv.handover;
    if (!h) {
      return el("section", { class: "card nv-form sutun" }, el("h2", null, "Təhvil"),
        el("p", { class: "mut" }, "Təhvil hələ yazılmayıb: növbə rəisi növbənin sonunda doldurur."));
    }
    return el("section", { class: "card nv-form sutun" },
      el("div", { class: "nv-arali" }, el("h2", null, "Təhvil"),
        h.submitted_at ? chip("təhvil verilib · " + saat(h.submitted_at), "c-b") : chip("qaralama", "c-g")),
      tehvilEsas(h), tehvilQeyd(h));
  }

  function tehvilFormu(tv, xulase) {
    const h = tv.handover;
    // E1 qaralamada yazılmayan istehsalı 0 saxlayır: hamısı 0-dırsa sahələr boş açılır ki, 0 təsadüfən təhvilə düşməsin
    const hamisiSifir = h ? h.production.every((x) => Number(x.quantity_kg) === 0) : true;
    const f = {
      istehsal: {},
      son: h ? h.last_product : "",
      qeyd: h && h.note ? h.note : "",
      dayanmalar: h ? h.downtime_records.map((d) => ({ sebeb: d.reason, bas: inputVaxti(d.started_at), son: inputVaxti(d.ended_at) })) : [],
    };
    for (const x of h ? h.production : []) f.istehsal[x.product] = hamisiSifir ? "" : reqemYaz(x.quantity_kg);

    // İstehsal
    const istehsalInp = {};
    const istehsal = el("fieldset", { class: "sutun" }, el("legend", { class: "k" }, "İstehsal, kq *"),
      el("div", { class: "nv-istehsal" }, MEHSULLAR.map(([kod, ad]) => {
        const inp = el("input", { class: "inp", inputmode: "decimal", autocomplete: "off", value: f.istehsal[kod] || "", "data-mehsul": kod });
        inp.addEventListener("input", () => {
          f.istehsal[kod] = inp.value;
          inp.removeAttribute("aria-invalid");
        });
        istehsalInp[kod] = inp;
        return el("label", null, ad, inp);
      })));

    // Xəttdəki son məhsul (A1 qərarı №4)
    const allergen = el("span", { class: "nv-sira" });
    const segler = MEHSULLAR.map(([kod, ad]) =>
      el("button", { type: "button", class: "seg", "aria-pressed": String(f.son === kod), "data-mehsul": kod }, ad));
    const segQrupu = el("div", { class: "nv-seg", role: "group", "aria-labelledby": "son-mehsul" }, segler);
    function allergenYenile() {
      allergen.replaceChildren(SUDLU.has(f.son)
        ? el("span", { class: "nv-sira" }, chip("Allergen: süd", "c-o"), mut("Tünd şokolada keçməzdən əvvəl allergen təmizləməsi lazımdır.", "sm"))
        : mut("Növbəti növbə allergen təmizləməsini bilsin (A1 №4)", "sm"));
    }
    for (const s of segler) {
      s.addEventListener("click", () => {
        f.son = s.dataset.mehsul;
        for (const x of segler) x.setAttribute("aria-pressed", String(x === s));
        segQrupu.removeAttribute("aria-invalid");
        allergenYenile();
      });
    }
    allergenYenile();
    const sonMehsul = el("div", { class: "sutun nv-son-mehsul" },
      el("span", { class: "k", id: "son-mehsul" }, "Xəttdəki son məhsul *"), segQrupu, allergen);

    // Dayanmalar (əl ilə)
    const cemi = el("h2", { class: "k" });
    const siyahi = el("div", { class: "sutun nv-dayanmalar" });
    function cemiYenile() {
      const n = f.dayanmalar.reduce((s, d) => s + (d.bas && d.son ? deqiqe(d.bas, d.son) : 0), 0);
      cemi.textContent = `Dayanmalar · cəmi ${n} dəq`;
      xulase.dayanma.textContent = n + " dəq";
    }
    function dayanmaSetri(d) {
      const muddet = el("strong", { class: "nv-muddet" });
      const sebeb = el("input", { class: "inp nv-d-sebeb", "aria-label": "Dayanmanın səbəbi", placeholder: "məs. allergen təmizləməsi, tünddən südlüyə keçid (planlı)", value: d.sebeb });
      const bas = el("input", { class: "inp", type: "datetime-local", value: d.bas });
      const son = el("input", { class: "inp", type: "datetime-local", value: d.son });
      const yenile = () => {
        muddet.textContent = d.bas && d.son ? deqiqe(d.bas, d.son) + " dəq" : "— dəq";
        cemiYenile();
      };
      sebeb.addEventListener("input", () => { d.sebeb = sebeb.value; sebeb.removeAttribute("aria-invalid"); });
      bas.addEventListener("input", () => { d.bas = bas.value; bas.removeAttribute("aria-invalid"); yenile(); });
      son.addEventListener("input", () => { d.son = son.value; son.removeAttribute("aria-invalid"); yenile(); });
      const sil = el("button", { type: "button", class: "btn s", "aria-label": "Dayanmanı sil" }, "Sil");
      const setir = el("div", { class: "nv-dayanma" }, chip("əl ilə", "c-k"), sebeb,
        el("label", { class: "nv-d-bas" }, mut("Başlama", "sm"), bas), el("label", { class: "nv-d-son" }, mut("Bitmə", "sm"), son),
        muddet, sil);
      sil.addEventListener("click", () => {
        f.dayanmalar.splice(f.dayanmalar.indexOf(d), 1);
        setir.remove();
        cemiYenile();
      });
      d.sahe = { sebeb, bas, son };
      yenile();
      return setir;
    }
    for (const d of f.dayanmalar) siyahi.append(dayanmaSetri(d));
    const elave = el("button", { type: "button", class: "btn" }, "+ Əl ilə əlavə et");
    elave.addEventListener("click", () => {
      const d = { sebeb: "", bas: "", son: "" };
      f.dayanmalar.push(d);
      siyahi.append(dayanmaSetri(d));
      d.sahe.sebeb.focus();
    });
    cemiYenile();
    const dayanmalar = el("div", { class: "sutun" }, el("div", { class: "nv-arali" }, cemi, elave), siyahi,
      mut("Planlı dayanmaları (məs. allergen təmizləməsi) əl ilə əlavə edin.", "sm"));

    // Qeyd
    const qeyd = el("textarea", { class: "inp", id: "tehvil-qeyd", rows: "3", maxlength: "2000",
      placeholder: "məs. konşun reduktorunda rulman dəyişdirildi, ehtiyat hissə sifariş lazımdır" });
    qeyd.value = f.qeyd;
    qeyd.addEventListener("input", () => {
      f.qeyd = qeyd.value;
      qeyd.removeAttribute("aria-invalid");
    });
    const qeydBloku = el("div", { class: "sutun" },
      el("label", { class: "k", for: "tehvil-qeyd" }, "Növbəti növbəyə qeyd *"), qeyd, mut("Qeyd yoxdursa “yoxdur” yazın.", "sm"));
    const ai = aiXulase(qeyd, f);
    xulase.ai = ai.kart;

    /** Formanı yoxlayır və E1-ə göndəriləcək məlumatı yığır. tam = təhvil (hər şey məcburi), əks halda qaralama. */
    function topla(tam) {
      const xetalar = [];
      const production = [];
      let bosIstehsal = 0;
      for (const [kod, ad] of MEHSULLAR) {
        const deyer = String(f.istehsal[kod] || "").trim();
        if (!deyer) {
          bosIstehsal++;
          if (tam) istehsalInp[kod].setAttribute("aria-invalid", "true");
          continue;
        }
        const n = reqemOxu(deyer);
        if (isNaN(n) || n < 0) {
          xetalar.push(`${ad}: istehsalı kq ilə yazın (məs. 260 və ya 12,5)`);
          istehsalInp[kod].setAttribute("aria-invalid", "true");
          continue;
        }
        production.push({ product: kod, quantity_kg: n });
      }
      if (tam && bosIstehsal) xetalar.push("istehsalı hər məhsul üçün yazın (olmayıbsa 0)");
      if (!f.son) {
        xetalar.push("xəttdəki son məhsulu seçin");
        segQrupu.setAttribute("aria-invalid", "true");
      }
      const downtimeRecords = [];
      let dayanmaSehvi = false;
      for (const d of f.dayanmalar) {
        if (!d.sebeb.trim() && !d.bas && !d.son) continue; // boş sətir nəzərə alınmır
        let dogru = true;
        for (const [ad, sahe] of [["sebeb", d.sahe.sebeb], ["bas", d.sahe.bas], ["son", d.sahe.son]]) {
          if (!String(d[ad]).trim()) {
            sahe.setAttribute("aria-invalid", "true");
            dogru = false;
          }
        }
        if (dogru && vaxtMs(d.son) < vaxtMs(d.bas)) {
          d.sahe.son.setAttribute("aria-invalid", "true");
          dogru = false;
        }
        if (!dogru) {
          dayanmaSehvi = true;
          continue;
        }
        downtimeRecords.push({ reason: d.sebeb.trim(), started_at: d.bas + ":00", ended_at: d.son + ":00" });
      }
      if (dayanmaSehvi) xetalar.push("dayanma sətrini tamamlayın: səbəb, başlama, bitmə (bitmə başlamadan sonra)");
      if (tam && !f.qeyd.trim()) {
        xetalar.push("növbəti növbəyə qeyd yazın (yoxdursa “yoxdur”)");
        qeyd.setAttribute("aria-invalid", "true");
      }
      const melumat = { last_product: f.son, note: f.qeyd.trim(), downtime_records: downtimeRecords };
      if (production.length === MEHSULLAR.length) melumat.production = production;
      return { xetalar, melumat };
    }

    const xetaMesaji = (xetalar) => "Formanı tamamlayın: " + xetalar.join("; ") + ".";
    const ver = el("button", { type: "button", class: "btn p" }, "Təhvil ver");
    const saxla = el("button", { type: "button", class: "btn" }, "Qaralama saxla");
    const tesdiqYeri = el("div");
    saxla.addEventListener("click", () => isle(saxla, async () => {
      const { xetalar, melumat } = topla(false);
      if (xetalar.length) return mesaj("xeta", xetaMesaji(xetalar));
      await api("POST", "/api/shifts/handover/draft", melumat);
      mesaj("ugur", `Qaralama saxlanıldı · ${saat(indi())}.` +
        (melumat.production ? "" : " İstehsal tam yazılmayıb, ona görə qaralamaya düşmədi."));
    }));
    ver.addEventListener("click", () => {
      const { xetalar, melumat } = topla(true);
      if (xetalar.length) return mesaj("xeta", xetaMesaji(xetalar));
      mesajEl.replaceChildren();
      const beli = el("button", { type: "button", class: "btn p" }, "Bəli, təhvil ver");
      const xeyr = el("button", { type: "button", class: "btn" }, "Ləğv et");
      xeyr.addEventListener("click", () => {
        tesdiqYeri.replaceChildren();
        ver.focus();
      });
      beli.addEventListener("click", () => isle(beli, async () => {
        await api("POST", "/api/shifts/handover/submit", melumat);
        mesaj("ugur", `Növbə təhvil verildi · ${saat(indi())}. Növbəti briqadanın rəisi “Qəbul” bölməsində qəbul edəcək.`);
        await tehvilEkrani(true);
      }));
      tesdiqYeri.replaceChildren(el("div", { class: "nv-tesdiq sutun", role: "group", "aria-label": "Təhvili təsdiqləyin" },
        el("strong", null, "Növbə təhvil verilsin?"),
        el("span", null, "Bir əməliyyatda: vaxt yazılır, davam edən işlər “yarımçıq” olur, növbə “təhvildə” olur və forma bağlanır."),
        el("div", { class: "setir" }, beli, xeyr)));
      beli.focus();
    });

    return el("section", { class: "card nv-form sutun" },
      h && !h.submitted_at ? mut("Qaralama saxlanılıb, hələ təhvil verilməyib.", "sm") : null,
      el("div", { class: "nv-cut nv-cut-genis" }, istehsal, sonMehsul),
      dayanmalar,
      qeydBloku,
      el("div", { class: "setir" }, ver, saxla, ai.duyme, mut("* məcburi", "sm nv-uca")),
      tesdiqYeri);
  }

  /* ---------- F3 · AI xülasə (seçimli) ---------- */

  /** Qeydə yazılan istinad: “nasazlıq #12”, “çeklist P04/2”, “anbar SP-RUL-0003”. */
  const menbeAdi = (m, k) => (m ? m.label.charAt(0).toLocaleLowerCase("az") + m.label.slice(1) : k);
  const menbeChip = (m, k) => (m && m.url
    ? el("a", { class: "chip c-k nv-ai-menbe", href: m.url, target: "_blank", rel: "noopener" }, m.label)
    : chip(m ? m.label : k, "c-k"));

  /** EK04: “Növbə xülasəsi”. Bəndlər redaktə olunur; “Təsdiqlə” mətni qeyd sahəsinə əlavə edir.
   *  Bazaya yalnız E1-in “Qaralama saxla” və ya “Təhvil ver” yazır — təsdiqsiz heç nə yazılmır (F3). */
  function aiXulase(qeyd, f) {
    const konf = M.ai_xulase;
    const isLocal = konf && konf.provider === "local";
    const ic = el("div", { class: "sutun nv-ai-ic", "aria-live": "polite" });
    const kart = el("section", { class: "card sutun nv-ai" },
      el("div", { class: "nv-arali" }, el("h2", null, "Növbə xülasəsi")), ic);
    const izah = (...evvel) => ic.replaceChildren(...evvel,
      el("p", { class: "mut" }, "Növbə ərzində qeydə alınmış nasazlıqlar, görülən işlər, dayanmalar və anbar əməliyyatları əsasında avtomatik xülasə hazırlayın. Xülasəni redaktə edib təhvil qeydinə əlavə edə bilərsiniz."),
      konf ? mut(`Xülasə üsulu: ${isLocal ? "avtomatik məlumat emalı" : konf.model}`, "sm") : null);
    izah();

    const duyme = el("button", { type: "button", class: "btn" },
      isLocal ? "Avtomatik xülasə hazırla" : "AI ilə xülasə hazırla");
    duyme.addEventListener("click", () => isle(duyme, async () => {
      ic.replaceChildren(mut("Xülasə hazırlanır… Bir neçə saniyə çəkə bilər."));
      let d;
      try {
        d = await api("POST", "/api/shifts/summary", {});
      } catch (x) {
        if (x.kod === "UNAUTHORIZED") return;
        izah(bildiris(x.kod === "NO_SOURCES" ? "info" : "xeta", x.message));
        return;
      }
      qaralama(d);
    }));

    function qaralama(d) {
      const bendler = d.bullets.map((b) => ({ text: b.text, sources: b.sources }));
      const siyahi = el("ol", { class: "nv-ai-bendler" });
      const tesdiq = el("button", { type: "button", class: "btn p" }, "Təsdiqlə və qeydə əlavə et");
      const legv = el("button", { type: "button", class: "btn" }, "Ləğv et");
      const tesdiqYenile = () => { tesdiq.disabled = !bendler.some((b) => b.text.trim()); };
      function ciz() {
        siyahi.replaceChildren(...bendler.map((b, i) => {
          const ta = el("textarea", { class: "inp", rows: "2", maxlength: "400", "aria-label": `Bənd ${i + 1}` });
          ta.value = b.text;
          ta.addEventListener("input", () => { b.text = ta.value; tesdiqYenile(); });
          const sil = el("button", { type: "button", class: "btn s", "aria-label": `Bənd ${i + 1}-i sil` }, "Sil");
          sil.addEventListener("click", () => { bendler.splice(i, 1); ciz(); tesdiqYenile(); });
          return el("li", { class: "sutun nv-ai-bend" }, ta,
            el("div", { class: "nv-ai-menbeler" }, mut("Mənbə:", "sm"), b.sources.map((k) => menbeChip(d.sources[k], k)), sil));
        }));
      }
      legv.addEventListener("click", () => izah());
      tesdiq.addEventListener("click", () => {
        const setirler = bendler.filter((b) => b.text.trim()).map((b) =>
          `• ${b.text.trim()} (mənbə: ${b.sources.map((k) => menbeAdi(d.sources[k], k)).join(", ")})`);
        const kohne = qeyd.value.trim();
        qeyd.value = (kohne ? kohne + "\n" : "") + setirler.join("\n");
        f.qeyd = qeyd.value;
        qeyd.removeAttribute("aria-invalid");
        izah(bildiris("ugur", `${setirler.length} bənd qeydə əlavə edildi. “Qaralama saxla” və ya “Təhvil ver” basanda saxlanacaq.`));
        qeyd.focus();
      });
      ciz();
      tesdiqYenile();
      if (d.empty) {
        tesdiq.disabled = true;
        ic.replaceChildren(
          el("p", { class: "sm mut" }, "Bu növbə üzrə xülasəyə daxil ediləcək məlumat qeydə alınmayıb."),
          el("div", { class: "setir" }, tesdiq, legv),
          mut("Xülasə hazırlamaq üçün əvvəlcə növbə ardıcılığında qeyd, nasazlıq və ya anbar əməliyyatı əlavə edin.", "sm"));
      } else {
        ic.replaceChildren(
          el("p", { class: "sm mut" }, `Xülasə ${bendler.length} bənd hazırdır` + (d.dropped ? `; mənbəsi olmayan ${d.dropped} bənd atıldı` : "")
            + ". Redaktə edin, lazımsızı silin, sonra təsdiqləyin."),
          siyahi, el("div", { class: "setir" }, tesdiq, legv),
          mut("Təsdiqləməsəniz heç nə yazılmır. Təsdiqdən sonra mətn qeyd sahəsinə düşür; bazaya “Qaralama saxla” və ya “Təhvil ver” ilə yazılır.", "sm"));
      }
    }
    return { kart, duyme };
  }

  /* ---------- 7. Tarixçə ---------- */

  async function tarixceEkrani() {
    meta(mut(ROL === "BAS_MUH" ? "Bütün briqadalar" : `Briqada ${BRIQADA}`));
    const { shifts } = await api("GET", "/api/shifts/history?limit=100");
    if (!shifts.length) return goster(bosKart("Hələ növbə yoxdur", ""));
    const setirler = shifts.map((s) => {
      const p = pencere(s.started_at);
      let tehvil = "—";
      if (s.handover_submitted_at) {
        tehvil = `verildi ${gun(s.handover_submitted_at)} ${saat(s.handover_submitted_at)}` + (s.accepted_by_id ? " · qəbul edildi" : "");
      } else if (s.handover_id) {
        tehvil = "qaralama";
      }
      return el("tr", null,
        el("td", null, el("a", { href: "/novbe/tarixce/" + s.id }, "№" + s.id)),
        el("td", null, "Briqada " + s.brigade),
        el("td", null, p ? `${p.ad} · ${p.saat}` : "—"),
        el("td", null, tarix(s.started_at)),
        el("td", null, `${saat(s.started_at)}–${s.ended_at ? saat(s.ended_at) : "…"}`),
        el("td", null, qisaAd(s.supervisor_name)),
        el("td", null, statusChip(s.status)),
        el("td", null, tehvil));
    });
    goster(el("section", { class: "card" }, el("div", { class: "cedvel-qutu" },
      el("table", { class: "t nv-tarixce" },
        el("thead", null, el("tr", null,
          ["№", "Briqada", "Növbə", "Tarix", "Saat", "Növbə rəisi", "Status", "Təhvil"].map((t) => el("th", { scope: "col" }, t)))),
        el("tbody", null, setirler)))));
  }

  async function detalEkrani() {
    const geri = el("p", null, el("a", { href: "/novbe/tarixce" }, "← Tarixçə"));
    let tv;
    try {
      tv = await api("GET", "/api/shifts/" + Number(M.novbe_id));
    } catch (x) {
      if (x.status !== 403 && x.status !== 404) throw x;
      meta();
      return goster(geri, bosKart(x.message, ""));
    }
    const sh = tv.shift;
    const h = tv.handover;
    meta(statusChip(sh.status));
    const melumat = el("section", { class: "card sutun nv-sol-genis" },
      el("h2", null, `Briqada ${sh.brigade}` + (pencere(sh.started_at) ? ` · ${pencere(sh.started_at).ad} · ${pencere(sh.started_at).saat}` : "")),
      el("div", { class: "nv-cut" },
        fv("Başladı", `${tarix(sh.started_at)} ${saat(sh.started_at)}`),
        fv("Bitdi", sh.ended_at ? `${tarix(sh.ended_at)} ${saat(sh.ended_at)}` : "—"),
        fv("Növbə rəisi", sh.supervisor_name || "—")),
      h
        ? [el("h2", null, "Təhvil"),
          el("div", { class: "nv-cut" },
            fv("Verdi", h.submitted_at
              ? `${h.submitted_by ? h.submitted_by.name : "—"}, ${tarix(h.submitted_at)} ${saat(h.submitted_at)}`
              : "qaralama, təhvil verilməyib"),
            fv("Qəbul etdi", h.accepted_by ? `${h.accepted_by.name} (Briqada ${h.accepted_by.brigade})` : "—")),
          tehvilEsas(h), tehvilQeyd(h)]
        : el("p", { class: "mut" }, "Təhvil yazılmayıb."));
    goster(geri, el("div", { class: "nv-iki" }, melumat,
      tv.pending_review_items.length ? el("section", { class: "card sutun nv-sag" }, problemBloku(tv.pending_review_items)) : null));
  }

  /* ---------- 8. Başlanğıc ---------- */

  const EKRANLAR = {
    ceklist: ceklistEkrani, panel: panelEkrani, tehvil: () => tehvilEkrani(), tarixce: tarixceEkrani, detal: detalEkrani,
  };
  const ekran = EKRANLAR[M.ekran];
  if (ekran) {
    ekran().catch((x) => {
      goster(el("p", null, el("button", { type: "button", class: "btn", onclick: () => location.reload() }, "Yenidən yüklə")));
      xetaGoster(x);
    });
  }
})();

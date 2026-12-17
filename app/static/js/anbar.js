/* E5, E6, F5 · Anbar ekranları
 *
 * Hər əməliyyat anbar API-si ilədir (app/stock.py, docs/openapi/anbar.yaml); bu fayl bazaya toxunmur.
 * Ekranı templates/anbar/ekran.html-dəki #anbar-melumat seçir (anbar.py doldurur):
 *   qaliqlar  EK07  qalıq, min, max, rəf; minimumdan aşağılar qırmızı və başda; axtarış, kateqoriya, “yalnız aşağı”
 *   hereket   EK08  məxaric (texnik, nasazlıq kartından), mədaxil və düzəliş (anbardar), tarixçə (hamı)
 *   hesabat   F5    sifariş siyahısı (qalıq < min, miqdar = max − qalıq), sərfiyyat (hansı hissə, nə qədər, hansı qurğuya)
 * API, DOM və vaxt köməkçiləri static/js/ortaq.js-dədir. DOM yalnız element və mətn düyünləri ilə qurulur.
 */
(function () {
  "use strict";

  const kok = document.getElementById("anbar");
  const melumatEl = document.getElementById("anbar-melumat");
  if (!kok || !melumatEl) return;
  const M = JSON.parse(melumatEl.textContent);
  const Z = window.Zavod;
  const { el, chip, k, mut, fv, bildiris, saat, gun, isoGun, indi, qisaAd } = Z;
  const api = Z.apiYarat("/api/stock/csrf", M.login_url);
  const { mesajEl, mesaj, xetaGoster, goster, meta, bosKart, isle } = Z.ekranYarat(kok, document.getElementById("anbar-meta"));

  /* ---------- 1. Ümumi ---------- */

  const VEZIYYET = { below_min: ["Minimumdan aşağı", "c-r"], at_min: ["Minimumda", "c-o"], normal: ["Normal", "c-ok"] };
  const NOV = { issue: "Məxaric", receipt: "Mədaxil", adjustment: "Düzəliş", initial: "İlkin qalıq" };
  const SEKME_ADI = { mexaric: "Məxaric", medaxil: "Mədaxil", duzelis: "Düzəliş", tarixce: "Tarixçə" };
  const HERF = { ə: "e", ı: "i", ö: "o", ü: "u", ş: "s", ç: "c", ğ: "g" };
  const sade = (s) => String(s || "").toLocaleLowerCase("az").replace(/[əıöüşçğ]/g, (h) => HERF[h]);
  const veziyyetChip = (h) => chip(...(VEZIYYET[h.state] || ["—", "c-g"]));
  const isareli = (n) => (n > 0 ? "+" + n : String(n).replace("-", "−"));
  const vaxtYaz = (v) => `${gun(v)} ${saat(v)}`;
  const hereketUrl = (prm) => "/anbar/hereket?" + new URLSearchParams(prm);
  const tamEded = (s) => (/^\d+$/.test(String(s).trim()) ? Number(s) : NaN);
  const vaxtMeta = () => meta(mut(`${gun(indi())} · ${saat(indi())}`, "an-saat"));

  let hisseSorgusu = null;
  /** Hissələr və qalıqları; yazandan sonra təzələnir. */
  function hisseler(yenile) {
    if (yenile || !hisseSorgusu) {
      hisseSorgusu = api("GET", "/api/stock/parts").then((d) => d.parts);
      hisseSorgusu.catch(() => { hisseSorgusu = null; });
    }
    return hisseSorgusu;
  }

  function hisseSecimi(siyahi, secili, { id, esas, bos } = {}) {
    const secim = (h) => el("option", { value: h.code, selected: h.code === secili },
      `${h.code} · ${h.name} · rəf ${h.shelf || "—"} · qalıq ${h.balance} ${h.unit}`);
    const diger = siyahi.filter((h) => h.code !== esas).sort((a, b) => a.code.localeCompare(b.code));
    const esasH = siyahi.find((h) => h.code === esas);
    return el("select", { class: "sel an-genis", id, required: true },
      bos ? el("option", { value: "", selected: !secili }, bos) : null,
      esasH ? [el("optgroup", { label: "Komponentin əsas ehtiyat hissəsi" }, secim(esasH)),
        el("optgroup", { label: "Digər hissələr" }, diger.map(secim))] : diger.map(secim));
  }

  const sahe = (etiket, idsi, ...ic) => el("div", { class: "sutun an-sahe" }, el("label", { class: "k", for: idsi }, etiket), ...ic);

  /** Hərəkət sətrində nasazlıq: anbardarın nasazlıq modulu yoxdur, nömrə adi mətndir (C2, bölmə 8.4). */
  function nasazliqHucresi(m) {
    if (!m.fault) return mut("—");
    const f = m.fault;
    const no = M.nasazliq_url ? el("a", { href: M.nasazliq_url + f.id }, "#" + f.id) : el("span", null, "#" + f.id);
    return [no, el("span", { class: "mut sm an-blok" },
      [f.component_tag || f.equipment_tag, f.component_name || f.equipment_name].filter(Boolean).join(" "))];
  }

  function hereketSetri(m, vurgula) {
    return el("tr", { class: vurgula ? "an-vurgu" : null },
      el("td", { class: "an-vaxt" }, vaxtYaz(m.time)),
      el("td", null, el("b", null, m.part.code), el("span", { class: "an-blok" }, m.part.name)),
      el("td", null, NOV[m.type] || m.type),
      el("td", { class: "n " + (m.quantity > 0 ? "an-musbet" : "an-menfi") }, isareli(m.quantity)),
      el("td", null, nasazliqHucresi(m)),
      el("td", null, m.user ? qisaAd(m.user.name) : "—"),
      el("td", { class: "an-qeyd" }, m.note || ""));
  }

  const hereketBasligi = () => el("thead", null, el("tr", null,
    el("th", null, "Vaxt"), el("th", null, "Hissə"), el("th", null, "Növ"), el("th", { class: "n" }, "Miqdar"),
    el("th", null, "Nasazlıq"), el("th", null, "Kim"), el("th", null, "Qeyd")));

  /** EK08-in sağ sütunu: son hərəkətlər (bu nasazlığınkı vurğulanır); ilkin qalıqlar burada göstərilmir. */
  async function sonHereketler(vurgulaNasazliq) {
    const d = await api("GET", "/api/stock/moves?" + new URLSearchParams({ limit: "6", type: "receipt,issue,adjustment" }));
    return el("section", { class: "card sutun an-son" },
      el("div", { class: "an-arali" }, el("h2", null, "Son hərəkətlər"),
        el("button", { type: "button", class: "an-link", onclick: () => hereketSekmesiAc("tarixce") }, "Bütün tarixçə")),
      d.moves.length
        ? el("div", { class: "an-cedvel-ic" }, el("table", { class: "t an-hereketler" }, hereketBasligi(),
          el("tbody", null, d.moves.map((m) => hereketSetri(m, vurgulaNasazliq && m.fault && m.fault.id === vurgulaNasazliq)))))
        : mut("Hələ hərəkət yoxdur."));
  }

  /* ---------- 2. EK07 · Qalıqlar ---------- */

  async function qaliqlarEkrani() {
    vaxtMeta();
    const d = await api("GET", "/api/stock/parts");
    const axtar = el("input", { class: "inp an-axtar", type: "search", placeholder: "Kod və ya ad ilə axtar", value: M.ilkin.q, "aria-label": "Kod və ya ad ilə axtar" });
    const kat = el("select", { class: "sel", "aria-label": "Kateqoriya" }, el("option", { value: "" }, "Kateqoriya: hamısı"),
      d.categories.map((c) => el("option", { value: c, selected: c === M.ilkin.kateqoriya }, c)));
    const asagi = el("input", { type: "checkbox", id: "an-asagi", checked: M.ilkin.asagi });
    const govde = el("tbody");
    const alt = el("div", { class: "an-alt-setir" });

    const setir = (h) => el("tr", { class: h.state === "below_min" ? "an-asagi" : null },
      el("td", null, el("a", { class: "an-kod", href: hereketUrl({ sekme: "tarixce", hisse: h.code }) }, h.code)),
      el("td", null, h.name), el("td", null, h.category),
      el("td", { class: "n" }, el("b", null, String(h.balance))), el("td", null, h.unit),
      el("td", { class: "n" }, String(h.min)), el("td", { class: "n" }, String(h.max)),
      el("td", null, h.shelf || "—"), el("td", null, veziyyetChip(h)));

    function yenile() {
      const q = sade(axtar.value.trim());
      const secilen = d.parts.filter((h) => (!kat.value || h.category === kat.value)
        && (!asagi.checked || h.state === "below_min") && (!q || sade(h.code + " " + h.name).includes(q)));
      govde.replaceChildren(...(secilen.length ? secilen.map(setir)
        : [el("tr", null, el("td", { colspan: 9 }, mut("Seçimə uyğun hissə yoxdur.")))]));
      const s = d.summary;
      alt.replaceChildren(
        el("span", null, `${s.total} hissə · ${s.below_min} minimumdan aşağı · ${s.at_min} minimumda`
          + (secilen.length !== s.total ? ` · göstərilir: ${secilen.length}` : "")),
        el("span", null, "Qalıq = hərəkətlərin cəmi"));
      const u = new URL(location.href);
      for (const [ad, deyer] of [["q", axtar.value.trim()], ["kateqoriya", kat.value], ["asagi", asagi.checked ? "1" : ""]]) {
        if (deyer) u.searchParams.set(ad, deyer); else u.searchParams.delete(ad);
      }
      history.replaceState(null, "", u);
    }
    axtar.addEventListener("input", yenile);
    kat.addEventListener("change", yenile);
    asagi.addEventListener("change", yenile);

    const say = d.summary.below_min;
    goster(
      say ? bildiris("xeta", `${say} hissə minimumdan aşağıdır. Anbardar və baş mühəndis xəbərdar edilib.`) : null,
      el("div", { class: "an-suzgec" }, axtar, kat, el("label", { class: "an-yoxla", for: "an-asagi" }, asagi, "Yalnız minimumdan aşağı")),
      el("div", { class: "card an-cedvel" }, el("table", { class: "t" },
        el("thead", null, el("tr", null, el("th", null, "Kod"), el("th", null, "Ad"), el("th", null, "Kateqoriya"),
          el("th", { class: "n" }, "Qalıq"), el("th", null, "Vahid"), el("th", { class: "n" }, "Min"), el("th", { class: "n" }, "Max"),
          el("th", null, "Rəf"), el("th", null, "Vəziyyət"))),
        govde)),
      alt);
    yenile();
  }

  /* ---------- 3. EK08 · Hərəkət ---------- */

  let hereketSekmesiAc = () => {};

  async function hereketEkrani() {
    const f = M.nasazliq;
    meta(mut(`${gun(indi())} · ${saat(indi())}`, "an-saat"),
      f && f.id && M.nasazliq_url ? el("a", { class: "an-geri", href: M.nasazliq_url + f.id }, `← Nasazlıq #${f.id}-ə qayıt`) : null);
    let sekme = M.sekme;
    const tablar = el("nav", { class: "an-tablar", "aria-label": "Anbar hərəkəti" });
    const mezmun = el("div", { class: "an-mezmun" });
    const CIZ = { mexaric: mexaricSekmesi, medaxil: medaxilSekmesi, duzelis: duzelisSekmesi, tarixce: tarixceSekmesi };

    function tablariQur() {
      tablar.replaceChildren(...M.sekmeler.map((t) => el("button", {
        type: "button", class: "tab" + (t === sekme ? " on" : ""), "aria-current": t === sekme ? "page" : null,
        onclick: () => { mesajEl.replaceChildren(); hereketSekmesiAc(t); },
      }, SEKME_ADI[t])));
    }
    async function ciz() {
      mezmun.replaceChildren(mut("Yüklənir…"));
      const parca = await CIZ[sekme](f);
      mezmun.replaceChildren(...[parca].flat(Infinity).filter(Boolean));
    }
    hereketSekmesiAc = async (t) => {
      if (!M.sekmeler.includes(t)) return;
      sekme = t;
      const u = new URL(location.href);
      u.searchParams.set("sekme", t);
      history.replaceState(null, "", u);
      tablariQur();
      try { await ciz(); } catch (x) { xetaGoster(x); }
    };
    goster(M.sekmeler.length > 1 ? tablar : null, mezmun);
    tablariQur();
    await ciz();
  }

  /** Yazandan sonra: mesaj yuxarıda qalır, qalıqlar və cari sekmə təzələnir. */
  async function yazandanSonra(sekme, ...metn) {
    await hisseler(true);
    await hereketSekmesiAc(sekme);
    mesaj("ugur", ...metn);
  }

  /* 3.1 Məxaric: texnik, öz icradakı nasazlığının kartından (C2 bölmə 5, qərar 3) */
  async function mexaricSekmesi(f) {
    if (!f) {
      const d = await api("GET", "/api/faults?" + new URLSearchParams({ status: "in_progress", assigned_to_me: "true", limit: "20" }))
        .catch(() => ({ faults: [] }));
      return el("div", { class: "an-iki" },
        el("section", { class: "card sutun an-forma" }, el("h2", null, "Ehtiyat hissə nasazlıq kartından götürülür"),
          el("p", { class: "mut" }, "İcradakı işinizin kartında “+ Ehtiyat hissə götür” basın: hissə həmin nasazlığa bağlanır."),
          d.faults.length
            ? el("div", { class: "sutun an-isler" }, d.faults.map((x) => el("a", { class: "an-is", href: hereketUrl({ nasazliq: x.id }) },
              el("b", null, "#" + x.id), ` · ${x.equipment_tag}`, x.component_tag ? ` · ${x.component_tag}` : "", ` · ${x.fault_type_name || x.fault_code}`)))
            : mut("İcradakı işiniz yoxdur.")),
        await sonHereketler(null));
    }
    if (f.xeta) {
      return bosKart(`Nasazlıq #${f.id}`, f.xeta,
        M.nasazliq_url ? el("a", { class: "btn", href: M.nasazliq_url + f.id }, "Nasazlığın kartına qayıt") : null);
    }
    const siyahi = await hisseler();
    let secili = siyahi.some((h) => h.code === f.esas_hisse) ? f.esas_hisse : "";
    const sec = hisseSecimi(siyahi, secili, { id: "mx-hisse", esas: f.esas_hisse, bos: secili ? null : "Hissəni seçin" });
    const miqdar = el("input", { class: "inp an-miqdar", id: "mx-miqdar", type: "number", min: "1", step: "1", value: "1", inputmode: "numeric" });
    const vahid = el("span", { class: "mut" });
    const qaliq = el("div", { class: "an-qaliq", "aria-live": "polite" });
    const xeberdarliq = el("div");
    const gonder = el("button", { type: "button", class: "btn p" }, "Məxaric et");
    const kodlar = el("section", { class: "card an-kodlar" });
    const tap = () => siyahi.find((h) => h.code === sec.value);

    function yenile() {
      const h = tap();
      const n = tamEded(miqdar.value);
      vahid.textContent = h ? h.unit : "";
      xeberdarliq.replaceChildren();
      let olar = Boolean(h) && n >= 1;
      if (h) {
        const sonra = Number.isFinite(n) ? h.balance - n : h.balance;
        qaliq.replaceChildren(k("Qalıq", "span"), el("b", null, `${h.balance} → ${sonra}`), mut(` · min ${h.min}`));
        if (n > h.balance) {
          olar = false;
          xeberdarliq.replaceChildren(bildiris("xeta", `Anbarda ${h.balance} ${h.unit} var: bu qədər götürmək olmaz.`));
        } else if (n >= 1 && sonra < h.min) {
          xeberdarliq.replaceChildren(bildiris("xeta", "Qalıq minimumdan aşağı düşəcək. Anbardar və baş mühəndis xəbərdar ediləcək."));
        }
      } else {
        qaliq.replaceChildren(mut("Hissəni seçin."));
      }
      gonder.disabled = !olar;
      kodlar.replaceChildren(el("h2", null, "İki fərqli kod"), el("div", { class: "an-kod-iki" },
        fv("Komponent kodu · harada", el("b", null, f.komponent_tag || f.qurgu_tag),
          el("span", { class: "mut sm an-blok" }, `${f.komponent_ad || f.qurgu_ad}: zavodda bir yer. Qalığı yoxdur, nasazlıq ona açılır.`)),
        fv("Ehtiyat hissə kodu · nə", el("b", null, h ? h.code : "—"),
          el("span", { class: "mut sm an-blok" }, "Anbarda mal növü: qalıq, min, rəf. Məxaric ona yazılır."))));
    }
    sec.addEventListener("change", yenile);
    miqdar.addEventListener("input", yenile);
    gonder.addEventListener("click", () => isle(gonder, async () => {
      const h = tap();
      const n = tamEded(miqdar.value);
      const d = await api("POST", "/api/stock/issue", { fault_id: f.id, part_code: h.code, quantity: n });
      const p = d.part;
      await yazandanSonra("mexaric", `${p.code} · ${n} ${p.unit} məxaric edildi, nasazlıq #${f.id}-ə bağlandı. Qalıq: ${p.balance}, min ${p.min}.`,
        d.below_min ? " Minimumdan aşağıdır: anbardar və baş mühəndis xəbərdar edildi." : "",
        M.nasazliq_url ? [" ", el("a", { href: M.nasazliq_url + f.id }, `Nasazlıq #${f.id}-ə qayıt`)] : null);
    }));

    const esas = siyahi.find((h) => h.code === f.esas_hisse);
    const forma = el("section", { class: "card sutun an-forma" }, el("h2", null, "Ehtiyat hissə götür"),
      fv("Nasazlıq · komponent (harada)", el("span", { class: "an-sabit" },
        el("b", null, `#${f.id} · ${f.komponent_tag || f.qurgu_tag}`), ` ${f.komponent_ad || f.qurgu_ad} · ${f.nov_ad}`,
        mut(" · nasazlıqdan gəlir, dəyişmir"))),
      sahe("Ehtiyat hissə · anbardan nə götürülür *", "mx-hisse", sec,
        el("p", { class: "mut sm an-ipucu" }, esas
          ? `Komponentin əsas ehtiyat hissəsi ${esas.code} (${esas.name}) təklif olunur; təmirə başqası lazımdırsa, onu seçin.`
          : "Komponentin əsas ehtiyat hissəsi yoxdur: lazım olanı seçin.")),
      el("div", { class: "setir an-miqdar-setir" }, sahe("Miqdar *", "mx-miqdar", el("div", { class: "setir" }, miqdar, vahid)), qaliq),
      xeberdarliq,
      el("div", { class: "setir" }, gonder,
        M.nasazliq_url ? el("a", { class: "btn", href: M.nasazliq_url + f.id }, "Ləğv et") : null,
        el("a", { class: "an-link", href: "/anbar" }, "Qalıqlara bax")),
      el("p", { class: "mut sm" }, "Qalıq çatmırsa “Məxaric et” bağlıdır. Anbardar təsdiqləmir; səhər gecə məxaricini yoxlayır."));
    yenile();
    return el("div", { class: "an-iki" }, forma, el("div", { class: "sutun an-sag" }, await sonHereketler(f.id), kodlar));
  }

  /* 3.2 Mədaxil: anbardar (C2 bölmə 6) */
  async function medaxilSekmesi() {
    const siyahi = await hisseler();
    const sec = hisseSecimi(siyahi, M.ilkin.hisse, { id: "md-hisse", bos: "Hissəni seçin" });
    const miqdar = el("input", { class: "inp an-miqdar", id: "md-miqdar", type: "number", min: "1", step: "1", value: "1", inputmode: "numeric" });
    const vahid = el("span", { class: "mut" });
    const qeyd = el("input", { class: "inp", id: "md-qeyd", maxlength: "300", placeholder: "məs. qaimə № 1245, “Texnika” MMC" });
    const qaliq = el("div", { class: "an-qaliq", "aria-live": "polite" });
    const gonder = el("button", { type: "button", class: "btn p" }, "Mədaxil et");
    const tap = () => siyahi.find((h) => h.code === sec.value);
    function yenile() {
      const h = tap();
      const n = tamEded(miqdar.value);
      vahid.textContent = h ? h.unit : "";
      qaliq.replaceChildren(...(h ? [k("Qalıq", "span"), el("b", null, `${h.balance} → ${h.balance + (n >= 1 ? n : 0)}`), mut(` · min ${h.min}, max ${h.max}`),
        n >= 1 && h.balance + n > h.max ? el("span", { class: "an-blok an-diqqet" }, `Max-dan (${h.max}) çox olacaq.`) : null] : [mut("Hissəni seçin.")]));
      gonder.disabled = !(h && n >= 1 && qeyd.value.trim().length >= 3);
    }
    for (const x of [sec, miqdar, qeyd]) x.addEventListener("input", yenile);
    sec.addEventListener("change", yenile);
    gonder.addEventListener("click", () => isle(gonder, async () => {
      const h = tap();
      const n = tamEded(miqdar.value);
      const d = await api("POST", "/api/stock/receipt", { part_code: h.code, quantity: n, note: qeyd.value.trim() });
      await yazandanSonra("medaxil", `${d.part.code} · +${n} ${d.part.unit} mədaxil yazıldı. Qalıq: ${d.part.balance}.`);
    }));
    yenile();
    return el("div", { class: "an-iki" },
      el("section", { class: "card sutun an-forma" }, el("h2", null, "Anbara mədaxil"),
        sahe("Ehtiyat hissə *", "md-hisse", sec),
        el("div", { class: "setir an-miqdar-setir" }, sahe("Miqdar *", "md-miqdar", el("div", { class: "setir" }, miqdar, vahid)), qaliq),
        sahe("Sənəd və ya təchizatçı *", "md-qeyd", qeyd),
        el("div", { class: "setir" }, gonder, el("a", { class: "an-link", href: "/anbar" }, "Qalıqlara bax")),
        el("p", { class: "mut sm" }, "Hərəkət (+) yazılır; qalıq hərəkətlərin cəmidir.")),
      el("div", { class: "sutun an-sag" }, await sonHereketler(null)));
  }

  /* 3.3 Düzəliş: inventarizasiya fərqi, səbəb məcburi; köhnə hərəkət dəyişmir (C2 bölmə 6) */
  async function duzelisSekmesi() {
    const siyahi = await hisseler();
    const sec = hisseSecimi(siyahi, M.ilkin.hisse, { id: "dz-hisse", bos: "Hissəni seçin" });
    const faktiki = el("input", { class: "inp an-miqdar", id: "dz-faktiki", type: "number", min: "0", step: "1", inputmode: "numeric" });
    const sebeb = el("textarea", { class: "inp", id: "dz-sebeb", maxlength: "300", placeholder: "məs. sayımda 1 ədəd az çıxdı" });
    const sistem = el("b", null, "—");
    const ferqEl = el("b", null, "—");
    const gonder = el("button", { type: "button", class: "btn p" }, "Düzəlişi yaz");
    const tap = () => siyahi.find((h) => h.code === sec.value);
    function yenile() {
      const h = tap();
      const n = tamEded(faktiki.value);
      sistem.textContent = h ? `${h.balance} ${h.unit}` : "—";
      const ferq = h && Number.isFinite(n) ? n - h.balance : NaN;
      ferqEl.textContent = Number.isFinite(ferq) ? (ferq === 0 ? "0 · fərq yoxdur" : isareli(ferq)) : "—";
      ferqEl.className = ferq > 0 ? "an-musbet" : ferq < 0 ? "an-menfi" : "";
      gonder.disabled = !(Number.isFinite(ferq) && ferq !== 0 && sebeb.value.trim().length >= 5);
    }
    for (const x of [faktiki, sebeb]) x.addEventListener("input", yenile);
    sec.addEventListener("change", yenile);
    gonder.addEventListener("click", () => isle(gonder, async () => {
      const h = tap();
      const d = await api("POST", "/api/stock/adjustment", {
        part_code: h.code, actual_quantity: tamEded(faktiki.value), system_quantity: h.balance, reason: sebeb.value.trim(),
      }).catch(async (x) => {
        if (x.kod === "STOCK_CHANGED") await hisseler(true);
        throw x;
      });
      await yazandanSonra("duzelis", `${d.part.code} · düzəliş ${isareli(d.difference)} ${d.part.unit} yazıldı. Qalıq: ${d.part.balance}.`);
    }));
    yenile();
    return el("div", { class: "an-iki" },
      el("section", { class: "card sutun an-forma" }, el("h2", null, "İnventarizasiya düzəlişi"),
        sahe("Ehtiyat hissə *", "dz-hisse", sec),
        el("div", { class: "an-uc" }, fv("Sistemdə", sistem), sahe("Faktiki say *", "dz-faktiki", faktiki), fv("Fərq", ferqEl)),
        sahe("Səbəb *", "dz-sebeb", sebeb),
        el("div", { class: "setir" }, gonder),
        el("p", { class: "mut sm" }, "Köhnə hərəkət silinmir və dəyişdirilmir: fərq ayrıca düzəliş kimi yazılır.")),
      el("div", { class: "sutun an-sag" }, await sonHereketler(null)));
  }

  /* 3.4 Tarixçə: hamı oxuyur; anbardar səhər gecə məxaricini yoxlayır (C2 bölmə 5.6) */
  async function tarixceSekmesi() {
    const siyahi = await hisseler();
    const s = { hisse: M.ilkin.hisse, nov: "", since: "", until: "", offset: 0 };
    const hisseSec = el("select", { class: "sel", "aria-label": "Hissə" }, el("option", { value: "" }, "Hissə: hamısı"),
      siyahi.slice().sort((a, b) => a.code.localeCompare(b.code)).map((h) => el("option", { value: h.code, selected: h.code === s.hisse }, `${h.code} · ${h.name}`)));
    const novSec = el("select", { class: "sel", "aria-label": "Növ" }, el("option", { value: "" }, "Növ: hamısı"),
      Object.entries(NOV).map(([a, ad]) => el("option", { value: a }, ad)));
    const since = el("input", { class: "inp an-vaxt-sahe", type: "datetime-local", "aria-label": "Başlanğıc" });
    const until = el("input", { class: "inp an-vaxt-sahe", type: "datetime-local", "aria-label": "Son" });
    const basliq = el("div");
    const govde = el("tbody");
    const alt = el("div", { class: "an-alt-setir" });
    const dahaCox = el("button", { type: "button", class: "btn" }, "Daha çox");
    let cem = 0;

    async function yukle(elaveEt) {
      s.offset = elaveEt ? s.offset + 50 : 0;
      const prm = { limit: "50", offset: String(s.offset) };
      if (hisseSec.value) prm.part_code = hisseSec.value;
      if (novSec.value) prm.type = novSec.value;
      if (since.value) prm.since = since.value;
      if (until.value) prm.until = until.value;
      const d = await api("GET", "/api/stock/moves?" + new URLSearchParams(prm));
      cem = d.total;
      const setirler = d.moves.map((m) => hereketSetri(m, false));
      if (elaveEt) govde.append(...setirler);
      else govde.replaceChildren(...(setirler.length ? setirler : [el("tr", null, el("td", { colspan: 7 }, mut("Seçimə uyğun hərəkət yoxdur.")))]));
      const gosterilen = govde.querySelectorAll("tr").length;
      dahaCox.hidden = gosterilen >= cem;
      alt.replaceChildren(el("span", null, `${cem} hərəkət` + (gosterilen < cem ? ` · göstərilir: ${gosterilen}` : "")), el("span", null, "Hərəkət silinmir və dəyişdirilmir"));
      const h = siyahi.find((x) => x.code === hisseSec.value);
      basliq.replaceChildren(h ? el("section", { class: "card an-hisse-basliq" },
        el("div", { class: "an-arali" }, el("h2", null, `${h.code} · ${h.name}`), veziyyetChip(h)),
        el("div", { class: "an-hisse-melumat" }, fv("Qalıq", el("b", null, `${h.balance} ${h.unit}`)), fv("Min / max", `${h.min} / ${h.max}`),
          fv("Rəf", h.shelf || "—"), fv("Kateqoriya", h.category))) : null);
    }
    const tezele = () => yukle(false).catch(xetaGoster);
    for (const x of [hisseSec, novSec, since, until]) x.addEventListener("change", tezele);
    dahaCox.addEventListener("click", () => isle(dahaCox, () => yukle(true)));
    const gece = M.anbardar ? el("button", {
      type: "button", class: "btn", onclick: () => {
        // Dünən 15:00 → bu gün 07:00: axşam və gecə növbələrinin məxarici (anbardar gündüzdür)
        since.value = `${isoGun(new Date(Date.now() - 86400000).toISOString())}T15:00`;
        until.value = `${isoGun(indi())}T07:00`;
        novSec.value = "issue";
        tezele();
      },
    }, "Gecə məxarici") : null;
    const temizle = el("button", { type: "button", class: "an-link", onclick: () => {
      hisseSec.value = ""; novSec.value = ""; since.value = ""; until.value = ""; tezele();
    } }, "Filtrləri sıfırla");
    await yukle(false);
    return [basliq,
      el("div", { class: "an-suzgec" }, hisseSec, novSec, el("label", { class: "an-vaxt-etiket" }, "Başlanğıc", since),
        el("label", { class: "an-vaxt-etiket" }, "Son", until), gece, temizle),
      el("div", { class: "card an-cedvel" }, el("table", { class: "t an-hereketler" }, hereketBasligi(), govde)),
      alt, el("div", { class: "setir" }, dahaCox)];
  }

  /* ---------- 4. F5 · Hesabat ---------- */

  async function hesabatEkrani() {
    vaxtMeta();
    const capEt = document.getElementById("cap-et");
    if (capEt) capEt.addEventListener("click", () => window.print());
    const sifaris = await api("GET", "/api/stock/orders");
    const bu = isoGun(indi());
    const since = el("input", { class: "inp an-tarix", type: "date", value: isoGun(new Date(Date.now() - 29 * 86400000).toISOString()), "aria-label": "Başlanğıc" });
    const until = el("input", { class: "inp an-tarix", type: "date", value: bu, "aria-label": "Son" });
    const serfiyyat = el("div", { class: "sutun" });

    const cemler = Object.entries(sifaris.totals).map(([v, n]) => `${n} ${v}`).join(", ");
    const sifarisKarti = el("section", { class: "card sutun an-hesabat-kart" },
      el("div", { class: "an-arali" }, el("h2", null, "Sifariş siyahısı"), mut("qalıq < min · sifariş = max − qalıq", "sm")),
      sifaris.orders.length
        ? [el("div", { class: "an-cedvel-ic" }, el("table", { class: "t" },
          el("thead", null, el("tr", null, el("th", null, "Kod"), el("th", null, "Ad"), el("th", { class: "n" }, "Qalıq"), el("th", { class: "n" }, "Min"),
            el("th", { class: "n" }, "Max"), el("th", { class: "n" }, "Sifariş"), el("th", null, "Vahid"), el("th", null, "Rəf"))),
          el("tbody", null, sifaris.orders.map((h) => el("tr", null,
            el("td", null, el("a", { class: "an-kod", href: hereketUrl({ sekme: "tarixce", hisse: h.code }) }, h.code)), el("td", null, h.name),
            el("td", { class: "n an-menfi" }, String(h.balance)), el("td", { class: "n" }, String(h.min)), el("td", { class: "n" }, String(h.max)),
            el("td", { class: "n" }, el("b", null, String(h.order_quantity))), el("td", null, h.unit), el("td", null, h.shelf || "—")))))),
          el("div", { class: "an-alt-setir" }, el("span", null, `${sifaris.count} hissə · sifariş: ${cemler}`),
            el("span", null, "Siyahı “Anbar qalıqları”ndakı “Minimumdan aşağı” hissələrdir"))]
        : mut("Minimumdan aşağı hissə yoxdur: sifariş lazım deyil."));

    async function serfiyyatYukle() {
      const d = await api("GET", "/api/stock/consumption?" + new URLSearchParams({ since: since.value, until: until.value }));
      const setirler = [];
      for (const p of d.by_part) {
        setirler.push(el("tr", { class: "an-qrup" },
          el("td", null, el("b", null, p.part.code), " ", p.part.name), el("td", null, mut("cəmi")),
          el("td", { class: "n" }, el("b", null, `${p.quantity} ${p.part.unit}`)), el("td", { class: "n" }, String(p.issues))));
        for (const r of d.rows.filter((x) => x.part.code === p.part.code)) {
          setirler.push(el("tr", null, el("td", null),
            el("td", null, r.equipment ? `${r.equipment.tag} ${r.equipment.name || ""}` : mut("nasazlığa bağlı deyil")),
            el("td", { class: "n" }, `${r.quantity} ${r.part.unit}`), el("td", { class: "n" }, String(r.issues))));
        }
      }
      serfiyyat.replaceChildren(setirler.length
        ? el("div", { class: "an-cedvel-ic" }, el("table", { class: "t an-serfiyyat" },
          el("thead", null, el("tr", null, el("th", null, "Hissə"), el("th", null, "Qurğu"), el("th", { class: "n" }, "Miqdar"), el("th", { class: "n" }, "Məxaric sayı"))),
          el("tbody", null, setirler)))
        : mut("Bu dövrdə məxaric olmayıb."),
      el("div", { class: "an-alt-setir" }, el("span", null, `${tarixYaz(d.since)} – ${tarixYaz(d.until)} · ${d.total_issues} məxaric`),
        el("span", null, "Yalnız məxaric sayılır; düzəliş sərfiyyat deyil")));
    }
    const tarixYaz = (s) => s.split("-").reverse().join(".");
    const yenile = () => serfiyyatYukle().catch(xetaGoster);
    since.addEventListener("change", yenile);
    until.addEventListener("change", yenile);
    await serfiyyatYukle();
    goster(sifarisKarti, el("section", { class: "card sutun an-hesabat-kart" },
      el("div", { class: "an-arali" }, el("h2", null, "Sərfiyyat: hansı hissə, nə qədər, hansı qurğuya"),
        el("div", { class: "setir an-tarixler" }, el("label", { class: "an-vaxt-etiket" }, "Başlanğıc", since), el("label", { class: "an-vaxt-etiket" }, "Son", until))),
      serfiyyat));
  }

  /* ---------- 5. Başlanğıc ---------- */

  const EKRANLAR = { qaliqlar: qaliqlarEkrani, hereket: hereketEkrani, hesabat: hesabatEkrani };
  const ekran = EKRANLAR[M.ekran];
  if (ekran) {
    ekran().catch((x) => {
      goster(el("p", null, el("button", { type: "button", class: "btn", onclick: () => location.reload() }, "Yenidən yüklə")));
      xetaGoster(x);
    });
  }
})();

/* Ekranların ortaq köməkçiləri (T5): E2 (novbe.js) və E4 (nasazliq.js) bunu işlədir.
 *
 *   apiYarat(csrfYolu, loginUrl)  E1/E4 JSON API: CSRF tokeni, 401 → giriş səhifəsi, xətada API-nin mesajı
 *   el, chip, k, mut, fv, bildiris DOM yalnız element və mətn düyünləri ilə qurulur: istifadəçi mətni HTML kimi işləmir
 *   ekranYarat(kok, metaEl)        mesaj yeri, ekranı göstərmək, başlıq yanındakı məlumat, düymə işi
 *   saat, gun, tarix, ...          hər yerdə Bakı vaxtı
 *
 * Səhifədə novbe.js və ya nasazliq.js-dən əvvəl yüklənir (hər ikisi defer).
 */
window.Zavod = (function () {
  "use strict";

  /* ---------- API ---------- */

  class ApiXetasi extends Error {
    constructor(status, kod, metn) {
      super(metn);
      this.status = status;
      this.kod = kod;
    }
  }

  /** API çağıran funksiya qaytarır: api(metod, yol, body) → uğurda `data`, xətada ApiXetasi. */
  function apiYarat(csrfYolu, loginUrl) {
    let token = null;

    async function csrf() {
      if (!token) token = (await api("GET", csrfYolu)).csrf_token;
      return token;
    }

    async function api(metod, yol, body, tekrar) {
      const secim = { method: metod, credentials: "same-origin", headers: { Accept: "application/json" } };
      if (metod !== "GET") {
        secim.headers["Content-Type"] = "application/json";
        secim.headers["X-CSRF-Token"] = await csrf();
        secim.body = JSON.stringify(body || {});
      }
      let cavab;
      try {
        cavab = await fetch(yol, secim);
      } catch (e) {
        throw new ApiXetasi(0, "SEBEKE", "Serverə qoşulmaq olmadı. Şəbəkəni yoxlayıb yenidən cəhd edin.");
      }
      if (cavab.status === 401) {
        location.assign(loginUrl + "?next=" + encodeURIComponent(location.pathname + location.search));
        throw new ApiXetasi(401, "UNAUTHORIZED", "Sessiya bitib, yenidən daxil olun.");
      }
      let json = null;
      try {
        json = await cavab.json();
      } catch (e) {
        json = null;
      }
      if (cavab.ok && json && json.success) return json.data || {};
      const xeta = (json && json.error) || {};
      if (xeta.code === "CSRF_INVALID" && metod !== "GET" && !tekrar) {
        token = null; // sessiya yenilənibsə tokeni bir dəfə təzələ
        return api(metod, yol, body, true);
      }
      throw new ApiXetasi(cavab.status, xeta.code || "HTTP_" + cavab.status,
        xeta.message || "Gözlənilməz xəta (" + cavab.status + ").");
    }

    return api;
  }

  /* ---------- DOM ---------- */

  function el(teq, atr, ...usaqlar) {
    const e = document.createElement(teq);
    for (const [ad, deyer] of Object.entries(atr || {})) {
      if (deyer == null || deyer === false) continue;
      if (ad === "class") e.className = deyer;
      else if (ad === "value") e.value = deyer;
      else if (ad.startsWith("on") && typeof deyer === "function") e.addEventListener(ad.slice(2), deyer);
      else e.setAttribute(ad, deyer === true ? "" : String(deyer));
    }
    for (const u of usaqlar.flat(Infinity)) {
      if (u == null || u === false || u === "") continue;
      e.append(u instanceof Node ? u : String(u));
    }
    return e;
  }

  const chip = (metn, sinif) => el("span", { class: "chip " + sinif }, metn);
  const k = (metn, teq) => el(teq || "h3", { class: "k" }, metn);
  const mut = (metn, sinif) => el("span", { class: "mut" + (sinif ? " " + sinif : "") }, metn);
  const fv = (etiket, ...deyer) => el("div", { class: "fv" }, k(etiket), el("span", null, ...deyer));
  const bildiris = (nov, ...metn) =>
    el("div", { class: "bildiris bildiris--" + nov, role: nov === "xeta" ? "alert" : null }, ...metn);

  /** Ekranın ümumi hissələri: yuxarıda mesaj yeri, gövdə, başlıq yanındakı məlumat. */
  function ekranYarat(kok, metaEl) {
    const mesajEl = el("div", { class: "mesajlar", "aria-live": "polite" });

    function mesaj(nov, ...metn) {
      mesajEl.replaceChildren(bildiris(nov, ...metn));
      mesajEl.scrollIntoView({ block: "nearest" });
    }

    function xetaGoster(x) {
      if (x && x.kod === "UNAUTHORIZED") return;
      if (!(x instanceof ApiXetasi)) console.error(x);
      mesaj("xeta", (x && x.message) || "Gözlənilməz xəta.");
    }

    function goster(...parcalar) {
      kok.replaceChildren(mesajEl, ...parcalar.flat(Infinity).filter(Boolean));
    }

    function meta(...parcalar) {
      if (metaEl) metaEl.replaceChildren(...parcalar.flat(Infinity).filter(Boolean));
    }

    function bosKart(basliq, metn, ...elave) {
      return el("section", { class: "card bos-kart sutun" }, el("h2", null, basliq),
        metn ? el("p", { class: "mut" }, metn) : null, ...elave);
    }

    /** Düymə basılanda: iş bitənə qədər düymə bağlı qalır (iki dəfə göndərilməsin), xəta yuxarıda yazılır. */
    async function isle(duyme, is) {
      if (duyme.disabled) return;
      duyme.disabled = true;
      duyme.setAttribute("aria-busy", "true");
      try {
        await is();
      } catch (x) {
        xetaGoster(x);
      } finally {
        duyme.disabled = false;
        duyme.removeAttribute("aria-busy");
      }
    }

    return { mesajEl, mesaj, xetaGoster, goster, meta, bosKart, isle };
  }

  /* ---------- Vaxt: hər yerdə Bakı vaxtı ---------- */

  const BAKI_FORMATI = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Baku", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });

  function hisseler(deyer) {
    if (!deyer) return null;
    const s = String(deyer);
    const m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(s);
    if (m && !/(Z|[+-]\d{2}:?\d{2})$/.test(s)) {
      // Saat qurşağı yazılmayıb: API belə vaxtı Bakı vaxtı sayır, olduğu kimi oxunur
      return { year: m[1], month: m[2], day: m[3], hour: m[4], minute: m[5] };
    }
    const t = new Date(s);
    if (isNaN(t)) return null;
    const p = {};
    for (const x of BAKI_FORMATI.formatToParts(t)) p[x.type] = x.value;
    return p;
  }

  const saat = (v) => { const p = hisseler(v); return p ? p.hour + ":" + p.minute : "—"; };
  const gun = (v) => { const p = hisseler(v); return p ? p.day + "." + p.month : "—"; };
  const tarix = (v) => { const p = hisseler(v); return p ? p.day + "." + p.month + "." + p.year : "—"; };
  const isoGun = (v) => { const p = hisseler(v); return p ? `${p.year}-${p.month}-${p.day}` : ""; };
  const inputVaxti = (v) => { const p = hisseler(v); return p ? `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}` : ""; };
  const indi = () => new Date().toISOString();

  /** Bakı vaxtının hissələrindən müqayisə üçün millisaniyə (saat qurşağı olan və olmayan vaxtlar eyni şkalada). */
  function vaxtMs(v) {
    const p = hisseler(v);
    return p ? Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute) : null;
  }

  function deqiqe(bas, son) {
    const a = vaxtMs(bas);
    const b = vaxtMs(son);
    return a == null || b == null ? 0 : Math.max(0, Math.round((b - a) / 60000));
  }

  /* ---------- Ad və rəqəm ---------- */

  /** “Elvin Məmmədov” → “Elvin M.” (eskizlərdəki kimi). */
  function qisaAd(ad) {
    const h = String(ad || "").trim().split(/\s+/).filter(Boolean);
    return h.length < 2 ? h[0] || "" : h[0] + " " + h[h.length - 1][0] + ".";
  }

  function reqemYaz(x) {
    const n = Number(x);
    return Number.isFinite(n) ? String(Math.round(n * 100) / 100).replace(".", ",") : "—";
  }

  /** “42,5” və “42.5” → 42.5; boş və ya səhv → NaN. */
  function reqemOxu(s) {
    const t = String(s == null ? "" : s).trim().replace(",", ".");
    return /^-?\d+(\.\d+)?$/.test(t) ? Number(t) : NaN;
  }

  return {
    ApiXetasi, apiYarat, el, chip, k, mut, fv, bildiris, ekranYarat,
    hisseler, saat, gun, tarix, isoGun, inputVaxti, indi, vaxtMs, deqiqe, qisaAd, reqemYaz, reqemOxu,
  };
})();

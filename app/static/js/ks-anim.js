// KakaoOS · analitika animasiyaları
//  - KPI rəqəmləri 0-dan sayaraq böyüyür (məlumat gələndə avtomatik)
//  - xətt qrafikləri soldan sağa "çəkilir", sütunlar böyüyür
//  - donut qrafiklər (window.ksDonut)
// Animasiyalar `prefers-reduced-motion` açıq olanda söndürülür.
(function () {
  "use strict";
  var azHereket = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var main = document.getElementById("mezmun");
  if (!main) return;

  /* ---------- 1. Rəqəm sayğacı ---------- */
  var SAY_SEL = ".big, .kpi-box-num, .mttr-value, .sv, .ks-count";
  var RE = /^(\s*)(-?\d[\d\s.,]*)(.*)$/;

  function parse(str) {
    var m = String(str).match(RE);
    if (!m) return null;
    var raw = m[2].trim();
    var sep = /\d \d/.test(raw) ? " " : /\d,\d{3}(\D|$)/.test(raw) ? "," : "";
    var dec = 0, num;
    if (sep) {
      num = parseFloat(raw.split(sep).join(""));
    } else {
      var norm = raw.replace(",", ".");
      var d = norm.split(".")[1];
      dec = d ? d.length : 0;
      num = parseFloat(norm);
    }
    if (!isFinite(num)) return null;
    return { pre: m[1], num: num, dec: dec, sep: sep, post: m[3] };
  }
  function fmt(p, v) {
    var s = v.toFixed(p.dec);
    if (p.sep) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, p.sep);
    return p.pre + s + p.post;
  }
  function say(el) {
    if (el._ksBusy) return;
    var son = el.textContent;
    if (son === el._ksSon) return;
    var p = parse(son);
    el._ksSon = son;
    if (!p || p.num === 0 || azHereket) return;
    var t0 = performance.now(), dur = Math.min(1600, 700 + Math.log10(Math.abs(p.num) + 1) * 250);
    el._ksBusy = true;
    el.classList.add("ks-counting");
    (function addim(t) {
      var k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
      el.textContent = k < 1 ? fmt(p, p.num * e) : son;
      if (k < 1) requestAnimationFrame(addim);
      else { el._ksBusy = false; el.classList.remove("ks-counting"); el.classList.add("ks-counted"); }
    })(t0);
  }

  /* ---------- 2. Qrafiklərin "çəkilməsi" ---------- */
  function cek(svg) {
    if (azHereket || !svg || svg._ksT) return;
    svg._ksT = setTimeout(function () {
      svg._ksT = null;
      svg.classList.remove("ks-reveal");
      void svg.getBoundingClientRect();
      svg.classList.add("ks-reveal");
    }, 30);
  }
  var QRAFIK_SEL = "#trend-svg, .kpi-spark svg, svg.ks-chart, .ks-donut svg";

  /* ---------- Müşahidəçi: məlumat gəldikcə tətbiq et ---------- */
  function yoxla(node) {
    if (!node || node.nodeType !== 1) node = node && node.parentElement;
    if (!node) return;
    var s = node.closest && node.closest(SAY_SEL);
    if (s) say(s);
    if (node.querySelectorAll) node.querySelectorAll(SAY_SEL).forEach(say);
    var g = node.closest && node.closest("svg");
    if (g && g.matches(QRAFIK_SEL)) cek(g);
    if (node.querySelectorAll) node.querySelectorAll(QRAFIK_SEL).forEach(cek);
  }
  new MutationObserver(function (list) {
    list.forEach(function (m) {
      yoxla(m.target);
      m.addedNodes && m.addedNodes.forEach(function (n) { if (n.nodeType === 1) yoxla(n); });
    });
  }).observe(main, { childList: true, subtree: true, characterData: true });
  main.querySelectorAll(SAY_SEL).forEach(say);

  /* ---------- 3. Donut qrafik ---------- */
  window.ksDonut = function (box, items, merkezAd) {
    var cem = items.reduce(function (s, x) { return s + (x.value || 0); }, 0);
    box.classList.add("ks-donut");
    box.classList.remove("chart-placeholder");
    if (!cem) { box.textContent = "Məlumat yoxdur."; return; }
    var R = 54, C = 2 * Math.PI * R, ofs = 0;
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 140 140");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", items.map(function (x) { return x.label + ": " + x.value; }).join(", "));
    var bg = document.createElementNS(NS, "circle");
    bg.setAttribute("cx", 70); bg.setAttribute("cy", 70); bg.setAttribute("r", R);
    bg.setAttribute("fill", "none"); bg.setAttribute("stroke", "var(--xett)"); bg.setAttribute("stroke-width", 16);
    svg.appendChild(bg);
    items.forEach(function (x, i) {
      if (!x.value) return;
      var len = C * x.value / cem;
      var c = document.createElementNS(NS, "circle");
      c.setAttribute("cx", 70); c.setAttribute("cy", 70); c.setAttribute("r", R);
      c.setAttribute("fill", "none"); c.setAttribute("stroke", x.color); c.setAttribute("stroke-width", 16);
      c.setAttribute("stroke-dasharray", Math.max(0, len - 2) + " " + C);
      c.setAttribute("stroke-dashoffset", -ofs);
      c.setAttribute("transform", "rotate(-90 70 70)");
      c.setAttribute("class", "ks-seg");
      c.style.setProperty("--len", Math.max(0, len - 2));
      c.style.setProperty("--C", C);
      c.style.animationDelay = (0.15 + i * 0.18) + "s";
      var tt = document.createElementNS(NS, "title");
      tt.textContent = x.label + ": " + x.value + " (" + Math.round(100 * x.value / cem) + "%)";
      c.appendChild(tt);
      svg.appendChild(c);
      ofs += len;
    });
    var wrap = document.createElement("div");
    wrap.className = "ks-donut-wrap";
    var ring = document.createElement("div");
    ring.className = "ks-donut-ring";
    ring.appendChild(svg);
    var mid = document.createElement("div");
    mid.className = "ks-donut-mid";
    mid.innerHTML = '<b class="ks-count">' + cem + "</b><span>" + (merkezAd || "cəmi") + "</span>";
    ring.appendChild(mid);
    var leg = document.createElement("ul");
    leg.className = "ks-legend";
    items.forEach(function (x, i) {
      var li = document.createElement("li");
      li.style.animationDelay = (0.3 + i * 0.12) + "s";
      li.innerHTML = '<i style="background:' + x.color + '"></i><span></span><b></b><em></em>';
      li.children[1].textContent = x.label;
      li.children[2].textContent = x.value;
      li.children[3].textContent = Math.round(100 * x.value / cem) + "%";
      leg.appendChild(li);
    });
    wrap.appendChild(ring);
    wrap.appendChild(leg);
    box.replaceChildren(wrap);
  };
})();

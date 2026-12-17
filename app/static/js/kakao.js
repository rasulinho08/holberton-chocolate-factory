// KakaoOS · tema keçidi, ⌘K komanda paneli, toast, AI nasazlıq bildirişi (səs + foto)
(function () {
  "use strict";

  var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[c];
    });
  }
  function toast(msg) {
    var t = document.createElement("div");
    t.className = "ks-toast"; t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, 2600);
  }
  window.ksToast = toast;

  /* ---------- 1. Tema ---------- */
  function temaQoy(t) {
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("ks-tema", t); } catch (e) {}
  }
  function temaDeyis() {
    var cari = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    temaQoy(cari);
    toast(cari === "dark" ? "🌙 Qaranlıq rejim" : "☀️ İşıqlı rejim");
  }
  var tb = document.getElementById("theme-toggle");
  if (tb) tb.addEventListener("click", temaDeyis);

  /* ---------- 2. ⌘K komanda paneli ---------- */
  var scrim = document.getElementById("cmdk");
  var inp = document.getElementById("cmdk-inp");
  var list = document.getElementById("cmdk-list");
  var openBtn = document.getElementById("cmdk-open");
  if (scrim && inp && list) {
    var sabit = [];
    try {
      JSON.parse(document.getElementById("cmdk-menyu").textContent || "[]").forEach(function (g) {
        (g.bendler || []).forEach(function (b) { sabit.push({ grp: "Səhifələr", ic: "↗", ad: b.ad, alt: b.url, url: b.url }); });
      });
    } catch (e) {}
    var emrler = [
      { grp: "Əmrlər", ic: "📺", ad: "Canlı TV / Rəqəmsal əkiz", alt: "/tv", url: "/tv" },
      { grp: "Əmrlər", ic: "🎙", ad: "Səslə nasazlıq bildir (AI)", alt: "AI", run: function () { window.ksAiFault && window.ksAiFault(true); } },
      { grp: "Əmrlər", ic: "📷", ad: "Fotoyla nasazlıq bildir (AI)", alt: "AI", run: function () { window.ksAiFault && window.ksAiFault(false); } },
      { grp: "Əmrlər", ic: "＋", ad: "Yeni nasazlıq (forma)", alt: "/nasazliq/yeni", url: "/nasazliq/yeni" },
      { grp: "Əmrlər", ic: "📄", ad: "Avto hesabat (PDF)", alt: "/hesabat/avto", url: "/hesabat/avto" },
      { grp: "Əmrlər", ic: "🌓", ad: "İşıqlı / qaranlıq rejim", alt: "tema", run: temaDeyis },
      { grp: "Əmrlər", ic: "✦", ad: "Köməkçini aç", alt: "AI", run: function () { window.KakaoChat && window.KakaoChat.ac(); } },
    ];
    var items = [], sel = 0, tmr = null, seq = 0;

    function cek(arr) {
      list.innerHTML = "";
      items = arr;
      if (!arr.length) { list.innerHTML = '<div class="cmdk-empty">Heç nə tapılmadı</div>'; return; }
      var grp = null;
      arr.forEach(function (it, i) {
        if (it.grp !== grp) {
          grp = it.grp;
          var h = document.createElement("div"); h.className = "cmdk-grp"; h.textContent = grp; list.appendChild(h);
        }
        var b = document.createElement("button");
        b.type = "button"; b.className = "cmdk-it" + (i === sel ? " sel" : ""); b.setAttribute("role", "option");
        b.innerHTML = '<span class="cmdk-ic">' + esc(it.ic) + "</span><span>" + esc(it.ad) + '</span><span class="cmdk-sub">' + esc(it.alt || "") + "</span>";
        b.addEventListener("mouseenter", function () { sel = i; isiqla(); });
        b.addEventListener("click", function () { icra(it); });
        list.appendChild(b);
      });
    }
    function isiqla() {
      var bs = list.querySelectorAll(".cmdk-it");
      bs.forEach(function (b, i) { b.classList.toggle("sel", i === sel); });
      if (bs[sel]) bs[sel].scrollIntoView({ block: "nearest" });
    }
    function icra(it) {
      bagla();
      if (it.run) it.run(); else if (it.url) location.assign(it.url);
    }
    function filtr(q) {
      var n = q.toLowerCase();
      var lokal = emrler.concat(sabit).filter(function (x) { return !n || x.ad.toLowerCase().indexOf(n) >= 0 || (x.alt || "").toLowerCase().indexOf(n) >= 0; });
      sel = 0;
      var ai = q.length > 2 ? [{ grp: "AI", ic: "✦", ad: "Köməkçidən soruş: “" + q + "”", alt: "Enter", run: function () { window.KakaoChat && window.KakaoChat.sorus(q); } }] : [];
      cek(lokal.slice(0, 9).concat(ai));
      clearTimeout(tmr);
      if (q.length < 2) return;
      var my = ++seq;
      tmr = setTimeout(function () {
        fetch("/api/kakao/search?q=" + encodeURIComponent(q), { credentials: "same-origin" })
          .then(function (r) { return r.json(); })
          .then(function (j) {
            if (my !== seq || !j.success) return;
            var ik = { qurgu: "⚙", zona: "▦", nasazliq: "⚠", hisse: "📦" };
            var ad = { qurgu: "Qurğular", zona: "Zonalar", nasazliq: "Nasazlıqlar", hisse: "Ehtiyat hissələri" };
            var db = [];
            (j.data || []).forEach(function (x) {
              db.push({ grp: ad[x.tip] || "Nəticə", ic: ik[x.tip] || "•", ad: x.ad, alt: x.alt, url: x.url });
              if (x.fault_url) db.push({ grp: ad[x.tip], ic: "⚠", ad: "Nasazlıq bildir: " + x.alt, alt: "forma", url: x.fault_url });
            });
            cek(db.concat(lokal.slice(0, 5)).concat(ai));
          }).catch(function () {});
      }, 160);
    }
    function ac() { scrim.hidden = false; inp.value = ""; inp.focus(); filtr(""); }
    function bagla() { scrim.hidden = true; }
    window.ksCmdk = ac;
    if (openBtn) openBtn.addEventListener("click", ac);
    scrim.addEventListener("mousedown", function (e) { if (e.target === scrim) bagla(); });
    inp.addEventListener("input", function () { filtr(inp.value.trim()); });
    inp.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(sel + 1, items.length - 1); isiqla(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(sel - 1, 0); isiqla(); }
      else if (e.key === "Enter") { e.preventDefault(); if (items[sel]) icra(items[sel]); }
      else if (e.key === "Escape") { bagla(); }
    });
    document.addEventListener("keydown", function (e) {
      var yazir = /INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "") || (document.activeElement || {}).isContentEditable;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); scrim.hidden ? ac() : bagla(); }
      else if (e.key === "/" && !yazir && scrim.hidden) { e.preventDefault(); ac(); }
    });
  }

  /* ---------- 3. AI nasazlıq bildirişi: səs + foto ---------- */
  var modal = null, sekilData = "", rec = null;
  function modalQur() {
    if (modal) return modal;
    modal = document.createElement("div");
    modal.className = "cmdk-scrim vf-scrim"; modal.hidden = true;
    modal.innerHTML =
      '<div class="cmdk vf" role="dialog" aria-modal="true" aria-label="AI nasazlıq bildirişi">' +
      '<div class="vf-head"><div><div class="vf-title">✦ AI ilə nasazlıq bildir</div>' +
      '<div class="vf-sub">Danışın və ya şəkil çəkin — AI qurğunu, komponenti və nasazlıq növünü özü tapacaq.</div></div>' +
      '<button type="button" class="icon-btn vf-x" aria-label="Bağla">✕</button></div>' +
      '<div class="vf-body">' +
      '<div class="vf-mic-wrap"><button type="button" class="vf-mic" aria-label="Danış">' +
      '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0"/><line x1="12" y1="17" x2="12" y2="22"/></svg></button>' +
      '<div class="vf-wave" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>' +
      '<div class="vf-hint">Basın və danışın: “Konşlama maşınında reduktordan güclü səs gəlir, xətt işləyir”</div></div>' +
      '<textarea class="inp vf-text" rows="3" placeholder="…və ya buraya yazın"></textarea>' +
      '<div class="vf-row"><label class="btn vf-foto"><input type="file" accept="image/*" capture="environment" hidden>📷 Foto əlavə et</label>' +
      '<img class="vf-prev" alt="" hidden><span class="vf-foto-ad mut sm"></span>' +
      '<button type="button" class="btn p vf-go">✦ Analiz et</button></div>' +
      '<div class="vf-res" hidden></div></div></div>';
    document.body.appendChild(modal);
    var q = function (s) { return modal.querySelector(s); };
    q(".vf-x").addEventListener("click", function () { modal.hidden = true; if (rec) rec.stop(); });
    modal.addEventListener("mousedown", function (e) { if (e.target === modal) { modal.hidden = true; if (rec) rec.stop(); } });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && modal && !modal.hidden) modal.hidden = true; });

    var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    var mic = q(".vf-mic"), txt = q(".vf-text");
    if (!SR) { q(".vf-hint").textContent = "Bu brauzer səs tanımır (Chrome istifadə edin). Mətni yazın və ya foto əlavə edin."; mic.disabled = true; }
    mic.addEventListener("click", function () {
      if (!SR) return;
      if (rec) { rec.stop(); return; }
      rec = new SR(); rec.lang = "az-AZ"; rec.interimResults = true; rec.continuous = false;
      var baza = txt.value ? txt.value + " " : "";
      mic.classList.add("dinleyir"); modal.querySelector(".vf").classList.add("dinleyir");
      rec.onresult = function (ev) {
        var t = ""; for (var i = 0; i < ev.results.length; i++) t += ev.results[i][0].transcript;
        txt.value = baza + t;
      };
      rec.onend = rec.onerror = function () {
        mic.classList.remove("dinleyir"); modal.querySelector(".vf").classList.remove("dinleyir"); rec = null;
        if (txt.value.trim()) analiz();
      };
      rec.start();
    });

    q(".vf-foto input").addEventListener("change", function (e) {
      var f = e.target.files && e.target.files[0];
      if (!f) return;
      var r = new FileReader();
      r.onload = function () {
        // Şəkli 1280px-ə kiçilt (sürətli yükləmə)
        var img = new Image();
        img.onload = function () {
          var s = Math.min(1, 1280 / Math.max(img.width, img.height));
          var c = document.createElement("canvas"); c.width = img.width * s; c.height = img.height * s;
          c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
          sekilData = c.toDataURL("image/jpeg", 0.85);
          var p = q(".vf-prev"); p.src = sekilData; p.hidden = false;
          q(".vf-foto-ad").textContent = f.name;
        };
        img.src = r.result;
      };
      r.readAsDataURL(f);
    });
    q(".vf-go").addEventListener("click", analiz);

    function analiz() {
      var res = q(".vf-res"), go = q(".vf-go");
      var metn = txt.value.trim();
      if (!metn && !sekilData) { toast("Danışın, yazın və ya foto əlavə edin"); return; }
      go.disabled = true; go.textContent = "Analiz edilir…";
      res.hidden = false; res.innerHTML = '<div class="vf-loading"><span></span><span></span><span></span> AI kataloqu yoxlayır…</div>';
      fetch("/api/ai/fault-parse", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ text: metn, image: sekilData || undefined }),
      }).then(function (r) { return r.json(); }).then(function (j) {
        if (!j.success) { res.innerHTML = '<div class="bildiris bildiris--xeta">' + esc((j.error || {}).message || "Xəta") + "</div>"; return; }
        var d = j.data, pct = Math.round((d.eminlik || 0) * 100);
        var modeAd = { gemini: "Gemini", anthropic: "Claude", openai: "OpenAI", groq: "Groq" }[d.mode] || "Lokal analiz";
        function sat(k, v, bos) { return '<div class="vf-f"><span>' + k + "</span><b>" + (v ? v : '<em class="mut">' + (bos || "tapılmadı — formada seçin") + "</em>") + "</b></div>"; }
        res.innerHTML =
          '<div class="vf-card">' +
          '<div class="vf-card-h"><span class="vf-badge">✦ ' + esc(modeAd) + '</span><span class="vf-conf"><i style="width:' + pct + '%"></i></span><span class="sm mut">' + pct + "% əminlik</span></div>" +
          sat("Qurğu", d.qurgu ? esc(d.qurgu.tag) + " · " + esc(d.qurgu.ad) + ' <span class="chip">' + esc(d.qurgu.kritiklik) + "</span>" : "") +
          sat("Komponent", d.komponent ? esc(d.komponent.ad) : "", "bilinmir") +
          sat("Nasazlıq növü", d.nov ? esc(d.nov.kateqoriya) + " → " + esc(d.nov.ad) : "") +
          sat("Kimə gedəcək", d.nov ? esc(d.nov.kime) : "") +
          sat("Xətt dayanıb?", d.dayanma === true ? '<span style="color:var(--qirmizi)">Bəli, dayanıb</span>' : d.dayanma === false ? "Yox" : "") +
          (d.foto_musahide ? sat("Fotoda", esc(d.foto_musahide)) : "") +
          '<p class="sm mut vf-izah">' + esc(d.izah || "") + "</p>" +
          '<a class="btn p lg genis" href="' + esc(d.form_url) + '">Formu doldur və yoxla →</a></div>';
      }).catch(function () {
        res.innerHTML = '<div class="bildiris bildiris--xeta">Bağlantı xətası</div>';
      }).finally(function () { go.disabled = false; go.textContent = "✦ Analiz et"; });
    }
    return modal;
  }
  window.ksAiFault = function (sesle) {
    var m = modalQur(); m.hidden = false;
    setTimeout(function () {
      if (sesle) { var b = m.querySelector(".vf-mic"); if (b && !b.disabled) b.click(); }
      else m.querySelector(".vf-foto input").click();
    }, 150);
  };
  document.querySelectorAll("[data-ai-fault]").forEach(function (b) {
    b.addEventListener("click", function () { window.ksAiFault(b.getAttribute("data-ai-fault") === "ses"); });
  });
})();

// ---------- Proqnozlaşdırıcı texniki xidmət kartı (#pm-kart) ----------
(function () {
  var k = document.getElementById("pm-kart");
  if (!k) return;
  function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : s; return d.innerHTML; }
  fetch("/api/predict?limit=" + (k.getAttribute("data-limit") || 6), { credentials: "same-origin" })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (j) {
      if (!j || !j.success || !j.data.items.length) return;
      var items = j.data.items;
      k.innerHTML =
        '<div class="pm-head"><div><h2>🔮 Proqnozlaşdırıcı texniki xidmət <span class="pm-tag">AI · beta</span></h2>' +
        '<p class="panel-sub mut sm">Nasazlıq tarixçəsindən hər qurğu üçün növbəti nasazlıq vaxtı və 7 günlük ehtimal (' + esc(j.data.model) + ').</p></div>' +
        '<a class="btn s" href="/tv">Canlı TV →</a></div><div class="pm-grid">' +
        items.map(function (x) {
          var col = x.risk >= 70 ? "#ef4444" : x.risk >= 45 ? "#f59e0b" : x.risk >= 25 ? "#eab308" : "#22c55e";
          var c = 2 * Math.PI * 22, off = c * (1 - x.risk / 100);
          var eta = x.qalan_gun <= 0 ? '<b style="color:#ef4444">gecikib</b> — indi yoxlayın' :
            x.qalan_gun < 1 ? "<b>~" + Math.round(x.qalan_gun * 24) + " saat</b> ərzində" : "<b>~" + x.qalan_gun.toFixed(1) + " gün</b> ərzində";
          var hisse = x.ehtiyat_hazir === false ? ' · <span style="color:#ef4444">ehtiyat hissəsi yoxdur!</span>' : x.ehtiyat_hazir ? " · ehtiyat hissəsi hazırdır ✓" : "";
          return '<div class="pm-it ' + esc(x.seviyye) + '"><div class="pm-top">' +
            '<svg class="pm-ring" viewBox="0 0 54 54"><circle cx="27" cy="27" r="22" fill="none" stroke="var(--xett)" stroke-width="5"/>' +
            '<circle cx="27" cy="27" r="22" fill="none" stroke="' + col + '" stroke-width="5" stroke-linecap="round" stroke-dasharray="' + c + '" stroke-dashoffset="' + off + '" transform="rotate(-90 27 27)"/>' +
            '<text x="27" y="32" text-anchor="middle">' + x.risk + "</text></svg>" +
            '<div class="pm-ad"><code>' + esc(x.tag) + " · " + esc(x.kritiklik) + " sinfi</code>" + esc(x.ad) + "</div></div>" +
            '<div class="pm-eta">Növbəti nasazlıq: ' + eta + "</div>" +
            '<div class="pm-meta">' + x.nasazliq_sayi + " nasazlıq · MTBF " + x.mtbf_gun + " gün · 7 günlük ehtimal " + x.ehtimal_7g + "% · tipik: " + esc(x.tipik_nasazliq) + hisse + "</div>" +
            '<div class="pm-rec">→ ' + esc(x.tovsiye) + "</div>" +
            '<div class="pm-act"><a class="btn s" href="/struktur?q=' + encodeURIComponent(x.tag) + '">Pasport</a>' +
            '<a class="btn s" href="/nasazliq?q=' + encodeURIComponent(x.tag) + '">Tarixçə</a></div></div>';
        }).join("") + "</div>";
      k.hidden = false;
    }).catch(function () {});
})();

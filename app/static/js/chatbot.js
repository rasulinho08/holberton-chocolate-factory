// Canlı verilənlər bazasına bağlı AI Zavod Köməkçisi (Floating Chatbot Widget)
(function () {
  "use strict";

  var fab = document.getElementById("ai-chat-fab");
  var panel = document.getElementById("ai-chat-panel");
  var closeBtn = document.getElementById("ai-chat-close");
  var bodyEl = document.getElementById("ai-chat-messages");
  var form = document.getElementById("ai-chat-form");
  var input = document.getElementById("ai-chat-input");
  var chipsWrap = document.getElementById("ai-chat-chips");
  var csrfMeta = document.querySelector('meta[name="csrf-token"]');

  if (!fab || !panel || !bodyEl || !form || !input) return;

  var QUICK_PROMPTS = [
    "Ümumi vəziyyət və xülasə",
    "Kritik nasazlıqlar hansılardır?",
    "Aşağı anbar qalıqları",
    "Ən çox dayanan zonalar",
    "Son 7 günün şokolad istehsalı",
    "Cari növbədə kimlər var?"
  ];

  var busy = false;
  var sesliSual = false;

  function danis(metn) {
    if (!("speechSynthesis" in window)) return;
    try {
      var temiz = String(metn).replace(/[*`•#]/g, "").slice(0, 600);
      var u = new SpeechSynthesisUtterance(temiz);
      var sesler = speechSynthesis.getVoices();
      var tr = sesler.find(function (v) { return /^az|^tr/i.test(v.lang); });
      if (tr) { u.voice = tr; u.lang = tr.lang; } else { u.lang = "tr-TR"; }
      u.rate = 1.05;
      speechSynthesis.cancel(); speechSynthesis.speak(u);
    } catch (e) {}
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Sadə, təhlükəsiz markdown formatlama (**bold**, `code`, yeni sətir)
  function formatReply(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, '<code class="ai-code">$1</code>')
      .replace(/\n/g, "<br>");
  }

  function appendMessage(role, html, links) {
    var msg = document.createElement("div");
    msg.className = "ai-msg ai-msg--" + role;
    var bubble = document.createElement("div");
    bubble.className = "ai-bubble";
    bubble.innerHTML = html;
    msg.appendChild(bubble);

    if (links && links.length) {
      var lwrap = document.createElement("div");
      lwrap.className = "ai-links";
      links.forEach(function (lk) {
        var a = document.createElement("a");
        a.className = "ai-link-pill";
        a.href = lk.url;
        a.textContent = lk.label + " →";
        lwrap.appendChild(a);
      });
      msg.appendChild(lwrap);
    }

    bodyEl.appendChild(msg);
    bodyEl.scrollTop = bodyEl.scrollHeight;
    return msg;
  }

  function renderChips(list) {
    if (!chipsWrap) return;
    chipsWrap.innerHTML = "";
    (list || QUICK_PROMPTS).slice(0, 4).forEach(function (q) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ai-chip";
      btn.textContent = q;
      btn.addEventListener("click", function () {
        sendQuestion(q);
      });
      chipsWrap.appendChild(btn);
    });
  }

  async function sendQuestion(text) {
    var q = (text || "").trim();
    if (!q || busy) return;
    busy = true;
    input.value = "";
    appendMessage("user", escapeHtml(q));

    var typing = appendMessage("bot", '<span class="ai-typing">Analiz edirəm…</span>');

    try {
      var token = csrfMeta ? csrfMeta.getAttribute("content") : "";
      var res = await fetch("/api/ai/chat", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": token || "",
          Accept: "application/json",
        },
        body: JSON.stringify({ message: q, csrf_token: token }),
      });

      var json = await res.json();
      typing.remove();

      if (!res.ok || !json.success) {
        appendMessage("bot", escapeHtml((json.error && json.error.message) || "Sorğu icra olunmadı."));
      } else {
        var d = json.data || {};
        var modeAd = { gemini: "Gemini", anthropic: "Claude", openai: "OpenAI", groq: "Groq" }[d.mode] || "Lokal SQL";
        var m = appendMessage("bot", formatReply(d.reply || "Cavab tapılmadı.") +
          '<div class="ai-mode-badge">✦ ' + escapeHtml(modeAd) + '</div>', d.quick_links || []);
        if (sesliSual) danis(d.reply || "");
      }
    } catch (err) {
      typing.remove();
      appendMessage("bot", "Bağlantı xətası baş verdi. Yenidən cəhd edin.");
    } finally {
      busy = false;
      sesliSual = false;
      input.focus();
    }
  }

  function togglePanel(open) {
    var shouldOpen = typeof open === "boolean" ? open : panel.hidden;
    panel.hidden = !shouldOpen;
    fab.setAttribute("aria-expanded", String(shouldOpen));
    if (shouldOpen) {
      if (bodyEl.children.length === 0) {
        appendMessage(
          "bot",
          "Salam! Mən **Zavod AI Köməkçisiyəm**. Canlı bazaya bağlıyam — nasazlıqlar, anbar qalığı, zonalar, növbə və ya istehsalat barədə istədiyini soruş (məs. `Z05-KON-01` haqqında).",
          [{ label: "Avto PDF Hesabat", url: "/hesabat/avto" }]
        );
        renderChips(QUICK_PROMPTS);
      }
      setTimeout(function () {
        input.focus();
      }, 60);
    }
  }

  fab.addEventListener("click", function () {
    togglePanel();
  });
  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      togglePanel(false);
    });
  }

  // Double-submit guard-ı chatbot formuna mane olmasın deyə birbaşa handler
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    e.stopImmediatePropagation();
    sendQuestion(input.value);
  });

  // 🎙 Səslə sual (Web Speech API, az-AZ)
  var micBtn = document.getElementById("ai-chat-mic");
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (micBtn && !SR) micBtn.hidden = true;
  if (micBtn && SR) {
    var rec = null;
    micBtn.addEventListener("click", function () {
      if (rec) { rec.stop(); return; }
      rec = new SR();
      rec.lang = "az-AZ"; rec.interimResults = true; rec.maxAlternatives = 1;
      micBtn.classList.add("dinleyir");
      rec.onresult = function (ev) {
        var t = ""; for (var i = 0; i < ev.results.length; i++) t += ev.results[i][0].transcript;
        input.value = t;
        if (ev.results[ev.results.length - 1].isFinal) { sesliSual = true; sendQuestion(t); }
      };
      rec.onend = rec.onerror = function () { micBtn.classList.remove("dinleyir"); rec = null; };
      rec.start();
    });
  }

  window.KakaoChat = { ac: function () { togglePanel(true); }, sorus: function (q) { togglePanel(true); setTimeout(function () { sendQuestion(q); }, 120); } };

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !panel.hidden) {
      togglePanel(false);
    }
  });
})();

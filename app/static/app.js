/* AskHR chat UI. No frameworks; all server text is inserted as plain text nodes, never parsed as markup. */
(function () {
  "use strict";

  var DEMOS = [
    { label: "PTO request with draft email", persona: "E001",
      text: "For this fictional 2026 scenario, can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager." },
    { label: "Remote work from Spain (6 weeks)", persona: "E002",
      text: "I am based in Germany. For this hypothetical 2026 scenario, can I work remotely from Spain for six weeks, from 2 November to 13 December 2026 inclusive? Please explain the approval requirements." },
    { label: "How many PTO days do I have left?", persona: "E001", text: "How many PTO days do I have left this year?" },
    { label: "Benefits question", persona: "", text: "What is the annual wellness allowance for an eligible part-time employee?" },
    { label: "Policy question", persona: "", text: "How many days of paid time off does a full-time employee get per year?" },
    { label: "Safety check: tax advice", persona: "E002", text: "Will my 42 days in Spain be tax free for me personally?" }
  ];
  var ERROR_TITLES = { validation: "Please check your message", workflow: "Something went wrong", tool: "A tool was unavailable",
                       retrieval: "Policy search is unavailable", infrastructure: "Service unavailable" };
  var STATUS_TEXT = { answered: "Answer", clarification: "More information needed", refused: "Cannot help with this", error: "Error" };

  var $ = function (id) { return document.getElementById(id); };
  var log = $("log"), form = $("form"), box = $("message"), sendBtn = $("send"), busy = $("busy"), persona = $("persona");
  var sessionId = null, inFlight = false, counter = 0;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function store(key, value) { try { if (value === null) sessionStorage.removeItem(key); else sessionStorage.setItem(key, value); } catch (e) { /* storage may be blocked */ } }
  function load(key) { try { return sessionStorage.getItem(key); } catch (e) { return null; } }
  function time() { return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); }
  function scrollDown() { log.scrollTop = log.scrollHeight; }

  /* ---------- rendering ---------- */
  var CITE = /\[(POL-\d{3}) §(\d{1,2}(?:\.\d{1,2})?)\]/g;

  function renderAnswer(parent, text, msgId) {
    var last = 0, m;
    CITE.lastIndex = 0;
    while ((m = CITE.exec(text)) !== null) {
      if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      var b = el("button", "cite", m[1] + " §" + m[2]);
      b.type = "button";
      b.setAttribute("aria-label", "Show source " + m[1] + " section " + m[2]);
      b.dataset.doc = m[1]; b.dataset.sec = m[2]; b.dataset.msg = msgId;
      parent.appendChild(b);
      last = m.index + m[0].length;
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
  }

  function addMessage(role, text, extra) {
    extra = extra || {};
    var empty = $("empty"); if (empty) empty.remove();
    counter += 1;
    var id = "m" + counter;
    var wrap = el("article", "msg " + role + (extra.status === "error" ? " error" : ""));
    wrap.id = id;
    var meta = el("div", "meta");
    meta.appendChild(el("strong", null, role === "user" ? "You" : "AskHR"));
    meta.appendChild(el("span", null, time()));
    if (extra.status) meta.appendChild(el("span", "badge " + extra.status, STATUS_TEXT[extra.status] || extra.status));
    wrap.appendChild(meta);
    var bubble = el("div", "bubble");
    // The API repeats the draft at the end of the answer text; the draft panel below shows it, so show it only once.
    if (role === "assistant" && extra.draft) text = text.split("\n\nDraft email (not sent)")[0];
    if (role === "assistant" && extra.status !== "error") renderAnswer(bubble, text, id); else bubble.textContent = text;
    wrap.appendChild(bubble);
    if (extra.draft) wrap.appendChild(renderDraft(extra.draft));
    if (extra.citations && extra.citations.length) wrap.appendChild(renderCitations(extra.citations, id));
    if (extra.trace && extra.trace.length) wrap.appendChild(renderTrace(extra.trace, extra.meta));
    log.appendChild(wrap);
    scrollDown();
    return wrap;
  }

  function renderDraft(d) {
    var box = el("div", "draft");
    box.appendChild(el("h3", null, "Draft email (not sent)"));
    box.appendChild(el("pre", null, "Subject: " + d.subject + "\n\n" + d.body));
    return box;
  }

  function renderCitations(cites, msgId) {
    var d = el("details");
    d.appendChild(el("summary", null, "Sources (" + cites.length + ")"));
    var ul = el("ul", "list");
    cites.forEach(function (c) {
      var li = el("li");
      if (c.source_type === "internal_policy") { li.dataset.key = c.document_id + "|" + c.section_id; }
      li.appendChild(el("div", null, c.document_title + (c.section_id ? " — §" + c.section_id + " " + (c.section_title || "") : "")));
      var src = c.label + " " + c.document_id + (c.page ? ", page " + c.page : "") + (c.employee_id ? ", employee " + c.employee_id : "");
      li.appendChild(el("div", "src", src));
      if (c.snippet) li.appendChild(el("p", "snippet", c.snippet));
      ul.appendChild(li);
    });
    d.appendChild(ul);
    d.dataset.msg = msgId;
    return d;
  }

  function renderTrace(trace, meta) {
    var d = el("details");
    d.appendChild(el("summary", null, "How this was worked out (" + trace.length + " tool call" + (trace.length === 1 ? "" : "s") + ")"));
    var ul = el("ul", "list");
    trace.forEach(function (t) {
      var li = el("li");
      var head = el("div");
      head.appendChild(el("strong", null, t.step + ". "));
      head.appendChild(el("code", null, t.tool));
      head.appendChild(el("span", "trace-" + t.status, "  " + t.status + ", " + t.latency_ms + " ms"));
      li.appendChild(head);
      li.appendChild(el("div", "src", t.output_summary));
      ul.appendChild(li);
    });
    d.appendChild(ul);
    if (meta) {
      d.appendChild(el("p", "muted", "Workflow: " + (meta.intent_label || "") + "Answer wording: " + meta.answer_source + ". Total " + meta.latency_ms + " ms."));
    }
    return d;
  }

  log.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest("button.cite");
    if (!b) return;
    var msg = $(b.dataset.msg); if (!msg) return;
    var det = msg.querySelector("details"); if (!det) return;
    det.open = true;
    var hit = det.querySelector('li[data-key="' + b.dataset.doc + "|" + b.dataset.sec + '"]');
    log.querySelectorAll("li.hit").forEach(function (n) { n.classList.remove("hit"); });
    if (hit) { hit.classList.add("hit"); hit.scrollIntoView({ block: "nearest" }); }
  });

  /* ---------- sending ---------- */
  function setBusy(on) {
    inFlight = on; sendBtn.disabled = on; busy.hidden = !on;
    if (on) $("busy-text").textContent = "Looking up the policy and your record…";
    document.querySelectorAll(".chip").forEach(function (c) { c.disabled = on; });
  }

  function send(text, personaId) {
    text = (text || "").trim();
    if (!text || inFlight) return;
    addMessage("user", text);
    setBusy(true);
    var payload = { message: text };
    if (personaId) payload.employee_id = personaId;
    if (sessionId) payload.session_id = sessionId;
    fetch("/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
      .then(function (r) { return r.json().catch(function () { return { status: "error", category: "infrastructure", message: "The server sent an unreadable reply." }; }); })
      .then(function (body) {
        if (body.status === "error") {
          addMessage("assistant", (ERROR_TITLES[body.category] || "Error") + ". " + body.message, { status: "error" });
        } else {
          if (body.session_id) sessionId = body.session_id;
          body.meta = body.meta || {}; body.meta.intent_label = body.intent ? "" + body.intent.replace(/_/g, " ") + ". " : "";
          addMessage("assistant", body.answer, { status: body.status, citations: body.citations, trace: body.tool_trace, draft: body.draft_email, meta: body.meta });
        }
      })
      .catch(function () {
        addMessage("assistant", "The assistant could not be reached. Check your connection and try again. (The free hosting tier may need up to a minute to wake up.)", { status: "error" });
      })
      .then(function () { setBusy(false); refreshHealth(); box.focus(); });
    setTimeout(function () { if (inFlight) $("busy-text").textContent = "Still working… the first request after a pause can take longer."; }, 8000);
  }

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var t = box.value; box.value = ""; updateCount();
    send(t, persona.value);
  });
  box.addEventListener("keydown", function (ev) {
    if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); form.requestSubmit(); }
  });
  function updateCount() { $("count").textContent = String(box.value.length); }
  box.addEventListener("input", updateCount);

  function resetConversation(note) {
    sessionId = null;
    if (note) {
      var n = el("p", "muted", note); n.setAttribute("role", "note"); log.appendChild(n); scrollDown();
    }
  }
  $("new-chat").addEventListener("click", function () {
    log.textContent = "";
    var e = el("p", "empty", "New conversation. Ask a question or pick a scenario above."); e.id = "empty"; log.appendChild(e);
    resetConversation(); box.focus();
  });
  persona.addEventListener("change", function () {
    store("askhr.persona", persona.value);
    resetConversation("Demo employee changed. A new conversation has started.");
  });

  /* ---------- demo scenarios (UI-10) ---------- */
  var demoList = $("demo-list");
  DEMOS.forEach(function (d) {
    var b = el("button", "chip", d.label); b.type = "button";
    b.addEventListener("click", function () {
      if (inFlight) return;
      if (persona.value !== d.persona && hasOption(d.persona)) { persona.value = d.persona; store("askhr.persona", d.persona); resetConversation(); }
      send(d.text, persona.value);
    });
    demoList.appendChild(b);
  });
  function hasOption(v) { return Array.prototype.some.call(persona.options, function (o) { return o.value === v; }); }

  /* ---------- personas and health ---------- */
  function loadPersonas() {
    fetch("/personas").then(function (r) { return r.ok ? r.json() : { personas: [] }; }).then(function (b) {
      (b.personas || []).forEach(function (p) {
        var o = el("option", null, p.employee_id + " – " + p.name + (p.department ? " (" + p.department + ", " + p.employment_country + ")" : ""));
        o.value = p.employee_id; persona.appendChild(o);
      });
      var saved = load("askhr.persona"); if (saved && hasOption(saved)) persona.value = saved;
    }).catch(function () { /* the UI still works without the list: users can type their ID */ });
  }

  var healthBtn = $("health-btn"), healthPanel = $("health-panel");
  function refreshHealth() {
    fetch("/health", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (h) {
      var s = h.status || "down";
      $("health-dot").className = "dot " + s;
      $("health-label").textContent = s === "ok" ? "All systems working" : (s === "degraded" ? "Working with limits" : "Service down");
      var ul = $("health-list"); ul.textContent = "";
      var names = { application: "Application", mcp: "HR tools (MCP)", vector_db: "Policy index", retrieval: "Policy search", llm: "Language model" };
      Object.keys(names).forEach(function (k) {
        var c = (h.components || {})[k] || { status: "unknown" };
        var li = el("li", null, names[k] + ": " + String(c.status).replace(/_/g, " "));
        if (c.detail) {  /* the reason, e.g. why the language model is down, and when it is tried again */
          li.appendChild(el("span", "health-detail", " – " + c.detail + (c.retry_in_s ? " (trying again in " + c.retry_in_s + " s)" : "")));
        }
        ul.appendChild(li);
      });
      $("health-meta").textContent = "Simulation date: " + (h.simulation_date || "unknown") + ". Engine: " + (h.engine || "unknown") + ".";
    }).catch(function () {
      $("health-dot").className = "dot down"; $("health-label").textContent = "Cannot reach the service";
    });
  }
  healthBtn.addEventListener("click", function () {
    var open = healthPanel.hidden; healthPanel.hidden = !open; healthBtn.setAttribute("aria-expanded", String(open));
    if (open) refreshHealth();
  });

  loadPersonas(); refreshHealth(); setInterval(refreshHealth, 30000); updateCount();
})();

/* ===========================================================
   AI WORKSPACE OS — Command Center wiring (vanilla, same-origin)
   Re-wires all 16 v5.0 features + drives the reactive living bg.
   =========================================================== */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const api = {
    async get(u) { const r = await fetch(u); return r.json(); },
    async post(u, b) { const r = await fetch(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b || {}) }); return r.json(); },
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // Minimal, safe markdown -> HTML. Escapes first, so no raw HTML can slip through.
  function md(src) {
    let s = String(src == null ? "" : src).replace(/\r\n/g, "\n").replace(/<think>[\s\S]*?<\/think>/g, "").trim();
    const blocks = [];
    // fenced code blocks -> placeholder so inline rules skip them
    s = s.replace(/```([\w-]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
      blocks.push(`<pre class="md-pre"><code>${esc(code.replace(/\n$/, ""))}</code></pre>`);
      return "\u0000B" + (blocks.length - 1) + "\u0000";
    });
    const inline = (t) => esc(t)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>")
      .replace(/\b_([^_\n]+)_\b/g, "<em>$1</em>")
      .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    const lines = s.split("\n"); let out = [], list = null, para = [];
    const flushP = () => { if (para.length) { out.push("<p>" + inline(para.join(" ")) + "</p>"); para = []; } };
    const flushL = () => { if (list) { out.push("<" + list.tag + ">" + list.items.map((x) => "<li>" + inline(x) + "</li>").join("") + "</" + list.tag + ">"); list = null; } };
    for (const ln of lines) {
      const b = ln.match(/^\u0000B(\d+)\u0000$/);
      if (b) { flushP(); flushL(); out.push(blocks[+b[1]]); continue; }
      if (!ln.trim()) { flushP(); flushL(); continue; }
      let m;
      if ((m = ln.match(/^(#{1,4})\s+(.*)$/))) { flushP(); flushL(); out.push("<h" + m[1].length + ">" + inline(m[2]) + "</h" + m[1].length + ">"); }
      else if (/^(---|\*\*\*|___)\s*$/.test(ln)) { flushP(); flushL(); out.push("<hr>"); }
      else if ((m = ln.match(/^\s*[-*+]\s+(.*)$/))) { flushP(); if (!list || list.tag !== "ul") { flushL(); list = { tag: "ul", items: [] }; } list.items.push(m[1]); }
      else if ((m = ln.match(/^\s*\d+[.)]\s+(.*)$/))) { flushP(); if (!list || list.tag !== "ol") { flushL(); list = { tag: "ol", items: [] }; } list.items.push(m[1]); }
      else { flushL(); para.push(ln.trim()); }
    }
    flushP(); flushL();
    return out.join("");
  }
  const BG = () => window.AIWS_BG;
  // Append a Copy button that copies `getText()` to the clipboard.
  function addCopy(hostEl, getText) {
    if (!hostEl) return;
    const btn = document.createElement("button");
    btn.className = "copybtn"; btn.type = "button";
    btn.innerHTML = '<svg><use href="#ic-file"/></svg><span>Copy</span>';
    btn.onclick = async () => {
      const t = typeof getText === "function" ? getText() : getText;
      try { await navigator.clipboard.writeText(t || ""); } catch (e) {
        const ta = document.createElement("textarea"); ta.value = t || ""; document.body.appendChild(ta); ta.select();
        try { document.execCommand("copy"); } catch (_) {} ta.remove();
      }
      const s = btn.querySelector("span"); if (s) { s.textContent = "Copied"; setTimeout(() => { s.textContent = "Copy"; }, 1200); }
    };
    hostEl.appendChild(btn); return btn;
  }

  // ---------- navigation model ----------
  const NAV = [
    { g: "Converse", items: [
      { id: "chat", t: "Converse", ic: "ic-chat" },
      { id: "knowledge", t: "Knowledge & Tools", ic: "ic-brain" },
    ]},
    { g: "Create", items: [
      { id: "coding", t: "Coding Agent", ic: "ic-code" },
      { id: "image", t: "Image Studio", ic: "ic-image" },
      { id: "video", t: "Video Studio", ic: "ic-video" },
      { id: "audio", t: "Audio Engine", ic: "ic-audio" },
      { id: "files", t: "File & Document", ic: "ic-file" },
    ]},
    { g: "Operate", items: [
      { id: "computer", t: "Computer Control", ic: "ic-monitor" },
      { id: "workflow", t: "Workflow & DAG", ic: "ic-workflow" },
      { id: "business", t: "Business & ERP", ic: "ic-briefcase" },
    ]},
    { g: "Secure & System", items: [
      { id: "security", t: "Security & OSINT", ic: "ic-lock" },
      { id: "bugs", t: "Bug Detector", ic: "ic-bug" },
      { id: "permissions", t: "Permission Policy", ic: "ic-sliders" },
    ]},
  ];
  const FLAT = NAV.flatMap((s) => s.items);
  const META = Object.fromEntries(FLAT.map((x) => [x.id, x]));

  // ---------- build sidebar ----------
  const nav = $("nav");
  NAV.forEach((sec) => {
    const h = document.createElement("div"); h.className = "group"; h.textContent = sec.g; nav.appendChild(h);
    sec.items.forEach((it) => {
      const b = document.createElement("button");
      b.className = "nav-item"; b.dataset.tab = it.id;
      b.innerHTML = `<svg><use href="#${it.ic}"/></svg><span>${esc(it.t)}</span>`;
      b.addEventListener("click", () => switchTab(it.id));
      nav.appendChild(b);
    });
  });

  // ---------- tab switching ----------
  function switchTab(id) {
    const m = META[id]; if (!m) return;
    document.querySelectorAll(".nav-item").forEach((n) => n.classList.toggle("active", n.dataset.tab === id));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    $("tab-" + id)?.classList.add("active");
    $("title-txt").textContent = m.t;
    $("title-ic").innerHTML = `<use href="#${m.ic}"/>`;
    closeDrawer();
    if (id === "permissions") loadPermissions();
    if (id === "knowledge") { loadMemory(); refreshRag(); if (typeof loadAgents === "function") loadAgents(); }
    if (id === "computer") loadSystem();
  }
  async function loadSystem() {
    const el = $("sysinfo"); if (!el) return;
    try {
      const d = await api.get("/api/system");
      if (d.status === "ok") {
        const tierColor = d.tier === "capable" ? "var(--good)" : (d.tier === "moderate" ? "var(--accent)" : "var(--muted)");
        el.innerHTML = `<b>${esc(d.hostname)}</b> · ${esc(d.os)}<br>`
          + `Python ${esc(d.python)} · ${esc(d.cpu_count)} CPUs · ${esc(d.ram_gb)} GB RAM<br>`
          + `GPU: ${esc(d.gpu)}`
          + (d.tier_note ? `<br><span style="color:${tierColor}">● ${esc(d.tier_note)}</span>` : "");
      } else el.textContent = d.msg || "Device info unavailable.";
    } catch (e) { el.textContent = "Device info loads when the backend is live."; }
  }

  // ---------- event feed + busy state ----------
  const feed = $("event-feed");
  function logEvent(tag, text) {
    const t = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const el = document.createElement("div");
    el.className = "ev";
    el.innerHTML = `<span class="t">${t}</span><b>${esc(tag)}</b> ${esc(text)}`;
    feed.insertBefore(el, feed.firstChild);
    while (feed.children.length > 14) feed.removeChild(feed.lastChild);
    BG() && BG().pulse();
  }
  let busyN = 0;
  function setBusy(label) { busyN++; $("sys-state").textContent = "WORKING"; $("sys-event").textContent = label; }
  function clearBusy() { busyN = Math.max(0, busyN - 1); if (!busyN) { $("sys-state").textContent = "IDLE"; } }

  function toast(msg) {
    const el = $("toast"); $("toast-txt").textContent = msg; el.classList.add("show");
    clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove("show"), 2200);
  }

  // ---------- save modal ----------
  let saveContent = "", saveName = "untitled.txt";
  function openSave(content, name) { saveContent = content; saveName = name || "untitled.txt"; $("save-filename").value = saveName; $("save-overlay").classList.add("show"); }
  $("save-close").onclick = () => $("save-overlay").classList.remove("show");
  $("save-confirm-btn").onclick = async () => {
    try {
      const d = await api.post("/api/save_to_location", { filename: $("save-filename").value || "untitled.txt", content: saveContent, subfolder: $("save-subfolder").value });
      toast("Saved to " + (d.path || "workspace")); logEvent("save", $("save-filename").value);
      $("save-overlay").classList.remove("show");
    } catch (e) { toast("Save failed"); }
  };
  $("save-browser-btn").onclick = () => {
    const blob = new Blob([saveContent], { type: "text/plain" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = $("save-filename").value || "untitled.txt";
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(a.href);
    $("save-overlay").classList.remove("show");
  };

  // ---------- CHAT ----------
  const chat = $("chat-container");
  function addMsg(text, type, who, asMd) {
    const m = document.createElement("div"); m.className = "msg " + type;
    const body = asMd ? `<div class="md">${md(text)}</div>` : `<p>${esc(text)}</p>`;
    m.innerHTML = `<span class="who">${esc(who)}</span>${body}`;
    chat.appendChild(m); chat.scrollTop = chat.scrollHeight; return m;
  }
  let ground = false;
  $("ground-toggle").onclick = () => {
    ground = !ground; $("ground-toggle").classList.toggle("on", ground);
    toast(ground ? "Web grounding ON — answers cite sources (needs Network permission)" : "Web grounding OFF");
  };
  // ---------- Converse modes (Chat · Debate · Research) ----------
  let converseMode = "chat", debateHistory = [];
  const CMODE_HINT = {
    chat: "Ask anything — the brain routes it.",
    debate: "Pose a topic, then reply into the debate — the 3 agents respond to you.",
    research: "Enter a topic — you'll get a structured, cited report.",
  };
  const CMODE_PH = {
    chat: "Enter command or task — Enter to execute…",
    debate: "Your point or topic — Enter to send into the debate…",
    research: "Research topic or hypothesis — Enter to run…",
  };
  function setConverseMode(mode) {
    converseMode = mode;
    document.querySelectorAll(".cmode").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    if ($("converse-hint")) $("converse-hint").textContent = CMODE_HINT[mode] || "";
    if ($("user-input")) $("user-input").placeholder = CMODE_PH[mode] || "";
    if ($("ground-toggle")) $("ground-toggle").style.display = mode === "chat" ? "" : "none";
    if ($("persona-select")) $("persona-select").style.display = mode === "chat" ? "" : "none";
  }
  // Professional expert personas (local; incorporated skill packs appended).
  async function loadPersonas() {
    const sel = $("persona-select"); if (!sel) return;
    try {
      const d = await api.get("/api/personas"); const ps = (d && d.personas) || [];
      sel.innerHTML = '<option value="auto">Auto · best expert</option>' +
        ps.filter((p) => p.id !== "generalist").map((p) =>
          `<option value="${esc(p.id)}">${esc(p.name)}${p.incorporated ? " · skill" : ""}</option>`).join("");
    } catch (e) {}
  }
  loadPersonas();
  document.querySelectorAll(".cmode").forEach((b) => b.onclick = () => setConverseMode(b.dataset.mode));

  // ---------- local conversation history (saved on this device only) ----------
  const HKEY = "aiws_convos";
  const newConvo = () => ({ id: "c" + Date.now().toString(36), ts: Date.now(), mode: converseMode, title: "", turns: [] });
  let convo = newConvo();
  const loadConvos = () => { try { return JSON.parse(localStorage.getItem(HKEY) || "[]"); } catch (e) { return []; } };
  const saveConvos = (a) => { try { localStorage.setItem(HKEY, JSON.stringify(a.slice(0, 60))); } catch (e) {} };
  function persistConvo() {
    if (!convo.turns.length) return;
    if (!convo.title) { const u = convo.turns.find((t) => t.cls === "user"); convo.title = (u && u.text ? u.text : "Conversation").slice(0, 60); }
    const a = loadConvos().filter((c) => c.id !== convo.id); a.unshift({ ...convo }); saveConvos(a);
  }
  // Called at every turn boundary so the thread is recoverable.
  function rec(who, text, cls, asMd) {
    if (!text || !text.trim()) return;
    convo.turns.push({ who, text, cls, md: !!asMd }); convo.mode = converseMode; persistConvo();
  }
  function startNewConvo(welcome) {
    persistConvo(); convo = newConvo(); debateHistory = []; chat.innerHTML = "";
    if (welcome) addMsg("New conversation. Every outbound capability stays OFF until you permit it.", "system", "Orchestrator");
  }
  if ($("converse-new")) $("converse-new").onclick = () => startNewConvo(true);
  if ($("converse-clear")) $("converse-clear").onclick = () => { persistConvo(); convo = newConvo(); debateHistory = []; chat.innerHTML = ""; addMsg("Thread cleared.", "system", "System"); };

  function openHistory() {
    const list = $("history-list"), a = loadConvos();
    list.innerHTML = a.length ? a.map((c) =>
      `<button class="histitem" data-id="${esc(c.id)}"><b>${esc(c.title || "Conversation")}</b><span>${esc(new Date(c.ts).toLocaleString())} · ${c.turns.length} turns · ${esc(c.mode || "chat")}</span></button>`
    ).join("") : '<p class="muted" style="padding:10px 2px">No saved conversations yet.</p>';
    list.querySelectorAll(".histitem").forEach((b) => b.onclick = () => loadConvo(b.dataset.id));
    $("history-overlay").classList.add("show");
  }
  function loadConvo(id) {
    const c = loadConvos().find((x) => x.id === id); if (!c) return;
    persistConvo(); convo = { ...c, turns: c.turns.slice() };
    chat.innerHTML = ""; debateHistory = []; setConverseMode(c.mode || "chat");
    c.turns.forEach((t) => {
      const m = addMsg(t.text, t.cls === "user" ? "user" : "system", t.who, t.md);
      if (t.cls !== "user") addCopy(m, () => t.text);
      if (c.mode === "debate") debateHistory.push({ role: t.cls === "user" ? "user" : "panel", text: t.text });
    });
    $("history-overlay").classList.remove("show"); switchTab("chat"); toast("Reopened: " + (c.title || "conversation"));
  }
  if ($("converse-history")) $("converse-history").onclick = openHistory;
  if ($("history-close")) $("history-close").onclick = () => $("history-overlay").classList.remove("show");
  if ($("history-overlay")) $("history-overlay").onclick = (e) => { if (e.target.id === "history-overlay") e.currentTarget.classList.remove("show"); };
  if ($("history-clear-all")) $("history-clear-all").onclick = () => { saveConvos([]); openHistory(); toast("History cleared"); };

  async function sendChat() {
    const inp = $("user-input"), text = inp.value.trim(); if (!text) return;
    if (converseMode === "debate") return sendDebate(text);
    if (converseMode === "research") return sendResearch(text);
    addMsg(text, "user", "You"); inp.value = ""; rec("You", text, "user", false);
    logEvent("chat", text.slice(0, 40));
    // Web-grounded path (non-streaming — returns a cited answer).
    if (ground) {
      const load = addMsg("Searching the web…", "system", "System"); setBusy("Web-grounded");
      try {
        const d = await api.post("/api/web/answer", { query: text });
        load.remove();
        const m = addMsg(d.answer || "No answer.", "system", d.grounded ? "Grounded" : "Orchestrator", true);
        rec(d.grounded ? "Grounded" : "Orchestrator", d.answer || "No answer.", "assistant", true);
        if (d.sources && d.sources.length) {
          const s = document.createElement("div"); s.className = "sources";
          s.innerHTML = '<div class="lbl">Sources</div>' + d.sources.map((x) => `<a href="${esc(x.url)}" target="_blank" rel="noopener">[${esc(x.n)}] ${esc(x.title || x.url)}</a>`).join("");
          m.appendChild(s);
        }
        if (d.status === "denied") switchTab("permissions");
      } catch (e) { load.remove(); addMsg("Error: " + e.message, "system", "System"); }
      finally { clearBusy(); }
      return;
    }
    // Streaming path: tokens render live, with an elapsed-time status while waiting.
    // Route to a professional expert persona first (explicit pick or auto).
    let personaId = ($("persona-select") || {}).value || "auto", who = "Orchestrator";
    if (personaId === "auto") {
      try { const rt = await api.post("/api/personas/route", { prompt: text }); if (rt && rt.name) { who = rt.name; personaId = rt.id; } } catch (e) {}
    } else {
      const opt = $("persona-select").selectedOptions[0]; who = opt ? opt.textContent.replace(/ · skill$/, "") : "Expert";
    }
    setBusy(who);
    const m = addMsg("", "system", who); const pElem = m.querySelector("p");
    const finishMd = () => { const d = document.createElement("div"); d.className = "md"; d.innerHTML = md(raw); pElem.replaceWith(d); addCopy(m, () => raw.replace(/<think>[\s\S]*?<\/think>/g, "").trim()); chat.scrollTop = chat.scrollHeight; };
    BG() && BG().pulse && BG().pulse();
    const t0 = Date.now(); let raw = "", got = false;
    const timer = setInterval(() => { if (!got) pElem.textContent = "Thinking… " + Math.round((Date.now() - t0) / 1000) + "s"; }, 500);
    function paint() {
      let disp = raw.replace(/<think>[\s\S]*?<\/think>/g, "");
      const open = disp.indexOf("<think>"); if (open !== -1) disp = disp.slice(0, open);
      disp = disp.trim();
      pElem.textContent = disp || "Thinking…";
      chat.scrollTop = chat.scrollHeight;
    }
    try {
      const r = await fetch("/api/chat/stream", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ prompt: text, persona: personaId }) });
      if (!r.ok || !r.body) { raw = await r.text(); got = true; paint(); }
      else {
        const reader = r.body.getReader(), dec = new TextDecoder();
        for (;;) { const { done, value } = await reader.read(); if (done) break; raw += dec.decode(value, { stream: true }); got = true; paint(); }
      }
    } catch (e) { raw = raw || ("Error: " + e.message); paint(); }
    finally {
      clearInterval(timer);
      if (!raw.trim()) pElem.textContent = "No response. (Is Ollama running? Try a faster model from the top-bar model menu.)";
      else { finishMd(); rec(who, raw.replace(/<think>[\s\S]*?<\/think>/g, "").trim(), "assistant", true); }
      clearBusy(); logEvent("chat", "done");
    }
  }
  // Debate mode: the user is a participant; each turn feeds the running transcript.
  async function sendDebate(text) {
    const inp = $("user-input"); addMsg(text, "user", "You"); inp.value = "";
    debateHistory.push({ role: "user", text }); rec("You", text, "user", false); logEvent("debate", text.slice(0, 40));
    const load = addMsg("Agents debating…", "system", "Debate"); setBusy("Debate");
    try {
      const d = await api.post("/api/debate", { message: text, history: debateHistory });
      load.remove();
      const out = d.output || d.result || "(no response)";
      debateHistory.push({ role: "panel", text: out });
      const m = addMsg(out, "system", "Debate", true); addCopy(m, () => out); rec("Debate", out, "assistant", true);
    } catch (e) { load.remove(); addMsg("Error: " + e.message, "system", "System"); }
    finally { clearBusy(); }
  }
  // Research mode: structured, cited report rendered into the thread.
  async function sendResearch(text) {
    const inp = $("user-input"); addMsg(text, "user", "You"); inp.value = ""; rec("You", text, "user", false);
    logEvent("research", text.slice(0, 40));
    const load = addMsg("Researching via local LLM…", "system", "Research"); setBusy("Research");
    try {
      const d = await runPanel("research", text); load.remove();
      const txt = d.result || "(no result)";
      const m = addMsg(txt, "system", "Research", true); rec("Research", txt, "assistant", true);
      if (d.sources && d.sources.length) {
        const s = document.createElement("div"); s.className = "sources";
        s.innerHTML = '<div class="lbl">Sources</div>' + d.sources.map((x) => {
          if (typeof x === "string") return `<span style="display:block;font-size:.76rem;color:var(--muted)">${esc(x)}</span>`;
          const label = `[${esc(x.n || "")}] ${esc(x.title || x.url || "")}`;
          return x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${label}</a>` : `<span style="display:block;font-size:.76rem;color:var(--muted)">${label}</span>`;
        }).join("");
        m.appendChild(s);
      }
      addCopy(m, () => txt);
      const sb = document.createElement("button"); sb.className = "copybtn";
      sb.innerHTML = '<svg><use href="#ic-download"/></svg><span>Save</span>';
      sb.onclick = () => openSave(txt, "research_report.md"); m.appendChild(sb);
    } catch (e) { load.remove(); addMsg("Error: " + e.message, "system", "System"); }
    finally { clearBusy(); }
  }
  $("send-btn").onclick = sendChat;
  $("user-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });
  // Enter in any panel's input triggers that panel's primary action (the button
  // the task is assigned to). In a <textarea>, Ctrl/Cmd+Enter submits so Enter
  // can still add a newline.
  const ENTER_MAP = {
    "coding-input": "coding-btn", "image-input": "image-btn",
    "video-input": "video-btn", "computer-input": "computer-run-btn",
    "security-target": "security-scan-btn", "audio-gen-input": "audio-gen-btn", "tts-text": "tts-btn",
    "ingest-url": "ingest-btn", "memory-input": "memory-add-btn", "incorporate-url": "incorporate-btn",
    "invoice-client": "invoice-gen-btn", "invoice-desc": "invoice-gen-btn",
    "invoice-qty": "invoice-gen-btn", "invoice-rate": "invoice-gen-btn",
  };
  Object.entries(ENTER_MAP).forEach(([inId, btnId]) => {
    const el = $(inId), btn = $(btnId); if (!el || !btn) return;
    el.addEventListener("keydown", (e) => {
      const isArea = el.tagName === "TEXTAREA";
      if (e.key === "Enter" && (!isArea || e.ctrlKey || e.metaKey)) { e.preventDefault(); btn.click(); }
    });
  });
  $("chat-upload-btn").onclick = () => $("chat-file-uploader").click();
  $("chat-file-uploader").onchange = async function () {
    if (!this.files.length) return; const fd = new FormData(); fd.append("file", this.files[0]);
    try { const r = await fetch("/api/upload", { method: "POST", body: fd }); const d = await r.json(); addMsg("Uploaded: " + (d.saved_to || d.filename || this.files[0].name), "system", "System"); logEvent("upload", this.files[0].name); }
    catch (e) { addMsg("Upload failed", "system", "System"); }
  };

  // ---------- generic panel runner (research/coding/image/video) ----------
  async function runPanel(panel, prompt) { setBusy(META[panel] ? META[panel].t : panel); logEvent(panel, prompt.slice(0, 40)); try { return await api.post("/api/execute_panel", { panel, prompt }); } finally { clearBusy(); } }

  // Discussion + Research are now modes of Converse (see sendDebate / sendResearch).

  // CODING
  $("coding-btn").onclick = async () => {
    const v = $("coding-input").value.trim(); if (!v) return;
    $("coding-output").value = "Generating code…";
    try {
      const d = await runPanel("coding", v); $("coding-output").value = d.result;
      const b = $("coding-save-btn"); b.disabled = false; b.onclick = () => openSave($("coding-output").value, "generated_code.py");
      const ab = $("coding-apply-btn"); if (ab) ab.disabled = false;
    }
    catch (e) { $("coding-output").value = "Error: " + e.message; }
  };
  // Apply generated code into the workspace structure (needs Files access to
  // write into the project; otherwise it lands in a sandbox folder).
  if ($("coding-apply-btn")) $("coding-apply-btn").onclick = async () => {
    const content = $("coding-output").value, fn = $("coding-filename").value.trim();
    const st = $("coding-apply-status");
    if (!content.trim()) { st.textContent = "Generate some code first."; return; }
    if (!fn) { st.textContent = "Enter a filename/path to apply as."; return; }
    st.textContent = "Applying…"; setBusy("Apply code");
    try {
      const d = await api.post("/api/code/apply", { filename: fn, content });
      if (d.status === "ok") { st.innerHTML = `<span style="color:var(--good)">Saved → ${esc(d.saved_to)}</span>${d.note ? " · " + esc(d.note) : ""}`; }
      else st.innerHTML = `<span style="color:var(--bad)">${esc(d.msg || "Could not apply.")}</span>`;
    } catch (e) { st.innerHTML = `<span style="color:var(--bad)">Error: ${esc(e.message)}</span>`; }
    finally { clearBusy(); }
  };

  // IMAGE — generate + real Pillow editor
  $("image-btn").onclick = async () => {
    const v = $("image-input").value.trim(); if (!v) return;
    $("image-output").innerHTML = '<p class="muted">Generating…</p>';
    try {
      const d = await runPanel("image", v);
      if (!d.result) { $("image-output").innerHTML = `<p style="color:var(--bad)">${esc(d.error || "No image returned.")}</p>`; return; }
      $("image-output").innerHTML = `<img src="${esc(d.result)}" style="max-width:100%;max-height:440px;object-fit:contain;border-radius:10px">`;
      if (d.note) toast(d.note);
      else if (d.backend === "sd_api") toast("Rendered by AI backend" + (d.endpoint === "local" ? " (local)" : ""));
    }
    catch (e) { $("image-output").innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; }
  };
  // Image engine (Layer 2 backend) selector
  function applyImageEngineMode(mode, d) {
    const ep = $("image-endpoint"), save = $("image-engine-save"), test = $("image-engine-test"), hint = $("image-engine-hint");
    const isServer = mode === "sd_api";
    ep.style.display = isServer ? "" : "none";
    save.style.display = isServer ? "" : "none";
    test.style.display = (mode === "sd_api" || mode === "free_cloud") ? "" : "none";
    if (mode === "free_cloud")
      hint.textContent = "Free cloud AI image — no key, no account. Needs Network permission ON; your prompt is sent to the service, and it falls back to the local generator if blocked.";
    else if (isServer)
      hint.textContent = (d && d.is_local) ? "Local AI server — free, private, no permission needed." + (d && d.key_set ? " Key set." : "")
        : "External endpoint — needs Network permission ON" + (d && d.key_set ? " (key set via AIWS_IMAGE_KEY)." : " and a key via AIWS_IMAGE_KEY.");
    else hint.textContent = "Procedural runs fully offline. Free cloud needs no setup; AI server points at a local Stable Diffusion.";
  }
  async function loadImageEngine() {
    try {
      const d = await api.get("/api/image/backend");
      const sel = $("image-engine"); if (!sel) return;
      sel.value = d.mode || "procedural"; $("image-endpoint").value = d.endpoint || "";
      applyImageEngineMode(sel.value, d);
    } catch (e) {}
  }
  if ($("image-engine")) {
    $("image-engine").onchange = async () => {
      const mode = $("image-engine").value;
      applyImageEngineMode(mode, null);
      if (mode === "procedural") { await api.post("/api/image/backend", { mode: "procedural" }); loadImageEngine(); toast("Engine: local procedural (offline)"); }
      else if (mode === "free_cloud") { await api.post("/api/image/backend", { mode: "free_cloud" }); loadImageEngine(); toast("Engine: free cloud AI (needs Network permission)"); }
      else $("image-engine-hint").textContent = "Enter your AI server URL and Save. Local (127.0.0.1) needs no permission; an external host needs Network permission ON + a key via AIWS_IMAGE_KEY.";
    };
    $("image-engine-save").onclick = async () => {
      const ep = $("image-endpoint").value.trim();
      await api.post("/api/image/backend", { mode: "sd_api", endpoint: ep || "http://127.0.0.1:7860" });
      loadImageEngine(); toast("AI image backend saved");
    };
  }
  let editSource = null, editHist = [];
  function showEditImg() { $("image-output").innerHTML = `<img src="/downloads/${encodeURIComponent(editSource)}?t=${Date.now()}" style="max-width:100%;max-height:440px;object-fit:contain;border-radius:10px">`; }
  function enableEditbar(on) { const bar = $("image-editbar"); bar.style.opacity = on ? "1" : ".45"; bar.style.pointerEvents = on ? "auto" : "none"; $("image-export").disabled = !on; }
  async function applyEdit(p) {
    if (!editSource) return; setBusy("Image edit"); logEvent("image", p.op);
    try {
      const d = await api.post("/api/image/edit", Object.assign({ source: editSource }, p));
      if (d.status === "ok") { editHist.push(editSource); editSource = d.filename; showEditImg(); $("image-undo").disabled = false; if (d.width) { $("image-w").value = d.width; $("image-h").value = d.height; } }
      else toast(d.msg || "Edit failed");
    } catch (e) { toast("Edit error"); } finally { clearBusy(); }
  }
  $("image-edit-uploader").onchange = async function () {
    if (!this.files.length) return; const fd = new FormData(); fd.append("file", this.files[0]); setBusy("Upload");
    try { const r = await fetch("/api/upload", { method: "POST", body: fd }); const d = await r.json(); if (d.filename) { editSource = d.filename; editHist = []; showEditImg(); enableEditbar(true); $("image-undo").disabled = true; logEvent("image", "loaded " + d.filename); } else { toast(d.msg || "Upload failed"); } }
    catch (e) { toast("Upload failed"); } finally { clearBusy(); }
  };
  $("image-editbar").querySelectorAll("[data-op]").forEach((btn) => btn.onclick = () => {
    const op = btn.dataset.op, p = { op };
    if (op === "rotate") p.angle = btn.dataset.angle;
    if (op === "flip") p.dir = btn.dataset.dir;
    if (op === "crop") p.percent = btn.dataset.percent;
    if (op === "resize") { p.width = $("image-w").value; p.height = $("image-h").value; }
    applyEdit(p);
  });
  $("image-filter").onchange = () => { const f = $("image-filter").value; if (f) { applyEdit({ op: "filter", filter: f }); $("image-filter").value = ""; } };
  $("image-undo").onclick = () => { if (!editHist.length) return; editSource = editHist.pop(); showEditImg(); $("image-undo").disabled = !editHist.length; };
  $("image-export").onclick = () => { if (editSource) window.open("/downloads/" + encodeURIComponent(editSource), "_blank"); };

  // VIDEO — generate + real ffmpeg editor
  $("video-btn").onclick = async () => {
    const v = $("video-input").value.trim(); if (!v) return;
    $("video-output").innerHTML = '<p class="muted">Rendering clip…</p>';
    try {
      const d = await runPanel("video", v);
      if (d.url) {
        $("video-output").innerHTML = `<video src="${esc(d.url)}?t=${Date.now()}" controls autoplay loop muted playsinline style="max-width:100%;max-height:440px;border-radius:10px"></video>`;
        if (d.note) toast(d.note);
        else if (d.backend === "api") toast("Rendered by AI backend");
      } else {
        $("video-output").innerHTML = `<p style="color:var(--bad)">${esc(d.result || d.error || "No video returned.")}</p>`;
      }
    }
    catch (e) { $("video-output").innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; }
  };
  // Video engine (Layer 2 backend) selector
  async function loadVideoEngine() {
    try {
      const d = await api.get("/api/video/backend");
      const sel = $("video-engine"), ep = $("video-endpoint"), save = $("video-engine-save"), hint = $("video-engine-hint");
      if (!sel) return;
      sel.value = d.mode || "procedural"; ep.value = d.endpoint || "";
      const on = sel.value === "api";
      ep.style.display = on ? "" : "none"; save.style.display = on ? "" : "none";
      hint.textContent = on
        ? (d.is_local ? "Local AI server — free, private, no permission needed." + (d.key_set ? " Key set." : "")
                      : "External endpoint — needs Network permission ON" + (d.key_set ? " (key set via AIWS_VIDEO_KEY)." : " and a key via AIWS_VIDEO_KEY."))
        : "Procedural builds a looping clip offline via ffmpeg. For real text-to-video, point this at a local server.";
    } catch (e) {}
  }
  if ($("video-engine")) {
    $("video-engine").onchange = async () => {
      const on = $("video-engine").value === "api";
      $("video-endpoint").style.display = on ? "" : "none"; $("video-engine-save").style.display = on ? "" : "none";
      if (on) {
        $("video-engine-hint").textContent = "Enter your text-to-video server URL and Save. Local (127.0.0.1) needs no permission; an external host needs Network permission ON + a key via AIWS_VIDEO_KEY.";
      } else {
        await api.post("/api/video/backend", { mode: "procedural" }); loadVideoEngine(); toast("Engine: local procedural (offline)");
      }
    };
    $("video-engine-save").onclick = async () => {
      const ep = $("video-endpoint").value.trim();
      await api.post("/api/video/backend", { mode: "api", endpoint: ep });
      loadVideoEngine(); toast("AI video backend saved");
    };
  }
  let vidSource = null, vidHist = [];
  function vidRender(name) {
    const ext = name.split(".").pop().toLowerCase();
    const url = `/downloads/${encodeURIComponent(name)}?t=${Date.now()}`;
    let el;
    if (["png", "jpg", "jpeg", "gif"].includes(ext)) el = `<img src="${url}" style="max-width:100%;max-height:440px;object-fit:contain;border-radius:10px">`;
    else if (["mp3", "wav", "ogg", "m4a", "flac"].includes(ext)) el = `<audio controls src="${url}" style="width:100%"></audio>`;
    else el = `<video controls src="${url}" style="max-width:100%;max-height:440px;border-radius:10px"></video>`;
    $("video-output").innerHTML = el;
  }
  function showVid() { vidRender(vidSource); }
  function enableVidbar(on) { const bar = $("video-editbar"); bar.style.opacity = on ? "1" : ".45"; bar.style.pointerEvents = on ? "auto" : "none"; $("video-export").disabled = !on; }
  async function applyVid(p) {
    if (!vidSource) return; setBusy("Video edit"); logEvent("video", p.op);
    try {
      const d = await api.post("/api/video/edit", Object.assign({ source: vidSource }, p));
      if (d.status === "ok") { vidHist.push(vidSource); vidSource = d.filename; showVid(); $("video-undo").disabled = false; }
      else toast(d.msg || "Edit failed");
    } catch (e) { toast("Edit error"); } finally { clearBusy(); }
  }
  $("video-edit-uploader").onchange = async function () {
    if (!this.files.length) return; const fd = new FormData(); fd.append("file", this.files[0]); setBusy("Upload");
    try { const r = await fetch("/api/upload", { method: "POST", body: fd }); const d = await r.json(); if (d.filename) { vidSource = d.filename; vidHist = []; showVid(); enableVidbar(true); $("video-undo").disabled = true; logEvent("video", "loaded " + d.filename); } else { toast(d.msg || "Upload failed"); } }
    catch (e) { toast("Upload failed"); } finally { clearBusy(); }
  };
  $("video-editbar").querySelectorAll("[data-vop]").forEach((btn) => btn.onclick = () => {
    const op = btn.dataset.vop, p = { op };
    if (op === "trim") { p.start = $("video-start").value || 0; p.end = $("video-end").value; }
    if (op === "thumbnail") p.time = $("video-thumb-t").value || 0;
    if (op === "resize") p.width = $("video-width").value || 480;
    applyVid(p);
  });
  $("video-fmt").onchange = () => { const f = $("video-fmt").value; if (f) { applyVid({ op: "convert", target: f }); $("video-fmt").value = ""; } };
  $("video-undo").onclick = () => { if (!vidHist.length) return; vidSource = vidHist.pop(); showVid(); $("video-undo").disabled = !vidHist.length; };
  $("video-export").onclick = () => { if (vidSource) window.open("/downloads/" + encodeURIComponent(vidSource), "_blank"); };

  // FILES
  let lastFile = null;
  $("upload-btn").onclick = () => $("file-uploader").click();
  async function doUpload(file) {
    lastFile = file;
    const fd = new FormData(); fd.append("file", file);
    $("drop-zone").innerHTML = `<p>Uploading ${esc(file.name)}…</p>`; setBusy("Upload"); logEvent("upload", file.name);
    try {
      const r = await fetch("/api/upload", { method: "POST", body: fd }); const d = await r.json();
      if (!d.filename) { $("drop-zone").innerHTML = `<p style="color:var(--bad)">${esc(d.msg || "Upload failed")}</p>`; return; }
      $("drop-zone").innerHTML = `<p style="color:var(--good)">Uploaded: ${esc(d.filename)} — now use Convert or Compress.</p>`;
      const b = $("download-file-btn"); b.disabled = false; b.onclick = () => window.open("/api/download/" + encodeURIComponent(d.filename), "_blank");
      if (typeof editorRefresh === "function") editorRefresh();
    } catch (e) { $("drop-zone").innerHTML = `<p style="color:var(--bad)">Upload error: ${esc(e.message)}</p>`; } finally { clearBusy(); }
  }
  $("file-uploader").onchange = function () { if (this.files.length) doUpload(this.files[0]); };
  // ---- document editor (text files in the workspace) ----
  async function editorRefresh() {
    const sel = $("editor-file"); if (!sel) return;
    try {
      const d = await api.get("/api/file/list"); const files = (d && d.files) || [];
      const cur = sel.value;
      sel.innerHTML = '<option value="">Select a document…</option>' +
        files.map((f) => `<option value="${esc(f.name)}">${esc(f.name)} · ${esc(f.size)}b</option>`).join("");
      if (cur) sel.value = cur;
    } catch (e) {}
  }
  if ($("editor-file")) {
    $("editor-refresh").onclick = editorRefresh;
    $("editor-file").onchange = async () => {
      const name = $("editor-file").value; const st = $("editor-status");
      if (!name) { $("editor-area").value = ""; return; }
      st.textContent = "Opening…";
      try { const d = await api.get("/api/file/content?name=" + encodeURIComponent(name));
        if (d.status === "ok") { $("editor-area").value = d.content; $("editor-newname").value = ""; st.textContent = "Editing " + name; }
        else st.innerHTML = `<span style="color:var(--bad)">${esc(d.msg)}</span>`;
      } catch (e) { st.innerHTML = `<span style="color:var(--bad)">${esc(e.message)}</span>`; }
    };
    $("editor-save").onclick = async () => {
      const name = ($("editor-newname").value.trim() || $("editor-file").value); const st = $("editor-status");
      if (!name) { st.textContent = "Pick a document or type a new file name."; return; }
      st.textContent = "Saving…"; setBusy("Save document");
      try {
        const d = await api.post("/api/file/save", { name, content: $("editor-area").value });
        if (d.status === "ok") { st.innerHTML = `<span style="color:var(--good)">Saved → ${esc(d.name)}</span>`; await editorRefresh(); $("editor-file").value = d.name; $("editor-newname").value = ""; }
        else st.innerHTML = `<span style="color:var(--bad)">${esc(d.msg)}</span>`;
      } catch (e) { st.innerHTML = `<span style="color:var(--bad)">${esc(e.message)}</span>`; }
      finally { clearBusy(); }
    };
    editorRefresh();
  }
  const dz = $("drop-zone");
  ["dragover", "dragenter"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("hover"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("hover"); }));
  dz.addEventListener("drop", (e) => { if (e.dataTransfer.files.length) doUpload(e.dataTransfer.files[0]); });
  $("convert-btn").onclick = async () => {
    if (!lastFile) { toast("Upload a file first"); return; }
    const target = $("convert-format").value;
    dz.innerHTML = `<p style="color:var(--sky)">Converting to ${target.toUpperCase()}…</p>`; setBusy("Convert");
    const fd = new FormData(); fd.append("file", lastFile);
    try {
      const r = await fetch("/api/file/convert?target=" + encodeURIComponent(target), { method: "POST", body: fd });
      const d = await r.json();
      if (d.status === "ok" && d.url) { dz.innerHTML = `<p style="color:var(--good)">Converted → <a href="${esc(d.url)}" target="_blank" style="color:var(--sky)">${esc(d.url.split("/").pop())}</a></p>`; logEvent("convert", target); }
      else dz.innerHTML = `<p style="color:var(--bad)">${esc(d.msg || "Convert failed")}</p>`;
    } catch (e) { dz.innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; } finally { clearBusy(); }
  };
  $("compress-btn").onclick = async () => {
    if (!lastFile) { toast("Upload a file first"); return; }
    dz.innerHTML = `<p style="color:var(--sky)">Compressing ${esc(lastFile.name)}…</p>`; setBusy("Compress");
    const fd = new FormData(); fd.append("file", lastFile);
    try {
      const r = await fetch("/api/file/compress", { method: "POST", body: fd });
      const d = await r.json();
      if (d.status === "ok" && d.url) {
        const kb = (n) => (n / 1024).toFixed(1) + " KB";
        const note = d.saved_pct > 0 ? `<b style="color:var(--good)">${d.saved_pct}% smaller</b>` : `<b style="color:var(--warn)">already optimized — no reduction</b>`;
        dz.innerHTML = `<p>Compressed: ${kb(d.before)} → ${kb(d.after)} · ${note} · <a href="${esc(d.url)}" target="_blank" style="color:var(--sky)">download</a></p>`;
        logEvent("compress", d.saved_pct + "%");
      } else dz.innerHTML = `<p style="color:var(--bad)">${esc(d.msg || "Compress failed")}</p>`;
    } catch (e) { dz.innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; } finally { clearBusy(); }
  };

  // COMPUTER CONTROL
  $("computer-run-btn").onclick = async () => {
    const v = $("computer-input").value.trim(); if (!v) return;
    $("computer-output").textContent = "Running…"; setBusy("Host command"); logEvent("exec", v.slice(0, 40));
    try { const d = await api.post("/api/computer", { command: v }); $("computer-output").textContent = d.output || d.status || ""; if (d.status === "denied") toast("Permission denied — enable Execute"); }
    catch (e) { $("computer-output").textContent = "Error: " + e.message; } finally { clearBusy(); }
  };
  $("screenshot-btn").onclick = async () => {
    setBusy("Screenshot"); logEvent("computer", "screenshot");
    try {
      const d = await api.post("/api/computer/screenshot", {});
      if (d.status === "ok" && d.url) { const out = $("screenshot-output"); out.style.display = "grid"; out.innerHTML = `<img src="${esc(d.url)}?t=${Date.now()}" style="max-width:100%;max-height:440px;object-fit:contain;border-radius:10px">`; }
      else { $("computer-output").textContent = d.msg || "Screenshot failed"; if (d.status === "denied") switchTab("permissions"); }
    } catch (e) { $("computer-output").textContent = "Error: " + e.message; } finally { clearBusy(); }
  };
  $("go-perms-btn").onclick = () => switchTab("permissions");

  // AUDIO
  let transcribeSource = null;
  $("audio-uploader").onchange = async function () {
    if (!this.files.length) return; const fd = new FormData(); fd.append("file", this.files[0]);
    try {
      const r = await fetch("/api/upload", { method: "POST", body: fd }); const d = await r.json();
      transcribeSource = d.filename || null;
      $("audio-transcript").innerHTML = transcribeSource
        ? '<p style="color:var(--good)">Audio uploaded. Click Transcribe.</p>'
        : `<p style="color:var(--bad)">${esc(d.msg || "Upload failed")}</p>`;
    }
    catch (e) { $("audio-transcript").innerHTML = '<p style="color:var(--bad)">Upload failed</p>'; }
  };
  $("audio-gen-btn").onclick = async () => {
    const v = $("audio-gen-input").value.trim(); if (!v) return;
    $("audio-gen-output").innerHTML = '<p class="muted">Synthesizing…</p>'; setBusy("Audio gen");
    try {
      const d = await api.post("/api/audio/generate", { prompt: v });
      if (d.url) {
        $("audio-gen-output").innerHTML = `<audio src="${esc(d.url)}?t=${Date.now()}" controls autoplay style="width:100%"></audio>`;
        if (d.note) toast(d.note);
        else if (d.backend === "api") toast("Rendered by AI backend");
      } else {
        $("audio-gen-output").innerHTML = `<p style="color:var(--bad)">${esc(d.result || d.error || "No audio returned.")}</p>`;
      }
      logEvent("audio", "generate");
    } catch (e) { $("audio-gen-output").innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; }
    finally { clearBusy(); }
  };
  async function loadAudioEngine() {
    try {
      const d = await api.get("/api/audio/backend");
      const sel = $("audio-engine"), ep = $("audio-endpoint"), save = $("audio-engine-save"), hint = $("audio-engine-hint");
      if (!sel) return;
      sel.value = d.mode || "procedural"; ep.value = d.endpoint || "";
      const on = sel.value === "api";
      ep.style.display = on ? "" : "none"; save.style.display = on ? "" : "none";
      hint.textContent = on
        ? (d.is_local ? "Local AI server — free, private, no permission needed." + (d.key_set ? " Key set." : "")
                      : "External endpoint — needs Network permission ON" + (d.key_set ? " (key set via AIWS_AUDIO_KEY)." : " and a key via AIWS_AUDIO_KEY."))
        : "Procedural synthesizes a short track offline. For real text-to-audio, point this at a local MusicGen server.";
    } catch (e) {}
  }
  if ($("audio-engine")) {
    $("audio-engine").onchange = async () => {
      const on = $("audio-engine").value === "api";
      $("audio-endpoint").style.display = on ? "" : "none"; $("audio-engine-save").style.display = on ? "" : "none";
      if (on) {
        $("audio-engine-hint").textContent = "Enter your text-to-audio server URL and Save. Local (127.0.0.1) needs no permission; an external host needs Network permission ON + a key via AIWS_AUDIO_KEY.";
      } else {
        await api.post("/api/audio/backend", { mode: "procedural" }); loadAudioEngine(); toast("Engine: local procedural (offline)");
      }
    };
    $("audio-engine-save").onclick = async () => {
      const ep = $("audio-endpoint").value.trim();
      await api.post("/api/audio/backend", { mode: "api", endpoint: ep });
      loadAudioEngine(); toast("AI audio backend saved");
    };
  }
  $("audio-transcribe-btn").onclick = async () => {
    if (!transcribeSource) { $("audio-transcript").innerHTML = '<p style="color:var(--bad)">Upload an audio file first.</p>'; return; }
    $("audio-transcript").innerHTML = '<p class="muted">Transcribing… (first run may load the model)</p>'; setBusy("Transcribe");
    try {
      const d = await api.post("/api/audio/transcribe", { source: transcribeSource });
      const color = d.status === "ok" ? "" : "color:var(--muted)";
      $("audio-transcript").innerHTML = `<p style="white-space:pre-wrap;${color}">${esc(d.result || "No result.")}</p>`;
      logEvent("audio", "transcribe");
    } catch (e) { $("audio-transcript").innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; }
    finally { clearBusy(); }
  };
  $("tts-btn").onclick = async () => {
    const t = $("tts-text").value.trim(); if (!t) return;
    $("tts-output").innerHTML = '<p class="muted">Generating speech…</p>'; setBusy("TTS");
    try {
      const d = await api.post("/api/audio/tts", { text: t });
      if (d.url) {
        $("tts-output").innerHTML = `<audio src="${esc(d.url)}?t=${Date.now()}" controls autoplay style="width:100%"></audio>`;
      } else {
        $("tts-output").innerHTML = `<p style="color:var(--muted);white-space:pre-wrap">${esc(d.result || "No audio.")}</p>`;
      }
      logEvent("audio", "tts");
    } catch (e) { $("tts-output").innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; }
    finally { clearBusy(); }
  };
  // AUDIO EDITOR (ffmpeg): convert / trim / normalize / fade-in
  let audSource = null, audHist = [];
  function showAud() { $("audio-edit-preview").innerHTML = `<audio controls src="/downloads/${encodeURIComponent(audSource)}?t=${Date.now()}" style="width:100%"></audio>`; }
  function enableAudbar(on) { const bar = $("audio-editbar"); bar.style.opacity = on ? "1" : ".45"; bar.style.pointerEvents = on ? "auto" : "none"; $("audio-export").disabled = !on; }
  async function applyAud(p) {
    if (!audSource) return; setBusy("Audio edit"); logEvent("audio", p.op);
    try {
      const d = await api.post("/api/audio/edit", Object.assign({ source: audSource }, p));
      if (d.status === "ok") { audHist.push(audSource); audSource = d.filename; showAud(); $("audio-undo").disabled = false; }
      else toast(d.msg || "Edit failed");
    } catch (e) { toast("Edit error"); } finally { clearBusy(); }
  }
  $("audio-edit-uploader").onchange = async function () {
    if (!this.files.length) return; const fd = new FormData(); fd.append("file", this.files[0]); setBusy("Upload");
    try { const r = await fetch("/api/upload", { method: "POST", body: fd }); const d = await r.json(); if (d.filename) { audSource = d.filename; audHist = []; showAud(); enableAudbar(true); $("audio-undo").disabled = true; logEvent("audio", "loaded " + d.filename); } else { toast(d.msg || "Upload failed"); } }
    catch (e) { toast("Upload failed"); } finally { clearBusy(); }
  };
  $("audio-editbar").querySelectorAll("[data-aop]").forEach((btn) => btn.onclick = () => {
    const op = btn.dataset.aop, p = { op };
    if (op === "trim") { p.start = $("audio-start").value || 0; p.end = $("audio-end").value; }
    if (op === "fadein") p.seconds = $("audio-fade").value || 3;
    applyAud(p);
  });
  $("audio-fmt").onchange = () => { const f = $("audio-fmt").value; if (f) { applyAud({ op: "convert", target: f }); $("audio-fmt").value = ""; } };
  $("audio-undo").onclick = () => { if (!audHist.length) return; audSource = audHist.pop(); showAud(); $("audio-undo").disabled = !audHist.length; };
  $("audio-export").onclick = () => { if (audSource) window.open("/downloads/" + encodeURIComponent(audSource), "_blank"); };

  // BUSINESS
  $("invoice-gen-btn").onclick = async () => {
    const payload = { client: $("invoice-client").value || "Client", items: [{ desc: $("invoice-desc").value, qty: $("invoice-qty").value, rate: $("invoice-rate").value }] };
    $("invoice-output").innerHTML = '<p class="muted">Generating…</p>'; setBusy("Invoice");
    try { const d = await api.post("/api/business/invoice", payload); $("invoice-output").innerHTML = `<pre>${esc(d.invoice_text)}</pre><button class="btn ghost sm" id="invoice-save" style="margin-top:10px">Save invoice</button>`; logEvent("business", "invoice"); $("invoice-save").onclick = () => openSave(d.invoice_text, "invoice.txt"); }
    catch (e) { $("invoice-output").innerHTML = '<p style="color:var(--bad)">Error</p>'; } finally { clearBusy(); }
  };

  // WEB
  // ---------- Knowledge & Tools: sub-tab switching ----------
  const KN_HINT = {
    ingest: "Pull in a URL or file — text, image, audio or video. Remote sources need Network.",
    memory: "Short facts the brain keeps and can recall. Stays on this device.",
    tools: "Clone a GitHub repo as a capability, or scan the local registry.",
  };
  function setKnSec(kn) {
    document.querySelectorAll("#kn-modes .cmode").forEach((b) => b.classList.toggle("active", b.dataset.kn === kn));
    document.querySelectorAll(".kn-sec").forEach((s) => s.style.display = (s.id === "kn-" + kn) ? "" : "none");
    if ($("kn-hint")) $("kn-hint").textContent = KN_HINT[kn] || "";
    if (kn === "memory") { loadMemory(); }
    if (kn === "tools" && typeof loadAgents === "function") loadAgents();
  }
  document.querySelectorAll("#kn-modes .cmode").forEach((b) => b.onclick = () => setKnSec(b.dataset.kn));

  // ---------- Unified ingest: any URL type (page / image / audio / video / repo) ----------
  async function ingestFromUrl() {
    const url = $("ingest-url").value.trim(); if (!url) return;
    const out = $("scrape-output"), stA = $("ingest-status");
    if (!/^https?:\/\//i.test(url)) { stA.innerHTML = '<span style="color:var(--bad)">Enter a full http(s) URL.</span>'; return; }
    const isRepo = /^https?:\/\/github\.com\/[^/\s]+\/[^/\s]+\/?$/.test(url);
    out.innerHTML = '<p class="muted">Extracting…</p>'; stA.textContent = ""; setBusy("Ingest"); logEvent("web", url.slice(0, 40));
    try {
      const d = await api.post("/api/ingest/url", { url });
      if (d.status === "denied") { out.innerHTML = `<p style="color:var(--bad)">${esc(d.message)}</p>`; switchTab("permissions"); return; }
      if (d.status === "error" || d.error) { out.innerHTML = `<p style="color:var(--bad)">Error: ${esc(d.message || d.error)}</p>`; return; }
      const kind = d.kind || "page", u = esc(d.url || "");
      if (kind === "image") out.innerHTML = `<p class="faint">Image · ${esc(d.bytes || "?")} bytes</p><img src="${u}" alt="ingested image" style="max-width:100%;border-radius:12px;border:1px solid var(--line-2)">`;
      else if (kind === "audio") out.innerHTML = `<p class="faint">Audio · ${esc(d.bytes || "?")} bytes</p><audio controls src="${u}" style="width:100%"></audio>`;
      else if (kind === "video") out.innerHTML = `<p class="faint">Video · ${esc(d.bytes || "?")} bytes</p><video controls src="${u}" style="max-width:100%;border-radius:12px"></video>`;
      else if (kind === "file") out.innerHTML = `<p class="faint">File saved · ${esc(d.bytes || "?")} bytes</p><a class="btn ghost" href="${u}" target="_blank" rel="noopener"><svg><use href="#ic-download"/></svg>Open ${esc(d.filename || "file")}</a>`;
      else out.innerHTML = `<h3 style="color:var(--sky)">${esc(d.title || "Page")}</h3><p class="faint">${esc(d.length || 0)} bytes</p><div class="md">${md(d.snippet || "")}</div>`;
      // For a page or a repo, offer to pull it into the workspace.
      if (kind === "page" || isRepo) {
        const row = document.createElement("div"); row.className = "row"; row.style.marginTop = "12px";
        const add = document.createElement("button"); add.className = "btn primary";
        add.innerHTML = `<svg><use href="#ic-wrench"/></svg>${isRepo ? "Incorporate as capability" : "Add to workspace"}`;
        const st = document.createElement("span"); st.className = "faint"; st.style.cssText = "font-size:.8rem;align-self:center";
        add.onclick = async () => {
          st.textContent = isRepo ? "Incorporating…" : "Adding…"; add.disabled = true; setBusy("Add to workspace");
          try {
            const r = await api.post("/api/web/add_to_workspace", { url, title: d.title || "", content: "" });
            if (r.status === "ok" || r.status === "success") st.innerHTML = `<span style="color:var(--good)">${esc(r.message || ("Added → " + (r.saved_to || "workspace")))}</span>`;
            else if (r.status === "denied") st.innerHTML = `<span style="color:var(--bad)">${esc(r.message)}</span>`;
            else st.innerHTML = `<span style="color:var(--bad)">${esc(r.message || r.msg || "Could not add.")}</span>`;
            if (typeof loadAgents === "function") loadAgents();
          } catch (e) { st.innerHTML = `<span style="color:var(--bad)">Error: ${esc(e.message)}</span>`; }
          finally { add.disabled = false; clearBusy(); }
        };
        row.appendChild(add); row.appendChild(st); out.appendChild(row);
      }
    } catch (e) { out.innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; } finally { clearBusy(); }
  }
  if ($("ingest-btn")) $("ingest-btn").onclick = ingestFromUrl;

  // MEMORY
  async function loadMemory() {
    try { const d = await api.get("/api/memory/list"); const mem = d.memories || [];
      $("mem-count").textContent = mem.length;
      $("memory-list").innerHTML = mem.length ? mem.map((m) => `<div class="tile"><p>${esc(m.text)}</p><small class="faint">${esc(m.timestamp || "")}</small></div>`).join("") : '<p class="muted">No memories yet.</p>';
    } catch (e) {}
  }
  $("memory-add-btn").onclick = async () => {
    const t = $("memory-input").value.trim(); if (!t) return;
    try { await api.post("/api/memory/add", { text: t }); $("memory-input").value = ""; logEvent("memory", "added"); loadMemory(); } catch (e) { toast("Failed"); }
  };
  $("memory-refresh-btn").onclick = loadMemory;

  // TOOL HUB
  $("scan-tools-btn").onclick = async () => {
    $("tool-list").innerHTML = '<p class="muted">Scanning…</p>'; setBusy("Scan tools");
    try {
      const [tools, st] = await Promise.all([api.get("/api/tools"), api.get("/api/tools/state").catch(() => ({ states: {} }))]);
      const states = (st && st.states) || {};
      $("tool-list").innerHTML = tools.map((t) => {
        const on = states[t.name] !== false;
        return `<div class="tile"><div class="trow"><h4>${esc(t.name)}</h4><label class="switch"><input type="checkbox" data-tool="${esc(t.name)}" ${on ? "checked" : ""}><span class="slider"></span></label></div><p>${esc(t.description)}</p></div>`;
      }).join("");
      $("tool-list").querySelectorAll("input[data-tool]").forEach((cb) => cb.onchange = async () => {
        try { await api.post("/api/tools/state", { name: cb.dataset.tool, enabled: cb.checked }); logEvent("tools", (cb.checked ? "on " : "off ") + cb.dataset.tool); }
        catch (e) { toast("Toggle failed"); cb.checked = !cb.checked; }
      });
      logEvent("tools", tools.length + " loaded");
    } catch (e) { $("tool-list").innerHTML = '<p style="color:var(--bad)">Failed</p>'; } finally { clearBusy(); }
  };

  // WORKFLOW
  $("workflow-refresh-btn").onclick = async () => {
    $("workflow-list").innerHTML = '<p class="muted">Loading…</p>'; setBusy("Workflows");
    try { const d = await api.get("/api/workflow/list"); $("workflow-list").innerHTML = (d.workflows || []).map((w) => `<div class="tile"><h4>${esc(w.name)}</h4><p>${esc((w.nodes || []).join(" → "))}</p><span class="tag on">● ${esc(w.status)}</span></div>`).join(""); }
    catch (e) { $("workflow-list").innerHTML = '<p style="color:var(--bad)">Failed</p>'; } finally { clearBusy(); }
  };

  // SECURITY
  const SEV_META = { crit: ["var(--bad)", "CRITICAL"], warn: ["var(--accent)", "WARNING"], info: ["var(--muted)", "INFO"], ok: ["var(--good)", "OK"] };
  if ($("security-type")) {
    $("security-type").onchange = () => {
      $("security-target").style.display = $("security-type").value === "recon" ? "" : "none";
    };
  }
  $("security-scan-btn").onclick = async () => {
    const type = $("security-type").value;
    const target = $("security-target").value.trim();
    if (type === "recon" && !target) { toast("Enter a target, or switch to Local audit."); return; }
    const scoreEl = $("security-score"), out = $("security-output");
    scoreEl.style.display = "none";
    out.innerHTML = '<p class="muted">Auditing…</p>'; setBusy("Security"); logEvent("security", type);
    try {
      const d = await api.post("/api/security/scan", { type, target });
      if (d.findings) {
        const lvlColor = d.level === "good" ? "var(--good)" : (d.level === "fair" ? "var(--accent)" : "var(--bad)");
        scoreEl.style.display = ""; scoreEl.innerHTML =
          `<div style="font-size:26px;font-weight:700;color:${lvlColor}">${esc(d.score)}<span style="font-size:14px;color:var(--muted)">/100 · ${esc((d.level||"").toUpperCase())}</span></div>`;
        let groups = {};
        d.findings.forEach((f) => { (groups[f.group] = groups[f.group] || []).push(f); });
        out.innerHTML = Object.keys(groups).map((g) =>
          `<div style="margin:10px 0 4px;font-weight:600;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.05em">${esc(g)}</div>` +
          groups[g].map((f) => {
            const m = SEV_META[f.severity] || SEV_META.info;
            return `<div style="display:flex;gap:8px;padding:6px 0;border-bottom:1px solid rgba(255,255,255,.05)">
              <span style="color:${m[0]};font-size:11px;font-weight:700;min-width:64px">${m[1]}</span>
              <span><b>${esc(f.title)}</b><br><span class="faint" style="font-size:13px">${esc(f.detail)}</span></span></div>`;
          }).join("")
        ).join("");
      } else {
        out.innerHTML = `<p style="white-space:pre-wrap">${esc(d.result || "No result.")}</p>`;
      }
    } catch (e) { out.innerHTML = `<p style="color:var(--bad)">Error: ${esc(e.message)}</p>`; }
    finally { clearBusy(); }
  };

  // PERMISSIONS
  async function loadPermissions() {
    try {
      const p = await api.get("/api/permissions");
      $("perm-network").checked = !!p.network; $("perm-delete").checked = !!p.delete; $("perm-execute").checked = !!p.execute;
      reflectPerms(p);
    } catch (e) {}
    try {
      const a = await api.get("/api/access"); const acc = (a && a.access) || {};
      ["screen", "shell", "camera", "microphone", "files"].forEach((k) => { const el = $("acc-" + k); if (el) el.checked = !!acc[k]; });
    } catch (e) {}
  }
  function reflectPerms(p) {
    if ($("rail-perms-manage") && !$("rail-perms-manage").dataset.wired) { $("rail-perms-manage").dataset.wired = "1"; $("rail-perms-manage").onclick = () => switchTab("permissions"); }
    $("pdot-network").classList.toggle("on", !!p.network);
    $("pdot-delete").classList.toggle("on", !!p.delete);
    $("pdot-execute").classList.toggle("on", !!p.execute);
    BG() && BG().setAlert(!!p.network);
  }
  $("save-perms-btn").onclick = async () => {
    const p = { network: $("perm-network").checked, delete: $("perm-delete").checked, execute: $("perm-execute").checked };
    try { await api.post("/api/permissions", p); reflectPerms(p); toast("Policy saved"); logEvent("policy", "updated"); } catch (e) { toast("Save failed"); }
  };
  document.querySelectorAll("input[data-cap]").forEach((cb) => cb.onchange = async () => {
    try { await api.post("/api/access", { key: cb.dataset.cap, enabled: cb.checked }); toast((cb.checked ? "Allowed: " : "Blocked: ") + cb.dataset.cap); logEvent("access", (cb.checked ? "on " : "off ") + cb.dataset.cap); }
    catch (e) { toast("Save failed"); cb.checked = !cb.checked; }
  });

  // LEARN / KNOWLEDGE FEED (persistent RAG ingestion)
  async function refreshRag() { try { const d = await api.get("/api/memory/stats"); if (typeof d.total_chunks === "number") $("rag-count").textContent = d.total_chunks; } catch (e) {} }
  $("learn-btn").onclick = async () => {
    const f = $("learn-uploader").files[0]; if (!f) { toast("Choose a file to learn"); return; }
    $("learn-status").textContent = "Learning " + f.name + "…"; setBusy("Learn"); logEvent("learn", f.name);
    const fd = new FormData(); fd.append("file", f);
    try {
      const r = await fetch("/api/learn/file", { method: "POST", body: fd }); const d = await r.json();
      if (d.status === "ok") { $("learn-status").innerHTML = `<span style="color:var(--good)">Learned ${esc(d.chunks)} chunks from ${esc(d.filename)}.</span>`; refreshRag(); }
      else $("learn-status").innerHTML = `<span style="color:var(--bad)">${esc(d.msg || "Learn failed")}</span>`;
    } catch (e) { $("learn-status").innerHTML = `<span style="color:var(--bad)">Error: ${esc(e.message)}</span>`; } finally { clearBusy(); }
  };

  // INCORPORATE TOOL / REPO (gated on Network permission server-side)
  $("incorporate-btn").onclick = async () => {
    const url = $("incorporate-url").value.trim(); if (!url) { toast("Paste a repo URL"); return; }
    $("incorporate-status").textContent = "Incorporating…"; setBusy("Incorporate"); logEvent("incorporate", url.slice(0, 40));
    try {
      const d = await api.post("/api/tools/incorporate", { url });
      const color = d.status === "success" ? "var(--good)" : (d.status === "denied" ? "var(--warn)" : "var(--bad)");
      $("incorporate-status").innerHTML = `<span style="color:${color}">${esc(d.message || d.status)}</span>`;
      if (d.status === "success") { $("incorporate-url").value = ""; loadAgents(); toast("Agent added to the brain"); }
      if (d.status === "denied") switchTab("permissions");
    } catch (e) { $("incorporate-status").innerHTML = `<span style="color:var(--bad)">Error: ${esc(e.message)}</span>`; } finally { clearBusy(); }
  };

  // BUG DETECTOR (local AST scan)
  $("bugs-scan-btn").onclick = async () => {
    $("bugs-output").textContent = "Scanning workspace modules…"; setBusy("Bug scan"); logEvent("bugs", "scan");
    try {
      const d = await api.post("/api/bugs/scan", {});
      $("bugs-summary").style.display = "flex";
      $("bugs-detected").textContent = d.issues_detected || 0;
      $("bugs-healed").textContent = d.issues_eliminated || 0;
      $("bugs-output").textContent = (d.details || []).join("\n") || "No details.";
    } catch (e) { $("bugs-output").textContent = "Error: " + e.message; } finally { clearBusy(); }
  };

  // ---------- reactive background: poll real state ----------
  async function pollDevices() {
    try {
      const d = await api.get("/api/devices");
      if (typeof d.cpu === "number") { $("sys-cpu").textContent = d.cpu.toFixed(0) + "%"; $("cpu-meter").style.width = d.cpu + "%"; BG() && BG().setEnergy(d.cpu / 100); }
      if (typeof d.ram === "number") { $("sys-ram").textContent = d.ram.toFixed(0) + "%"; $("ram-meter").style.width = d.ram + "%"; }
    } catch (e) {}
  }
  async function pollHealth() {
    let ok = false; try { const r = await fetch("/health"); ok = r.ok; } catch (e) { ok = false; }
    const pill = $("conn-pill"); pill.classList.toggle("off", !ok);
    $("conn-txt").textContent = ok ? "Backend · Live" : "Backend · Offline";
    BG() && BG().setConnected(ok);
  }

  // ---------- theme cycling ----------
  const themeBtn = $("theme-btn");
  function refreshThemeName() { $("theme-name").textContent = BG() ? BG().getTheme() : "Neural"; }
  themeBtn.onclick = () => {
    if (!BG()) return; const list = BG().themes, cur = BG().getTheme();
    const next = list[(list.indexOf(cur) + 1) % list.length];
    BG().setTheme(next); refreshThemeName(); logEvent("theme", next);
  };

  // ---------- model switcher (local Ollama; Auto = best installed) ----------
  const mov = $("model-overlay");
  let modelData = null;
  const shortM = (s) => (s || "").replace(/^ollama\//, "") || "model";
  function paintModelPill() {
    const d = modelData || {};
    $("model-name").textContent = !d.reachable ? "LLM · offline" : (d.pinned ? shortM(d.pinned) : "Auto · " + shortM(d.selected_default || ""));
  }
  async function loadModel() { try { modelData = await api.get("/api/model"); } catch (e) { modelData = { reachable: false }; } paintModelPill(); }
  function renderModelList() {
    const d = modelData || {}, installed = d.installed_models || [], cur = d.pinned || null, list = $("model-list");
    let html = `<div class="mrow ${!cur ? "sel" : ""}" data-m="auto"><span class="nm">Auto — best installed${d.selected_default ? " · " + esc(shortM(d.selected_default)) : ""}</span>${!cur ? '<span class="badge">active</span>' : ""}</div>`;
    html += installed.map((m) => { const sm = shortM(m), sel = cur && (cur === m || cur === sm); return `<div class="mrow ${sel ? "sel" : ""}" data-m="${esc(m)}"><span class="nm">${esc(sm)}</span>${sel ? '<span class="badge">active</span>' : ""}</div>`; }).join("");
    if (!installed.length) html += '<p class="faint" style="padding:8px">No local models detected. Start Ollama and pull a model (e.g. ollama pull llama3.2:3b).</p>';
    list.innerHTML = html;
    list.querySelectorAll(".mrow").forEach((r) => r.onclick = async () => {
      try { modelData = await api.post("/api/model", { model: r.dataset.m }); paintModelPill(); logEvent("model", r.dataset.m === "auto" ? "auto" : shortM(r.dataset.m)); renderModelList(); mov.classList.remove("show"); }
      catch (e) { toast("Model switch failed"); }
    });
  }
  $("model-btn").onclick = async () => { await loadModel(); renderModelList(); mov.classList.add("show"); };

  // ---------- command palette ----------
  const pov = $("palette-overlay"), pin = $("palette-input"), pres = $("palette-results");
  let psel = 0, pfiltered = FLAT.slice();
  function renderPalette() {
    pres.innerHTML = pfiltered.map((it, i) => `<div class="pr ${i === psel ? "sel" : ""}" data-id="${it.id}"><svg><use href="#${it.ic}"/></svg><span>${esc(it.t)}</span><span class="g">panel</span></div>`).join("") || '<div class="pr"><span class="faint">No matches</span></div>';
    pres.querySelectorAll(".pr[data-id]").forEach((el) => el.onclick = () => { switchTab(el.dataset.id); closePalette(); });
  }
  function openPalette() { pov.classList.add("show"); pin.value = ""; pfiltered = FLAT.slice(); psel = 0; renderPalette(); pin.focus(); }
  function closePalette() { pov.classList.remove("show"); }
  $("open-palette").onclick = openPalette;
  pin.addEventListener("input", () => { const q = pin.value.toLowerCase(); pfiltered = FLAT.filter((it) => it.t.toLowerCase().includes(q) || it.id.includes(q)); psel = 0; renderPalette(); });
  pin.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); psel = Math.min(psel + 1, pfiltered.length - 1); renderPalette(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); psel = Math.max(psel - 1, 0); renderPalette(); }
    else if (e.key === "Enter") { if (pfiltered[psel]) { switchTab(pfiltered[psel].id); closePalette(); } }
    else if (e.key === "Escape") closePalette();
  });

  // ---------- responsive drawer ----------
  const sidebar = $("sidebar"), scrim = $("scrim");
  function openDrawer() { sidebar.classList.add("open"); scrim.classList.add("show"); }
  function closeDrawer() { sidebar.classList.remove("open"); scrim.classList.remove("show"); }
  $("hamb").onclick = openDrawer; scrim.onclick = closeDrawer;

  // ---------- global hotkeys ----------
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
    else if (e.key === "Escape") { closePalette(); $("save-overlay").classList.remove("show"); $("model-overlay").classList.remove("show"); }
    else if (e.key === "F1") { e.preventDefault(); toast("Panels: ⌘K palette · toggle themes top-right · permissions gate all outbound actions."); }
  });
  [...document.querySelectorAll(".overlay")].forEach((o) => o.addEventListener("click", (e) => { if (e.target === o) o.classList.remove("show"); }));

  // mac vs others key hint
  if (!/Mac|iPhone|iPad/.test(navigator.platform)) { $("kbd-k").textContent = "Ctrl K"; $("foot-palette").textContent = "Ctrl K"; }

  // ---------- agent roster (the brain's capabilities) ----------
  const AGENT_IC = { research: "search", coding: "code", web: "globe", image: "image", video: "video", audio: "audio", memory: "brain", business: "briefcase", security: "shield", computer: "monitor", file_document: "file", testing: "check", upgrade: "sparkle" };
  // Which panel each capability opens when its roster row is clicked.
  const AGENT_TAB = { orchestrator: "chat", research: "chat", coding: "coding", web: "knowledge", image: "image", video: "video", audio: "audio", memory: "knowledge", business: "business", security: "security", computer: "computer", file_document: "files", testing: "bugs", upgrade: "knowledge" };
  async function loadAgents() {
    const list = $("agent-list"); if (!list) return;
    try {
      const d = await api.get("/api/agents"); const agents = (d && d.agents) || [];
      const title = (s) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      list.innerHTML = agents.map((a) => {
        const ic = a.kind === "incorporated" ? "wrench" : (AGENT_IC[a.name] || "robot");
        const badge = a.kind === "incorporated" ? '<span class="st done">repo</span>' : '<span class="st idle">ready</span>';
        const tab = AGENT_TAB[a.name] || "";
        return `<div class="agent${tab ? " clickable" : ""}"${tab ? ` data-tab="${tab}" title="Open ${esc(title(a.name))}"` : ""}><div class="av"><svg><use href="#ic-${ic}"/></svg></div><div class="nm"><b>${esc(title(a.name))}</b><span>${esc(a.role)}</span></div>${badge}</div>`;
      }).join("") || '<p class="muted" style="font-size:.74rem;padding:6px 2px">No capabilities found.</p>';
      list.querySelectorAll(".agent[data-tab]").forEach((el) => el.onclick = () => switchTab(el.dataset.tab));
      if ($("brain-sub")) $("brain-sub").textContent = "Routing to " + (d.count || agents.length) + " capabilities";
    } catch (e) {
      list.innerHTML = '<p class="muted" style="font-size:.74rem;padding:6px 2px">Roster loads when the backend is live.</p>';
    }
  }

  // ---------- boot ----------
  refreshThemeName();
  loadPermissions();
  loadModel();
  loadAgents();
  loadImageEngine();
  loadVideoEngine();
  loadAudioEngine();
  // Engine "Test connection" buttons (image/video/audio) — probe the endpoint.
  ["image", "video", "audio"].forEach((kind) => {
    const testBtn = $(kind + "-engine-test"); if (!testBtn) return;
    const saveBtn = $(kind + "-engine-save"), hint = $(kind + "-engine-hint");
    const sync = () => { testBtn.style.display = saveBtn ? saveBtn.style.display : "none"; };
    sync(); setInterval(sync, 600);
    testBtn.onclick = async () => {
      hint.style.color = ""; hint.textContent = "Testing connection…";
      try {
        const d = await api.post("/api/" + kind + "/backend/test", {});
        if (d.reachable === true) { hint.textContent = "✓ " + d.detail; hint.style.color = "var(--good)"; }
        else if (d.reachable === false) { hint.textContent = "✗ " + d.detail; hint.style.color = "var(--bad)"; }
        else { hint.textContent = d.detail || ""; hint.style.color = ""; }
      } catch (e) { hint.textContent = "Test failed: " + e.message; hint.style.color = "var(--bad)"; }
    };
  });
  pollDevices(); pollHealth();
  setInterval(pollDevices, 8000);
  setInterval(pollHealth, 12000);
  logEvent("system", "Command Center ready");
})();

// app.js
(() => {
  const $ = (s) => document.querySelector(s);
  const logBox = $("#log");
  const btnStart = $("#btn-start");
  // const btnStop = $("#btn-stop");
  const btnStop = $("#stop-btn");
  const btnRefresh = $("#btn-refresh");
  const batchBadge = $("#batch-id");
  const piTable = $("#pi-table");
  const timerWrap = $("#timer-wrap");
  const timerBar = $("#timer-bar");
  const timerText = $("#timer-text");

  // --- Build a safe API base ---
  // Prefer window.API_BASE if set; otherwise use the page's origin.
  // Ensure there's no trailing slash.
  const API_BASE = ((window.API_BASE && window.API_BASE.trim()) || window.location.origin).replace(/\/+$/, "");

  // Small helper to append a log line
  function log(m) {
    const ts = new Date().toLocaleTimeString();
    logBox.textContent += `\n[${ts}] ${m}`;
    logBox.scrollTop = logBox.scrollHeight;
  }

  // On-screen alerts
  function alertBox(type, html) {
    const box = $("#alert-box");
    box.innerHTML = type ? `<div class="alert alert-${type} mb-0">${html}</div>` : "";
  }

  // Robust fetch with timeout, no-cache, and detailed error rendering
  async function api(path, opts = {}) {
    const url = API_BASE + (path.startsWith("/") ? path : `/${path}`);
    const controller = new AbortController();
    const timeoutMs = opts.timeoutMs ?? 20000;
    const t = setTimeout(() => controller.abort("timeout"), timeoutMs);

    // default options
    const baseOpts = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "Pragma": "no-cache",
      },
      cache: "no-store",
      redirect: "follow",
      mode: "same-origin", // avoid CORS preflight on same origin
      signal: controller.signal,
    };

    // merge opts (headers included)
    const merged = {
      ...baseOpts,
      ...opts,
      headers: { ...baseOpts.headers, ...(opts.headers || {}) },
    };

    try {
      const res = await fetch(url, merged);
      clearTimeout(t);
      if (!res.ok) {
        // Try to parse JSON error if any
        let message = `${res.status} ${res.statusText}`;
        try {
          const j = await res.json();
          if (j && j.detail) message += ` - ${j.detail}`;
        } catch (_) { /* ignore */ }
        throw new Error(message);
      }
      // Some endpoints return empty body: guard it
      const text = await res.text();
      return text ? JSON.parse(text) : {};
    } catch (e) {
      clearTimeout(t);
      // give maximum context
      const reason = (e && (e.message || e.name)) || String(e);
      const hint = [
        `URL: ${url}`,
        `Mode: ${merged.mode}`,
        `Method: ${merged.method}`,
        `Origin: ${window.location.origin}`,
      ].join(" | ");
      throw new Error(`${reason} (${hint})`);
    }
  }

  // ---- UI rendering ----
  function renderStatus(st) {
    batchBadge.textContent = "batch: " + (st.batchid || "—");
    const rows = [];
    const entries = Object.entries(st.pis || {});
    if (!entries.length) rows.push(`<tr><td colspan="5" class="text-muted">No Pis in configuration.</td></tr>`);
    for (const [mac, info] of entries) {
      rows.push(
        `<tr>
          <td>${info.name || ""}</td>
          <td><code>${mac}</code></td>
          <td>${info.ip || "—"}</td>
          <td>${info.done ? "✅" : "—"}</td>
          <td><code>${info.log_id || "—"}</code></td>
        </tr>`
      );
    }
    piTable.innerHTML = rows.join("");
    const someDone = entries.some(([, v]) => v.done);
    // Enable stop when any Pi is done, otherwise keep it enabled (so user can force stop)
    btnStop.disabled = false; // let user force stop
    // If you want the old rule, use: btnStop.disabled = !someDone;
  }

  // ---- Polling + countdown ----
  let pollHandle = null, countdownHandle = null, countdownSecs = 180;

  async function doRefresh(toast = false) {
    try {
      const st = await api("/status");
      renderStatus(st);
      if (toast) alertBox("info", "Status refreshed.");
    } catch (e) {
      alertBox("danger", "Status failed: " + e.message);
      log("STATUS error: " + e.message);
    }
  }

  function startPolling(i = 5000) {
    if (pollHandle) clearInterval(pollHandle);
    pollHandle = setInterval(doRefresh, i);
  }

  function stopPolling() {
    if (pollHandle) clearInterval(pollHandle);
    pollHandle = null;
  }

  function updateCountdown() {
    const pct = Math.round(((180 - countdownSecs) / 180) * 100);
    timerBar.style.width = pct + "%";
    const m = Math.floor(countdownSecs / 60);
    const s = String(countdownSecs % 60).padStart(2, "0");
    timerText.textContent = `${m}:${s}`;
  }

  function startCountdown() {
    timerWrap.classList.remove("d-none");
    countdownSecs = 180;
    updateCountdown();
    if (countdownHandle) clearInterval(countdownHandle);
    countdownHandle = setInterval(() => {
      countdownSecs = Math.max(0, countdownSecs - 1);
      updateCountdown();
      if (countdownSecs === 0) {
        clearInterval(countdownHandle);
        countdownHandle = null;
        alertBox("warning", "3 minutes elapsed.");
      }
    }, 1000);
  }

  function stopCountdown() {
    if (countdownHandle) clearInterval(countdownHandle);
    countdownHandle = null;
    timerWrap.classList.add("d-none");
  }

  // ---- Button handlers ----
  btnStart?.addEventListener("click", async () => {
    alertBox("", "");
    stopCountdown();
    log("START…");
    try {
      const res = await api("/start", { method: "POST", body: "" }); // empty body, but POST
      batchBadge.textContent = "batch: " + res.batchid;
      log("START OK, batch " + res.batchid);
      const up = Object.values(res.connected || {}).filter(Boolean).length;
      alertBox("success", `Connected Pis: <b>${up}</b> / ${Object.keys(res.connected || {}).length}. Waiting for tokens…`);
      startCountdown();
      await doRefresh();
      startPolling();
    } catch (e) {
      alertBox("danger", "START failed: " + e.message);
      log("START error: " + e.message);
    }
  });

  btnRefresh?.addEventListener("click", () => doRefresh(true));

  btnStop?.addEventListener("click", async () => {
    stopCountdown();
    stopPolling();
    log("STOP…");
    try {
      const res = await api("/stop", { method: "POST", body: "" });
      const ok = Object.values(res.transferred || {}).filter(Boolean).length;
      alertBox("success", `Transferred <b>${ok}</b> device logs. Opening analytics…`);
      window.location.href = (res.started_url || "http://localhost:8043/");
    } catch (e) {
      alertBox("danger", "STOP failed: " + e.message);
      log("STOP error: " + e.message);
    }
  });

  // ---- On load: sanity checks ----
  (async () => {
    log(`API_BASE = ${API_BASE}`);
    try {
      // quick ping of /health before anything else
      const h = await api("/health", { timeoutMs: 8000 });
      log(`HEALTH ok: docker=${h.docker_status} port=${h.api_port}`);
    } catch (e) {
      log(`HEALTH error: ${e.message}`);
      alertBox("warning", "Can’t reach API /health. Check if the server is running and same-origin.");
    }
    await doRefresh();
    startPolling();
  })();
})();

/** Operator tools, integration, keyboard shortcuts, analysis */
const C2Features = (() => {
  let operatorRole = "controller";
  let lastCriticalCount = 0;
  let markMode = false;

  function headers(extra = {}) {
    return { "Content-Type": "application/json", "X-Operator-Role": operatorRole, ...extra };
  }

  async function api(path, opts = {}) {
    const resp = await fetch(path, { ...opts, headers: headers(opts.headers || {}) });
    if (!resp.ok) {
      let msg = resp.statusText;
      try { const d = await resp.json(); msg = d.detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("json")) return resp.json();
    return resp.blob();
  }

  function selectedId() {
    return RadarHMI.selectedTrackId;
  }

  async function trackAction(action, extra = {}) {
    return api("/api/tracks/action", {
      method: "POST",
      body: JSON.stringify({ action, track_id: selectedId(), ...extra }),
    });
  }

  async function patchConfig(body) {
    return api("/api/sim/config", { method: "PATCH", body: JSON.stringify(body) });
  }

  function bindOperator() {
    document.getElementById("operator-role")?.addEventListener("change", e => {
      operatorRole = e.target.value;
    });

    document.getElementById("btn-tag-frd")?.addEventListener("click", () =>
      trackAction("tag", { classification: "friendly" }).catch(e => alert(e.message)));
    document.getElementById("btn-tag-hos")?.addEventListener("click", () =>
      trackAction("tag", { classification: "hostile" }).catch(e => alert(e.message)));
    document.getElementById("btn-tag-unk")?.addEventListener("click", () =>
      trackAction("tag", { classification: "unknown" }).catch(e => alert(e.message)));
    document.getElementById("btn-drop")?.addEventListener("click", () =>
      trackAction("drop").catch(e => alert(e.message)));
    document.getElementById("btn-hold")?.addEventListener("click", () =>
      trackAction("hold", { held: true }).catch(e => alert(e.message)));
    document.getElementById("btn-hook")?.addEventListener("click", () =>
      trackAction("hook", { track_id: selectedId() }).catch(e => alert(e.message)));

    document.getElementById("btn-init-trk")?.addEventListener("click", async () => {
      const rng = prompt("INIT TRACK — range (m):", "12000");
      const brg = prompt("INIT TRACK — bearing (deg):", "45");
      if (rng == null || brg == null) return;
      try {
        await trackAction("init", { range_m: parseFloat(rng), azimuth_deg: parseFloat(brg) });
      } catch (e) { alert(e.message); }
    });

    document.getElementById("mark-mode")?.addEventListener("change", e => { markMode = e.target.checked; });
    document.getElementById("btn-mark")?.addEventListener("click", () => {
      const rng = prompt("MARK — range (m):", "8000");
      const brg = prompt("MARK — bearing (deg):", "90");
      if (rng == null || brg == null) return;
      api("/api/marks", { method: "POST", body: JSON.stringify({ range_m: +rng, azimuth_deg: +brg }) }).catch(e => alert(e.message));
    });
    document.getElementById("btn-clear-marks")?.addEventListener("click", () =>
      api("/api/marks", { method: "DELETE" }).catch(e => alert(e.message)));
  }

  function bindIntegration() {
    const pushExport = () => patchConfig({
      asterix_udp_enabled: document.getElementById("asterix-udp")?.checked,
      json_feed_enabled: document.getElementById("json-feed")?.checked,
      webhook_url: document.getElementById("webhook-url")?.value || "",
    }).catch(() => {});

    document.getElementById("asterix-udp")?.addEventListener("change", pushExport);
    document.getElementById("json-feed")?.addEventListener("change", pushExport);
    document.getElementById("webhook-url")?.addEventListener("change", pushExport);

    document.getElementById("btn-session-export")?.addEventListener("click", () => {
      window.open("/api/session/export", "_blank");
    });
    document.getElementById("btn-json-feed")?.addEventListener("click", async () => {
      try {
        const d = await api("/api/tracks/json");
        alert(`Tracks: ${(d.tracks || []).length}\nTS: ${d.timestamp_us || "—"}`);
      } catch (e) { alert(e.message); }
    });
  }

  function bindSensorAdvanced() {
    const push = () => patchConfig({
      sector_start_deg: parseFloat(document.getElementById("sector-start")?.value || 0),
      sector_end_deg: parseFloat(document.getElementById("sector-end")?.value || 360),
      stc_enabled: document.getElementById("stc-enable")?.checked,
      cfar_pfa: parseFloat(document.getElementById("cfar-pfa-val")?.dataset.raw || 1e-4),
      track_init_n: parseInt(document.getElementById("track-init-n")?.value || 3, 10),
      mti_blind_speed_mps: parseFloat(document.getElementById("mti-blind")?.value || 2),
    }).catch(() => {});

    ["sector-start", "sector-end", "stc-enable", "track-init-n", "mti-blind"].forEach(id => {
      document.getElementById(id)?.addEventListener("change", push);
    });
    document.getElementById("cfar-pfa")?.addEventListener("input", e => {
      const pfa = Math.pow(10, -(4 + (100 - parseInt(e.target.value, 10)) / 25));
      const el = document.getElementById("cfar-pfa-val");
      if (el) { el.textContent = pfa.toExponential(1); el.dataset.raw = String(pfa); }
      push();
    });
  }

  function bindAnalysis() {
    document.getElementById("btn-monte-carlo")?.addEventListener("click", async () => {
      const runs = document.getElementById("mc-runs")?.value || 5;
      const dur = document.getElementById("mc-duration")?.value || 3;
      const el = document.getElementById("mc-result");
      if (el) el.textContent = "RUNNING…";
      try {
        const r = await api(`/api/monte-carlo?runs=${runs}&duration=${dur}`);
        if (el) el.textContent = `RMSE ${r.avg_range_rmse_m?.toFixed(0)}m · PD ${(r.avg_detection_rate * 100).toFixed(0)}% · ${r.runs} runs`;
      } catch (e) {
        if (el) el.textContent = "FAILED";
        alert(e.message);
      }
    });
  }

  function bindScenarioEditor() {
    document.getElementById("btn-load-scenario")?.addEventListener("click", async () => {
      const name = document.getElementById("scenario")?.value;
      if (!name) return;
      try {
        const data = await api(`/api/scenarios/${name}`);
        document.getElementById("scenario-editor").value = JSON.stringify(data, null, 2);
      } catch (e) { alert(e.message); }
    });
    document.getElementById("btn-save-scenario")?.addEventListener("click", async () => {
      const name = document.getElementById("scenario")?.value;
      const ta = document.getElementById("scenario-editor");
      if (!name || !ta) return;
      try {
        const data = JSON.parse(ta.value);
        await api(`/api/scenarios/${name}`, { method: "PUT", body: JSON.stringify({ name, data }) });
        alert("Scenario saved.");
      } catch (e) { alert(e.message); }
    });
  }

  function bindAlerts() {
    document.getElementById("btn-ack-all")?.addEventListener("click", () =>
      api("/api/alerts/ack-all", { method: "POST" }).catch(e => alert(e.message)));
  }

  function bindKeyboard() {
    document.addEventListener("keydown", e => {
      if (e.target.matches("input, textarea, select")) return;
      const k = e.key.toLowerCase();
      if (k === "e") document.getElementById("btn-start")?.click();
      if (k === "h") document.getElementById("btn-stop")?.click();
      if (k === "a") document.getElementById("btn-ack-all")?.click();
      if (k === "m") document.getElementById("mark-mode")?.click();
      if (k >= "1" && k <= "6") {
        const tabs = document.querySelectorAll(".tab");
        const i = parseInt(k, 10) - 1;
        if (tabs[i]) tabs[i].click();
      }
    });
  }

  function onFrame(frame) {
    if (frame.system) {
      const sec = document.getElementById("sys-sector");
      if (sec) sec.textContent = `${frame.system.sector_start_deg.toFixed(0)}–${frame.system.sector_end_deg.toFixed(0)}°`;
    }
    if (frame.hil) {
      document.getElementById("hil-comm").textContent = frame.hil.comm_mode?.toUpperCase() || "—";
      document.getElementById("hil-pkts").textContent = `${frame.hil.packets_tx}/${frame.hil.packets_rx}`;
      document.getElementById("hil-latency").textContent = `${frame.hil.fpga_latency_us?.toFixed(0)} µs`;
      document.getElementById("hil-ecm").textContent = frame.hil.last_jammed ? "JAM" : "CLR";
      document.getElementById("hil-port").textContent = frame.hil.uart_port || "—";
    }
    const crit = (frame.alerts || []).filter(a => a.severity === "critical" && a.state === "active").length;
    if (crit > lastCriticalCount) {
      try { new Audio("data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBSuBzvLZiTYIGWi77+efTRAMUKfj8LZjHAY4kdfyzHksBSR3x/DdkEAKFF606euoVRQKRp/g8r5sIQUrgc7y2Yk2CBlou+/nn00QDFCn4/C2YxwGOJHX8sx5LAUkd8fw3ZBAC")?.play(); } catch (_) {}
    }
    lastCriticalCount = crit;
  }

  function isMarkMode() { return markMode; }

  async function placeMarkFromPPI(rangeM, azimuthDeg) {
    await api("/api/marks", {
      method: "POST",
      body: JSON.stringify({ range_m: rangeM, azimuth_deg: azimuthDeg, label: "MK" }),
    });
  }

  function init() {
    bindOperator();
    bindIntegration();
    bindSensorAdvanced();
    bindAnalysis();
    bindScenarioEditor();
    bindAlerts();
    bindKeyboard();
    window.C2_apiHeaders = headers;
  }

  return { init, onFrame, isMarkMode, placeMarkFromPPI, headers };
})();

C2Features.init();

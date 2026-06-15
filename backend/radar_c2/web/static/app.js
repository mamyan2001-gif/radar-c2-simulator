const canvas = document.getElementById("radar");
const bscope = document.getElementById("bscope");
const ctx = canvas.getContext("2d");
const bctx = bscope.getContext("2d");
const MAX_RANGE_DEFAULT = 50000;
let maxRange = MAX_RANGE_DEFAULT;
let displayRange = 15000;
let mapScopeRange = 15000;
const RADAR_LAT = 52.0;
const RADAR_LON = 4.0;

let ws = null;
let wsGeneration = 0;
let lastFrame = null;
let map = null;
let mapRadarMarker = null;
let mapRangeLayers = [];
let mapRangeLabel = null;
let mapDisplayRange = 0;
let mapMaxRange = 0;
let mapMarkers = { truth: {}, tracks: {}, measurements: {} };
let mapMarkerState = { truth: {}, tracks: {}, measurements: {} };
let mapFadingIds = { truth: new Set(), tracks: new Set(), measurements: new Set() };
let mapTrailLayers = { truth: {}, tracks: {} };
let mapTrailPoints = { truth: {}, tracks: {} };
const MAP_TRAIL_LEN = 80;
let mapBoundsFit = false;
let truthTrails = {};
let trackTrails = {};
const TRAIL_LEN = 80;
let lastFrameTime = performance.now();
let fps = 0;
let replayTotal = 0;

function resizeCanvas() {
  const area = document.getElementById("display-area");
  if (!area) return;

  const areaW = area.clientWidth - 16;
  const areaH = area.clientHeight - 16;
  const scopeW = Math.min(Math.max(areaW, 400), 960);

  const ppi = Math.min(areaW, areaH, 720);
  canvas.width = Math.max(280, ppi);
  canvas.height = Math.max(280, ppi);

  const scopeH = Math.min(Math.max(areaH - 40, 180), 320);
  bscope.width = scopeW;
  bscope.height = scopeH;
  const ascope = document.getElementById("ascope");
  const rhi = document.getElementById("rhi");
  const doppler = document.getElementById("doppler");
  if (ascope) { ascope.width = scopeW; ascope.height = scopeH; }
  if (rhi) { rhi.width = scopeW; rhi.height = Math.min(scopeH + 40, 360); }
  if (doppler) { doppler.width = scopeW; doppler.height = scopeH; }

  if (map) setTimeout(() => map.invalidateSize(), 50);
  if (lastFrame) drawFrame(lastFrame);
}

function xyFromPolar(rangeM, azimuthDeg) {
  const rad = (azimuthDeg * Math.PI) / 180;
  return [rangeM * Math.cos(rad), rangeM * Math.sin(rad)];
}

function targetXY(t) {
  if (t.x_m != null && t.y_m != null) return [t.x_m, t.y_m];
  return xyFromPolar(t.range_m, t.azimuth_deg);
}

function pushTrail(store, id, xM, yM) {
  if (!store[id]) store[id] = [];
  const pts = store[id];
  const last = pts[pts.length - 1];
  if (last && Math.hypot(last.x_m - xM, last.y_m - yM) < 0.5) return;
  pts.push({ x_m: xM, y_m: yM });
  if (pts.length > TRAIL_LEN) pts.shift();
}

function drawTrails(store, color, alpha = 0.45) {
  const rangeM = RadarHMI.getDisplayRange(lastFrame, maxRange, displayRange);
  ctx.strokeStyle = color;
  ctx.globalAlpha = alpha;
  ctx.lineWidth = 2;
  for (const pts of Object.values(store)) {
    if (pts.length < 2) continue;
    ctx.beginPath();
    const cx = canvas.width / 2;
    const scale = (canvas.width / 2 - 30) / rangeM;
    const [x0, y0] = [cx + pts[0].x_m * scale, cx - pts[0].y_m * scale];
    ctx.moveTo(x0, y0);
    for (let i = 1; i < pts.length; i++) {
      ctx.lineTo(cx + pts[i].x_m * scale, cx - pts[i].y_m * scale);
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

function pruneTrails(store, activeIds) {
  for (const id of Object.keys(store)) {
    if (!activeIds.has(Number(id))) delete store[id];
  }
}

function initMap() {
  if (map) return;
  map = L.map("map").setView([RADAR_LAT, RADAR_LON], 11);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18 }).addTo(map);
  mapRadarMarker = L.circleMarker([RADAR_LAT, RADAR_LON], { radius: 7, color: "#59c2ff", fillOpacity: 0.9 })
    .bindTooltip("Radar site", { permanent: false }).addTo(map);
  updateMapRangeScope(mapScopeRange, maxRange);
}

function fitMapToScope() {
  if (!map || mapBoundsFit) return;
  const cosLat = Math.cos(RADAR_LAT * Math.PI / 180);
  const dLat = mapScopeRange / 111320;
  const dLon = mapScopeRange / (111320 * cosLat);
  map.fitBounds(
    [[RADAR_LAT - dLat, RADAR_LON - dLon], [RADAR_LAT + dLat, RADAR_LON + dLon]],
    { padding: [40, 40], maxZoom: 13, animate: false }
  );
  mapBoundsFit = true;
}

function createPlusIcon(color, animClass = "", size = 18) {
  return L.divIcon({
    className: "map-plus-wrap",
    html: `<div class="map-plus ${animClass}" style="color:${color}">+</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function validLatLon(lat, lon) {
  return Number.isFinite(lat) && Number.isFinite(lon);
}

function runTargetAppear(el) {
  if (!el) return;
  el.classList.remove("target-disappear");
  el.classList.add("target-appear");
  el.addEventListener("animationend", () => el.classList.remove("target-appear"), { once: true });
}

function updateMapRangeScope(rangeM, maxRangeM) {
  if (!map) return;
  if (rangeM === mapDisplayRange && maxRangeM === mapMaxRange && mapRangeLayers.length) return;
  mapDisplayRange = rangeM;
  mapMaxRange = maxRangeM;
  for (const layer of mapRangeLayers) map.removeLayer(layer);
  mapRangeLayers = [];
  for (const frac of [0.25, 0.5, 0.75, 1.0]) {
    const radiusM = rangeM * frac;
    const isOuter = frac === 1;
    const circle = L.circle([RADAR_LAT, RADAR_LON], {
      radius: radiusM,
      color: isOuter ? "#59c2ff" : "#243850",
      weight: isOuter ? 2 : 1,
      opacity: isOuter ? 0.85 : 0.55,
      fillColor: isOuter ? "#59c2ff" : "transparent",
      fillOpacity: isOuter ? 0.04 : 0,
      dashArray: isOuter ? null : "6 8",
    }).addTo(map);
    mapRangeLayers.push(circle);
  }
  if (maxRangeM > rangeM) {
    mapRangeLayers.push(L.circle([RADAR_LAT, RADAR_LON], {
      radius: maxRangeM, color: "#626a73", weight: 1, opacity: 0.35, fillOpacity: 0, dashArray: "3 10",
    }).addTo(map));
  }
  const labelLat = RADAR_LAT + rangeM / 111320;
  mapRangeLabel = L.marker([labelLat, RADAR_LON], {
    icon: L.divIcon({
      className: "map-range-label-wrap",
      html: `<div class="map-range-label">${(rangeM / 1000).toFixed(0)} km</div>`,
      iconSize: [48, 16], iconAnchor: [24, 8],
    }),
    interactive: false,
  }).addTo(map);
  mapRangeLayers.push(mapRangeLabel);
}

function latLonFromXY(xM, yM) {
  const degPerM = 1 / 111320;
  const cosLat = Math.cos(RADAR_LAT * Math.PI / 180);
  return [RADAR_LAT + yM * degPerM, RADAR_LON + xM * degPerM / cosLat];
}

function pushMapTrail(store, id, lat, lon) {
  if (!store[id]) store[id] = [];
  const pts = store[id];
  const last = pts[pts.length - 1];
  if (last && Math.hypot(last[0] - lat, last[1] - lon) < 1e-7) return;
  pts.push([lat, lon]);
  if (pts.length > MAP_TRAIL_LEN) pts.shift();
}

function updateMapPlusMarker(store, stateStore, fadingSet, id, lat, lon, color, label, size = 18) {
  if (!validLatLon(lat, lon)) return;
  if (fadingSet.has(id)) {
    fadingSet.delete(id);
    const marker = store[id];
    if (marker) {
      marker.setLatLng([lat, lon]);
      stateStore[id] = { visible: true };
      runTargetAppear(marker.getElement()?.querySelector(".map-plus"));
    }
    return;
  }
  if (!store[id]) {
    const marker = L.marker([lat, lon], { icon: createPlusIcon(color, "target-appear", size) })
      .bindTooltip(label, { direction: "top", offset: [0, -8] }).addTo(map);
    store[id] = marker;
    stateStore[id] = { visible: true };
    const el = marker.getElement()?.querySelector(".map-plus");
    if (el) runTargetAppear(el);
    else requestAnimationFrame(() => runTargetAppear(marker.getElement()?.querySelector(".map-plus")));
  } else {
    store[id].setLatLng([lat, lon]);
  }
}

function fadeOutMapMarker(store, stateStore, fadingSet, id) {
  const marker = store[id];
  if (!marker || fadingSet.has(id)) return;
  fadingSet.add(id);
  stateStore[id] = { visible: false };
  const el = marker.getElement()?.querySelector(".map-plus");
  if (!el) {
    map.removeLayer(marker);
    delete store[id]; delete stateStore[id]; fadingSet.delete(id);
    return;
  }
  el.classList.remove("target-appear");
  el.classList.add("target-disappear");
  el.addEventListener("animationend", () => {
    if (store[id]) { map.removeLayer(store[id]); delete store[id]; }
    delete stateStore[id]; fadingSet.delete(id);
  }, { once: true });
}

function updateMapTrailLayer(store, id, points, color) {
  if (points.length < 2) {
    if (store[id]) { map.removeLayer(store[id]); delete store[id]; }
    return;
  }
  if (!store[id]) store[id] = L.polyline(points, { color, weight: 2, opacity: 0.55 }).addTo(map);
  else store[id].setLatLngs(points);
}

function pruneMapObjects(markerStore, markerState, fadingSet, trailLayerStore, trailPointStore, activeIds) {
  for (const id of Object.keys(markerStore)) {
    if (!activeIds.has(Number(id))) fadeOutMapMarker(markerStore, markerState, fadingSet, Number(id));
  }
  for (const id of Object.keys(trailLayerStore)) {
    if (!activeIds.has(Number(id))) {
      map.removeLayer(trailLayerStore[id]);
      delete trailLayerStore[id]; delete trailPointStore[id];
    }
  }
}

function resetMapDynamicLayers() {
  if (!map) return;
  for (const store of [mapMarkers.truth, mapMarkers.tracks, mapMarkers.measurements, mapTrailLayers.truth, mapTrailLayers.tracks]) {
    for (const layer of Object.values(store)) map.removeLayer(layer);
  }
  if (window._mapOverlayLayers) window._mapOverlayLayers.forEach(l => map.removeLayer(l));
  window._mapOverlayLayers = [];
  mapMarkers = { truth: {}, tracks: {}, measurements: {} };
  mapMarkerState = { truth: {}, tracks: {}, measurements: {} };
  mapFadingIds = { truth: new Set(), tracks: new Set(), measurements: new Set() };
  mapTrailLayers = { truth: {}, tracks: {} };
  mapTrailPoints = { truth: {}, tracks: {} };
  mapBoundsFit = false;
  mapDisplayRange = 0;
  mapMaxRange = 0;
}

function trackMapColor(t) {
  if (t.classification === "friendly") return "#7fd962";
  if (t.classification === "hostile") return "#f07178";
  if (t.coasting) return "#626a73";
  return "#ffb454";
}

function drawMap(frame) {
  if (!map) return;
  updateMapRangeScope(mapScopeRange, maxRange);
  RadarHMI.drawMapOverlays(map, frame, latLonFromXY);

  const truthIds = new Set();
  for (const t of frame.truth || []) {
    truthIds.add(t.aircraft_id);
    const [lat, lon] = latLonFromXY(t.x_m, t.y_m);
    pushMapTrail(mapTrailPoints.truth, t.aircraft_id, lat, lon);
    updateMapPlusMarker(mapMarkers.truth, mapMarkerState.truth, mapFadingIds.truth,
      t.aircraft_id, lat, lon, "#7fd962", `Truth ${t.aircraft_id}`);
    updateMapTrailLayer(mapTrailLayers.truth, t.aircraft_id, mapTrailPoints.truth[t.aircraft_id] || [], "#7fd962");
  }
  pruneMapObjects(mapMarkers.truth, mapMarkerState.truth, mapFadingIds.truth,
    mapTrailLayers.truth, mapTrailPoints.truth, truthIds);

  const trackIds = new Set();
  for (const t of frame.tracks || []) {
    trackIds.add(t.target_id);
    const [x, y] = targetXY(t);
    const [lat, lon] = latLonFromXY(x, y);
    pushMapTrail(mapTrailPoints.tracks, t.target_id, lat, lon);
    const col = trackMapColor(t);
    updateMapPlusMarker(mapMarkers.tracks, mapMarkerState.tracks, mapFadingIds.tracks,
      t.target_id, lat, lon, col, `${t.callsign || "TK" + t.target_id} [${t.classification}]`);
    updateMapTrailLayer(mapTrailLayers.tracks, t.target_id, mapTrailPoints.tracks[t.target_id] || [], col);
  }
  pruneMapObjects(mapMarkers.tracks, mapMarkerState.tracks, mapFadingIds.tracks,
    mapTrailLayers.tracks, mapTrailPoints.tracks, trackIds);

  for (const id of Object.keys(mapMarkers.measurements)) {
    map.removeLayer(mapMarkers.measurements[id]);
    delete mapMarkers.measurements[id];
  }
  (frame.measurements || []).forEach((m, idx) => {
    const [x, y] = xyFromPolar(m.range_m, m.azimuth_deg);
    const [lat, lon] = latLonFromXY(x, y);
    if (!validLatLon(lat, lon)) return;
    const col = RadarHMI.measMapColor(m.sensor_id);
    const marker = L.marker([lat, lon], { icon: createPlusIcon(col, "", 14) })
      .bindTooltip(`${RadarHMI.measLabel(m.sensor_id)} ${Math.round(m.range_m / 1000)} km`, { direction: "top", offset: [0, -8] })
      .addTo(map);
    mapMarkers.measurements[`m-${idx}`] = marker;
  });

  if (!mapBoundsFit) fitMapToScope();
}

function drawFrame(frame) {
  lastFrame = frame;
  window._lastFrame = frame;
  if (frame.max_range_m) maxRange = frame.max_range_m;
  if (frame.display_range_m) displayRange = frame.display_range_m;
  window._lastMaxRange = maxRange;
  window._lastDisplayRange = displayRange;

  const rangeM = RadarHMI.getDisplayRange(frame, maxRange, displayRange);
  RadarHMI.drawPPI(ctx, canvas, frame, rangeM, truthTrails, trackTrails, pushTrail, pruneTrails, drawTrails);
  RadarHMI.drawBScope(bctx, bscope, frame, rangeM);
  RadarHMI.drawAScope(frame, rangeM);
  RadarHMI.drawRHI(frame, rangeM);
  RadarHMI.drawDoppler(frame, rangeM);

  try { drawMap(frame); } catch (err) { console.error("Map draw error:", err); }

  const now = performance.now();
  fps = Math.round(1000 / Math.max(1, now - lastFrameTime));
  lastFrameTime = now;

  document.getElementById("stat-time").textContent = ((frame.timestamp_us || 0) / 1e6).toFixed(2) + " s";
  document.getElementById("stat-truth").textContent = (frame.truth || []).length;
  document.getElementById("stat-tracks").textContent = (frame.tracks || []).length;
  document.getElementById("stat-rmse").textContent = (frame.metrics?.range_rmse_m || 0).toFixed(0) + " m";
  document.getElementById("stat-pd").textContent = ((frame.metrics?.detection_rate || 0) * 100).toFixed(0) + "%";
  document.getElementById("stat-fps").textContent = String(fps);
  document.getElementById("latency-hud").textContent = `${fps} FPS · ${(rangeM / 1000).toFixed(0)} km`;

  RadarHMI.updatePanels(frame);

  if (frame.replay_index != null) document.getElementById("scrubber").value = frame.replay_index;
}

function setStatus(running) {
  const b = document.getElementById("status-badge");
  b.textContent = running ? "LIVE" : "STOPPED";
  b.className = "mil-state " + (running ? "live" : "stopped");
  document.getElementById("sys-mode").textContent = running ? "SEARCH" : "STBY";
}

function showBottomPanel(name) {
  document.querySelectorAll(".bottom-tab").forEach(t => {
    t.classList.toggle("active", t.dataset.panel === name);
  });
  document.querySelectorAll(".bottom-content").forEach(p => {
    p.classList.toggle("active", p.id === "panel-" + name);
  });
}

function disconnect() {
  wsGeneration += 1;
  if (ws) { ws.close(); ws = null; }
  setStatus(false);
}

function attachLiveSocketHandlers(generation) {
  if (!ws || generation !== wsGeneration) return;
  ws.onmessage = (ev) => {
    try { drawFrame(JSON.parse(ev.data)); } catch (err) { console.error("Frame error:", err); }
  };
  ws.onclose = () => {
    if (generation !== wsGeneration) return;
    ws = null;
    setStatus(false);
  };
}

async function readApiError(resp) {
  try {
    const data = await resp.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) return data.detail.map(d => d.msg || d).join("; ");
  } catch (_) { /* ignore */ }
  return resp.statusText || "Request failed";
}

function connectReplay(filename, startIndex = 0) {
  disconnect();
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws/replay/${filename}`);
  ws.onopen = () => { setStatus(true); ws.send(JSON.stringify({ start_index: startIndex })); };
  ws.onmessage = ev => {
    const f = JSON.parse(ev.data);
    if (f.replay_total) replayTotal = f.replay_total;
    document.getElementById("scrubber").max = Math.max(0, replayTotal - 1);
    document.getElementById("scrubber").disabled = false;
    drawFrame(f);
  };
  ws.onclose = () => setStatus(false);
}

async function loadOptions() {
  try {
    const [profiles, scenarios, replays] = await Promise.all([
      fetch("/api/profiles").then(r => r.json()),
      fetch("/api/scenarios").then(r => r.json()),
      fetch("/api/replays").then(r => r.json()),
    ]);
    if (profiles.length) document.getElementById("profile").innerHTML = profiles.map(p => `<option value="${p}">${p}</option>`).join("");
    if (scenarios.length) document.getElementById("scenario").innerHTML = scenarios.map(s => `<option value="${s}">${s}</option>`).join("");
    document.getElementById("replay-file").innerHTML = replays.length
      ? replays.map(f => `<option value="${f}">${f}</option>`).join("") : '<option value="">none</option>';
  } catch (err) { console.error("Failed to load options:", err); }
}

async function patchConfig(body) {
  const hdr = window.C2_apiHeaders ? window.C2_apiHeaders() : { "Content-Type": "application/json" };
  await fetch("/api/sim/config", { method: "PATCH", headers: hdr, body: JSON.stringify(body) });
}

async function startSim() {
  const btn = document.getElementById("btn-start");
  const scenario = document.getElementById("scenario").value;
  if (!scenario) { alert("No scenario selected."); return; }

  btn.disabled = true;
  try {
    truthTrails = {}; trackTrails = {};
    RadarHMI.resetSelection();
    mapScopeRange = maxRange;
    resetMapDynamicLayers();
    const body = {
      duration_s: 0,
      dt: parseFloat(document.getElementById("dt").value),
      seed: parseInt(document.getElementById("seed").value, 10),
      max_range_m: maxRange,
      profile: document.getElementById("profile").value || "dev",
      scenario_file: "scenarios/" + scenario,
    };
    disconnect();
    const generation = wsGeneration;
    ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/live`);
    await new Promise((resolve, reject) => {
      const onOpen = () => { ws.removeEventListener("open", onOpen); resolve(); };
      ws.addEventListener("open", onOpen);
      ws.addEventListener("error", () => reject(new Error("WebSocket connection failed")), { once: true });
      ws.addEventListener("close", () => { if (generation === wsGeneration) reject(new Error("WebSocket closed")); }, { once: true });
    });
    if (generation !== wsGeneration) return;
    attachLiveSocketHandlers(generation);
    const hdr = window.C2_apiHeaders ? window.C2_apiHeaders() : { "Content-Type": "application/json" };
    const resp = await fetch("/api/sim/start", { method: "POST", headers: hdr, body: JSON.stringify(body) });
    if (!resp.ok) throw new Error(await readApiError(resp));
    setStatus(true);
  } catch (err) {
    disconnect();
    alert(`Start failed: ${err.message}`);
  } finally {
    btn.disabled = false;
  }
}

document.getElementById("btn-start").addEventListener("click", startSim);
document.getElementById("btn-stop").addEventListener("click", async () => {
  disconnect();
  const hdr = window.C2_apiHeaders ? window.C2_apiHeaders() : {};
  await fetch("/api/sim/stop", { method: "POST", headers: hdr });
});
document.getElementById("btn-replay").addEventListener("click", () => { const f = document.getElementById("replay-file").value; if (f) connectReplay(f, 0); });
document.getElementById("btn-scrub").addEventListener("click", () => { const f = document.getElementById("replay-file").value; if (f) connectReplay(f, parseInt(document.getElementById("scrubber").value, 10)); });

document.querySelectorAll(".tab").forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
    tab.classList.add("active");
    const view = tab.dataset.view;
    document.getElementById("view-" + view).classList.add("active");
    if (view === "map") {
      setTimeout(() => { if (!map) initMap(); resizeCanvas(); if (lastFrame) drawMap(lastFrame); }, 100);
    } else {
      resizeCanvas();
    }
  });
});

document.querySelectorAll(".bottom-tab").forEach(tab => {
  tab.addEventListener("click", () => showBottomPanel(tab.dataset.panel));
});

document.querySelectorAll(".adv-tab").forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".adv-tab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".adv-pane").forEach(p => p.classList.remove("active"));
    tab.classList.add("active");
    const pane = document.getElementById("adv-" + tab.dataset.adv);
    if (pane) pane.classList.add("active");
  });
});

window.showBottomPanel = showBottomPanel;

RadarHMI.initControls(patchConfig);
RadarHMI.initCanvasEvents(canvas);
window.addEventListener("resize", resizeCanvas);
resizeCanvas();
loadOptions();
setStatus(false);

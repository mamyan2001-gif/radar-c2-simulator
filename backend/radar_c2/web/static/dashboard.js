/* Radar HMI — scopes, symbology, overlays, operator panels */
const RadarHMI = (() => {
  const COL = {
    radar: "#ffb454", fused: "#39bae6", ecm: "#e06c75", secondary: "#c678dd",
    truth: "#7fd962", track: "#f07178", friendly: "#7fd962", hostile: "#f07178",
    unknown: "#ffb454", coasting: "#626a73", grid: "#1e2733", gridLit: "#243850",
    sweep: "rgba(89,194,255,0.55)", geofence: "rgba(240,113,120,0.12)",
    geofenceLine: "#f07178", rain: "rgba(57,186,230,0.08)", rainLine: "#39bae6",
    sector: "rgba(89,194,255,0.06)", label: "#8b949e", selected: "#59c2ff",
  };

  let selectedTrackId = null;
  let alertedTrackIds = new Set();
  let ackedAlerts = new Set();
  let ppiAutoRange = true;
  let manualRangeKm = 15;
  let showTruth = true;
  let aScopeBearing = 0;
  let sweepAz = 0;
  let cursorPos = null;
  let lastAlerts = [];

  const ascope = document.getElementById("ascope");
  const rhi = document.getElementById("rhi");
  const doppler = document.getElementById("doppler");
  const actx = ascope?.getContext("2d");
  const rctx = rhi?.getContext("2d");
  const dctx = doppler?.getContext("2d");

  function measColor(sensorId) {
    if (sensorId === 1) return COL.fused;
    if (sensorId === 99) return COL.ecm;
    if (sensorId >= 2) return COL.secondary;
    return COL.radar;
  }

  function measLabel(sensorId) {
    if (sensorId === 1) return "Fused/ADS-B";
    if (sensorId === 99) return "ECM False";
    if (sensorId >= 2) return "Secondary";
    return "Radar";
  }

  function getDisplayRange(frame, maxRange, displayRange) {
    if (ppiAutoRange) return displayRange;
    return Math.min(maxRange, manualRangeKm * 1000);
  }

  function xyToCanvas(xM, yM, size, rangeM, pad = 30) {
    const cx = size / 2;
    const scale = (size / 2 - pad) / rangeM;
    return [cx + xM * scale, cx - yM * scale];
  }

  function xyFromPolar(rangeM, azimuthDeg) {
    const rad = (azimuthDeg * Math.PI) / 180;
    return [rangeM * Math.cos(rad), rangeM * Math.sin(rad)];
  }

  function targetXY(t) {
    if (t.x_m != null && t.y_m != null) return [t.x_m, t.y_m];
    return xyFromPolar(t.range_m, t.azimuth_deg);
  }

  function drawGrid(ctx, size, rangeM) {
    const cx = size / 2;
    ctx.strokeStyle = COL.grid;
    ctx.fillStyle = COL.label;
    ctx.font = "10px monospace";
    for (let i = 1; i <= 4; i++) {
      const r = (size / 2 - 30) * (i / 4);
      ctx.beginPath();
      ctx.arc(cx, cx, r, 0, Math.PI * 2);
      ctx.stroke();
      const km = ((rangeM * i) / 4 / 1000).toFixed(0);
      ctx.fillText(`${km}`, cx + 4, cx - r + 12);
    }
    for (let deg = 0; deg < 360; deg += 30) {
      const rad = (deg * Math.PI) / 180;
      const r0 = 30;
      const r1 = size / 2 - 30;
      const x0 = cx + r0 * Math.sin(rad);
      const y0 = cx - r0 * Math.cos(rad);
      const x1 = cx + r1 * Math.sin(rad);
      const y1 = cx - r1 * Math.cos(rad);
      ctx.beginPath();
      ctx.moveTo(x0, y0);
      ctx.lineTo(x1, y1);
      ctx.stroke();
      if (deg % 90 === 0) {
        const lx = cx + (r1 + 12) * Math.sin(rad);
        const ly = cx - (r1 + 12) * Math.cos(rad);
        ctx.fillText(`${deg}°`, lx - 8, ly + 4);
      }
    }
  }

  function drawSector(ctx, size, rangeM, startDeg, endDeg) {
    if (startDeg === 0 && endDeg >= 360) return;
    const cx = size / 2;
    const r = size / 2 - 30;
    const s = ((startDeg - 90) * Math.PI) / 180;
    const e = ((endDeg - 90) * Math.PI) / 180;
    ctx.fillStyle = COL.sector;
    ctx.beginPath();
    ctx.moveTo(cx, cx);
    ctx.arc(cx, cx, r, s, e);
    ctx.closePath();
    ctx.fill();
  }

  function drawGeofence(ctx, size, rangeM, gf) {
    if (!gf) return;
    const [cxp, cyp] = xyToCanvas(gf.center_x_m, gf.center_y_m, size, rangeM);
    const scale = (size / 2 - 30) / rangeM;
    const rr = gf.radius_m * scale;
    ctx.fillStyle = COL.geofence;
    ctx.strokeStyle = COL.geofenceLine;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.arc(cxp, cyp, rr, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = COL.geofenceLine;
    ctx.font = "9px monospace";
    ctx.fillText(gf.label, cxp - rr * 0.3, cyp);
  }

  function drawRainZone(ctx, size, rangeM, env) {
    if (!env?.rain_enabled) return;
    const [cxp, cyp] = xyToCanvas(env.rain_center_x_m, env.rain_center_y_m, size, rangeM);
    const scale = (size / 2 - 30) / rangeM;
    const rr = env.rain_radius_m * scale;
    ctx.fillStyle = COL.rain;
    ctx.strokeStyle = COL.rainLine;
    ctx.setLineDash([4, 6]);
    ctx.beginPath();
    ctx.arc(cxp, cyp, rr, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillText("RAIN", cxp - 12, cyp);
  }

  function drawSweep(ctx, size, rangeM, azDeg) {
    const cx = size / 2;
    const r = size / 2 - 30;
    const rad = (azDeg * Math.PI) / 180;
    const x1 = cx + r * Math.sin(rad);
    const y1 = cx - r * Math.cos(rad);
    ctx.strokeStyle = COL.sweep;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, cx);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.lineWidth = 1;
  }

  function drawTrackSymbol(ctx, x, y, t, selected, alerted) {
    const cls = t.classification || "unknown";
    const coast = t.coasting;
    const col = cls === "friendly" ? COL.friendly : cls === "hostile" ? COL.hostile : cls === "coasting" ? COL.coasting : COL.unknown;
    if (selected || alerted) {
      ctx.strokeStyle = COL.selected;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(x, y, 12, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.strokeStyle = col;
    ctx.fillStyle = col;
    ctx.lineWidth = coast ? 1 : 2;
    if (cls === "friendly") {
      ctx.beginPath();
      ctx.arc(x, y, 5, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(x, y, 2, 0, Math.PI * 2);
      ctx.fill();
    } else if (cls === "hostile") {
      ctx.beginPath();
      ctx.moveTo(x, y - 7);
      ctx.lineTo(x + 7, y);
      ctx.lineTo(x, y + 7);
      ctx.lineTo(x - 7, y);
      ctx.closePath();
      ctx.stroke();
    } else {
      if (coast) ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(x - 6, y - 6); ctx.lineTo(x + 6, y + 6);
      ctx.moveTo(x + 6, y - 6); ctx.lineTo(x - 6, y + 6);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    if (t.target_id != null) {
      ctx.fillStyle = col;
      ctx.font = "9px monospace";
      ctx.fillText(`${t.callsign || "TK" + t.target_id}`, x + 8, y - 8);
    }
  }

  function drawVelocityVector(ctx, xM, yM, vx, vy, color, size, rangeM) {
    const speed = Math.hypot(vx, vy);
    if (speed < 5) return;
    const [x0, y0] = xyToCanvas(xM, yM, size, rangeM);
    const scale = (size / 2 - 30) / rangeM;
    const len = Math.min(70, speed * scale * 2.5);
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x0 + (vx / speed) * len, y0 - (vy / speed) * len);
    ctx.stroke();
  }

  function drawPPI(ctx, canvas, frame, rangeM, truthTrails, trackTrails, pushTrail, pruneTrails, drawTrails) {
    const size = canvas.width;
    const cx = size / 2;
    ctx.clearRect(0, 0, size, size);
    sweepAz = frame.sweep_azimuth_deg ?? sweepAz;

    drawGrid(ctx, size, rangeM);
    if (frame.system) drawSector(ctx, size, rangeM, frame.system.sector_start_deg, frame.system.sector_end_deg);
    drawGeofence(ctx, size, rangeM, frame.geofence);
    drawRainZone(ctx, size, rangeM, frame.environment);
    for (const gz of frame.guard_zones || []) {
      drawGeofence(ctx, size, rangeM, { center_x_m: gz.center_x_m, center_y_m: gz.center_y_m, radius_m: gz.radius_m, label: gz.label });
    }
    drawSweep(ctx, size, rangeM, sweepAz);

    ctx.fillStyle = COL.label;
    ctx.font = "11px monospace";
    ctx.fillText(`RNG ${(rangeM / 1000).toFixed(0)} km ${ppiAutoRange ? "(auto)" : "(manual)"}`, 8, 16);

    if (showTruth) {
      for (const t of frame.truth || []) {
        const [x, y] = targetXY(t);
        pushTrail(truthTrails, t.aircraft_id, x, y);
      }
    }
    for (const t of frame.tracks || []) {
      const [x, y] = targetXY(t);
      pushTrail(trackTrails, t.target_id, x, y);
    }
    if (showTruth) pruneTrails(truthTrails, new Set((frame.truth || []).map(t => t.aircraft_id)));
    pruneTrails(trackTrails, new Set((frame.tracks || []).map(t => t.target_id)));
    if (showTruth) drawTrails(truthTrails, COL.truth, 0.35);
    drawTrails(trackTrails, COL.track, 0.4);

    for (const m of frame.measurements || []) {
      const [x, y] = xyFromPolar(m.range_m, m.azimuth_deg);
      const [px, py] = xyToCanvas(x, y, size, rangeM);
      ctx.fillStyle = measColor(m.sensor_id ?? 0);
      const r = m.sensor_id === 99 ? 4 : 3;
      ctx.beginPath();
      ctx.arc(px, py, r, 0, Math.PI * 2);
      ctx.fill();
    }

    if (showTruth) {
      for (const t of frame.truth || []) {
        const [x, y] = targetXY(t);
        const [px, py] = xyToCanvas(x, y, size, rangeM);
        drawVelocityVector(ctx, x, y, t.vx_mps || 0, t.vy_mps || 0, COL.truth, size, rangeM);
        ctx.fillStyle = COL.truth;
        ctx.globalAlpha = 0.5;
        ctx.beginPath(); ctx.arc(px, py, 4, 0, Math.PI * 2); ctx.fill();
        ctx.globalAlpha = 1;
      }
    }

    alertedTrackIds = new Set((frame.alerts || []).map(a => a.track_id));
    for (const t of frame.tracks || []) {
      const [x, y] = targetXY(t);
      const [px, py] = xyToCanvas(x, y, size, rangeM);
      drawVelocityVector(ctx, x, y, t.vx_mps || 0, t.vy_mps || 0, COL.track, size, rangeM);
      const hooked = frame.system?.hooked_track_id === t.target_id;
      drawTrackSymbol(ctx, px, py, t, t.target_id === selectedTrackId || hooked, alertedTrackIds.has(t.target_id));
    }

    for (const mk of frame.marks || []) {
      const [px, py] = xyToCanvas(mk.x_m, mk.y_m, size, rangeM);
      ctx.strokeStyle = COL.selected;
      ctx.fillStyle = COL.selected;
      ctx.beginPath();
      ctx.moveTo(px - 5, py); ctx.lineTo(px + 5, py);
      ctx.moveTo(px, py - 5); ctx.lineTo(px, py + 5);
      ctx.stroke();
      ctx.font = "8px monospace";
      ctx.fillText(mk.label || "MK", px + 6, py - 4);
    }

    if (cursorPos) {
      const dx = cursorPos.x - cx;
      const dy = cx - cursorPos.y;
      const rng = Math.hypot(dx, dy) / ((size / 2 - 30) / rangeM);
      const brg = (Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360;
      ctx.strokeStyle = "rgba(89,194,255,0.35)";
      ctx.beginPath();
      ctx.moveTo(cx, cx);
      ctx.lineTo(cursorPos.x, cursorPos.y);
      ctx.stroke();
      ctx.fillStyle = "#59c2ff";
      ctx.font = "10px monospace";
      ctx.fillText(`${(rng / 1000).toFixed(1)}km ${brg.toFixed(0)}°`, cursorPos.x + 10, cursorPos.y - 6);
    }
  }

  function drawBScope(bctx, bscope, frame, rangeM) {
    bctx.clearRect(0, 0, bscope.width, bscope.height);
    bctx.strokeStyle = COL.grid;
    bctx.fillStyle = COL.label;
    bctx.font = "10px monospace";
    bctx.beginPath();
    bctx.moveTo(40, 10); bctx.lineTo(40, bscope.height - 20);
    bctx.lineTo(bscope.width - 10, bscope.height - 20);
    bctx.stroke();
    for (let i = 1; i <= 4; i++) {
      const y = bscope.height - 20 - (i / 4) * (bscope.height - 40);
      bctx.strokeStyle = COL.gridLit;
      bctx.beginPath(); bctx.moveTo(40, y); bctx.lineTo(bscope.width - 10, y); bctx.stroke();
      bctx.fillText(`${((rangeM * i) / 4 / 1000).toFixed(0)}`, 8, y + 4);
    }
    for (const m of frame.measurements || []) {
      const x = 40 + (m.azimuth_deg / 360) * (bscope.width - 50);
      const y = bscope.height - 20 - (m.range_m / rangeM) * (bscope.height - 40);
      bctx.fillStyle = measColor(m.sensor_id ?? 0);
      bctx.fillRect(x - 1, y - 1, 3, 3);
    }
    for (const t of frame.tracks || []) {
      const x = 40 + (t.azimuth_deg / 360) * (bscope.width - 50);
      const y = bscope.height - 20 - (t.range_m / rangeM) * (bscope.height - 40);
      const col = t.classification === "friendly" ? COL.friendly : t.classification === "hostile" ? COL.hostile : COL.track;
      bctx.fillStyle = col;
      bctx.fillRect(x - 3, y - 3, 6, 6);
    }
    if (showTruth) {
      for (const t of frame.truth || []) {
        const x = 40 + (t.azimuth_deg / 360) * (bscope.width - 50);
        const y = bscope.height - 20 - (t.range_m / rangeM) * (bscope.height - 40);
        bctx.fillStyle = COL.truth;
        bctx.globalAlpha = 0.45;
        bctx.beginPath(); bctx.arc(x, y, 2, 0, Math.PI * 2); bctx.fill();
        bctx.globalAlpha = 1;
      }
    }
  }

  function drawAScope(frame, rangeM) {
    if (!actx) return;
    const w = ascope.width, h = ascope.height;
    actx.clearRect(0, 0, w, h);
    actx.strokeStyle = COL.grid;
    actx.beginPath();
    actx.moveTo(40, 10); actx.lineTo(40, h - 20); actx.lineTo(w - 10, h - 20); actx.stroke();
    actx.fillStyle = COL.label;
    actx.font = "10px monospace";
    actx.fillText(`Brg ${aScopeBearing}°`, w - 80, 16);
    const gate = 3;
    for (const m of frame.measurements || []) {
      let da = Math.abs(m.azimuth_deg - aScopeBearing);
      if (da > 180) da = 360 - da;
      if (da > gate) continue;
      const x = 40 + (m.range_m / rangeM) * (w - 50);
      const y = h - 20 - (m.strength / 65535) * (h - 50);
      actx.fillStyle = measColor(m.sensor_id ?? 0);
      actx.fillRect(x, y, 2, h - 20 - y);
    }
    for (const t of frame.tracks || []) {
      let da = Math.abs(t.azimuth_deg - aScopeBearing);
      if (da > 180) da = 360 - da;
      if (da > gate) continue;
      const x = 40 + (t.range_m / rangeM) * (w - 50);
      actx.fillStyle = COL.track;
      actx.fillRect(x - 1, h - 60, 3, 40);
    }
  }

  function drawRHI(frame, rangeM) {
    if (!rctx) return;
    const w = rhi.width, h = rhi.height;
    rctx.clearRect(0, 0, w, h);
    rctx.strokeStyle = COL.grid;
    rctx.beginPath();
    rctx.moveTo(40, 10); rctx.lineTo(40, h - 20); rctx.lineTo(w - 10, h - 20); rctx.stroke();
    const maxAlt = 12000;
    for (const t of frame.tracks || []) {
      const x = 40 + (t.range_m / rangeM) * (w - 50);
      const y = h - 20 - (t.altitude_m / maxAlt) * (h - 40);
      rctx.fillStyle = t.classification === "friendly" ? COL.friendly : COL.track;
      rctx.beginPath(); rctx.arc(x, y, 4, 0, Math.PI * 2); rctx.fill();
    }
    if (showTruth) {
      for (const t of frame.truth || []) {
        const x = 40 + (t.range_m / rangeM) * (w - 50);
        const y = h - 20 - (t.altitude_m / maxAlt) * (h - 40);
        rctx.fillStyle = COL.truth;
        rctx.globalAlpha = 0.4;
        rctx.beginPath(); rctx.arc(x, y, 3, 0, Math.PI * 2); rctx.fill();
        rctx.globalAlpha = 1;
      }
    }
    rctx.fillStyle = COL.label;
    rctx.font="10px monospace";
    rctx.fillText("Alt (m)", 4, 14);
    rctx.fillText("Range", w - 50, h - 4);
  }

  function drawDoppler(frame, rangeM) {
    if (!dctx) return;
    const w = doppler.width, h = doppler.height;
    dctx.clearRect(0, 0, w, h);
    dctx.strokeStyle = COL.grid;
    dctx.beginPath();
    dctx.moveTo(40, h / 2); dctx.lineTo(w - 10, h / 2);
    dctx.moveTo(40, 10); dctx.lineTo(40, h - 10); dctx.stroke();
    const maxV = 400;
    for (const m of frame.measurements || []) {
      const x = 40 + (m.range_m / rangeM) * (w - 50);
      const y = h / 2 - (m.velocity_mps / maxV) * (h / 2 - 20);
      dctx.fillStyle = measColor(m.sensor_id ?? 0);
      dctx.fillRect(x, y, 2, 2);
    }
    for (const t of frame.tracks || []) {
      const x = 40 + (t.range_m / rangeM) * (w - 50);
      const y = h / 2 - (t.velocity_mps / maxV) * (h / 2 - 20);
      dctx.fillStyle = COL.track;
      dctx.fillRect(x - 1, y - 1, 4, 4);
    }
  }

  function qualityBar(q) {
    const pct = Math.min(100, Math.round((q / 255) * 100));
    const col = q >= 160 ? "#7fd962" : q >= 80 ? "#ffb454" : "#f07178";
    return `<span class="quality-bar"><span class="quality-fill" style="width:${pct}%;background:${col}"></span></span>`;
  }

  function trackRowHtml(t) {
    const cls = (t.classification || "unk").slice(0, 3).toUpperCase();
    const sel = t.target_id === selectedTrackId ? " selected" : "";
    const al = alertedTrackIds.has(t.target_id) ? " alerted" : "";
    const coast = t.coasting ? " coasting" : "";
    return `<tr class="track-row${sel}${al}${coast}" data-id="${t.target_id}">` +
      `<td>${t.target_id}</td><td>${cls}</td>` +
      `<td>${t.range_m.toFixed(0)}</td><td>${t.azimuth_deg.toFixed(0)}</td>` +
      `<td>${(t.altitude_m / 1000).toFixed(1)}</td>` +
      `<td>${(t.heading_deg || 0).toFixed(0)}</td>` +
      `<td>${qualityBar(t.quality)}</td></tr>`;
  }

  function trackRowHtmlBottom(t) {
    const cls = (t.classification || "unk").slice(0, 3).toUpperCase();
    const sel = t.target_id === selectedTrackId ? " selected" : "";
    const al = alertedTrackIds.has(t.target_id) ? " alerted" : "";
    const coast = t.coasting ? " coasting" : "";
    return `<tr class="track-row${sel}${al}${coast}" data-id="${t.target_id}">` +
      `<td>${t.target_id}</td><td>${cls}</td>` +
      `<td>${t.range_m.toFixed(0)} M</td><td>${t.azimuth_deg.toFixed(1)}°</td>` +
      `<td>${t.altitude_m.toFixed(0)} M</td>` +
      `<td>${(t.heading_deg || 0).toFixed(0)}°</td>` +
      `<td>${t.velocity_mps.toFixed(1)} M/S</td>` +
      `<td>${qualityBar(t.quality)}</td></tr>`;
  }

  function bindTrackRows(container, frame) {
    container.querySelectorAll(".track-row").forEach(row => {
      row.addEventListener("click", () => {
        selectedTrackId = parseInt(row.dataset.id, 10);
        updateTrackDetail(frame);
        if (typeof showBottomPanel === "function") showBottomPanel("detail");
      });
    });
  }

  function renderTrackTables(frame) {
    const tracks = frame.tracks || [];
    const trackCount = document.getElementById("track-count");
    if (trackCount) trackCount.textContent = tracks.length;

    const tbody = document.getElementById("track-table");
    if (tbody) {
      if (!tracks.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty">NO TRACKS</td></tr>';
      } else {
        tbody.innerHTML = tracks.map(trackRowHtml).join("");
        bindTrackRows(tbody, frame);
      }
    }

    const tbodyBottom = document.getElementById("track-table-bottom");
    if (tbodyBottom) {
      if (!tracks.length) {
        tbodyBottom.innerHTML = '<tr><td colspan="8" class="empty">NO TRACK DATA — EXEC TO START</td></tr>';
      } else {
        tbodyBottom.innerHTML = tracks.map(trackRowHtmlBottom).join("");
        bindTrackRows(tbodyBottom, frame);
      }
    }
  }

  function renderFusionTables(fusion) {
    const rows = fusion.length
      ? fusion.map(f =>
          `<tr><td>${f.track_id}</td><td>${f.callsign || "—"}</td><td>${f.source}</td><td>${f.correlated ? "Y" : "N"}</td></tr>`
        ).join("")
      : null;
    const ft = document.getElementById("fusion-table");
    if (ft) ft.innerHTML = rows || '<tr><td colspan="4" class="empty">NO DATA</td></tr>';
    const ftb = document.getElementById("fusion-table-bottom");
    if (ftb) {
      ftb.innerHTML = fusion.length
        ? fusion.map(f =>
            `<tr><td>${f.track_id}</td><td>${f.callsign || "—"}</td><td>${f.source}</td><td>${f.correlated ? "YES" : "NO"}</td><td>${f.correlated ? "CORR" : "—"}</td></tr>`
          ).join("")
        : '<tr><td colspan="5" class="empty">NO FUSION DATA</td></tr>';
    }
  }

  function renderAlertLists() {
    const html = !lastAlerts.length
      ? '<li class="empty">NO ACTIVE ALERTS</li>'
      : lastAlerts.map(a => {
          const st = a.state || "active";
          return `<li class="${a.severity} ${st}">[${st.toUpperCase()}] ${a.message}</li>`;
        }).join("");
    const alertList = document.getElementById("alert-list");
    if (alertList) alertList.innerHTML = html;
    const alertBottom = document.getElementById("alert-list-bottom");
    if (alertBottom) alertBottom.innerHTML = html.replace(/NO ACTIVE ALERTS/g, "NO ALERTS");
  }

  function updatePanels(frame) {
    const sys = frame.system;
    if (sys) {
      document.getElementById("sys-mode").textContent = sys.mode;
      document.getElementById("sys-comm").textContent = sys.comm_mode.toUpperCase();
      document.getElementById("sys-scenario").textContent = sys.scenario_name || "—";
      document.getElementById("sys-scan").textContent = `${sys.scan_rpm} RPM`;
      document.getElementById("sys-pri").textContent = `${sys.pri_us.toFixed(0)} µs`;
      document.getElementById("sys-freq").textContent = `${sys.sample_rate_mhz.toFixed(0)} MHz`;
      document.getElementById("sys-sector").textContent = `${sys.sector_start_deg}–${sys.sector_end_deg}°`;
      const rec = document.getElementById("sys-rec");
      const recOn = sys.recording && frame.replay_index == null;
      if (rec) {
        rec.textContent = recOn ? "ON" : "OFF";
        rec.classList.toggle("on", recOn);
      }
      if (sys.detection_threshold != null) {
        const sl = document.getElementById("det-threshold");
        if (sl && !sl.matches(":active")) {
          sl.value = Math.round(sys.detection_threshold * 100);
          document.getElementById("det-threshold-val").textContent = sys.detection_threshold.toFixed(2);
        }
      }
    }

    const banner = document.getElementById("ppi-threat-banner");
    if (frame.threats?.jamming_active) {
      banner.textContent = "⚠ ECM JAMMING ACTIVE";
      banner.classList.remove("hidden");
    } else if (frame.threats?.ecm_enabled) {
      banner.textContent = `ECM: ${frame.threats.false_target_count} FALSE TGTS`;
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
    }

    renderTrackTables(frame);
    updateTrackDetail(frame);
    renderFusionTables(frame.fusion || []);
    lastAlerts = frame.alerts || [];
    renderAlertLists();
    if (typeof C2Features !== "undefined") C2Features.onFrame(frame);

    const audit = document.getElementById("audit-log");
    const tail = frame.audit_tail || [];
    if (audit) {
      audit.innerHTML = tail.length
        ? tail.slice().reverse().map(e => `<li>[${e.kind}] ${JSON.stringify(e.payload).slice(0, 80)}</li>`).join("")
        : '<li class="empty">—</li>';
    }
  }

  function updateTrackDetail(frame) {
    const t = (frame.tracks || []).find(x => x.target_id === selectedTrackId);
    const empty = '<span class="muted">SELECT TRACK ON PPI OR P6</span>';
    const boxes = ["track-detail", "track-detail-bottom"];
    if (!t) {
      boxes.forEach(id => {
        const box = document.getElementById(id);
        if (box) { box.innerHTML = empty; box.className = "track-detail muted"; }
      });
      return;
    }
    const f = (frame.fusion || []).find(x => x.track_id === t.target_id);
    const html = `
      <div><span class="lbl">ID</span> ${t.target_id} · ${t.callsign || "—"}</div>
      <div><span class="lbl">CLS</span> ${(t.classification || "UNK").toUpperCase()}${t.coasting ? " · COAST" : ""}</div>
      <div><span class="lbl">RNG</span> ${t.range_m.toFixed(0)} M · <span class="lbl">BRG</span> ${t.azimuth_deg.toFixed(1)}°</div>
      <div><span class="lbl">VEL</span> ${t.velocity_mps.toFixed(1)} M/S · <span class="lbl">HDG</span> ${(t.heading_deg || 0).toFixed(0)}°</div>
      <div><span class="lbl">ALT</span> ${t.altitude_m.toFixed(0)} M · <span class="lbl">Q</span> ${t.quality}/255</div>
      <div><span class="lbl">FUSION</span> ${f?.correlated ? "ADS-B CORRELATED" : "RADAR ONLY"}</div>
      <div><span class="lbl">GEOFENCE</span> ${t.in_geofence ? "INSIDE ⚠" : "CLEAR"}</div>
      <div><span class="lbl">CPA</span> ${t.cpa_range_m?.toFixed(0) || 0} M · ${t.cpa_time_s?.toFixed(0) || 0} S</div>
      <div><span class="lbl">GF ETA</span> ${t.geofence_eta_s != null ? t.geofence_eta_s.toFixed(0) + " S" : "—"} · <span class="lbl">HELD</span> ${t.held ? "Y" : "N"}</div>`;
    boxes.forEach(id => {
      const box = document.getElementById(id);
      if (box) { box.className = "track-detail"; box.innerHTML = html; }
    });
  }

  function findTrackAt(canvas, frame, rangeM, mx, my) {
    for (const t of frame.tracks || []) {
      const [x, y] = targetXY(t);
      const [px, py] = xyToCanvas(x, y, canvas.width, rangeM);
      if (Math.hypot(px - mx, py - my) < 14) return t.target_id;
    }
    return null;
  }

  function initControls(onConfigChange) {
    document.getElementById("ppi-auto-range")?.addEventListener("change", e => {
      ppiAutoRange = e.target.checked;
    });
    document.getElementById("manual-range")?.addEventListener("input", e => {
      manualRangeKm = parseInt(e.target.value, 10);
      document.getElementById("manual-range-val").textContent = `${manualRangeKm} KM`;
    });
    document.getElementById("show-truth")?.addEventListener("change", e => {
      showTruth = e.target.checked;
    });
    document.getElementById("ascope-bearing")?.addEventListener("input", e => {
      aScopeBearing = parseInt(e.target.value, 10);
      document.getElementById("ascope-bearing-val").textContent = `${aScopeBearing}°`;
    });
    let threshTimer = null;
    document.getElementById("det-threshold")?.addEventListener("input", e => {
      const v = parseInt(e.target.value, 10) / 100;
      document.getElementById("det-threshold-val").textContent = v.toFixed(2);
      clearTimeout(threshTimer);
      threshTimer = setTimeout(() => onConfigChange({ detection_threshold: v }), 200);
    });
    document.getElementById("mti-enable")?.addEventListener("change", e => {
      onConfigChange({ mti_enabled: e.target.checked });
    });
    document.getElementById("btn-export-asterix")?.addEventListener("click", () => {
      window.open("/api/asterix/export", "_blank");
    });
    document.getElementById("btn-snapshot")?.addEventListener("click", () => {
      const c = document.getElementById("radar");
      const a = document.createElement("a");
      a.download = `ppi_${Date.now()}.png`;
      a.href = c.toDataURL("image/png");
      a.click();
    });
  }

  function initCanvasEvents(canvas) {
    canvas.addEventListener("mousemove", e => {
      const rect = canvas.getBoundingClientRect();
      cursorPos = { x: (e.clientX - rect.left) * (canvas.width / rect.width), y: (e.clientY - rect.top) * (canvas.height / rect.height) };
      const cx = canvas.width / 2;
      const rangeM = window._lastDisplayRange ? RadarHMI.getDisplayRange(window._lastFrame || {}, window._lastMaxRange || 50000, window._lastDisplayRange || 15000) : manualRangeKm * 1000;
      const scale = (canvas.width / 2 - 30) / rangeM;
      const dx = cursorPos.x - cx;
      const dy = cx - cursorPos.y;
      const rng = Math.hypot(dx, dy) / scale;
      const brg = (Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360;
      document.getElementById("cursor-readout").textContent =
        rng > 500 ? `RNG ${(rng / 1000).toFixed(1)} km · BRG ${brg.toFixed(0)}°` : "RNG — · BRG —";
    });
    canvas.addEventListener("mouseleave", () => {
      cursorPos = null;
      document.getElementById("cursor-readout").textContent = "RNG — · BRG —";
    });
    canvas.addEventListener("click", e => {
      if (!window._lastFrame) return;
      const rect = canvas.getBoundingClientRect();
      const mx = (e.clientX - rect.left) * (canvas.width / rect.width);
      const my = (e.clientY - rect.top) * (canvas.height / rect.height);
      const rangeM = getDisplayRange(window._lastFrame, window._lastMaxRange, window._lastDisplayRange);
      const cx = canvas.width / 2;
      const scale = (canvas.width / 2 - 30) / rangeM;
      const dx = mx - cx;
      const dy = cx - my;
      const rng = Math.hypot(dx, dy) / scale;
      const brg = (Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360;

      if (typeof C2Features !== "undefined" && C2Features.isMarkMode() && rng > 500) {
        C2Features.placeMarkFromPPI(rng, brg).catch(err => alert(err.message));
        return;
      }

      const id = findTrackAt(canvas, window._lastFrame, rangeM, mx, my);
      if (id != null) {
        selectedTrackId = id;
        if (window._lastFrame) updateTrackDetail(window._lastFrame);
        if (typeof showBottomPanel === "function") showBottomPanel("detail");
      }
    });
  }

  function drawMapOverlays(map, frame, latLonFromXY) {
    if (!map || !frame.geofence) return;
    if (!window._mapOverlayLayers) window._mapOverlayLayers = [];
    window._mapOverlayLayers.forEach(l => map.removeLayer(l));
    window._mapOverlayLayers = [];
    const gf = frame.geofence;
    const [lat, lon] = latLonFromXY(gf.center_x_m, gf.center_y_m);
    const circle = L.circle([lat, lon], {
      radius: gf.radius_m, color: "#f07178", weight: 1, fillColor: "#f07178", fillOpacity: 0.08, dashArray: "5 8",
    }).bindTooltip(gf.label).addTo(map);
    window._mapOverlayLayers.push(circle);
    for (const gz of frame.guard_zones || []) {
      const [glat, glon] = latLonFromXY(gz.center_x_m, gz.center_y_m);
      const gzc = L.circle([glat, glon], {
        radius: gz.radius_m, color: "#c8a030", weight: 1, fillColor: "#c8a030", fillOpacity: 0.06, dashArray: "4 6",
      }).bindTooltip(gz.label).addTo(map);
      window._mapOverlayLayers.push(gzc);
    }
    if (frame.environment?.rain_enabled) {
      const env = frame.environment;
      const [rlat, rlon] = latLonFromXY(env.rain_center_x_m, env.rain_center_y_m);
      const rain = L.circle([rlat, rlon], {
        radius: env.rain_radius_m, color: "#39bae6", weight: 1, fillColor: "#39bae6", fillOpacity: 0.06,
      }).bindTooltip("Rain attenuation").addTo(map);
      window._mapOverlayLayers.push(rain);
    }
  }

  function measMapColor(sensorId) {
    return measColor(sensorId ?? 0);
  }

  return {
    getDisplayRange, drawPPI, drawBScope, drawAScope, drawRHI, drawDoppler,
    updatePanels, initControls, initCanvasEvents, drawMapOverlays, measMapColor, measLabel,
    get selectedTrackId() { return selectedTrackId; },
    resetSelection() { selectedTrackId = null; ackedAlerts.clear(); },
  };
})();

# 3-Minute Portfolio Demo Script

Rehearse this flow before sharing the repo or recording a GIF. Total time: ~3 minutes.

## Prerequisites

```bash
# Option A — Docker (recommended for reviewers)
docker compose up --build
open http://127.0.0.1:8080

# Option B — local
make install && make serve
open http://127.0.0.1:8080
```

Use profile **dev** or **demo** (not `hw` — requires UART hardware).

---

## Act 1 — Mission start (30 s)

1. Open the dashboard. Point out the **military TDP layout** (P1–P10 panels).
2. In **P1 MISSION CONTROL**, select scenario `training.yaml` (or `default.yaml`).
3. Click **EXEC** in the system bar (or press `E`).
4. Switch **P5** views: PPI → B-scope → Map (`1`–`6` keys).
5. On the map, note fixed range rings and live tracks updating.

**Say:** *"Python orchestrates truth, FPGA DSP, Kalman tracking, and pushes frames over WebSocket at 20 Hz."*

---

## Act 2 — Operator workflow (60 s)

1. In **P6 TRACK LIST**, click a track — detail appears in **P7**.
2. Open **P11 ADVANCED → OPERATOR** tab:
   - Tag track **FRD** / **HOS**
   - **HOOK** a track to follow it on PPI
3. Enable **MARK MODE**, click PPI to drop a reference point.
4. When **P8 ALERTS** fires (geofence / restricted zone), click **ACK** or press `A`.
5. Toggle **ROLE → VIEWER** and show write actions are blocked (403).

**Say:** *"Operator state, alert workflow, and role gating mirror a lightweight C2 console — portfolio-grade, not operational deployment."*

---

## Act 3 — Sensor & integration (45 s)

1. **P2 SENSOR**: narrow sector (e.g. 0°–90°), toggle MTI/STC, adjust CFAR.
2. **P11 → INTEGRATION**: enable **ASTERIX UDP**.
3. In a second terminal:

   ```bash
   cd backend && PYTHONPATH=. python ../tools/asterix_listener.py
   ```

4. Show datagrams arriving with decoded track IDs.
5. Click **EXPORT SESSION** — downloads ZIP with logs + config snapshot.

**Say:** *"Integration hooks prove the stack can feed external systems — ASTERIX, JSON feed, webhooks."*

---

## Act 4 — Analysis & FPGA path (45 s)

1. **P11 → ANALYSIS**: run Monte Carlo (5 runs × 3 s). Read RMSE and detection rate.
2. **P15 HIL** panel: show software vs hardware mode status.
3. Mention CI: `pytest` + API smoke tests + `iverilog` FPGA testbenches.

```bash
make test
cd fpga && make cfar_detector_tb
```

**Say:** *"Validation is automated in CI; FPGA modules are unit-tested in simulation before any board bring-up."*

---

## Recording a GIF

```bash
# macOS — select the browser window, ~15 s clip
# Or use OBS / ScreenToGif

# Suggested clip: EXEC → PPI with tracks → map → alert ack → ASTERIX listener terminal
```

Save as `docs/assets/demo.gif` and link from the README.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Port 8080 in use | `lsof -i :8080` then kill stale process |
| Blank sidebar panels | Hard refresh: Cmd+Shift+R (cache `?v=10`) |
| No tracks | Confirm EXEC is lit green; check scenario file exists |
| ASTERIX silent | Enable UDP toggle; confirm listener on port 8600 |

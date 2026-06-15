# Radar Command & Control Simulator

[![CI](https://github.com/mamyan2001-gif/radar-c2-simulator/actions/workflows/ci.yml/badge.svg)](https://github.com/mamyan2001-gif/radar-c2-simulator/actions/workflows/ci.yml)

Portfolio project demonstrating **end-to-end radar command & control**: FPGA-oriented DSP, multi-target Kalman tracking, military-style operator console, and integration hooks (ASTERIX, JSON, webhooks).

> **Scope:** Portfolio-grade tactical simulator with an FPGA integration path — not operational or STANAG-certified deployment software.

## Highlights

| Area | What it shows |
|------|----------------|
| **DSP / FPGA** | Pulse gen, matched filter, MTI, CFAR, sector gating — Verilog TBs in CI |
| **Tracking** | Gated Kalman association, operator drop/hold/hook/init |
| **C2 UI** | PPI, B-scope, A-scope, RHI, Doppler, Leaflet map — WebSocket @ ~20 Hz |
| **Ops** | Geofence alerts, ack workflow, audit log, role gating (controller/viewer) |
| **Integration** | ASTERIX Cat 048 UDP, session export ZIP, scenario YAML editor |
| **Validation** | pytest unit + API smoke tests, Monte Carlo batch analysis |

## Quick start

### Docker (one command)

```bash
docker compose up --build
# → http://127.0.0.1:8080
```

### Local

```bash
make install
make test
make serve
# → http://127.0.0.1:8080
```

Press **EXEC** (or `E`) to start the simulation. Use profile `dev` or `demo`.

## Screenshots

| Tactical display (PPI) | Dashboard overview |
|------------------------|-------------------|
| ![PPI display](docs/assets/1.png) | ![Dashboard](docs/assets/2.png) |

## Demo script

Follow the rehearsed [3-minute walkthrough](docs/DEMO.md) for portfolio presentations or GIF recording.

```bash
# Prove ASTERIX export (second terminal)
cd backend && PYTHONPATH=. python ../tools/asterix_listener.py
```

## Architecture

```
Scenario YAML → Truth engine → FPGA DSP (sim or HW) → Measurements
       → Kalman tracker → Alerts / fusion → WebSocket → Browser TDP
       → ASTERIX UDP / JSON / webhooks / session logs
```

See [Architecture](docs/ARCHITECTURE.md) for module breakdown.

## CLI

```bash
cd backend
PYTHONPATH=. python main.py simulate --profile demo --duration 10 --viz
PYTHONPATH=. python main.py monte-carlo --runs 10 --duration 5
PYTHONPATH=. python main.py replay data/replay/session.jsonl
```

## FPGA

```bash
cd fpga
make cfar_detector_tb pulse_generator_tb
```

## Documentation

| Doc | Purpose |
|-----|---------|
| [DEMO.md](docs/DEMO.md) | Portfolio presentation script |
| [VALIDATION.md](docs/VALIDATION.md) | Test strategy & Monte Carlo |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design |
| [PROTOCOL.md](docs/PROTOCOL.md) | Packet & ASTERIX formats |
| [BUILD_ORDER.md](docs/BUILD_ORDER.md) | FPGA bring-up order |

## API

| Endpoint | Description |
|----------|-------------|
| `GET /api/health` | Liveness + version |
| `POST /api/sim/start` | Start simulation |
| `WS /ws/live` | Live frame stream |
| `GET /api/tracks/json` | JSON track feed |
| `GET /api/session/export` | ZIP session download |

Role header: `X-Operator-Role: controller | viewer`

## Project structure

```
├── backend/          Python C2 stack + web dashboard
├── fpga/             Verilog DSP modules + testbenches
├── docs/             Architecture, demo, validation
├── tools/            ASTERIX UDP listener
├── Dockerfile
└── docker-compose.yml
```

## License

MIT — see [LICENSE](LICENSE).

Replace `mamyan2001-gif/radar-c2-simulator` in the CI badge URL if you fork this repository.

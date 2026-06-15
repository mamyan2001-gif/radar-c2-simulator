# Validation & Test Strategy

This project is a **portfolio-grade radar C2 simulator** with an FPGA integration path. Validation focuses on reproducible automated checks, not operational certification.

## Test layers

| Layer | What | How |
|-------|------|-----|
| Unit | Packets, Kalman, scenarios, alerts, intercept | `pytest tests/test_radar_c2.py` |
| API | HTTP lifecycle, roles, Monte Carlo | `pytest tests/test_api.py` |
| FPGA sim | CFAR, pulse gen (Verilog TB) | `cd fpga && make cfar_detector_tb` |
| Manual | Dashboard, WebSocket, map | [DEMO.md](DEMO.md) script |

```bash
make test
```

## Monte Carlo

Batch runs estimate range RMSE and detection probability under noise:

```bash
cd backend
PYTHONPATH=. python main.py monte-carlo --runs 20 --duration 5 --output data/mc_report.json
```

Use the **P11 → ANALYSIS** panel for an interactive run, or `GET /api/monte-carlo?runs=10&duration=3`.

Interpretation guidelines:

- **RMSE** — lower is better; compare across CFAR/STC settings
- **Detection rate** — fraction of truth targets with associated tracks
- Run with fixed **seed** for reproducible portfolio screenshots

## FPGA vs software (HIL)

| Mode | Profile | Behavior |
|------|---------|----------|
| Software DSP | `dev`, `demo` | `FpgaSimulator` in Python |
| Hardware path | `hw` | UART bridge to FPGA bitstream (requires `pyserial` + board) |

`GET /api/hil` reports active mode. Full SW/HW parity charts are a future enhancement; CI currently validates RTL testbenches independently.

## CI

GitHub Actions (`.github/workflows/ci.yml`):

1. **python** — install deps, `pytest` (unit + API)
2. **fpga** — `iverilog` compile + run CFAR and pulse generator testbenches

## What this is not

- Not STANAG / ICD certified
- Not penetration-tested for production deployment
- Not a substitute for range testing or EMC validation

For portfolio reviewers: the value is **end-to-end architecture** — scenario → DSP → tracking → C2 UI → export — with automated tests proving each layer.

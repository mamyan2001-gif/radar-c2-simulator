# Step-by-Step Build Order

## Phase 1 — Foundation

1. **Review architecture** — Read `docs/ARCHITECTURE.md` and `docs/PROTOCOL.md`.
2. **FPGA package** — Implement `fpga/rtl/pkg/radar_pkg.sv` (types, constants).
3. **Python protocol** — Implement `backend/radar_c2/protocol/packet.py` and unit tests.

## Phase 2 — FPGA Signal Path

4. **Pulse generator** — `pulse_generator.sv` + `pulse_generator_tb.sv`.
5. **Echo simulator** — `echo_simulator.sv` + testbench.
6. **Matched filter** — `matched_filter.sv` + testbench.
7. **FFT analyzer** — `fft_analyzer.sv` (64-pt radix-2).
8. **Target detector** — `target_detector.sv` + testbench.
9. **Track assigner** — `track_assigner.sv`.

Run FPGA sims:

```bash
cd fpga && mkdir -p sim && make all
```

Requires [Icarus Verilog](http://iverilog.icarus.com/) (`iverilog`, `vvp`).

## Phase 3 — FPGA Communication

10. **CRC module** — `crc16_ccitt.sv`.
11. **Packet encoder** — `packet_encoder.sv`.
12. **UART TX** — `uart_tx.sv`.
13. **Top integration** — `radar_top.sv` + `radar_top_tb.sv`.

## Phase 4 — Python Backend

14. **Scenario** — `scenario/aircraft.py`, `scenario/generator.py`.
15. **Ground truth** — `tracking/ground_truth.py`.
16. **FPGA software sim** — `bridge/fpga_sim.py`.
17. **Comm bridges** — `bridge/uart_sim.py`, `bridge/ethernet_sim.py`.
18. **Orchestrator** — `orchestrator/engine.py`.
19. **Replay** — `replay/recorder.py`, `replay/player.py`.
20. **Dashboard** — `viz/dashboard.py`.

Install and test:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest tests/ -q
python main.py simulate --duration 5 --viz
```

## Phase 5 — Hardware Bring-Up (Optional)

21. Synthesize `radar_top` for target FPGA (Xilinx/Intel flow).
22. Connect UART USB adapter; set `comm_mode=uart` in config.
23. Validate packet stream with logic analyzer or Python serial reader.
24. Tune detection threshold and range gate in `target_detector` / `track_assigner`.

## Phase 6 — Production Hardening

25. Add CI job for `pytest` + `iverilog` testbenches.
26. Add azimuth to protocol v2.
27. Integrate PyQt dashboard (optional upgrade from matplotlib).
28. Add Kalman filter tracker on Python side for smoother tracks.

## Verification Checklist

- [ ] All FPGA testbenches pass (`make all`)
- [ ] Python tests pass (`pytest`)
- [ ] 10 s simulation produces replay JSON
- [ ] Dashboard PNG renders ground truth vs tracks
- [ ] Packet CRC validated host ↔ FPGA

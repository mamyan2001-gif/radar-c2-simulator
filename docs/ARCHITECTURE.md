# Radar C2 System Architecture

## Text Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PYTHON COMMAND & CONTROL LAYER                        │
├─────────────────────────────────────────────────────────────────────────────┤
│  Scenario Generator ──► Ground Truth Engine ──► Orchestrator (main loop)    │
│         │                        │                         │                │
│         │                        └──── compare ────────────┤                │
│         │                                                  ▼                │
│         │                                    Communication Bridge           │
│         │                                    (UART / Ethernet / Sim)        │
│         │                                                  │                │
│         ▼                                                  ▼                │
│  Track Recorder ◄─────────────────────────────── FPGA Simulator (SW)        │
│         │                                                  │                │
│         ▼                                                  │                │
│  Track Player (Replay)          Visualization Dashboard ◄──┘                │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                          Binary Packet Protocol
                          [HEADER|TS|ID|R|V|S|CRC]
                                    │
┌─────────────────────────────────────────────────────────────────────────────┐
│                         FPGA REAL-TIME PROCESSING PIPELINE                  │
├─────────────────────────────────────────────────────────────────────────────┤
│  Pulse Generator ──► Echo Simulator ──► Matched Filter                      │
│                            │                    │                           │
│                            └──── frame buffer ───┼──► FFT Analyzer          │
│                                                  ▼                           │
│                                         Target Detector                      │
│                                                  │                           │
│                                                  ▼                           │
│                                         Track ID Assigner                    │
│                                                  │                           │
│                                                  ▼                           │
│                              Packet Encoder ──► UART TX                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Data Flow

1. **Scenario** spawns aircraft with position/velocity vectors.
2. **Ground truth** snapshots true range, azimuth, and radial velocity each frame.
3. **FPGA pipeline** (or `FpgaSimulator` in software mode) produces detections with noise.
4. **Bridge** serializes packets and delivers them to the host.
5. **Recorder** persists track history; **Dashboard** renders polar airspace view.
6. **Replay** rehydrates stored sessions for offline analysis.

## Operating Modes

| Mode | Description |
|------|-------------|
| `sim` | Full software loop, no hardware (default) |
| `uart` | Live serial link to FPGA board |
| `ethernet` | UDP bridge to embedded target |

## Clock Domains

- FPGA system clock: 100 MHz
- ADC sample rate: 10 Msps
- PRI window: 4096 samples (~410 µs)

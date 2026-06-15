# Radar C2 Communication Protocol

## Protocol v2 (28 bytes, big-endian) — current

| Offset | Size | Field | Type | Description |
|--------|------|-------|------|-------------|
| 0 | 2 | MAGIC | `uint16` | `0xA5C3` |
| 2 | 1 | VERSION | `uint8` | `0x02` |
| 3 | 1 | TYPE | `uint8` | 0=track, 1=detection, 2=status, 3=heartbeat |
| 4 | 4 | TIMESTAMP | `uint32` | Microseconds |
| 8 | 2 | TARGET_ID | `uint16` | Track ID |
| 10 | 4 | RANGE | `int32` | Q16.16 meters |
| 14 | 4 | VELOCITY | `int32` | Q8.8 m/s radial |
| 18 | 2 | AZIMUTH | `uint16` | Q8.8 degrees |
| 20 | 2 | ALTITUDE | `uint16` | Meters / 10 |
| 22 | 2 | STRENGTH | `uint16` | Signal strength |
| 24 | 1 | QUALITY | `uint8` | Track quality 0–255 |
| 25 | 1 | RESERVED | `uint8` | Reserved |
| 26 | 2 | CRC | `uint16` | CRC-16/CCITT over bytes 0–25 |

## Protocol v1 (20 bytes) — legacy

See original layout in git history; v1 lacks azimuth/altitude/quality.

## ASTERIX export

Simplified CAT048 encoder in `radar_c2/protocol/asterix.py` for interoperability demos.

## Transport

| Layer | Module | Default |
|-------|--------|---------|
| Simulated UART | `SimulatedUartBridge` | In-memory |
| Hardware UART | `HardwareUartBridge` | `/dev/ttyUSB0` 115200 |
| Ethernet UDP | `SimulatedEthernetBridge` | `:9000 |

// Radar C2 shared types, parameters, and protocol constants.
package radar_pkg;

  parameter int CLK_HZ           = 100_000_000;
  parameter int SAMPLE_HZ        = 10_000_000;
  parameter int FFT_SIZE         = 64;
  parameter int MAX_TARGETS      = 8;
  parameter int SAMPLE_WIDTH     = 16;
  parameter int RANGE_WIDTH      = 32;
  parameter int VELOCITY_WIDTH   = 32;
  parameter int STRENGTH_WIDTH   = 16;
  parameter int TARGET_ID_WIDTH  = 16;
  parameter int TIMESTAMP_WIDTH  = 32;

  // Fixed-point: Q8.8 m/s for velocity, Q16.16 for range in meters
  parameter int RANGE_FRAC       = 16;
  parameter int VELOCITY_FRAC    = 8;

  // Protocol magic header 0xA5C3
  parameter logic [15:0] PKT_MAGIC = 16'hA5C3;
  parameter int PKT_BYTES          = 20;

  typedef logic signed [SAMPLE_WIDTH-1:0] sample_t;
  typedef logic [RANGE_WIDTH-1:0]         range_t;
  typedef logic signed [VELOCITY_WIDTH-1:0] velocity_t;
  typedef logic [STRENGTH_WIDTH-1:0]      strength_t;
  typedef logic [TARGET_ID_WIDTH-1:0]     target_id_t;
  typedef logic [TIMESTAMP_WIDTH-1:0]     timestamp_t;

  typedef struct packed {
    logic [15:0]  magic;
    timestamp_t   timestamp;
    target_id_t   target_id;
    range_t       range_m;
    velocity_t    velocity_mps;
    strength_t    strength;
    logic [15:0]  crc16;
  } radar_packet_t;

  typedef struct packed {
    target_id_t   id;
    range_t       range_m;
    velocity_t    radial_velocity_mps;
    strength_t    strength;
    logic         valid;
  } detection_t;

endpackage

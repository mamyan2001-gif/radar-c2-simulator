// Threshold-based target detection from correlation peak + FFT Doppler bin.
import radar_pkg::*;

module target_detector #(
  parameter int THRESHOLD = 32'h0005_0000
) (
  input  logic clk,
  input  logic rst_n,
  input  logic corr_valid,
  input  logic [31:0] corr_peak,
  input  logic [15:0] corr_index,
  input  logic fft_valid,
  input  logic [15:0] doppler_bin,
  input  logic [31:0] doppler_power,
  output detection_t detection
);

  // Range: index * 15 m (fixed-point Q16.16)
  // Velocity: (bin - N/2) * v_resolution, simplified
  localparam int V_RES_MPS = 8; // Q8.8

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      detection.valid                <= 1'b0;
      detection.id                   <= '0;
      detection.range_m              <= '0;
      detection.radial_velocity_mps  <= '0;
      detection.strength             <= '0;
    end else if (corr_valid && corr_peak >= THRESHOLD) begin
      detection.valid               <= 1'b1;
      detection.id                  <= corr_index[TARGET_ID_WIDTH-1:0];
      detection.range_m             <= range_t'(corr_index * 15) << RANGE_FRAC;
      detection.strength            <= strength_t'(corr_peak[STRENGTH_WIDTH-1:0]);
      if (fft_valid) begin
        automatic int signed bin_off = $signed({1'b0, doppler_bin}) - FFT_SIZE/2;
        detection.radial_velocity_mps <= velocity_t'(bin_off * V_RES_MPS) << (VELOCITY_FRAC - 8);
      end
    end else begin
      detection.valid <= 1'b0;
    end
  end

endmodule

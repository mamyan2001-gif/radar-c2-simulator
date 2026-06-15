// Sector scan controller — beam azimuth scheduler
import radar_pkg::*;

module scan_controller #(
  parameter int SECTOR_DEG = 90,
  parameter int BEAM_STEP  = 2
) (
  input  logic clk,
  input  logic rst_n,
  input  logic enable,
  input  logic pri_tick,
  output logic [15:0] beam_azimuth_deg,
  output logic scan_valid
);

  logic [15:0] az;
  logic [15:0] az_end;

  assign az_end = SECTOR_DEG;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      az         <= '0;
      scan_valid <= 1'b0;
    end else if (enable && pri_tick) begin
      scan_valid <= 1'b1;
      if (az >= az_end - BEAM_STEP)
        az <= '0;
      else
        az <= az + BEAM_STEP;
    end else begin
      scan_valid <= 1'b0;
    end
  end

  assign beam_azimuth_deg = az;

endmodule

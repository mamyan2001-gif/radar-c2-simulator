// Clutter map — suppress static returns
import radar_pkg::*;

module clutter_map #(
  parameter int MAP_SIZE = 256,
  parameter int DECAY_SHIFT = 6
) (
  input  logic clk,
  input  logic rst_n,
  input  logic learn_en,
  input  logic valid_in,
  input  logic [15:0] range_bin,
  input  logic [31:0] power_in,
  output logic valid_out,
  output logic [31:0] filtered_power
);

  logic [31:0] map [0:MAP_SIZE-1];
  logic [31:0] clutter_est;
  logic [7:0] idx;

  assign idx = range_bin[7:0] % MAP_SIZE;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      valid_out <= 1'b0;
      filtered_power <= '0;
    end else if (valid_in) begin
      clutter_est = map[idx];
      if (learn_en && power_in > clutter_est)
        map[idx] <= clutter_est + ((power_in - clutter_est) >> DECAY_SHIFT);
      filtered_power <= power_in > clutter_est ? (power_in - clutter_est) : '0;
      valid_out <= 1'b1;
    end else begin
      valid_out <= 1'b0;
    end
  end

endmodule

// Motion Indication filter — 2-pulse canceler
import radar_pkg::*;

module mti_filter (
  input  logic clk,
  input  logic rst_n,
  input  logic valid_in,
  input  sample_t sample_in,
  output logic valid_out,
  output sample_t sample_out
);

  sample_t prev_sample;
  logic prev_valid;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      prev_sample <= '0;
      prev_valid  <= 1'b0;
      valid_out   <= 1'b0;
      sample_out  <= '0;
    end else begin
      valid_out  <= valid_in & prev_valid;
      sample_out <= valid_in & prev_valid ? sample_t'($signed(sample_in) - $signed(prev_sample)) : '0;
      prev_sample <= sample_in;
      prev_valid  <= valid_in;
    end
  end

endmodule

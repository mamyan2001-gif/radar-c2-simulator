// Cell-averaging CFAR detector (CA-CFAR)
import radar_pkg::*;

module cfar_detector #(
  parameter int GUARD_CELLS = 2,
  parameter int REF_CELLS   = 8,
  parameter int ALPHA_SHIFT = 4
) (
  input  logic clk,
  input  logic rst_n,
  input  logic valid_in,
  input  logic [31:0] power_in,
  output logic valid_out,
  output logic detection,
  output logic [31:0] threshold
);

  logic [31:0] ref_buf [0:REF_CELLS*2+GUARD_CELLS*2];
  logic [31:0] noise_sum;
  logic [31:0] cut;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      valid_out <= 1'b0;
      detection <= 1'b0;
      threshold <= '0;
      cut       <= '0;
    end else if (valid_in) begin
      for (int i = REF_CELLS*2+GUARD_CELLS*2; i > 0; i--)
        ref_buf[i] <= ref_buf[i-1];
      ref_buf[0] <= power_in;

      noise_sum = '0;
      for (int i = 1; i <= REF_CELLS; i++)
        noise_sum += ref_buf[i];
      for (int i = REF_CELLS + GUARD_CELLS*2 + 1; i <= REF_CELLS*2 + GUARD_CELLS*2; i++)
        if (i < REF_CELLS*2+GUARD_CELLS*2+1)
          noise_sum += ref_buf[i];

      cut = ref_buf[REF_CELLS + GUARD_CELLS];
      threshold <= (noise_sum >> ALPHA_SHIFT);
      detection <= cut > (noise_sum >> ALPHA_SHIFT);
      valid_out <= 1'b1;
    end else begin
      valid_out <= 1'b0;
    end
  end

endmodule

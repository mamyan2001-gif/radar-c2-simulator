// Sliding matched filter / correlation detector against reference pulse.
import radar_pkg::*;

module matched_filter #(
  parameter int TAP_LEN = 16
) (
  input  logic clk,
  input  logic rst_n,
  input  logic sample_valid,
  input  sample_t sample_in,
  output logic corr_valid,
  output logic [31:0] corr_peak,
  output logic [15:0] corr_index
);

  sample_t ref_template [TAP_LEN-1:0];
  sample_t delay_line [TAP_LEN-1:0];
  logic signed [31:0] corr_acc;
  logic signed [31:0] peak_hold;
  logic [15:0] peak_idx;
  logic [15:0] sample_idx;

  initial begin
    for (int i = 0; i < TAP_LEN; i++)
      ref_template[i] = sample_t'($signed(16'sh2000) - (i * 16'sh200));
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      corr_valid <= 1'b0;
      corr_peak  <= '0;
      corr_index <= '0;
      peak_hold  <= '0;
      peak_idx   <= '0;
      sample_idx <= '0;
      for (int d = 0; d < TAP_LEN; d++)
        delay_line[d] <= '0;
    end else if (sample_valid) begin
      delay_line[0] <= sample_in;
      for (int d = 1; d < TAP_LEN; d++)
        delay_line[d] <= delay_line[d-1];

      corr_acc = '0;
      for (int k = 0; k < TAP_LEN; k++)
        corr_acc += $signed(delay_line[k]) * $signed(ref_template[k]);

      if (corr_acc > peak_hold) begin
        peak_hold <= corr_acc;
        peak_idx  <= sample_idx;
      end

      sample_idx <= sample_idx + 1'b1;

      // Emit peak at end of PRI window (4096 samples)
      if (sample_idx == 16'd4095) begin
        corr_valid <= 1'b1;
        corr_peak  <= peak_hold[31:0];
        corr_index <= peak_idx;
        peak_hold  <= '0;
        peak_idx   <= '0;
        sample_idx <= '0;
      end else begin
        corr_valid <= 1'b0;
      end
    end else begin
      corr_valid <= 1'b0;
    end
  end

endmodule

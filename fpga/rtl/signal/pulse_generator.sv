// Generates periodic radar transmit pulses (PRI gate + sample strobe).
import radar_pkg::*;

module pulse_generator #(
  parameter int PRI_SAMPLES = 4096,
  parameter int PULSE_SAMPLES = 64
) (
  input  logic clk,
  input  logic rst_n,
  input  logic enable,
  output logic tx_pulse,
  output logic sample_valid,
  output logic [31:0] pri_counter
);

  logic [$clog2(PRI_SAMPLES+1)-1:0] pri_cnt;
  logic [$clog2(PULSE_SAMPLES+1)-1:0] pulse_cnt;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pri_cnt       <= '0;
      pulse_cnt     <= '0;
      tx_pulse      <= 1'b0;
      sample_valid  <= 1'b0;
    end else if (enable) begin
      sample_valid <= 1'b1;
      if (pri_cnt < PULSE_SAMPLES) begin
        tx_pulse  <= 1'b1;
        pulse_cnt <= pulse_cnt + 1'b1;
      end else begin
        tx_pulse  <= 1'b0;
        pulse_cnt <= '0;
      end

      if (pri_cnt == PRI_SAMPLES - 1) begin
        pri_cnt <= '0;
      end else begin
        pri_cnt <= pri_cnt + 1'b1;
      end
    end else begin
      tx_pulse     <= 1'b0;
      sample_valid <= 1'b0;
      pri_cnt      <= '0;
      pulse_cnt    <= '0;
    end
  end

  assign pri_counter = pri_cnt;

endmodule

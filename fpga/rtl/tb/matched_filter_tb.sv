`timescale 1ns/1ps
import radar_pkg::*;

module matched_filter_tb;

  logic clk, rst_n, sample_valid, corr_valid;
  sample_t sample_in;
  logic [31:0] corr_peak;
  logic [15:0] corr_index;

  matched_filter dut (
    .clk, .rst_n, .sample_valid, .sample_in,
    .corr_valid, .corr_peak, .corr_index
  );

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 0; sample_valid = 0; sample_in = '0;
    #20 rst_n = 1;

    for (int i = 0; i < 4200; i++) begin
      @(posedge clk);
      sample_valid = 1'b1;
      sample_in = (i > 100 && i < 116) ? sample_t'(16'sh4000) : sample_t'(16'sh0100);
    end

    @(posedge clk);
    if (corr_valid)
      $display("matched_filter_tb: peak=%0d index=%0d", corr_peak, corr_index);
    else
      $display("matched_filter_tb: ERROR no correlation peak");
    $finish;
  end

endmodule

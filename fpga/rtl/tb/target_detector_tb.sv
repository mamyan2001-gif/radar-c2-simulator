`timescale 1ns/1ps
import radar_pkg::*;

module target_detector_tb;

  logic clk, rst_n;
  logic corr_valid, fft_valid;
  logic [31:0] corr_peak;
  logic [15:0] corr_index, doppler_bin;
  logic [31:0] doppler_power;
  detection_t detection;

  target_detector #(
    .THRESHOLD(32'h0001_0000)
  ) dut (
    .clk, .rst_n,
    .corr_valid, .corr_peak, .corr_index,
    .fft_valid, .doppler_bin, .doppler_power,
    .detection
  );

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 0;
    corr_valid = 0; fft_valid = 0;
    corr_peak = 0; corr_index = 0;
    doppler_bin = 40; doppler_power = 0;
    #20 rst_n = 1;

    @(posedge clk);
    corr_valid = 1'b1;
    fft_valid  = 1'b1;
    corr_peak  = 32'h0008_0000;
    corr_index = 16'd10;

    @(posedge clk);
    corr_valid = 1'b0;

    @(posedge clk);
    if (detection.valid)
      $display("target_detector_tb: range=%0d strength=%0d",
               detection.range_m >> RANGE_FRAC, detection.strength);
    else
      $display("target_detector_tb: ERROR no detection");
    $finish;
  end

endmodule

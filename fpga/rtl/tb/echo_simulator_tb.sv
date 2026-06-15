`timescale 1ns/1ps
import radar_pkg::*;

module echo_simulator_tb;

  logic clk, rst_n, enable, tx_pulse, sample_valid;
  logic [31:0] time_counter;
  logic [MAX_TARGETS-1:0] tgt_enable;
  range_t    [MAX_TARGETS-1:0] tgt_range_m;
  velocity_t [MAX_TARGETS-1:0] tgt_velocity_mps;
  strength_t [MAX_TARGETS-1:0] tgt_strength;
  sample_t rx_sample;

  echo_simulator dut (
    .clk, .rst_n, .enable, .tx_pulse, .sample_valid, .time_counter,
    .tgt_enable, .tgt_range_m, .tgt_velocity_mps, .tgt_strength,
    .rx_sample
  );

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 0; enable = 0; tx_pulse = 0; time_counter = 0;
    tgt_enable = '0;
    tgt_range_m[0] = range_t'(150 << RANGE_FRAC);
    tgt_velocity_mps[0] = velocity_t'(120 << (VELOCITY_FRAC - 8));
    tgt_strength[0] = strength_t'(16'h3000);
    tgt_enable[0] = 1'b1;

    #20 rst_n = 1; enable = 1;

    repeat (512) begin
      @(posedge clk);
      sample_valid = 1'b1;
      tx_pulse = (time_counter < 8);
      time_counter++;
    end

    $display("echo_simulator_tb: last_sample=%0d", rx_sample);
    $finish;
  end

endmodule

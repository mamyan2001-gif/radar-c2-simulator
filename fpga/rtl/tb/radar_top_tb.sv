`timescale 1ns/1ps
import radar_pkg::*;

module radar_top_tb;

  logic clk, rst_n, enable, tx_serial, comm_busy;
  logic [MAX_TARGETS-1:0] tgt_enable;
  range_t    [MAX_TARGETS-1:0] tgt_range_m;
  velocity_t [MAX_TARGETS-1:0] tgt_velocity_mps;
  strength_t [MAX_TARGETS-1:0] tgt_strength;
  timestamp_t host_timestamp;

  radar_top dut (
    .clk, .rst_n, .enable,
    .tgt_enable, .tgt_range_m, .tgt_velocity_mps, .tgt_strength,
    .host_timestamp, .tx_serial, .comm_busy
  );

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 0; enable = 0; host_timestamp = 0;
    tgt_enable = '0;
    tgt_range_m[0] = range_t'(300 << RANGE_FRAC);
    tgt_velocity_mps[0] = velocity_t'(80 << (VELOCITY_FRAC - 8));
    tgt_strength[0] = strength_t'(16'h5000);
    tgt_enable[0] = 1'b1;

    #30 rst_n = 1; enable = 1;

    repeat (20000) begin
      @(posedge clk);
      host_timestamp <= host_timestamp + 1;
    end

    $display("radar_top_tb: integration complete comm_busy=%b", comm_busy);
    $finish;
  end

endmodule

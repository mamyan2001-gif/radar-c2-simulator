`timescale 1ns/1ps

module cfar_detector_tb;

  logic clk, rst_n, valid_in, valid_out, detection;
  logic [31:0] power_in, threshold;

  cfar_detector dut (
    .clk, .rst_n, .valid_in, .power_in,
    .valid_out, .detection, .threshold
  );

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 0; valid_in = 0; power_in = 0;
    #20 rst_n = 1;
    for (int i = 0; i < 64; i++) begin
      @(posedge clk);
      valid_in = 1;
      power_in = (i == 40) ? 32'h0008_0000 : 32'h0000_1000;
    end
    @(posedge clk);
    $display("cfar_tb: detection=%b threshold=%0d", detection, threshold);
    $finish;
  end

endmodule

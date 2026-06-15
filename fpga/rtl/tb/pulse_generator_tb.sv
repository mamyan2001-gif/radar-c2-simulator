`timescale 1ns/1ps

module pulse_generator_tb;

  logic clk, rst_n, enable;
  logic tx_pulse, sample_valid;
  logic [31:0] pri_counter;

  pulse_generator #(
    .PRI_SAMPLES(256),
    .PULSE_SAMPLES(8)
  ) dut (
    .clk, .rst_n, .enable,
    .tx_pulse, .sample_valid, .pri_counter
  );

  initial clk = 0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 0; enable = 0;
    #20 rst_n = 1;
    #10 enable = 1;

    repeat (600) @(posedge clk);

    $display("pulse_generator_tb: pulses=%0d samples=%0d",
             count_pulses(), count_samples());
    $finish;
  end

  int pulse_count, sample_count;
  always @(posedge clk) begin
    if (tx_pulse) pulse_count++;
    if (sample_valid) sample_count++;
  end

  function int count_pulses(); return pulse_count; endfunction
  function int count_samples(); return sample_count; endfunction

endmodule

// Synthetic echo generator: range delay + Doppler phase + AWGN.
import radar_pkg::*;

module echo_simulator #(
  parameter int NUM_TARGETS = MAX_TARGETS
) (
  input  logic clk,
  input  logic rst_n,
  input  logic enable,
  input  logic tx_pulse,
  input  logic sample_valid,
  input  logic [31:0] time_counter,
  input  logic [NUM_TARGETS-1:0] tgt_enable,
  input  range_t    [NUM_TARGETS-1:0] tgt_range_m,
  input  velocity_t [NUM_TARGETS-1:0] tgt_velocity_mps,
  input  strength_t [NUM_TARGETS-1:0] tgt_strength,
  output sample_t rx_sample
);

  logic [15:0] lfsr;
  sample_t noise;
  sample_t echo_sum;
  sample_t scaled_echo;

  function automatic int range_to_delay(input range_t range_m);
    return int'(range_m[RANGE_WIDTH-1:RANGE_FRAC]) / 15;
  endfunction

  function automatic sample_t saturate_add(input sample_t a, input sample_t b);
    logic signed [SAMPLE_WIDTH:0] sum;
    sum = $signed(a) + $signed(b);
    if (sum > $signed({1'b0, {SAMPLE_WIDTH-1{1'b1}}}))
      return sample_t'({1'b0, {SAMPLE_WIDTH-1{1'b1}}});
    if (sum < $signed({1'b1, {SAMPLE_WIDTH-1{1'b0}}}))
      return sample_t'({1'b1, {SAMPLE_WIDTH-1{1'b0}}});
    return sample_t'(sum[SAMPLE_WIDTH-1:0]);
  endfunction

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      lfsr <= 16'hACE1;
    else if (enable && sample_valid)
      lfsr <= {lfsr[14:0], lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10]};
  end

  assign noise = sample_valid ? sample_t'($signed(lfsr[SAMPLE_WIDTH-1:0]) >>> 2) : sample_t'('0);

  always_comb begin
    echo_sum = sample_t'('0);
    if (enable && sample_valid) begin
      for (int t = 0; t < NUM_TARGETS; t++) begin
        if (tgt_enable[t]) begin
          automatic int delay = range_to_delay(tgt_range_m[t]);
          automatic int phase = int'(time_counter[7:0]) + int'(tgt_velocity_mps[t][15:8]);
          automatic logic echo_active = tx_pulse || (int'(time_counter[11:0]) == delay);
          automatic sample_t echo_amp;
          if (echo_active)
            echo_amp = sample_t'($signed(tgt_strength[t][STRENGTH_WIDTH-1:4]) * (phase[0] ? 16'sh1 : -16'sh1));
          else
            echo_amp = sample_t'('0);
          echo_sum = saturate_add(echo_sum, echo_amp);
        end
      end
    end
    scaled_echo = saturate_add(echo_sum, noise);
    rx_sample   = enable ? scaled_echo : sample_t'('0);
  end

endmodule

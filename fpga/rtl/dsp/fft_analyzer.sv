// Radix-2 DIT FFT analyzer (64-point) for Doppler / frequency bin power.
import radar_pkg::*;

module fft_analyzer #(
  parameter int N = FFT_SIZE
) (
  input  logic clk,
  input  logic rst_n,
  input  logic frame_valid,
  input  sample_t [N-1:0] frame_in,
  output logic fft_valid,
  output logic [15:0] dominant_bin,
  output logic [31:0] dominant_power
);

  localparam int STAGES = $clog2(N);

  logic [STAGES:0] stage;
  logic [STAGES-1:0] stride;
  sample_t work_re [N-1:0];
  sample_t work_im [N-1:0];
  logic busy;

  // Twiddle approximations for 64-pt (cos/sin quantized)
  function automatic sample_t twiddle_re(input int k, input int s);
    case ((k << (STAGES - s)) & 63)
      0:  return 16'sh4000;
      8:  return 16'sh2D41;
      16: return 16'sh0000;
      24: return -16'sh2D41;
      default: return 16'sh2000;
    endcase
  endfunction

  function automatic sample_t twiddle_im(input int k, input int s);
    case ((k << (STAGES - s)) & 63)
      0:  return 16'sh0000;
      8:  return -16'sh2D41;
      16: return -16'sh4000;
      24: return -16'sh2D41;
      default: return -16'sh1000;
    endcase
  endfunction

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      stage          <= '0;
      stride         <= '0;
      busy           <= 1'b0;
      fft_valid      <= 1'b0;
      dominant_bin   <= '0;
      dominant_power <= '0;
    end else begin
      fft_valid <= 1'b0;

      if (frame_valid && !busy) begin
        for (int i = 0; i < N; i++) begin
          work_re[i] <= frame_in[i];
          work_im[i] <= '0;
        end
        stage  <= '0;
        stride <= '0;
        busy   <= 1'b1;
      end else if (busy) begin
        automatic int half = 1 << stage;
        for (int i = 0; i < N/2; i++) begin
          automatic int idx = (i >> stage) << (stage + 1);
          automatic int j   = idx + (i & (half - 1));
          automatic int k   = idx + (i & (half - 1)) + half;
          automatic sample_t tr = twiddle_re(i, stage);
          automatic sample_t ti = twiddle_im(i, stage);
          automatic logic signed [31:0] t_re = ($signed(work_re[k]) * tr - $signed(work_im[k]) * ti) >>> 14;
          automatic logic signed [31:0] t_im = ($signed(work_re[k]) * ti + $signed(work_im[k]) * tr) >>> 14;
          automatic sample_t u_re = work_re[j];
          automatic sample_t u_im = work_im[j];
          work_re[j] <= u_re + sample_t'(t_re);
          work_im[j] <= u_im + sample_t'(t_im);
          work_re[k] <= u_re - sample_t'(t_re);
          work_im[k] <= u_im - sample_t'(t_im);
        end

        if (stage == STAGES - 1) begin
          logic [31:0] max_pwr;
          logic [15:0] max_bin;
          max_pwr = 0;
          max_bin = 0;
          for (int b = 0; b < N; b++) begin
            automatic logic [31:0] pwr = work_re[b] * work_re[b] + work_im[b] * work_im[b];
            if (pwr > max_pwr) begin
              max_pwr = pwr;
              max_bin = b[15:0];
            end
          end
          dominant_bin   <= max_bin;
          dominant_power <= max_pwr;
          fft_valid      <= 1'b1;
          busy           <= 1'b0;
        end else begin
          stage <= stage + 1'b1;
        end
      end
    end
  end

endmodule

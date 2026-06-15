// Top-level radar signal processing pipeline + comm egress.
import radar_pkg::*;

module radar_top #(
  parameter int NUM_TARGETS = MAX_TARGETS
) (
  input  logic clk,
  input  logic rst_n,
  input  logic enable,
  input  logic [NUM_TARGETS-1:0] tgt_enable,
  input  range_t    [NUM_TARGETS-1:0] tgt_range_m,
  input  velocity_t [NUM_TARGETS-1:0] tgt_velocity_mps,
  input  strength_t [NUM_TARGETS-1:0] tgt_strength,
  input  timestamp_t host_timestamp,
  output logic tx_serial,
  output logic comm_busy
);

  logic tx_pulse, sample_valid;
  logic [31:0] pri_counter, time_counter;
  sample_t rx_sample;

  logic corr_valid;
  logic [31:0] corr_peak;
  logic [15:0] corr_index;

  sample_t frame_buf [FFT_SIZE-1:0];
  logic [15:0] frame_cnt;
  logic frame_ready;
  logic fft_valid;
  logic [15:0] doppler_bin;
  logic [31:0] doppler_power;

  detection_t raw_det, tracked_det;

  logic pkt_valid, byte_valid, pkt_done;
  logic [7:0] tx_byte;
  logic uart_start, uart_busy;
  radar_packet_t pkt;

  pulse_generator u_pulse (
    .clk, .rst_n, .enable,
    .tx_pulse, .sample_valid, .pri_counter
  );

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      time_counter <= '0;
    else if (enable && sample_valid)
      time_counter <= time_counter + 1'b1;
  end

  echo_simulator #(
    .NUM_TARGETS(NUM_TARGETS)
  ) u_echo (
    .clk, .rst_n, .enable, .tx_pulse, .sample_valid, .time_counter,
    .tgt_enable, .tgt_range_m, .tgt_velocity_mps, .tgt_strength,
    .rx_sample
  );

  matched_filter u_mf (
    .clk, .rst_n, .sample_valid, .sample_in(rx_sample),
    .corr_valid, .corr_peak, .corr_index
  );

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      frame_cnt    <= '0;
      frame_ready  <= 1'b0;
    end else if (sample_valid) begin
      frame_buf[frame_cnt] <= rx_sample;
      if (frame_cnt == FFT_SIZE - 1) begin
        frame_cnt   <= '0;
        frame_ready <= 1'b1;
      end else begin
        frame_cnt   <= frame_cnt + 1'b1;
        frame_ready <= 1'b0;
      end
    end else begin
      frame_ready <= 1'b0;
    end
  end

  fft_analyzer u_fft (
    .clk, .rst_n,
    .frame_valid(frame_ready),
    .frame_in(frame_buf),
    .fft_valid, .dominant_bin(doppler_bin), .dominant_power(doppler_power)
  );

  target_detector u_det (
    .clk, .rst_n,
    .corr_valid, .corr_peak, .corr_index,
    .fft_valid, .doppler_bin, .doppler_power,
    .detection(raw_det)
  );

  track_assigner u_trk (
    .clk, .rst_n,
    .detection_in(raw_det),
    .detection_out(tracked_det)
  );

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pkt_valid <= 1'b0;
      pkt       <= '0;
    end else if (tracked_det.valid && !pkt_valid && !comm_busy) begin
      pkt_valid            <= 1'b1;
      pkt.magic            <= PKT_MAGIC;
      pkt.timestamp        <= host_timestamp;
      pkt.target_id        <= tracked_det.id;
      pkt.range_m          <= tracked_det.range_m;
      pkt.velocity_mps     <= tracked_det.radial_velocity_mps;
      pkt.strength         <= tracked_det.strength;
      pkt.crc16            <= '0;
    end else if (pkt_done) begin
      pkt_valid <= 1'b0;
    end
  end

  packet_encoder u_enc (
    .clk, .rst_n, .pkt_valid, .pkt_in(pkt),
    .tx_byte_valid(byte_valid), .tx_byte, .pkt_done
  );

  assign uart_start = byte_valid && !uart_busy;

  uart_tx u_uart (
    .clk, .rst_n,
    .tx_start(uart_start),
    .tx_data(tx_byte),
    .tx_busy(uart_busy),
    .tx_serial
  );

  assign comm_busy = pkt_valid || uart_busy || (byte_valid);

endmodule

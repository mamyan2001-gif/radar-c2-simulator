// Serializes radar_packet_t to byte stream for UART/Ethernet bridge.
import radar_pkg::*;

module packet_encoder (
  input  logic clk,
  input  logic rst_n,
  input  logic pkt_valid,
  input  radar_packet_t pkt_in,
  output logic tx_byte_valid,
  output logic [7:0] tx_byte,
  output logic pkt_done
);

  typedef enum logic [2:0] {
    IDLE,
    SEND,
    DONE
  } state_t;

  state_t state;
  logic [4:0] byte_idx;
  logic [7:0] payload [0:PKT_BYTES-1];
  logic [15:0] crc_calc;

  crc16_ccitt u_crc (
    .data     (tx_byte),
    .crc_init (byte_idx == 5'd0 && state == SEND),
    .crc_en   (tx_byte_valid && byte_idx < PKT_BYTES - 2),
    .crc_in   (crc_calc),
    .crc_out  (crc_calc)
  );

  function automatic void pack_payload(input radar_packet_t p);
    payload[0]  = p.magic[15:8];
    payload[1]  = p.magic[7:0];
    payload[2]  = p.timestamp[31:24];
    payload[3]  = p.timestamp[23:16];
    payload[4]  = p.timestamp[15:8];
    payload[5]  = p.timestamp[7:0];
    payload[6]  = p.target_id[15:8];
    payload[7]  = p.target_id[7:0];
    payload[8]  = p.range_m[31:24];
    payload[9]  = p.range_m[23:16];
    payload[10] = p.range_m[15:8];
    payload[11] = p.range_m[7:0];
    payload[12] = p.velocity_mps[31:24];
    payload[13] = p.velocity_mps[23:16];
    payload[14] = p.velocity_mps[15:8];
    payload[15] = p.velocity_mps[7:0];
    payload[16] = p.strength[15:8];
    payload[17] = p.strength[7:0];
    payload[18] = p.crc16[15:8];
    payload[19] = p.crc16[7:0];
  endfunction

  radar_packet_t staged_pkt;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state          <= IDLE;
      byte_idx       <= '0;
      tx_byte_valid  <= 1'b0;
      tx_byte        <= '0;
      pkt_done       <= 1'b0;
      crc_calc       <= 16'hFFFF;
    end else begin
      tx_byte_valid <= 1'b0;
      pkt_done      <= 1'b0;

      case (state)
        IDLE: begin
          if (pkt_valid) begin
            staged_pkt = pkt_in;
            staged_pkt.crc16 = '0;
            pack_payload(staged_pkt);
            byte_idx <= '0;
            state    <= SEND;
          end
        end

        SEND: begin
          tx_byte_valid <= 1'b1;
          if (byte_idx < PKT_BYTES - 2) begin
            tx_byte  <= payload[byte_idx];
            byte_idx <= byte_idx + 1'b1;
          end else if (byte_idx == PKT_BYTES - 2) begin
            tx_byte  <= crc_calc[15:8];
            byte_idx <= byte_idx + 1'b1;
          end else begin
            tx_byte  <= crc_calc[7:0];
            byte_idx <= '0;
            state    <= DONE;
          end
        end

        DONE: begin
          pkt_done <= 1'b1;
          state    <= IDLE;
        end
      endcase
    end
  end

endmodule

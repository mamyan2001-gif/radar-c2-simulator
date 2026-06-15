// 8N1 UART transmitter (115200 baud @ 100 MHz default).
module uart_tx #(
  parameter int CLK_HZ = 100_000_000,
  parameter int BAUD   = 115_200
) (
  input  logic clk,
  input  logic rst_n,
  input  logic tx_start,
  input  logic [7:0] tx_data,
  output logic tx_busy,
  output logic tx_serial
);

  localparam int BAUD_DIV = CLK_HZ / BAUD;
  localparam int CTR_W    = $clog2(BAUD_DIV);

  typedef enum logic [1:0] { IDLE, START, DATA, STOP } state_t;
  state_t state;
  logic [CTR_W-1:0] baud_cnt;
  logic [2:0] bit_idx;
  logic [7:0] shifter;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state     <= IDLE;
      baud_cnt  <= '0;
      bit_idx   <= '0;
      shifter   <= '0;
      tx_serial <= 1'b1;
    end else begin
      case (state)
        IDLE: begin
          tx_serial <= 1'b1;
          if (tx_start) begin
            shifter  <= tx_data;
            baud_cnt <= '0;
            bit_idx  <= '0;
            state    <= START;
          end
        end
        START: begin
          tx_serial <= 1'b0;
          if (baud_cnt == BAUD_DIV - 1) begin
            baud_cnt <= '0;
            state    <= DATA;
          end else begin
            baud_cnt <= baud_cnt + 1'b1;
          end
        end
        DATA: begin
          tx_serial <= shifter[0];
          if (baud_cnt == BAUD_DIV - 1) begin
            baud_cnt <= '0;
            shifter  <= {1'b0, shifter[7:1]};
            if (bit_idx == 3'd7)
              state <= STOP;
            else
              bit_idx <= bit_idx + 1'b1;
          end else begin
            baud_cnt <= baud_cnt + 1'b1;
          end
        end
        STOP: begin
          tx_serial <= 1'b1;
          if (baud_cnt == BAUD_DIV - 1) begin
            baud_cnt <= '0;
            state    <= IDLE;
          end else begin
            baud_cnt <= baud_cnt + 1'b1;
          end
        end
      endcase
    end
  end

  assign tx_busy = (state != IDLE);

endmodule

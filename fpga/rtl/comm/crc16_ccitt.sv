// CRC-16/CCITT for packet integrity (polynomial 0x1021).
module crc16_ccitt (
  input  logic [7:0] data,
  input  logic crc_init,
  input  logic crc_en,
  input  logic [15:0] crc_in,
  output logic [15:0] crc_out
);

  logic [15:0] crc_reg;

  always_comb begin
    if (crc_init)
      crc_reg = 16'hFFFF;
    else
      crc_reg = crc_in;

    if (crc_en) begin
      crc_reg = crc_reg ^ {8'h00, data};
      for (int i = 0; i < 8; i++) begin
        if (crc_reg[15])
          crc_reg = (crc_reg << 1) ^ 16'h1021;
        else
          crc_reg = crc_reg << 1;
      end
    end
    crc_out = crc_reg;
  end

endmodule

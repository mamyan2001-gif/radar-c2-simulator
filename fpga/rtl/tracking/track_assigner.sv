// Simple nearest-neighbor track ID assignment with range gate.
import radar_pkg::*;

module track_assigner #(
  parameter int NUM_TRACKS = MAX_TARGETS,
  parameter int RANGE_GATE_M = 500
) (
  input  logic clk,
  input  logic rst_n,
  input  detection_t detection_in,
  output detection_t detection_out
);

  range_t    track_range [NUM_TRACKS-1:0];
  target_id_t track_id   [NUM_TRACKS-1:0];
  logic      track_valid [NUM_TRACKS-1:0];
  target_id_t next_id;

  function automatic logic range_match(range_t a, range_t b);
    automatic logic [RANGE_WIDTH-1:0] diff;
    diff = (a > b) ? (a - b) : (b - a);
    return diff <= (RANGE_GATE_M << RANGE_FRAC);
  endfunction

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      detection_out <= '0;
      next_id       <= target_id_t'(1);
      for (int i = 0; i < NUM_TRACKS; i++) begin
        track_valid[i] <= 1'b0;
        track_range[i] <= '0;
        track_id[i]    <= '0;
      end
    end else if (detection_in.valid) begin
      detection_out <= detection_in;
      automatic logic assigned = 1'b0;

      for (int i = 0; i < NUM_TRACKS && !assigned; i++) begin
        if (track_valid[i] && range_match(track_range[i], detection_in.range_m)) begin
          detection_out.id <= track_id[i];
          track_range[i]   <= detection_in.range_m;
          assigned         = 1'b1;
        end
      end

      if (!assigned) begin
        for (int i = 0; i < NUM_TRACKS && !assigned; i++) begin
          if (!track_valid[i]) begin
            track_valid[i]       <= 1'b1;
            track_range[i]       <= detection_in.range_m;
            track_id[i]          <= next_id;
            detection_out.id     <= next_id;
            next_id              <= next_id + 1'b1;
            assigned             = 1'b1;
          end
        end
      end
    end else begin
      detection_out.valid <= 1'b0;
    end
  end

endmodule

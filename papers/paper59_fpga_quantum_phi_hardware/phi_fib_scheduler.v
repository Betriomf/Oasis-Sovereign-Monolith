// SPDX-License-Identifier: CERN-OHL-P-2.0
// OASIS SOVEREIGN MONOLITH — PAPER 59 SYNTHESIZABLE RTL (VERILOG-2005)
// Generador hardware de estados admisibles de Fibonacci (veto "11") + DDS fase áurea
module phi_fib_scheduler #(
    parameter integer N = 20
)(
    input  wire          clk,
    input  wire          rst_n,
    input  wire          enable,
    output reg  [N-1:0]  fib_state,
    output reg  [31:0]   dds_phase_acc,
    output reg  [31:0]   cycle_count,
    output wire          adjacency_valid
);
    // Palabra DDS 32-bit para paso irracional pi/phi (medio giro: 2^31 / phi = 0x4F1BBCDD; giro completo 2*pi/phi: 0x9E3779B9)
    localparam [31:0] GOLDEN_HALF_TURN_WORD = 32'h4F1BBCDD;

    assign adjacency_valid = ((fib_state & (fib_state << 1)) == {N{1'b0}});

    // Propagación combinacional completa en 1 ciclo de reloj para saltar cualquier pareja "11"
    function [N-1:0] next_fib_valid;
        input [N-1:0] cur;
        reg   [N-1:0] cand;
        integer pass, i;
        begin
            cand = cur + {{(N-1){1'b0}}, 1'b1};
            for (pass = 0; pass < N; pass = pass + 1) begin
                for (i = N - 2; i >= 0; i = i - 1) begin
                    if (cand[i] && cand[i+1]) begin
                        cand = cand + ({{(N-1){1'b0}}, 1'b1} << i);
                        if (i > 0)
                            cand = cand & (~(({N{1'b1}}) >> (N - i)));
                    end
                end
            end
            next_fib_valid = cand;
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            fib_state     <= {N{1'b0}};
            dds_phase_acc <= 32'd0;
            cycle_count   <= 32'd0;
        end else if (enable) begin
            fib_state     <= next_fib_valid(fib_state);
            dds_phase_acc <= dds_phase_acc + GOLDEN_HALF_TURN_WORD;
            cycle_count   <= cycle_count + 32'd1;
        end
    end
endmodule

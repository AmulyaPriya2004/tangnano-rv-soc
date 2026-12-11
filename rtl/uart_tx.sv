// 8N1 UART transmitter. DIV = clock cycles per bit (27 MHz / 115200 ~= 234).
module uart_tx #(
    parameter integer DIV = 234
)(
    input  wire       clk,
    input  wire [7:0] data,
    input  wire       valid,   // pulse for one cycle to start a byte (ignored while busy)
    output reg        busy = 1'b0,
    output reg        txd  = 1'b1
);
    localparam integer  LAST_I = DIV - 1;
    localparam [15:0]   LAST   = LAST_I[15:0];  // last count of a bit period

    reg [15:0] cnt  = 16'd0;
    reg [3:0]  bitn = 4'd0;
    reg [9:0]  sh   = 10'h3FF;

    always @(posedge clk) begin
        if (!busy) begin
            txd <= 1'b1;
            if (valid) begin
                sh   <= {1'b1, data, 1'b0};  // stop, data (LSB first), start
                busy <= 1'b1;
                cnt  <= 16'd0;
                bitn <= 4'd0;
            end
        end else begin
            if (cnt == LAST) begin
                cnt  <= 16'd0;
                txd  <= sh[0];
                sh   <= {1'b1, sh[9:1]};
                bitn <= bitn + 4'd1;
                if (bitn == 4'd9) busy <= 1'b0;
            end else begin
                cnt <= cnt + 16'd1;
            end
        end
    end
endmodule

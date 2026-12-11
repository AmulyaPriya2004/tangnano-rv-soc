// UART receiver, 8N1, LSB first. DIV = clock cycles per bit.
// Every bit is sampled in its middle. valid is high for one clock when a
// byte with a correct stop bit has arrived; a byte without a stop bit is dropped.
module uart_rx #(
    parameter integer DIV = 234
)(
    input  wire       clk,
    input  wire       rxd,
    output reg  [7:0] data  = 8'd0,
    output reg        valid = 1'b0
);
    localparam integer LAST_I = DIV - 1;
    localparam integer HALF_I = DIV / 2 - 1;
    localparam [15:0]  LAST   = LAST_I[15:0];
    localparam [15:0]  HALF   = HALF_I[15:0];

    // rxd comes from outside the clock domain: two flip-flops first
    reg [1:0] sync = 2'b11;
    always @(posedge clk) sync <= {sync[0], rxd};
    wire rx = sync[1];

    reg        busy = 1'b0;
    reg [15:0] cnt  = 16'd0;
    reg [3:0]  bitn = 4'd0;   // 0 = start bit, 1-8 = data bits, 9 = stop bit
    reg [7:0]  sh   = 8'd0;

    always @(posedge clk) begin
        valid <= 1'b0;
        if (!busy) begin
            if (!rx) begin              // falling edge: start bit
                busy <= 1'b1;
                cnt  <= HALF;           // go to the middle of the start bit
                bitn <= 4'd0;
            end
        end else if (cnt != 16'd0) begin
            cnt <= cnt - 16'd1;
        end else begin
            cnt <= LAST;
            if (bitn == 4'd0) begin
                if (rx) busy <= 1'b0;   // high again: only a glitch
                else    bitn <= 4'd1;
            end else if (bitn != 4'd9) begin
                sh   <= {rx, sh[7:1]};
                bitn <= bitn + 4'd1;
            end else begin
                busy <= 1'b0;
                if (rx) begin
                    data  <= sh;
                    valid <= 1'b1;
                end
            end
        end
    end
endmodule

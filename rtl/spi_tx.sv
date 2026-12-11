// SPI transmitter, mode 0 (SCLK idles low, data sampled on the rising edge),
// MSB first, write only. DIV = clock cycles per SCLK half period:
// 27 MHz / (2 * DIV) = 6.75 MHz with DIV = 2.
module spi_tx #(
    parameter integer DIV = 2
)(
    input  wire       clk,
    input  wire [7:0] data,
    input  wire       valid,   // pulse for one cycle to send a byte (ignored while busy)
    output reg        busy = 1'b0,
    output reg        sclk = 1'b0,
    output wire       mosi
);
    localparam integer  LAST_I = DIV - 1;
    localparam [7:0]    LAST   = LAST_I[7:0];   // last count of a half period

    reg [7:0] cnt  = 8'd0;
    reg [2:0] bitn = 3'd0;
    reg [7:0] sh   = 8'd0;                  // bit 7 is on mosi

    assign mosi = sh[7];

    always @(posedge clk) begin
        if (!busy) begin
            sclk <= 1'b0;
            if (valid) begin
                sh   <= data;
                busy <= 1'b1;
                cnt  <= 8'd0;
                bitn <= 3'd0;
            end
        end else if (cnt != LAST) begin
            cnt <= cnt + 8'd1;
        end else begin
            cnt <= 8'd0;
            if (!sclk) begin
                sclk <= 1'b1;                    // the screen samples mosi here
            end else begin
                sclk <= 1'b0;
                if (bitn == 3'd7) begin
                    busy <= 1'b0;
                end else begin
                    bitn <= bitn + 3'd1;
                    sh   <= {sh[6:0], 1'b0};
                end
            end
        end
    end
endmodule

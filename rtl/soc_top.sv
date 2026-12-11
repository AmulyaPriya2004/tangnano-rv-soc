// Tang Nano 20K SoC: riscv_core (5-stage RV32I) + 8 KB RAM + UART TX + LEDs.
// Memory map is in README.md.
//
// The core uses a req/ready handshake on both memory ports and wants read
// data in the cycle where ready is high. Block RAM reads take one clock, so
// every access here gets one wait state:
//   1st cycle of req: ready = 0, RAM output is registered
//   2nd cycle of req: ready = 1, rdata is valid, writes happen at this edge
module soc_top #(
    parameter integer MEM_WORDS = 2048,          // 8 KB, same as firmware/link.ld
    parameter         INIT_FILE = "firmware.hex"
)(
    input  wire       clk27,                     // 27 MHz board clock
    output wire [5:0] led_n,                     // LEDs, active low [verify polarity]
    output wire       uart_tx                    // to the BL616 USB-UART [verify pin]
);
    // power-on reset, 16 cycles
    reg [4:0] rst_cnt = 5'd0;
    always @(posedge clk27) if (!rst_cnt[4]) rst_cnt <= rst_cnt + 5'd1;
    wire rst = ~rst_cnt[4];

    wire        imem_req, imem_ready;
    wire [31:0] imem_rdata;
    wire        dmem_req, dmem_we, dmem_ready;
    wire [3:0]  dmem_be;
    wire [31:0] dmem_wdata, dmem_rdata;
    /* verilator lint_off UNUSEDSIGNAL */
    wire [31:0] imem_addr, dmem_addr;            // only the decoded bits are used
    wire        retire;                          // performance counter pulse, not used here
    /* verilator lint_on UNUSEDSIGNAL */

    riscv_core #(.RESET_PC(32'h0000_0000)) u_core (
        .clk       (clk27),
        .rst       (rst),
        .imem_req  (imem_req),
        .imem_addr (imem_addr),
        .imem_rdata(imem_rdata),
        .imem_ready(imem_ready),
        .dmem_req  (dmem_req),
        .dmem_we   (dmem_we),
        .dmem_be   (dmem_be),
        .dmem_addr (dmem_addr),
        .dmem_wdata(dmem_wdata),
        .dmem_rdata(dmem_rdata),
        .dmem_ready(dmem_ready),
        .retire    (retire)
    );

    // one wait state on each port
    reg i_wait = 1'b0;
    reg d_wait = 1'b0;
    always @(posedge clk27) begin
        i_wait <= !rst && imem_req && !imem_ready;
        d_wait <= !rst && dmem_req && !dmem_ready;
    end
    assign imem_ready = imem_req && i_wait;
    assign dmem_ready = dmem_req && d_wait;

    wire sel_ram  = (dmem_addr[31:28] == 4'h0);
    wire sel_uart = (dmem_addr[31:28] == 4'h1);
    wire sel_gpio = (dmem_addr[31:28] == 4'h2);
    wire wr       = dmem_ready && dmem_we;       // exactly one pulse per store

    // RAM: port A fetches instructions, port B is the data port
    localparam integer AW = $clog2(MEM_WORDS);
    reg [31:0] mem [0:MEM_WORDS-1];
    initial $readmemh(INIT_FILE, mem);

    wire [AW-1:0] iword = imem_addr[AW+1:2];
    wire [AW-1:0] dword = dmem_addr[AW+1:2];

    reg [31:0] imem_q = 32'd0;
    always @(posedge clk27)
        imem_q <= mem[iword];
    assign imem_rdata = imem_q;

    reg [31:0] ram_q = 32'd0;
    always @(posedge clk27) begin
        ram_q <= mem[dword];
        if (wr && sel_ram) begin
            if (dmem_be[0]) mem[dword][7:0]   <= dmem_wdata[7:0];
            if (dmem_be[1]) mem[dword][15:8]  <= dmem_wdata[15:8];
            if (dmem_be[2]) mem[dword][23:16] <= dmem_wdata[23:16];
            if (dmem_be[3]) mem[dword][31:24] <= dmem_wdata[31:24];
        end
    end

    // GPIO and UART (for sb the core copies the byte to all lanes,
    // so wdata[7:0] is fine for sb/sh/sw)
    reg  [5:0] led_q = 6'd0;
    wire       uart_busy;
    wire       uart_go = wr && sel_uart && (dmem_addr[3:2] == 2'b00);

    always @(posedge clk27)
        if (wr && sel_gpio && (dmem_addr[3:2] == 2'b00))
            led_q <= dmem_wdata[5:0];

    uart_tx #(.DIV(234)) u_uart (                // keep equal to DIV in sim/test_soc.py
        .clk  (clk27),
        .data (dmem_wdata[7:0]),
        .valid(uart_go),
        .busy (uart_busy),
        .txd  (uart_tx)
    );

    // data read mux, registered in the first cycle like the RAM
    reg        rd_ram   = 1'b1;
    reg [31:0] periph_q = 32'd0;
    always @(posedge clk27) begin
        rd_ram   <= sel_ram;
        periph_q <= sel_uart ? {31'd0, uart_busy} : {26'd0, led_q};
    end
    assign dmem_rdata = rd_ram ? ram_q : periph_q;

    assign led_n = ~led_q;
endmodule

// Tang Nano 20K SoC: riscv_core (5-stage RV32I) + 8 KB RAM + 1 KB boot ROM
// + UART + LEDs + SPI port for a 160x128 ST7735S screen + millisecond timer.
// Memory map is in README.md.
//
// The core starts in the boot ROM (boot/boot.S). After power-up it jumps
// straight to the program in RAM. When the PC sends BOOT_MAGIC over the UART,
// the core is reset with boot_req set, and the boot ROM loads a new program
// into RAM over the UART instead (host/load.py).
//
// The core uses a req/ready handshake on both memory ports and wants read
// data in the cycle where ready is high. Block RAM reads take one clock, so
// every access here gets one wait state:
//   1st cycle of req: ready = 0, RAM output is registered
//   2nd cycle of req: ready = 1, rdata is valid, writes happen at this edge
module soc_top #(
    parameter integer MEM_WORDS = 2048,          // 8 KB, same as firmware/link.ld
    parameter         INIT_FILE = "firmware.hex",
    parameter         BOOT_FILE = "boot.hex",    // boot ROM, 256 words
    parameter integer MS_DIV    = 27000          // clocks per timer tick: 1 ms at 27 MHz
)(
    input  wire       clk27,                     // 27 MHz board clock
    output wire [1:0] led_n,                     // LEDs, active low [verify pins and polarity]
    output wire       uart_tx,                   // to the BL616 USB-UART
    input  wire       uart_rx,                   // from the BL616 USB-UART
    output wire       lcd_sclk,                  // screen SPI clock
    output wire       lcd_mosi,                  // screen SPI data (SDA)
    output wire       lcd_cs_n,                  // screen chip select, active low
    output wire       lcd_dc,                    // screen RS: 0 = command, 1 = data
    output wire       lcd_rst_n,                 // screen reset, active low
    output wire       lcd_bl                     // screen backlight, 1 = on
);
    // Reset, 16 cycles: after configuration, and again when the boot magic
    // arrives on the UART. boot_req tells the boot ROM which one it was. The
    // magic is ignored while boot_req is set, so the program being loaded may
    // contain those bytes.
    localparam [31:0] BOOT_MAGIC = 32'hB00710AD;  // bytes B0 07 10 AD, in this order

    wire       rx_valid;
    wire [7:0] rx_data;
    reg [23:0] rx_last  = 24'd0;                 // the three bytes before rx_data
    reg        boot_req = 1'b0;
    wire       boot_magic = rx_valid && !boot_req && ({rx_last, rx_data} == BOOT_MAGIC);

    reg [4:0] rst_cnt = 5'd0;
    always @(posedge clk27) begin
        if (rx_valid)
            rx_last <= {rx_last[15:0], rx_data};
        if (boot_magic)
            rst_cnt <= 5'd0;
        else if (!rst_cnt[4])
            rst_cnt <= rst_cnt + 5'd1;
    end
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

    riscv_core #(.RESET_PC(32'h5000_0000)) u_core (     // start in the boot ROM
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

    wire       sel_ram  = (dmem_addr[31:28] == 4'h0);
    wire       sel_uart = (dmem_addr[31:28] == 4'h1);
    wire       sel_gpio = (dmem_addr[31:28] == 4'h2);
    wire       sel_lcd  = (dmem_addr[31:28] == 4'h3);
    wire       sel_tmr  = (dmem_addr[31:28] == 4'h4);
    wire       fetch_rom = (imem_addr[31:28] == 4'h5);  // boot ROM: instruction fetch only
    wire [1:0] reg_sel  = dmem_addr[3:2];         // register inside a peripheral
    wire       wr       = dmem_ready && dmem_we;  // exactly one pulse per store

    // RAM: port A fetches instructions, port B is the data port
    localparam integer AW = $clog2(MEM_WORDS);
    reg [31:0] mem [0:MEM_WORDS-1];
    initial $readmemh(INIT_FILE, mem);

    wire [AW-1:0] iword = imem_addr[AW+1:2];
    wire [AW-1:0] dword = dmem_addr[AW+1:2];

    reg [31:0] imem_q = 32'd0;
    always @(posedge clk27)
        imem_q <= mem[iword];

    // boot ROM on the fetch port, selected with the registered address like the RAM data.
    // Built from logic, not block RAM: as a block RAM ROM nextpnr reported hold
    // violations on its address pins.
    (* rom_style = "logic" *)
    reg [31:0] rom [0:255];
    initial $readmemh(BOOT_FILE, rom);

    reg [31:0] rom_q = 32'd0;
    reg        i_rom = 1'b0;
    always @(posedge clk27) begin
        rom_q <= rom[imem_addr[9:2]];
        i_rom <= fetch_rom;
    end
    assign imem_rdata = i_rom ? rom_q : imem_q;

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
    wire       uart_go = wr && sel_uart && (reg_sel == 2'd0);

    always @(posedge clk27)
        if (wr && sel_gpio && (reg_sel == 2'd0))
            led_q <= dmem_wdata[5:0];

    uart_tx #(.DIV(234)) u_uart (                // keep equal to DIV in sim/test_soc.py
        .clk  (clk27),
        .data (dmem_wdata[7:0]),
        .valid(uart_go),
        .busy (uart_busy),
        .txd  (uart_tx)
    );

    // UART receive: +4 bit 1 = byte waiting, +8 = the byte (reading it clears
    // bit 1), +12 = boot_req (any write clears it). No FIFO: a byte that is not
    // read before the next one arrives is lost.
    uart_rx #(.DIV(234)) u_uart_rx (             // same baud rate as uart_tx
        .clk  (clk27),
        .rxd  (uart_rx),
        .data (rx_data),
        .valid(rx_valid)
    );

    reg [7:0] rx_byte = 8'd0;
    reg       rx_full = 1'b0;
    wire      rx_take = dmem_ready && !dmem_we && sel_uart && (reg_sel == 2'd2);

    always @(posedge clk27) begin
        if (rst)
            rx_full <= 1'b0;
        else if (rx_valid) begin
            rx_byte <= rx_data;
            rx_full <= 1'b1;
        end else if (rx_take)
            rx_full <= 1'b0;

        if (boot_magic)
            boot_req <= 1'b1;
        else if (wr && sel_uart && (reg_sel == 2'd3))
            boot_req <= 1'b0;
    end

    // Screen: SPI data at +0, status at +4, control at +8.
    // Control bits: 0 = select (CS low), 1 = data (RS high), 2 = hold in reset, 3 = backlight.
    // After configuration the screen is held in reset until the firmware releases it.
    reg  [3:0] lcd_ctrl = 4'b0100;
    wire       spi_busy;
    wire       spi_go = wr && sel_lcd && (reg_sel == 2'd0);

    always @(posedge clk27)
        if (rst)
            lcd_ctrl <= 4'b0100;
        else if (wr && sel_lcd && (reg_sel == 2'd2))
            lcd_ctrl <= dmem_wdata[3:0];

    spi_tx #(.DIV(2)) u_spi (                    // 6.75 MHz SCLK
        .clk  (clk27),
        .data (dmem_wdata[7:0]),
        .valid(spi_go),
        .busy (spi_busy),
        .sclk (lcd_sclk),
        .mosi (lcd_mosi)
    );

    assign lcd_cs_n  = ~lcd_ctrl[0];
    assign lcd_dc    =  lcd_ctrl[1];
    assign lcd_rst_n = ~lcd_ctrl[2];
    assign lcd_bl    =  lcd_ctrl[3];

    // Timer: milliseconds since reset (MS_DIV clocks per tick)
    localparam integer MS_LAST_I = MS_DIV - 1;
    localparam [15:0]  MS_LAST   = MS_LAST_I[15:0];
    reg [15:0] ms_pre = 16'd0;
    reg [31:0] ms_cnt = 32'd0;
    always @(posedge clk27) begin
        if (rst) begin
            ms_pre <= 16'd0;
            ms_cnt <= 32'd0;
        end else if (ms_pre == MS_LAST) begin
            ms_pre <= 16'd0;
            ms_cnt <= ms_cnt + 32'd1;
        end else begin
            ms_pre <= ms_pre + 16'd1;
        end
    end

    // data read mux, registered in the first cycle like the RAM
    reg        rd_ram   = 1'b1;
    reg [31:0] periph_q = 32'd0;
    always @(posedge clk27) begin
        rd_ram <= sel_ram;
        if (sel_uart)
            case (reg_sel)
                2'd2:    periph_q <= {24'd0, rx_byte};
                2'd3:    periph_q <= {31'd0, boot_req};
                default: periph_q <= {30'd0, rx_full, uart_busy};
            endcase
        else if (sel_gpio)
            periph_q <= {26'd0, led_q};
        else if (sel_lcd)
            periph_q <= (reg_sel == 2'd2) ? {28'd0, lcd_ctrl} : {31'd0, spi_busy};
        else if (sel_tmr)
            periph_q <= ms_cnt;
        else
            periph_q <= 32'd0;
    end
    assign dmem_rdata = rd_ram ? ram_q : periph_q;

    assign led_n = ~led_q[1:0];
endmodule

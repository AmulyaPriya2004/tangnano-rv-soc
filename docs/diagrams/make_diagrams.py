#!/usr/bin/env python3
# Draws the diagrams of the documentation into docs/images/*.svg
#
#   python3 docs/diagrams/make_diagrams.py     (or: make diagrams)
#
# svg.py is the same small helper as in riscv-5stage-pipeline.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from svg import Drawing, DATA, CONTROL, BRANCH, WRITEBK, MEM_FILL, MEM_LINE, STAGE

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")

CORE_FILL, CORE_LINE = "#dbeafb", "#2f7fd1"
PER_FILL, PER_LINE = "#fff4c7", "#d9a400"
EXT_FILL, EXT_LINE = "#ececec", "#8d8d8d"
GLUE_FILL, GLUE_LINE = "#ffe3bf", "#e07000"


# ======================================================================
# 1. SoC overview
# ======================================================================

def soc_overview():
    d = Drawing(1100, 640)
    d.text(550, 28, "Tang Nano 20K SoC (soc_top)", 20, weight="bold")

    # board and FPGA
    d.rect(20, 50, 1060, 570, "#fafafa", "#9e9e9e", 1.5, rx=12, dash="8,5")
    d.text(40, 70, "Tang Nano 20K board", 14, anchor="start", weight="bold", color="#616161")
    d.rect(45, 90, 790, 500, "#ffffff", "#37474f", 2, rx=10)
    d.text(65, 110, "GW2AR-18 FPGA: soc_top", 14, anchor="start", weight="bold")

    # core
    d.rect(70, 140, 220, 250, CORE_FILL, CORE_LINE, 2, rx=8)
    d.text(180, 162, "riscv_core", 16, weight="bold", color=CORE_LINE)
    for i, n in enumerate(["IF", "ID", "EX", "MEM", "WB"]):
        fill, line = STAGE[n]
        d.rect(84 + i * 40, 182, 36, 140, fill, line, 1.3, rx=4)
        d.text(84 + i * 40 + 18, 252, n, 11, weight="bold", color=line)
    d.text(180, 345, "5-stage RV32I", 12, color="#555555")
    d.text(180, 365, "(riscv-5stage-pipeline)", 11, color="#555555")

    # wait-state logic
    d.box(330, 150, 120, 70, "1 wait state", GLUE_FILL, GLUE_LINE, size=13, sub="imem port")
    d.box(330, 300, 120, 70, "1 wait state", GLUE_FILL, GLUE_LINE, size=13, sub="dmem port")

    # boot ROM, on the fetch port only
    d.box(330, 232, 120, 52, "1 KB boot ROM", MEM_FILL, MEM_LINE, size=12, sub="0x5000_0000")
    d.line([(390, 220), (390, 232)], MEM_LINE, 2.2)

    # RAM
    d.box(500, 130, 150, 110, "8 KB RAM", MEM_FILL, MEM_LINE, size=15,
          sub="dual-port block RAM\nport A: fetch\nport B: data")

    # decode and peripherals
    d.box(500, 265, 110, 245, "address\ndecode", "#ffffff", DATA, size=13)
    d.box(670, 265, 140, 50, "UART TX / RX", PER_FILL, PER_LINE, size=14, sub="0x1000_0000")
    d.box(670, 330, 140, 50, "GPIO", PER_FILL, PER_LINE, size=14, sub="0x2000_0000")
    d.box(670, 395, 140, 50, "SPI screen port", PER_FILL, PER_LINE, size=13, sub="0x3000_0000")
    d.box(670, 460, 140, 50, "ms timer", PER_FILL, PER_LINE, size=14, sub="0x4000_0000")
    d.box(330, 500, 160, 60, "reset", "#ffffff", DATA, size=13, sub="power-up or boot magic")

    # wires: core <-> wait state
    d.line([(290, 175), (330, 175)], CORE_LINE, 2.2)
    d.line([(330, 200), (290, 200)], CORE_LINE, 2.2)
    d.line([(290, 325), (330, 325)], CORE_LINE, 2.2)
    d.line([(330, 350), (290, 350)], CORE_LINE, 2.2)
    d.text(310, 131, "req / ready", 10, color="#444444")

    # wait state -> RAM / decode
    d.line([(450, 185), (500, 185)], MEM_LINE, 2.2)
    d.line([(450, 335), (500, 335)], DATA, 2.2)
    d.line([(555, 265), (555, 240)], MEM_LINE, 2.2)
    d.text(573, 253, "RAM", 10, anchor="start", color=MEM_LINE)
    for y in (290, 355, 420, 485):
        d.line([(610, y), (670, y)], PER_LINE, 2.2)

    # reset
    d.line([(330, 530), (180, 530), (180, 390)], CONTROL, 1.8)
    d.text(255, 520, "rst", 11, color=CONTROL)

    # outside the FPGA
    d.box(880, 110, 170, 60, "27 MHz oscillator", EXT_FILL, EXT_LINE, size=13, sub="pin 4")
    d.line([(880, 140), (835, 140)], DATA, 2)
    d.text(858, 128, "clk27", 10, color="#444444")
    d.box(880, 215, 170, 85, "BL616", EXT_FILL, EXT_LINE, size=14, sub="USB-serial bridge\ntx: pin 69, rx: pin 70")
    d.line([(810, 290), (845, 290), (845, 257), (880, 257)], PER_LINE, 2.2)
    d.box(880, 325, 170, 60, "2 LEDs", EXT_FILL, EXT_LINE, size=14, sub="active low, pins 15-16")
    d.line([(810, 355), (880, 355)], PER_LINE, 2.2)
    d.box(880, 400, 170, 95, "160x128 screen", EXT_FILL, EXT_LINE, size=14,
          sub="ST7735S, SPI 6.75 MHz\npins 17-20, 30, 31")
    d.line([(810, 420), (880, 440)], PER_LINE, 2.2)
    d.line([(1050, 280), (1066, 280), (1066, 600), (1055, 600)], DATA, 1.8)
    d.text(1048, 600, "USB-C to PC: programming + serial port", 11, anchor="end", color="#555555")

    d.save(os.path.join(OUT, "soc_overview.svg"))


# ======================================================================
# 2. One wait state on the memory ports
# ======================================================================

def wait_state():
    cw = 100
    x0 = 150
    n = 6
    d = Drawing(x0 + n * cw + 40, 500)
    d.text((x0 + n * cw) / 2 + 60, 26, "Memory access with one wait state (soc_top)", 17,
           weight="bold")

    kinds = ["wait", "done", "wait", "done", "", ""]
    for c in range(n):
        x = x0 + c * cw
        if kinds[c]:
            fill = "#ede4f7" if kinds[c] == "wait" else "#dff3d6"
            d.rect(x, 55, cw, 360, fill, fill, 0, rx=0)
            d.text(x + cw / 2, 430, kinds[c], 12, weight="bold",
                   color=MEM_LINE if kinds[c] == "wait" else BRANCH)
        d.text(x + cw / 2, 48, str(c + 1), 12, color="#555555", weight="bold")
    d.text(x0 - 10, 48, "cycle", 12, anchor="end", color="#555555")
    for c in range(n + 1):
        d.line([(x0 + c * cw, 55), (x0 + c * cw, 415)], "#cfcfcf", 1, dash="3,4", arrow=False)

    def name(y, s):
        d.text(x0 - 15, y, s, 13, anchor="end", weight="bold")

    def bit(y, values, color=DATA):
        hi, lo = y - 14, y + 14
        pts = []
        for c, v in enumerate(values):
            lvl = hi if v else lo
            pts += [(x0 + c * cw, lvl), (x0 + (c + 1) * cw, lvl)]
        d.line(pts, color, 2, arrow=False)

    def bus(y, values, color=DATA):
        c = 0
        while c < len(values):
            v = values[c]
            k = c
            while k + 1 < len(values) and values[k + 1] == v:
                k += 1
            xa, xb = x0 + c * cw, x0 + (k + 1) * cw
            if v is None:
                d.line([(xa, y), (xb, y)], "#9e9e9e", 1.5, arrow=False)
            else:
                d.polygon([(xa + 5, y - 13), (xb - 5, y - 13), (xb, y), (xb - 5, y + 13),
                           (xa + 5, y + 13), (xa, y)], "#ffffff", color, 1.6)
                d.text((xa + xb) / 2, y, v, 12, weight="bold")
            c = k + 1

    name(80, "clk27")
    pts = []
    for c in range(n):
        x = x0 + c * cw
        pts += [(x, 94), (x, 66), (x + cw / 2, 66), (x + cw / 2, 94), (x + cw, 94)]
    d.line(pts, DATA, 1.8, arrow=False)

    name(130, "dmem_req");   bit(130, [1, 1, 1, 1, 0, 0])
    name(175, "dmem_we");    bit(175, [0, 0, 1, 1, 0, 0])
    name(220, "dmem_addr");  bus(220, ["A0", "A0", "A1", "A1", None, None])
    name(265, "d_wait");     bit(265, [0, 1, 0, 1, 0, 0], CONTROL)
    name(310, "dmem_ready"); bit(310, [0, 1, 0, 1, 0, 0], BRANCH)
    name(355, "ram_q");      bus(355, [None, "mem[A0]", None, None, None, None], MEM_LINE)
    name(400, "write");      bit(400, [0, 0, 0, 1, 0, 0], WRITEBK)

    d.text(40, 460, "Load (cycles 1-2): the RAM read is registered at the end of cycle 1; in cycle 2 "
           "ready = 1 and the core takes ram_q.", 12, anchor="start", color="#444444")
    d.text(40, 480, "Store (cycles 3-4): the write happens at the clock edge that ends the ready cycle, "
           "exactly once. The instruction port works the same way.", 12, anchor="start",
           color="#444444")
    d.save(os.path.join(OUT, "wait_state.svg"))


# ======================================================================
# 3. Development flow
# ======================================================================

def flow():
    d = Drawing(1100, 430)
    d.text(550, 28, "From C to the board: one firmware, two checks", 20, weight="bold")

    d.box(30, 160, 150, 80, "firmware/", "#ffffff", DATA, size=15, sub="main.c, start.S\nlink.ld")
    d.box(230, 160, 150, 80, "firmware.hex", MEM_FILL, MEM_LINE, size=14, sub="make firmware")
    d.line([(180, 200), (230, 200)], DATA, 2)

    # simulation path
    d.rect(430, 60, 380, 110, "#f1f8ec", STAGE["IF"][1], 1.5, rx=10)
    d.text(620, 80, "simulation (make sim)", 14, weight="bold", color=STAGE["IF"][1])
    d.box(450, 95, 150, 60, "Icarus Verilog", "#ffffff", DATA, size=13, sub="soc_top + core")
    d.box(640, 95, 150, 60, "cocotb test", "#ffffff", DATA, size=13, sub="decodes UART + SPI")
    d.line([(600, 125), (640, 125)], DATA, 2)

    # hardware path
    d.rect(430, 230, 640, 130, "#eef4fc", CORE_LINE, 1.5, rx=10)
    d.text(750, 250, "hardware (make bitstream, make program, make check)", 14, weight="bold",
           color=CORE_LINE)
    d.box(450, 270, 120, 70, "Yosys", "#ffffff", DATA, size=13, sub="synth_gowin")
    d.box(600, 270, 130, 70, "nextpnr", "#ffffff", DATA, size=13, sub="place + route")
    d.box(760, 270, 120, 70, "gowin_pack", "#ffffff", DATA, size=13, sub="soc_top.fs")
    d.box(910, 270, 140, 70, "Tang Nano 20K", EXT_FILL, EXT_LINE, size=13, sub="check_uart.py")
    d.line([(570, 305), (600, 305)], DATA, 2)
    d.line([(730, 305), (760, 305)], DATA, 2)
    d.line([(880, 305), (910, 305)], DATA, 2)

    d.line([(380, 190), (405, 190), (405, 125), (450, 125)], DATA, 2)
    d.line([(380, 210), (405, 210), (405, 305), (450, 305)], DATA, 2)

    # shared expected output
    d.box(860, 80, 190, 70, "host/expect.py", GLUE_FILL, GLUE_LINE, size=14,
          sub="BOOT OK, CNT 0-7, DONE")
    d.line([(860, 115), (790, 125)], GLUE_LINE, 1.8, dash="5,4")
    d.line([(955, 150), (980, 270)], GLUE_LINE, 1.8, dash="5,4")
    d.text(550, 400, "Both paths run the same firmware.hex and compare the UART text with the same "
           "expected lines.", 12, color="#555555")
    d.save(os.path.join(OUT, "flow.svg"))


def main():
    os.makedirs(OUT, exist_ok=True)
    soc_overview()
    wait_state()
    flow()
    print("wrote", ", ".join(sorted(f for f in os.listdir(OUT) if f.endswith(".svg"))))


if __name__ == "__main__":
    main()

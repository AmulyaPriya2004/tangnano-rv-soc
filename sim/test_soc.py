import inspect
import os
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, First, RisingEdge, Timer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "host"))
sys.path.insert(0, HERE)
from expect import EXPECTED, check  # noqa: E402
import st7735_model as lcd  # noqa: E402

CLK_NS = 37                # ~27 MHz
DIV = 234                  # must match DIV in rtl/soc_top.sv
MS_DIV = 27                # timer tick in simulation, set in sim/Makefile (27000 on the board)
IDLE_LIMIT = 5_000_000     # cycles without a start bit before we call it a hang (the screen
                           # is cleared before the first character: about 1.5 M cycles)

# What the screen must show at the end: (text, x, y, color), 2x font
SCREEN = [
    ("BOOT OK", 8, 8, lcd.GREEN),
    ("CNT 7", 8, 56, lcd.WHITE),
    ("DONE", 8, 104, lcd.GREEN),
]


def _unit_arg(cls):
    # cocotb 2.x renamed units= to unit=
    return "unit" if "unit" in inspect.signature(cls.__init__).parameters else "units"


def clock(sig, period_ns):
    return Clock(sig, period_ns, **{_unit_arg(Clock): "ns"})


def cycles(n):
    return Timer(n * CLK_NS, **{_unit_arg(Timer): "ns"})


async def read_byte(dut, text=""):
    """Receive one 8N1 byte on uart_tx, sampling in the middle of each bit.
    text is what was received so far, only for the error message."""
    timeout = cycles(IDLE_LIMIT)
    if await First(FallingEdge(dut.uart_tx), timeout) is timeout:
        assert False, f"no start bit, core or firmware is stuck (received so far: {text!r})"

    await cycles(DIV // 2)
    assert int(dut.uart_tx.value) == 0, "start bit too short"

    val = 0
    for i in range(8):
        await cycles(DIV)
        val |= int(dut.uart_tx.value) << i

    await cycles(DIV)
    assert int(dut.uart_tx.value) == 1, "no stop bit (framing error)"
    return val


async def count_uart_writes(dut, counter):
    """Count clock cycles where the SoC starts a UART byte (internal uart_go)."""
    while True:
        await RisingEdge(dut.uart_go)
        while True:
            await RisingEdge(dut.clk27)
            if not int(dut.uart_go.value):
                break
            counter[0] += 1


async def spi_monitor(dut, screen, resets):
    """Decode the screen's SPI pins (mode 0, MSB first) into bytes for the model."""
    bits = value = 0
    while True:
        await RisingEdge(dut.lcd_sclk)
        if int(dut.lcd_cs_n.value):
            screen.errors.append("SCLK pulse while CS is high")
            continue
        if not int(dut.lcd_rst_n.value):
            screen.errors.append("SPI byte while the screen is in reset")
        value = (value << 1) | int(dut.lcd_mosi.value)
        bits += 1
        if bits == 8:
            screen.byte(int(dut.lcd_dc.value), value, int(dut.ms_cnt.value))
            bits = value = 0


async def reset_monitor(dut, resets):
    """Record the timer value each time the screen comes out of reset."""
    while True:
        await RisingEdge(dut.lcd_rst_n)
        resets.append(int(dut.ms_cnt.value))


async def spi_idle(dut, quiet_cycles=5000):
    """Wait until SCLK has been quiet for a while (the last drawing is done)."""
    while True:
        quiet = cycles(quiet_cycles)
        if await First(RisingEdge(dut.lcd_sclk), quiet) is quiet:
            return


def check_init(screen, resets):
    """The init sequence and its delays, in timer ticks (milliseconds on the board)."""
    errs = []
    names = {lcd.SWRESET: "SWRESET", lcd.SLPOUT: "SLPOUT", lcd.COLMOD: "COLMOD",
             lcd.MADCTL: "MADCTL", lcd.DISPON: "DISPON"}
    want = [(lcd.SWRESET, []), (lcd.SLPOUT, []), (lcd.COLMOD, [0x05]),
            (lcd.MADCTL, [0x00]), (lcd.DISPON, [])]
    got = [(c, a) for c, a, _ in screen.commands[:len(want)]]
    if got != want:
        errs.append("init sequence " + str([(names.get(c, hex(c)), a) for c, a in got]))
        return errs
    if not resets:
        return errs + ["the screen never came out of reset"]
    t = {c: ms for c, _, ms in screen.commands[:len(want)]}
    if t[lcd.SWRESET] - resets[-1] < 120:
        errs.append(f"only {t[lcd.SWRESET] - resets[-1]} ms from reset to SWRESET (need 120)")
    if t[lcd.SLPOUT] - t[lcd.SWRESET] < 120:
        errs.append(f"only {t[lcd.SLPOUT] - t[lcd.SWRESET]} ms from SWRESET to SLPOUT (need 120)")
    if t[lcd.COLMOD] - t[lcd.SLPOUT] < 120:
        errs.append(f"only {t[lcd.COLMOD] - t[lcd.SLPOUT]} ms after SLPOUT (need 120)")
    return errs


@cocotb.test()
async def firmware_prints_expected_text(dut):
    dut.uart_rx.value = 1          # UART idle; the bootloader test drives it
    cocotb.start_soon(clock(dut.clk27, CLK_NS).start())
    writes = [0]
    screen = lcd.ST7735()
    resets = []
    cocotb.start_soon(count_uart_writes(dut, writes))
    cocotb.start_soon(spi_monitor(dut, screen, resets))
    cocotb.start_soon(reset_monitor(dut, resets))

    # UART
    max_len = sum(len(s) + 2 for s in EXPECTED) + 16
    text = ""
    while len(text) < max_len and not text.endswith("DONE\r\n"):
        text += chr(await read_byte(dut, text))

    dut._log.info(repr(text))
    errs = check(text)
    assert not errs, errs

    # one store per character: a store that fires twice would be hidden on
    # the pin because uart_tx ignores valid while busy
    assert writes[0] == len(text), f"{writes[0]} UART writes for {len(text)} characters"

    # last GPIO write in main.c is 7, the two LEDs show bits 1:0, active low
    assert int(dut.led_n.value) == (~7 & 0x3), f"led_n = {int(dut.led_n.value):02b}"

    # Screen
    await spi_idle(dut)
    screen.save_png(os.path.join(HERE, "screen.png"))
    dut._log.info(f"{len(screen.commands)} screen commands, picture in sim/screen.png")

    assert not screen.errors, screen.errors[:5]
    errs = check_init(screen, resets)
    assert not errs, errs
    assert int(dut.lcd_bl.value) == 1, "backlight is off"

    font = lcd.load_font(os.path.join(HERE, "..", "firmware", "font.c"))
    want = lcd.render(font, SCREEN)
    unwritten = sum(c is None for row in screen.fb for c in row)
    assert unwritten == 0, f"{unwritten} pixels never written"
    bad = [(x, y) for y in range(lcd.HEIGHT) for x in range(lcd.WIDTH)
           if screen.fb[y][x] != want[y][x]]
    if bad:
        lcd.save_png(os.path.join(HERE, "screen_expected.png"), want)
    assert not bad, f"screen differs from the expected picture in {len(bad)} pixels, first at {bad[0]}"

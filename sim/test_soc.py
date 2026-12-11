import inspect
import os
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "host"))
from expect import EXPECTED, check  # noqa: E402

DIV = 234           # must match DIV in rtl/soc_top.sv
IDLE_LIMIT = 200_000  # cycles without a start bit before we call it a hang


def clock(sig, period_ns):
    # cocotb 2.x renamed units= to unit=
    if "unit" in inspect.signature(Clock.__init__).parameters:
        return Clock(sig, period_ns, unit="ns")
    return Clock(sig, period_ns, units="ns")


async def read_byte(dut):
    """Receive one 8N1 byte on uart_tx, sampling in the middle of each bit."""
    idle = 0
    while int(dut.uart_tx.value) == 1:
        await RisingEdge(dut.clk27)
        idle += 1
        assert idle < IDLE_LIMIT, "no start bit, core or firmware is stuck"

    await ClockCycles(dut.clk27, DIV // 2)
    assert int(dut.uart_tx.value) == 0, "start bit too short"

    val = 0
    for i in range(8):
        await ClockCycles(dut.clk27, DIV)
        val |= int(dut.uart_tx.value) << i

    await ClockCycles(dut.clk27, DIV)
    assert int(dut.uart_tx.value) == 1, "no stop bit (framing error)"
    return val


async def count_uart_writes(dut, counter):
    """Count cycles where the SoC starts a UART byte (internal uart_go)."""
    while True:
        await RisingEdge(dut.clk27)
        if int(dut.uart_go.value):
            counter[0] += 1


@cocotb.test()
async def firmware_prints_expected_text(dut):
    cocotb.start_soon(clock(dut.clk27, 37).start())   # ~27 MHz
    writes = [0]
    cocotb.start_soon(count_uart_writes(dut, writes))

    max_len = sum(len(s) + 2 for s in EXPECTED) + 16
    text = ""
    while len(text) < max_len and not text.endswith("DONE\r\n"):
        text += chr(await read_byte(dut))

    dut._log.info(repr(text))
    errs = check(text)
    assert not errs, errs

    # one store per character: a store that fires twice would be hidden on
    # the pin because uart_tx ignores valid while busy
    assert writes[0] == len(text), f"{writes[0]} UART writes for {len(text)} characters"

    # last GPIO write in main.c is 7, LEDs are active low
    assert int(dut.led_n.value) == (~7 & 0x3F), f"led_n = {int(dut.led_n.value):06b}"

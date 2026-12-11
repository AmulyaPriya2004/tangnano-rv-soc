"""Bootloader test: load firmware/hello.bin into RAM over uart_rx, as host/load.py does.

Runs after test_soc in the same simulation, so the RAM holds firmware/main.c and
that program is running when the boot magic arrives. The loaded program prints a
different line, so its output shows that the RAM really was written.
"""
import os
import struct
import zlib

import cocotb
from cocotb.triggers import FallingEdge, First, Timer

from test_soc import CLK_NS, DIV, MS_DIV, clock, cycles

HERE = os.path.dirname(os.path.abspath(__file__))
HELLO = os.path.join(HERE, "..", "firmware", "hello.bin")

BOOT_MAGIC = bytes([0xB0, 0x07, 0x10, 0xAD])   # BOOT_MAGIC in rtl/soc_top.sv
TIMEOUT_MS = 1000                               # TIMEOUT_MS in boot/boot.S


async def uart_send(dut, data):
    """Drive uart_rx: 8N1, LSB first, DIV cycles per bit, no gap between bytes."""
    for b in data:
        for bit in [0] + [(b >> i) & 1 for i in range(8)] + [1]:
            dut.uart_rx.value = bit
            await cycles(DIV)


async def uart_listen(dut, out):
    """Decode uart_tx forever and append the bytes to out (a bytearray)."""
    while True:
        await FallingEdge(dut.uart_tx)
        await cycles(DIV // 2)
        val = 0
        for i in range(8):
            await cycles(DIV)
            val |= int(dut.uart_tx.value) << i
        await cycles(DIV)
        out.append(val if int(dut.uart_tx.value) else 0x100)   # 0x100 marks a framing error


async def wait_text(out, start, text, max_cycles, what):
    """Wait until text appears in out after position start; return the end position."""
    step = 2000
    for _ in range(max_cycles // step):
        pos = bytes(b & 0xFF for b in out).find(text, start)
        if pos >= 0:
            return pos + len(text)
        await cycles(step)
    got = bytes(b & 0xFF for b in out[start:])
    assert False, f"{what}: no {text!r} (received {got!r})"


def image(data, crc=None):
    """Length, program and CRC-32, as host/load.py sends them."""
    if crc is None:
        crc = zlib.crc32(data)
    return struct.pack("<I", len(data)) + data + struct.pack("<I", crc)


@cocotb.test()
async def bootloader_loads_program(dut):
    dut.uart_rx.value = 1
    cocotb.start_soon(clock(dut.clk27, CLK_NS).start())
    out = bytearray()
    cocotb.start_soon(uart_listen(dut, out))
    await cycles(100)

    # 1. Magic, then nothing: the loader must give up after TIMEOUT_MS.
    #    (in simulation a timer tick is MS_DIV cycles)
    await uart_send(dut, BOOT_MAGIC)
    pos = await wait_text(out, 0, b"LOAD\r\n", 20 * 10 * DIV, "after the boot magic")
    pos = await wait_text(out, pos, b"ERR\r\n", 2 * TIMEOUT_MS * MS_DIV + 10 * 10 * DIV,
                          "after a timeout")
    dut._log.info("timeout: ERR")

    # 2. A program with a wrong CRC. It contains the boot magic itself, which the
    #    hardware must ignore during a load (no second LOAD).
    bad = BOOT_MAGIC * 2
    await uart_send(dut, BOOT_MAGIC)
    pos = await wait_text(out, pos, b"LOAD\r\n", 20 * 10 * DIV, "after the boot magic")
    await uart_send(dut, image(bad, crc=zlib.crc32(bad) ^ 1))
    end = await wait_text(out, pos, b"ERR\r\n", 20 * 10 * DIV, "after a wrong CRC")
    assert bytes(out[pos:end]) == b"ERR\r\n", f"after a wrong CRC: {bytes(out[pos:end])!r}"
    pos = end
    dut._log.info("wrong CRC: ERR")

    # 3. The real program: OK, then its own output.
    with open(HELLO, "rb") as f:
        hello = f.read()
    await uart_send(dut, BOOT_MAGIC)
    pos = await wait_text(out, pos, b"LOAD\r\n", 20 * 10 * DIV, "after the boot magic")
    await uart_send(dut, image(hello))
    end = await wait_text(out, pos, b"HELLO FROM RAM\r\n", 40 * 10 * DIV, "after loading hello.bin")
    assert bytes(out[pos:end]) == b"OK\r\nHELLO FROM RAM\r\n", \
        f"after loading hello.bin: {bytes(out[pos:end])!r}"
    assert int(dut.boot_req.value) == 0, "boot_req still set after the load"
    dut._log.info(f"loaded {len(hello)} bytes: {bytes(out[pos:end])!r}")

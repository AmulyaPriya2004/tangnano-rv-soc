#!/usr/bin/env python3
"""Load a program into the board's RAM over the UART and run it.

    python3 host/load.py /dev/ttyUSB1 firmware/hello.bin [--listen 3] [--check]

Needs the bootloader bitstream on the board (boot/boot.S in the boot ROM).
Sends the boot magic, which resets the core into the boot ROM, then the
length, the program and its CRC-32. Afterwards it prints what the program
sends for --listen seconds. With --check the output is compared with
host/expect.py (the output of firmware/main.c), like make check.
"""
import argparse
import struct
import sys
import time
import zlib

import serial

from expect import check

BOOT_MAGIC = bytes([0xB0, 0x07, 0x10, 0xAD])   # BOOT_MAGIC in rtl/soc_top.sv
RAM_SIZE = 8192
TRIES = 3                                       # magic attempts before giving up
BAUD = 115200


def wait_for(ser, buf, words, timeout):
    """Read until one of words is in buf; return (word or None, buf)."""
    end = time.time() + timeout
    while time.time() < end:
        for w in words:
            if w in buf:
                return w, buf
        buf += ser.read(64)
    return None, buf


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("port")
    ap.add_argument("binary")
    ap.add_argument("--listen", type=float, default=3.0, help="seconds to show the output (default 3)")
    ap.add_argument("--check", action="store_true", help="compare the output with host/expect.py")
    args = ap.parse_args()

    with open(args.binary, "rb") as f:
        image = f.read()
    if not 0 < len(image) <= RAM_SIZE:
        sys.exit(f"{args.binary}: {len(image)} bytes, must be 1 to {RAM_SIZE}")

    with serial.Serial(args.port, BAUD, timeout=0.05) as ser:
        word = None
        for attempt in range(TRIES):
            # First let the line settle after opening the port: a glitch right before
            # the magic can make the receiver misread the four bytes. After a failed
            # try, wait longer than the boot ROM's 1 s timeout, so a load that did
            # start has ended (ERR) before the next magic.
            if attempt:
                print("no LOAD from the board, trying again")
            time.sleep(1.2 if attempt else 0.1)
            ser.reset_input_buffer()
            ser.write(BOOT_MAGIC)
            word, buf = wait_for(ser, b"", [b"LOAD\r\n"], 1.0)
            if word:
                break
        if word is None:
            sys.exit("no LOAD from the board: is the bootloader bitstream on it "
                     "(make bitstream, make flash), is this the right port, and is no other "
                     "program (make check, screen) reading it?")
        buf = buf[buf.index(word) + len(word):]

        ser.write(struct.pack("<I", len(image)) + image + struct.pack("<I", zlib.crc32(image)))
        send_time = len(image) * 10 / BAUD
        print(f"sent {len(image)} bytes from {args.binary} ({send_time:.2f} s)")

        word, buf = wait_for(ser, buf, [b"OK\r\n", b"ERR\r\n"], send_time + 2.0)
        if word != b"OK\r\n":
            sys.exit("the board answered ERR (wrong CRC or length, or bytes lost)" if word
                     else "no answer from the bootloader after the program was sent")
        out = buf[buf.index(word) + len(word):]

        end = time.time() + args.listen
        while time.time() < end and not (args.check and b"DONE" in out):
            out += ser.read(256)

    text = out.decode("ascii", errors="replace")
    print("loaded, the program says:")
    print(text)
    if args.check:
        errs = check(text)
        print("PASS" if not errs else "FAIL: " + "; ".join(errs))
        return 1 if errs else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())

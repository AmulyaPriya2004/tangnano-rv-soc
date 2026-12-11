# Usage: python3 host/check_uart.py /dev/ttyUSB1 [timeout_seconds]
import sys
import time

import serial

from expect import check

port = sys.argv[1]
timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0

buf = b""
with serial.Serial(port, 115200, timeout=0.2) as ser:
    print(f"Listening on {port} for {timeout:g} s: program the board now (make program).")
    end = time.time() + timeout
    while time.time() < end and b"DONE" not in buf:
        buf += ser.read(256)

text = buf.decode("ascii", errors="replace")
print(text)
errs = check(text)
print("PASS" if not errs else "FAIL: " + "; ".join(errs))
sys.exit(1 if errs else 0)

# Convert a raw little-endian binary to one 32-bit hex word per line ($readmemh format).
# Usage: bin2hex.py in.bin out.hex [words]   (pads with zeros up to `words`)
import struct
import sys

data = open(sys.argv[1], "rb").read()
data += b"\0" * ((-len(data)) % 4)
words = int(sys.argv[3]) if len(sys.argv) > 3 else len(data) // 4
if len(data) // 4 > words:
    sys.exit(f"{sys.argv[1]}: {len(data)} bytes does not fit in {words} words")
data += b"\0" * (words * 4 - len(data))
with open(sys.argv[2], "w") as f:
    for i in range(0, len(data), 4):
        f.write("%08x\n" % struct.unpack("<I", data[i:i + 4])[0])

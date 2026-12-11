#!/usr/bin/env python3
"""Test firmware/muldiv.c on the PC.

Compiles muldiv.c with the host gcc into a shared library, calls each function
through ctypes and compares with Python, using the RISC-V M extension results
for division by zero and overflow. Edge values plus random pairs.

The same C source is built for the core; the simulation runs it there too
(the boot self-test in main.c), but only on a few values.
"""
import ctypes
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "firmware", "muldiv.c")
RANDOM_PAIRS = 200_000

M32 = 0xFFFFFFFF


def s32(x):
    x &= M32
    return x - (1 << 32) if x & 0x80000000 else x


def ref(a, b):
    """Expected results for 32-bit a, b given as unsigned."""
    sa, sb = s32(a), s32(b)
    mul = (a * b) & M32
    if b == 0:
        return mul, M32, a, -1, sa
    udiv, umod = a // b, a % b
    if sa == -(1 << 31) and sb == -1:
        return mul, udiv, umod, sa, 0
    q = abs(sa) // abs(sb)              # C rounds toward zero
    if (sa < 0) != (sb < 0):
        q = -q
    return mul, udiv, umod, q, sa - q * sb


def build(tmp):
    lib = os.path.join(tmp, "muldiv.so")
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-shared", "-fPIC", "-fno-builtin",
                    SRC, "-o", lib], check=True)
    so = ctypes.CDLL(lib)
    u, s = ctypes.c_uint32, ctypes.c_int32
    for name, t in [("__mulsi3", u), ("__udivsi3", u), ("__umodsi3", u),
                    ("__divsi3", s), ("__modsi3", s)]:
        getattr(so, name).argtypes = [t, t]
        getattr(so, name).restype = t
    return so


def main():
    edges = [0, 1, 2, 3, 7, 10, 255, 0x7FFF, 0x10000, 0x7FFFFFFE, 0x7FFFFFFF,
             0x80000000, 0x80000001, 0xFFFFFFFE, 0xFFFFFFFF, 0xDEADBEEF, 12345678]
    rng = random.Random(1)
    pairs = [(a, b) for a in edges for b in edges]
    for _ in range(RANDOM_PAIRS):
        # mix full-range values with small ones, so small divisors get tested too
        a = rng.getrandbits(32) >> rng.randrange(32)
        b = rng.getrandbits(32) >> rng.randrange(32)
        pairs.append((a, b))

    with tempfile.TemporaryDirectory() as tmp:
        so = build(tmp)
        fails = 0
        for a, b in pairs:
            want = ref(a, b)
            got = (so.__mulsi3(a, b), so.__udivsi3(a, b), so.__umodsi3(a, b),
                   so.__divsi3(s32(a), s32(b)), so.__modsi3(s32(a), s32(b)))
            if got != want:
                fails += 1
                if fails <= 10:
                    print(f"FAIL a=0x{a:08x} b=0x{b:08x}: got {got}, want {want}")

    print(f"muldiv: {len(pairs)} pairs, {fails} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

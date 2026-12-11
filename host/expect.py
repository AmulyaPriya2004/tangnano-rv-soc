# Shared expected output for simulation and hardware checks.
EXPECTED = ["BOOT OK"] + [f"CNT {i}" for i in range(8)] + ["DONE"]


def check(text):
    lines = [l.strip() for l in text.replace("\r", "").split("\n") if l.strip()]
    errors = []
    pos = -1
    for want in EXPECTED:
        if want not in lines:
            errors.append(f"missing line: {want!r}")
            continue
        idx = lines.index(want)
        if idx <= pos:
            errors.append(f"out of order: {want!r}")
        pos = idx
    return errors

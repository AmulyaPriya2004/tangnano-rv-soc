#!/usr/bin/env bash
# Open-source build for the Tang Nano 20K: Yosys -> nextpnr-himbaechel -> gowin_pack.
# Same tool flow and device options as the `tangnano` target in lnf-2026-core.
# Run from the repository root after `make -C firmware` and `make -C boot`:
#   scripts/build_oss.sh            # build impl/soc_top.fs
#   scripts/build_oss.sh prog       # build and load into SRAM with openFPGALoader
# Uses the YoWASP tools from .venv (pip install -r requirements.txt) if present,
# otherwise yosys / nextpnr-himbaechel / gowin_pack from PATH.
set -euo pipefail
cd "$(dirname "$0")/.."

DEVICE=GW2AR-LV18QN88C8/I7
FAMILY=GW2A-18C
CST=constraints/tangnano20k.cst
OUT=impl

if [[ -x .venv/bin/yowasp-yosys ]]; then
    YOSYS=.venv/bin/yowasp-yosys
    NEXTPNR=.venv/bin/yowasp-nextpnr-himbaechel-gowin
    PACK=.venv/bin/gowin_pack
else
    YOSYS=yosys
    NEXTPNR=nextpnr-himbaechel
    PACK=gowin_pack
fi

[[ -f firmware/firmware.hex ]] || { echo "build the firmware first: make -C firmware"; exit 1; }
[[ -f boot/boot.hex ]] || { echo "build the boot ROM first: make -C boot"; exit 1; }
mkdir -p "$OUT/tmp"
cp firmware/firmware.hex boot/boot.hex .   # $readmemh paths are relative to here
export TMPDIR="$PWD/$OUT/tmp"           # the YoWASP tools can only write inside this tree

echo "== synthesis"
$YOSYS -q -p "read_slang --threads 1 rtl/rv32i_core.sv rtl/uart_tx.sv rtl/uart_rx.sv rtl/spi_tx.sv rtl/soc_top.sv --top soc_top;
              synth_gowin -top soc_top -family gw2a -json $OUT/soc.json;
              tee -q -o $OUT/synth_stat.txt stat; tee -q -o $OUT/synth_check.txt check"
grep -q "Found and reported 0 problems" "$OUT/synth_check.txt" || { cat "$OUT/synth_check.txt"; exit 1; }

echo "== place and route"
$NEXTPNR --json "$OUT/soc.json" --write "$OUT/soc_pnr.json" \
    --device "$DEVICE" --vopt family="$FAMILY" --vopt cst="$CST" \
    --freq 27 --log "$OUT/pnr.log" --report "$OUT/pnr_report.json" > /dev/null 2>&1 \
    || { tail -30 "$OUT/pnr.log"; exit 1; }
grep -E "Max frequency" "$OUT/pnr.log" | tail -1
grep -E "LUT4:|DFF:|BSRAM:" "$OUT/pnr.log"

echo "== bitstream"
$PACK -d "$DEVICE" -o "$OUT/soc_top.fs" "$OUT/soc_pnr.json"
rm -f firmware.hex boot.hex
echo "wrote $OUT/soc_top.fs"

if [[ "${1:-}" == prog ]]; then
    openFPGALoader -b tangnano20k "$OUT/soc_top.fs"
fi

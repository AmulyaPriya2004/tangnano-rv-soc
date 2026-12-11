#!/usr/bin/env bash
# Checks that the simulation test can fail: each case breaks a copy of the
# project in a known way, runs the cocotb test, and expects it to FAIL with
# a known message. The project itself is never changed.
#
#   scripts/check_mutants.sh          (needs firmware/firmware.hex: make firmware)
set -uo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# name | file | sed expression | expected message in the test log
cases=(
  "wrong text|firmware/main.c|s/i < 8/i < 7/|missing line: 'CNT 7'"
  "bus never ready|rtl/soc_top.sv|s/assign dmem_ready = dmem_req \&\& d_wait;/assign dmem_ready = 1'b0;/|no start bit"
  "wrong baud rate|rtl/soc_top.sv|s/uart_tx #(.DIV(234))/uart_tx #(.DIV(117))/|no stop bit"
  "no wait state|rtl/soc_top.sv|s/assign imem_ready = imem_req \&\& i_wait;/assign imem_ready = imem_req;/|no start bit"
  "LED polarity|rtl/soc_top.sv|s/assign led_n = ~led_q;/assign led_n = led_q;/|led_n ="
  "store sent twice|rtl/soc_top.sv|s/= dmem_ready \&\& dmem_we;/= dmem_req \&\& dmem_we;/|UART writes for"
)

fails=0
for c in "${cases[@]}"; do
    IFS='|' read -r name file expr want <<< "$c"
    dir="$work/$(echo "$name" | tr ' ' _)"
    mkdir -p "$dir"
    (cd "$root" && tar --exclude=.venv --exclude=.git --exclude=impl --exclude=sim_build -cf - .) | tar -xf - -C "$dir"
    rm -f "$dir/sim/results.xml" "$dir/sim/firmware.hex"
    [[ -d "$root/.venv" ]] && ln -s "$root/.venv" "$dir/.venv"

    sed -i "$expr" "$dir/$file"
    if cmp -s "$dir/$file" "$root/$file"; then
        printf '%-18s ERROR: the change did not apply\n' "$name"; fails=$((fails + 1)); continue
    fi
    make -C "$dir/firmware" -s > /dev/null 2>&1
    if make -C "$dir/sim" > "$dir/sim.log" 2>&1; then
        printf '%-18s ERROR: test passed on a broken design\n' "$name"; fails=$((fails + 1))
    elif grep -qF "$want" "$dir/sim.log"; then
        printf '%-18s ok, failed with: %s\n' "$name" "$(grep -m1 -oE 'AssertionError: .*' "$dir/sim.log" | cut -c17-)"
    else
        printf '%-18s ERROR: failed, but not with "%s"\n' "$name" "$want"; fails=$((fails + 1))
    fi
done

echo
if [[ $fails -eq 0 ]]; then echo "All ${#cases[@]} broken designs were caught."; else echo "$fails problem(s)."; exit 1; fi

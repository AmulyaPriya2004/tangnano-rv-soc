#!/usr/bin/env bash
# Checks that the simulation test can fail: each case breaks a copy of the
# project in a known way, runs the cocotb test, and expects it to FAIL with
# a known message. The project itself is never changed.
#
#   scripts/check_mutants.sh          (needs the firmware and boot ROM: make firmware boot)
set -uo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# name | file | sed expression | expected message in the test log
cases=(
  "wrong text|firmware/main.c|s/i < 8/i < 7/|missing line: 'CNT 7'"
  "bus never ready|rtl/soc_top.sv|s/assign dmem_ready = dmem_req \&\& d_wait;/assign dmem_ready = 1'b0;/|no start bit"
  "wrong baud rate|rtl/soc_top.sv|s/uart_tx #(.DIV(234))/uart_tx #(.DIV(117))/|no stop bit"
  "no wait state|rtl/soc_top.sv|s/assign imem_ready = imem_req \&\& i_wait;/assign imem_ready = imem_req;/|missing line: 'BOOT OK'"
  "LED polarity|rtl/soc_top.sv|s/assign led_n = ~led_q\[1:0\];/assign led_n = led_q[1:0];/|led_n ="
  "store sent twice|rtl/soc_top.sv|s/= dmem_ready \&\& dmem_we;/= dmem_req \&\& dmem_we;/|UART writes for"
  "SPI bit order|rtl/spi_tx.sv|s/assign mosi = sh\[7\];/assign mosi = sh[0];/|init sequence"
  "screen RS stuck|rtl/soc_top.sv|s/assign lcd_dc    =  lcd_ctrl\[1\];/assign lcd_dc    =  1'b0;/|init sequence"
  "short reset delay|firmware/lcd.c|s/delay_ms(120);                   \/\* reset/delay_ms(1);   \/\* reset/|from reset to SWRESET"
  "wrong pixel order|firmware/lcd.c|s/int gc = col >> 1;/int gc = col >> 2;/|screen differs"
  "wrong divide|firmware/muldiv.c|s/if (r >= d)/if (r > d)/|received so far: 'MATH FAIL"
  "RX bit order|rtl/uart_rx.sv|s/sh   <= {rx, sh\[7:1\]};/sh   <= {sh[6:0], rx};/|after the boot magic: no b'LOAD"
  "magic during load|rtl/soc_top.sv|s/rx_valid \&\& !boot_req \&\& /rx_valid \&\& /|after a wrong CRC"
  "CRC not checked|boot/boot.S|s/bne  a0, s6, fail/nop/|after a wrong CRC"
  "no timeout|boot/boot.S|s/bltu t0, t2, 9b/j    9b/|after a timeout"
  "boot_req kept|boot/boot.S|s/sw   zero, 12(s0)               # clear boot_req/nop/|boot_req still set"
)

# Each case runs in its own copy, so they can run in parallel.
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 2)}"

run_case() {   # name file expr want -> writes one result line to $dir/result
    local name="$1" file="$2" expr="$3" want="$4"
    local dir="$work/$(echo "$name" | tr ' ' _)"
    mkdir -p "$dir"
    (cd "$root" && tar --exclude=.venv --exclude=.git --exclude=impl --exclude=sim_build -cf - .) | tar -xf - -C "$dir"
    rm -f "$dir/sim/results.xml" "$dir/sim/firmware.hex" "$dir/sim/boot.hex"
    [[ -d "$root/.venv" ]] && ln -s "$root/.venv" "$dir/.venv"

    sed -i "$expr" "$dir/$file"
    if cmp -s "$dir/$file" "$root/$file"; then
        printf '%-18s ERROR: the change did not apply\n' "$name" > "$dir/result"; return
    fi
    make -C "$dir/firmware" -s > /dev/null 2>&1
    make -C "$dir/boot" -s > /dev/null 2>&1
    if make -C "$dir/sim" > "$dir/sim.log" 2>&1; then
        printf '%-18s ERROR: test passed on a broken design\n' "$name" > "$dir/result"
    elif grep -qF "$want" "$dir/sim.log"; then
        printf '%-18s ok, failed with: %s\n' "$name" \
            "$(grep -m1 -oE 'AssertionError: .*' "$dir/sim.log" | cut -c17- | cut -c1-90)" > "$dir/result"
    else
        printf '%-18s ERROR: failed, but not with "%s"\n' "$name" "$want" > "$dir/result"
    fi
}

for c in "${cases[@]}"; do
    IFS='|' read -r name file expr want <<< "$c"
    while [[ $(jobs -r | wc -l) -ge $JOBS ]]; do wait -n; done
    run_case "$name" "$file" "$expr" "$want" &
done
wait

fails=0
for c in "${cases[@]}"; do
    IFS='|' read -r name _ <<< "$c"
    line="$(cat "$work/$(echo "$name" | tr ' ' _)/result" 2>/dev/null || printf '%-18s ERROR: no result\n' "$name")"
    echo "$line"
    [[ "$line" == *ERROR* ]] && fails=$((fails + 1))
done

echo
if [[ $fails -eq 0 ]]; then echo "All ${#cases[@]} broken designs were caught."; else echo "$fails problem(s)."; exit 1; fi

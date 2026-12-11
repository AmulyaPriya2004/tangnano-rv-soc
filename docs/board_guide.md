# Running on the Tang Nano 20K

Step-by-step guide from source to a running board. Set up the tools first
([getting_started.md](getting_started.md)) and make sure `make all` passes.

## What you need

- Sipeed Tang Nano 20K
- USB-C cable that carries data (some cables only carry power)
- Linux PC with the tools from [getting_started.md](getting_started.md)

The board has a BL616 chip next to the USB-C connector. It does two jobs over the same cable: it
programs the FPGA (JTAG), and it is a USB-serial bridge for the FPGA's UART. No extra programmer or
serial adapter is needed.

## 1. One-time PC setup

Allow your user to open the serial port and the USB programmer:

```sh
sudo usermod -aG dialout,plugdev $USER
```

Log out and in again so the new groups take effect (`groups` should list `dialout`).

If `openFPGALoader` later reports that it cannot open the USB device, install its udev rules:
copy `99-openfpgaloader.rules` from the [openFPGALoader repository](https://github.com/trabucayre/openFPGALoader)
to `/etc/udev/rules.d/`, then:

```sh
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## 2. Check the pins

Open [constraints/tangnano20k.cst](../constraints/tangnano20k.cst) and compare every pin with the
Sipeed Tang Nano 20K schematic:

| Signal | Pin in the .cst | Function |
|---|---|---|
| `clk27` | 4 | 27 MHz oscillator |
| `uart_tx` | 69 | FPGA TX to the BL616 USB-serial bridge |
| `led_n[0..5]` | 15, 16, 17, 18, 19, 20 | on-board LEDs, active low |

## 3. Build

```sh
make firmware        # C -> firmware/firmware.hex
make sim             # must pass before you go to the board
make bitstream       # about 3-4 minutes
```

`make bitstream` runs `scripts/build_oss.sh`: Yosys synthesis, nextpnr place and route for
`GW2AR-LV18QN88C8/I7`, and `gowin_pack`. Check the end of the output:

```
Info: Max frequency for clock 'u_core.clk': 64.68 MHz (PASS at 27.00 MHz)
Info:                 LUT4:    6111/  20736    29%
Info:                  DFF:    1636/  15552    10%
Info:                BSRAM:       8/     46    17%
== bitstream
wrote impl/soc_top.fs
```

The firmware is part of the bitstream (it is the initial content of the block RAM), so after every
firmware change run `make bitstream` again.

## 4. Connect the board

Plug in the board, then:

```sh
openFPGALoader -b tangnano20k --detect   # should list the GW2AR-18
ls /dev/ttyUSB*                           # the BL616 shows up as two ports
```

One port is JTAG, the other is the UART. The UART is usually `/dev/ttyUSB1`; if you see no text in
step 5, use the other one (`PORT=/dev/ttyUSB0`).

## 5. Program and check

The firmware prints its text once, right after the FPGA starts. There is no reset button input, so
start the checker first and program the board while it waits.

Terminal 1, waits up to 30 seconds for the text:

```sh
make check                       # or: make check PORT=/dev/ttyUSB0 TIMEOUT=60
```

Terminal 2, within those 30 seconds:

```sh
make program
```

Terminal 1 prints the received text and the result:

```
BOOT OK
CNT 0
...
CNT 7
DONE

PASS
```

`make check` exits with status 0 on PASS and 1 on FAIL, so it can be used in scripts.

## 6. Check the LEDs

`make check` only reads the UART. Check the LEDs by eye: the firmware writes the counter to the
LEDs and the last value is 7 (binary 000111), and the LEDs are active low, so after the run

- LEDs 0, 1, 2 are **on**
- LEDs 3, 4, 5 are **off**

## SRAM or flash

| | Command | Survives power-off | Use for |
|---|---|---|---|
| SRAM | `make program` | no | development, the PASS check |
| flash | `make flash` | yes | keeping the design on the board |

After `make flash` the design starts at every power-up, but the text is printed before the serial
port can be opened, so use `make program` for the UART check.

## Gowin IDE instead of the open-source tools

```sh
cp firmware/firmware.hex .
gw_sh scripts/build_gowin.tcl
```

Then load the generated `.fs` file with the Gowin Programmer. This flow is not tested; check the
device name in `scripts/build_gowin.tcl` for your IDE version, and that the IDE finds
`firmware.hex` (the `$readmemh` path is relative to the project directory).

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `Permission denied` on `/dev/ttyUSB*` | user not in `dialout` | step 1, then log out and in |
| `openFPGALoader` finds no board | udev rules, or a power-only cable | step 1, try another cable |
| `make check` prints FAIL with empty text | wrong port, or the board was programmed before `make check` started | other `PORT`, start `make check` first |
| garbled characters | baud rate mismatch | `DIV` must be 234 in `rtl/soc_top.sv` and `sim/test_soc.py` (115200 baud at 27 MHz) |
| LEDs show the inverse pattern | LED polarity | change `assign led_n = ~led_q;` in `rtl/soc_top.sv` |
| `make bitstream` fails in nextpnr | see `impl/pnr.log` | the last lines name the problem (often a pin name that does not match the .cst) |
| works in simulation, not on the board | old bitstream | run `make bitstream` again after every firmware or RTL change |

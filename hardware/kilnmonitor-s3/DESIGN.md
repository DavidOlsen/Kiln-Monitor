# KilnMonitor S3 board — design spec

Custom board replacing the E32R40T: ESP32-S3 module, three Type-K thermocouple
channels, a heated narrowband O2 sensor front end, and a header for a separately
mounted SPI touchscreen. Assembled by JLCPCB (LCSC parts; prefer Basic parts).

Status: **schematic done, not yet laid out.** The circuit lives in
`kilnmonitor_s3.py` (SKiDL); see "Files" and "Open items" at the end.

## Decisions

| Item | Choice |
|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 (16 MB flash, 8 MB octal PSRAM), PCB antenna |
| Programming | USB-C, native S3 USB (no USB-serial bridge) |
| Power in | 12 V, 5.5×2.1 mm barrel jack, adapter ≥ 3 A |
| Thermocouples | 3× MCP9600, Type K only, mini TC jacks (hand-soldered, not JLC) |
| O2 sensor | 4-wire heated narrowband; MCP6002 + ADS1115 differential |
| Heater | Low-side logic-level N-MOSFET, ~100 Hz PWM |
| Display | Off-board, 14-pin 2.54 mm header (see below) |
| Assembly | JLCPCB, 2-layer, top-side SMT |

## Block diagram

```
 12V jack ─┬─ fuse 3A ─ reverse-pol. P-FET ─┬──────────────── heater + (O2 sensor)
           │                                │                 heater − ── MOSFET ── shunt ── PGND
           │                                └─ buck 12→5V 2A ─┬─ 5V ── display header VCC (if module needs 5V)
 USB-C ──── VBUS ── Schottky ───────────────────────────────┘
           D+/D− ── ESD ── ESP32-S3 IO20/IO19            5V ── LDO 3.3V 1A ─┬─ 3V3 (digital: S3, display, touch)
                                                                           └─ ferrite ── 3V3_A (MCP6002, ADS1115, MCP9600s)

 I2C (IO8/IO9) ── MCP9600 ×3 (0x65/66/67), ADS1115 (0x48), display touch (0x38)
 SPI ── display header           IO4 ── heater MOSFET gate
```

## O2 sensor front end

- U_A (MCP6002 half A): voltage follower on the sensor signal (black wire),
  10 kΩ + 100 nF input RC, 10 MΩ from the + input to VREF (reads 0 V when cold/open).
- U_B (half B): buffers VREF ≈ 0.50 V from a 56 kΩ / 10 kΩ divider on 3V3_A.
  VREF drives the sensor's **isolated** signal ground (grey wire) and ADS1115 AIN1.
- ADS1115: AIN0 − AIN1 differential, PGA ±2.048 V. AIN2 = heater shunt (RC filtered),
  AIN3 = 12 V rail via divider (e.g. 100 k / 10 k → ~1.1 V). ADDR → GND (0x48).
  ALERT/RDY → IO5.
- Why the offset: lean readings are 20–100 mV, inside the MCP6002's ~25 mV output
  swing limit near ground. Offsetting the sensor ground keeps both op-amp outputs at
  0.5–1.5 V.

## Heater driver

- 12 V → heater + ; heater − → MOSFET drain; source → 20 mΩ shunt → PGND.
- Gate: IO4 → 100 Ω → gate, 10 kΩ gate pull-down (off during boot/reset).
- SS34 Schottky across the heater connector (cable inductance).
- MOSFET: logic level, Rds(on) specified at Vgs = 2.5 V, ≥ 30 V, ≥ 10 A, in DPAK or
  PowerPAK/DFN for heat. Inrush when cold is several amps, ~1–1.5 A steady.

## Pin map (ESP32-S3-WROOM-1-N16R8)

| Function | GPIO | Notes |
|---|---|---|
| USB D− / D+ | 19 / 20 | Native USB |
| I2C SDA / SCL | 8 / 9 | 4.7 kΩ pull-ups to 3V3, 100 kHz |
| Touch INT / RST | 7 / 6 | |
| ADS1115 ALERT/RDY | 5 | |
| Heater PWM | 4 | LEDC |
| Display SCK / MOSI / MISO | 12 / 11 / 13 | |
| Display CS / DC / RST | 10 / 14 / 21 | |
| Display backlight | 47 | PWM; via small N-FET if the module's LED pin draws > 20 mA |
| Display SD card CS | 15 | Only if the module's SD slot is used |
| Status LED | 48 | |
| Buzzer (optional) | 2 | |
| Boot / Reset | 0 / EN | Buttons; EN RC = 10 kΩ / 1 µF |
| **Do not use** | 26–32, 33–37 | Flash and octal PSRAM |
| Avoid | 3, 45, 46 | Strapping pins |
| Spare | 1, 16–18, 38–42 | Break out to a header |

## Display header (J_DISP, 1×14, 2.54 mm)

Pin order matches the common 3.5" ST7796 + FT6336 SPI capacitive modules
(e.g. LCDWiki MSP3521-style). **Check against the module you buy before
ordering boards.**

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | VCC (3.3 V or 5 V, jumper-selectable) | 8 | LED (backlight) |
| 2 | GND | 9 | SDO / MISO |
| 3 | LCD_CS | 10 | CTP_SCL |
| 4 | LCD_RST | 11 | CTP_RST |
| 5 | LCD_DC (RS) | 12 | CTP_SDA |
| 6 | SDI / MOSI | 13 | CTP_INT |
| 7 | SCK | 14 | SD_CS |

### What to look for in a display

- ST7796 (320×480) driver, **4-wire SPI** — not 8/16-bit parallel, not RGB.
- **Capacitive** touch on I2C, FT6336/FT6236 (address 0x38). GT911 also works (0x5D/0x14).
- 14-pin 2.54 mm header in the order above, or close enough to rewire with a cable.
- Works with 3.3 V logic. A 5 V VCC pin is fine (it has its own regulator); select it with the jumper.

## Layout rules (for whoever routes it)

1. **Zones:** power/heater area on one edge, analog area (MCP6002, ADS1115, O2
   connector) on another, MCP9600s + TC jacks on a third, the S3 module's antenna
   on the board edge with no copper on either layer under or around it.
2. **Heater loop:** 12 V → connector → MOSFET → shunt → PGND kept short and wide
   (≥ 2 mm traces or pours), and not routed under the analog area.
3. **Grounds:** a single ground pour, but heater return current reaches the input
   connector without crossing the analog or thermocouple areas. Star point at the
   power input.
4. **MCP9600s:** right next to their TC jacks, away from the regulator, buck,
   MOSFET and S3 module (their on-die cold-junction sensor reads board temperature).
   Thermal relief slots between them and hot parts are worth it.
5. **USB:** D+/D− as a 90 Ω differential pair, short, ESD diode at the connector.
6. **Decoupling:** 100 nF at every IC supply pin, plus 10 µF bulk at the S3 module
   and 22 µF at its 3.3 V input (Wi-Fi transmit bursts).
7. **Protection:** TVS on the O2 and TC connector lines, on 12 V in, and on USB.
8. **Mounting:** 4× M3 holes; TC jacks and barrel jack on the board edge.

### Design rules and net classes (set by `build_pcb.py`)

Hard limits are JLCPCB standard 2-layer: 0.127 mm track/clearance, 0.3 mm min drill,
0.5 mm min via, 0.13 mm annular ring, 0.3 mm copper-to-edge, 1.0 mm silk text.

| Net class | Track | Clearance | Via | Nets |
|---|---|---|---|---|
| Default | 0.2 | 0.2 | 0.6/0.3 | signals |
| Power | 0.5 | 0.2 | 0.6/0.3 | +5V, +5V_BUCK, +3V3, +3V3A, VBUS, DISP_VCC, buck SW |
| HighCurrent | 1.0 | 0.3 | 0.8/0.4 | +12V, VIN_F, DC jack, HEATER_N, HEATER_SHUNT |
| USB | 0.3 (pair gap 0.2) | 0.2 | 0.6/0.3 | USB D+/D− both sides of the ESD chip |

Ground: GND pour on both layers. Keep B.Cu as an unbroken plane (only short
jumpers), stitch the top pour to it with vias, no split between analog and
digital ground. SMD pads connect solid to the pour; through-hole pads use
thermal reliefs for hand soldering. No power plane — power is routed as wide traces.

## Parts

The full JLCPCB BOM is generated into `bom_jlcpcb.csv` (LCSC numbers checked for
stock on 2026-12-23). Notable choices:

| Ref | Part | LCSC | Note |
|---|---|---|---|
| U4 | ESP32-S3-WROOM-1-N16R8 | C2913202 | |
| U5–U7 | MCP9600-E/MX | C220851 | Pins 6/7/9 tied to GND, so MCP9601 can't be substituted. Optional (not fitted) 2 M / 2.49 M / 487 k bias resistors give open-circuit detection; never fit the 0 Ω R17/R25/R33 |
| U9 | ADS1115IDGSR | C37593 | |
| U8 | MCP6002T-I/SN | C7377 | |
| U1 | AP63205WU-7 (12→5 V, 2 A) | C2071056 | L1 = SWPA6045S4R7MT 4.7 µH (C78804) |
| U2 | AP7361C-33E-13 (5→3.3 V, 1 A LDO) | C500795 | Low dropout, needed after the 5 V OR-ing diodes |
| Q1 | AO4407A (reverse-polarity P-FET) | C2841482 | |
| Q3 | AO4406A (heater N-FET, 14 mΩ @ 4.5 V) | C5155213 | |
| R39 | 20 mΩ 3 W 2512 shunt | C5375467 | |
| F1 | 3 A polyfuse, 1812 | C2892380 | |
| J1 | HRO TYPE-C-31-M-12 | C165948 | |
| DC1 | DC005-T20 barrel jack | C111567 | Footprint from JLC (easyeda2kicad) |
| BUZZER1 | MLT-5020 magnetic buzzer | C94598 | Footprint from JLC (easyeda2kicad) |
| J7 | JST XH 4-pin (O2 sensor) | C144395 | |
| J3 | 1×14 female header (display) | C2905420 | |
| J4–J6 | Mini Type-K PCB jacks | — | Hand-soldered (e.g. Omega PCC-SMP-K) |

The ESP32-S3 module, MCP9600, ADS1115 and most connectors are JLC "Extended"
parts (about $3 setup fee each); passives are "Basic".

## Files

| File | What it is |
|---|---|
| `kilnmonitor_s3.py` | The circuit (SKiDL). Edit this, then regenerate everything. |
| `kilnmonitor_s3.net` | KiCad netlist — import into the PCB editor (File → Import → Netlist). |
| `schematic/` | Auto-drawn KiCad schematic, one sheet per block. Electrically identical to the netlist but cluttered; treat as a reference. |
| `bom_jlcpcb.csv` | JLCPCB assembly BOM. `bom_not_assembled.csv` lists DNP and hand-fit parts. |
| `lib/` | Project symbol/footprints: MCP960x symbol, miniature TC PCB socket footprint (generated by `lib/gen_lib.py`), JLC buzzer and barrel jack. |
| `check_netlists.py` | Confirms the schematic's connectivity matches the netlist. |
| `build_pcb.py` | First-pass placement: wrote the first-pass `schematic/schematic.kicad_pcb` (unrouted) with GND pours on both layers, and writes JLCPCB design rules and net classes into `schematic/schematic.kicad_pro`. Run with KiCad's bundled Python. **Overwrites the board** — stop using it once routing starts, and use Update PCB from Schematic instead. |
| `netparse.py` | Small netlist reader used by `build_pcb.py`. |

Regenerate:
```
python3 -m venv .venv && .venv/bin/pip install skidl schematizer
.venv/bin/python kilnmonitor_s3.py --sch     # netlist + ERC (+ schematic)
kicad-cli sch export netlist -o /tmp/sch.net schematic/schematic.kicad_sch
python3 check_netlists.py kilnmonitor_s3.net /tmp/sch.net
python3 make_bom.py
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 build_pcb.py
```

## Open items before ordering

1. **Thermocouple jacks:** footprint `TC_Jack_Mini_PCB`, checked against the vendor STEP
   model (`lib/3d/XE-1139-001.step`, also used as the footprint's 3D model): 7.9 mm pitch,
   round Ø1.3 mm pins (1.6 mm drill, 2.6 × 3.6 mm oval pads) 16.25 mm behind the plug
   face, Ø2.7 mm screw hole 6 mm behind the face. The board is **104.25 × 90 mm** so each
   plug face **overhangs the right edge by 4 mm** for the case wall. **Polarity:** the
   wider contact (TC−) is pad 2, the lower pin of each pair with the plug face to the
   right; TC+ is pad 1, the upper pin. Confirmed by exporting the board to STEP. The pins
   stick out about 2.4 mm below the board, so use standoffs of at least 3 mm.
2. **Display header pinout: confirmed** against the chosen 3.5" 480×320 SPI capacitive
   module (ST7796 + capacitive touch, 14-pin 2.54 mm header plus microSD slot). Its order
   1 VCC, 2 GND, 3 LCD_CS, 4 LCD_RST, 5 LCD_RS (DC), 6 MOSI, 7 SCK, 8 LED, 9 MISO,
   10 CTP_SCL, 11 CTP_RST, 12 CTP_SDA, 13 CTP_INT, 14 SD_CS matches J3 pin for pin.
   **Display VCC is 5 V** (R_DVCC5 fitted, R_DVCC3 not fitted), as the module's maker
   recommends; at 3.3 V its backlight is dimmer.
   **The display connects by cable**, not plugged onto this board, and mounts in the
   enclosure. J3 stays a 1×14 female socket, so use a 14-wire male-to-female jumper ribbon
   (module pins → female end). Keep it short (≤ 15 cm) and run SPI at ≤ 27 MHz over it.
3. **MCP9600 checked against the datasheet** (DS20005426F): pinout matches; pins 6, 7
   and 9 are now tied to GND as Table 3-1 requires (they were floating, following
   Adafruit's MCP9601 layout); this retires the MCP9601 option. The VSENSE 0 Ω resistors
   (R17, R25, R33) are kept on the board only to preserve reference numbers and must
   never be fitted. Addresses: 0x67 = ADDR to VDD, 0x65 = 10 k/22 k (datasheet values),
   0x66 = 10 k/47 k (datasheet suggests 43 k; 47 k gives 0.825·VDD, inside the
   0.781–0.844·VDD window). Decoupling, 100 nF input capacitor, ferrites and the
   3.35 mm exposed pad all match.
4. **DC005 barrel jack checked** against its 3D model: pad 1 (rear) is the 2.0 mm centre
   pin (+); pads 2 and 3 are the sleeve and switch, both GND.
5. **AP63205 checked** against its datasheet (DS41326 Rev. 3-2, Table 3): 4.7 µH, ≥ 10 µF
   in, 2 × 22 µF out, 100 nF bootstrap, FB to the output, EN to VIN — all match.
6. **Routed (Freerouting + hand fixes), DRC clean:** 0 errors, 0 unconnected; only
   silkscreen warnings and item 7 remain. Still to do: tidy silkscreen, then generate
   Gerbers, drill files, BOM and the JLC CPL/position file. `build_pcb.py` must not be
   re-run now — it would erase the routing.
7. **Thermal vias enlarged:** `build_pcb.py` opens the ESP32 and MCP9600 thermal vias
   from 0.2 to 0.3 mm drill (JLCPCB's standard 2-layer minimum). DRC reports these four
   footprints as differing from the library, which is expected. Don't run "Update
   footprints from library" on U4–U7, or the vias go back to 0.2 mm.
8. **RXD0 is not connected.** UART0 RX (ESP32 pad 36) couldn't be routed to the
   expansion header without cutting the ground plane under the module, so it was
   dropped; J2 pin 4 is unused. TXD0 (boot log) is still on J2 pin 3, and native
   USB handles flashing and the serial console.
9. **Expansion header J2 is left unpopulated** (user's choice). Its footprint stays on the
   board, so a 1×10 2.54 mm header can be hand-soldered later if the spare GPIO or the
   TXD0 boot log is needed. It has no LCSC part, so it's already in `bom_not_assembled.csv`.
10. **O2 heater is under 18 W** (user's sensor), so the 3 A fuse, the 3 A JST XH
   connector and a 12 V 3 A supply are adequate.

## Ordering files (JLCPCB)

Generated 2026-12-29 into `fab/`:

- `kilnmonitor-s3-gerbers.zip`: Gerbers (F/B copper, paste, silk, mask, Edge.Cuts) and
  Excellon drill files (separate PTH/NPTH), from `kicad-cli pcb export gerbers/drill`.
- `bom_jlcpcb.csv`: copy of `bom_jlcpcb.csv` (108 parts), from `make_bom.py`.
- `cpl_jlcpcb.csv`: placement file, from `make_cpl.py` (run with KiCad's bundled Python).
  `cpl_corrections.csv` holds the rotation/origin offset that maps each KiCad footprint onto
  the EasyEDA footprint JLCPCB places with; every entry was found by matching pads, not guessed.

Order options: 2 layers, 1.6 mm, HASL lead-free or ENIG, top-side Standard PCBA (the barrel jack,
J3 and J7 are through-hole). In JLCPCB's placement preview, check the polarity of D1–D9, the LED
D5 and the ICs before confirming.

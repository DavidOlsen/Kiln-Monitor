"""KilnMonitor S3 board — circuit description (SKiDL).

Run:  .venv/bin/python kilnmonitor_s3.py
Writes: kilnmonitor_s3.net (import into KiCad PCB editor) and runs SKiDL ERC.
        With --sch, also tries to draw a KiCad schematic (needs `schematizer`).

See DESIGN.md for the reasoning behind each block. Every part carries an
LCSC field for JLCPCB assembly; parts with DNP=1 are fitted only for the
MCP9601 option (see "Thermocouple channels").
"""

import os
import sys
from pathlib import Path

HERE = Path(__file__).parent
KICAD = "/Applications/KiCad/KiCad.app/Contents/SharedSupport"
os.environ.setdefault("KICAD10_SYMBOL_DIR", f"{KICAD}/symbols")
os.environ.setdefault("KICAD_SYMBOL_DIR", f"{KICAD}/symbols")
os.environ.setdefault("KICAD10_FOOTPRINT_DIR", f"{KICAD}/footprints")

from skidl import (  # noqa: E402
    ERC, KICAD10, TEMPLATE, Group, Net, Part, Pin, generate_netlist, lib_search_paths,
    set_default_tool, POWER,
)

set_default_tool(KICAD10)
import builtins  # noqa: E402
NC = builtins.NC  # SKiDL installs its no-connect net as a builtin
lib_search_paths[KICAD10].append(str(HERE / "lib"))

# ---------------------------------------------------------------------------
# Part helpers
# ---------------------------------------------------------------------------
FP_R0603 = "Resistor_SMD:R_0603_1608Metric"
FP_C0603 = "Capacitor_SMD:C_0603_1608Metric"
FP_C0805 = "Capacitor_SMD:C_0805_2012Metric"
FP_C1206 = "Capacitor_SMD:C_1206_3216Metric"

R_LCSC = {
    "0": "C21189", "100": "C22775", "1k": "C21190", "4.7k": "C23162", "5.1k": "C23186",
    "10k": "C25804", "22k": "C31850", "47k": "C25819", "56k": "C23206", "100k": "C25803",
    "487k": "C23183", "2M": "C22976", "2.49M": "C270940", "10M": "C7250",
}
C_LCSC = {  # value -> (footprint, LCSC)
    "10nF": (FP_C0603, "C57112"), "100nF": (FP_C0603, "C14663"), "1uF": (FP_C0603, "C15849"),
    "4.7uF": (FP_C0603, "C19666"), "10uF": (FP_C0603, "C19702"),          # 10 V: 3V3/5V rails only
    "10uF/50V": (FP_C1206, "C13585"), "22uF/25V": (FP_C0805, "C45783"),
}

_r = Part("Device", "R", dest=TEMPLATE, footprint=FP_R0603)
_c = Part("Device", "C", dest=TEMPLATE)


def R(value, a, b, dnp=False, ref=None):
    r = _r(value=value)
    r.fields["LCSC"] = R_LCSC[value]
    if dnp:
        r.fields["DNP"] = "1"
    if ref:
        r.ref = ref
    r[1] += a
    r[2] += b
    return r


def C(value, a, b):
    fp, lcsc = C_LCSC[value]
    c = _c(value=value, footprint=fp)
    c.fields["LCSC"] = lcsc
    c[1] += a
    c[2] += b
    return c


def part(lib, name, lcsc, footprint=None, value=None):
    kw = {}
    if footprint:
        kw["footprint"] = footprint
    if value:
        kw["value"] = value
    p = Part(lib, name, **kw)
    p.fields["LCSC"] = lcsc
    if lib == "jlc":  # EasyEDA-converted symbols leave pin types unspecified
        for pin in p.pins:
            pin.func = Pin.types.PASSIVE
    return p


# ---------------------------------------------------------------------------
# Nets
# ---------------------------------------------------------------------------
GND = Net("GND"); GND.drive = POWER
VIN_RAW = Net("VIN_RAW")          # barrel jack +, before protection
VIN_F = Net("VIN_F")              # after fuse
VIN12 = Net("+12V"); VIN12.drive = POWER
V5_BUCK = Net("+5V_BUCK")
VBUS = Net("VBUS")
V5 = Net("+5V"); V5.drive = POWER
V3 = Net("+3V3"); V3.drive = POWER
V3A = Net("+3V3A"); V3A.drive = POWER
SDA, SCL = Net("I2C_SDA"), Net("I2C_SCL")

# ---------------------------------------------------------------------------
# Power input: 12 V barrel jack -> polyfuse -> reverse-polarity P-FET -> TVS
# ---------------------------------------------------------------------------
# Footprint/symbol from JLC's EasyEDA library (easyeda2kicad C111567).
# DC-005 convention: pin 1 = centre pin (+), pins 2/3 = sleeve/switch. Confirm on the datasheet.
with Group("power"):
    J1 = part("jlc", "DC005-2.0MM", "C111567", "jlc:DC-IN-TH_DC005-T20", "DC005-T20 12V")
    J1[1] += VIN_RAW
    J1[2] += GND
    J1[3] += GND

    F1 = part("Device", "Polyfuse", "C2892380", "Fuse:Fuse_1812_4532Metric", "3A hold 24V")
    F1[1] += VIN_RAW
    F1[2] += VIN_F

    # P-FET in the + line: body diode conducts at first, then Vgs = -12 V turns it fully on.
    # Reversed input keeps it off. AO4407A Vgs(max) = +/-25 V.
    Q1 = part("Transistor_FET", "IRF7404", "C2841482", value="AO4407A")
    Q1["D"] += VIN_F
    Q1["S"] += VIN12
    R("10k", Q1["G"], GND)

    D1 = part("Device", "D_TVS", "C19077570", "Diode_SMD:D_SMB", "SMBJ15CA")
    D1[1] += VIN12
    D1[2] += GND
    C("22uF/25V", VIN12, GND)
    C("22uF/25V", VIN12, GND)

    # 12 V -> 5 V buck (AP63205WU, fixed 5 V out, 2 A)
    U1 = part("Regulator_Switching", "AP63205WU", "C2071056")
    SW5, BST5 = Net("BUCK_SW"), Net("BUCK_BST")
    U1["IN"] += VIN12
    U1["EN"] += VIN12
    U1["GND"] += GND
    U1["SW"] += SW5
    U1["BST"] += BST5
    U1["FB"] += V5_BUCK
    C("10uF/50V", VIN12, GND)
    C("100nF", VIN12, GND)
    C("100nF", BST5, SW5)
    L1 = part("Device", "L", "C78804", "Inductor_SMD:L_Sunlord_SWPA6045S", "4.7uH 3.3A")
    L1[1] += SW5
    L1[2] += V5_BUCK
    C("22uF/25V", V5_BUCK, GND)
    C("22uF/25V", V5_BUCK, GND)

    # 5 V OR-ing: buck and USB VBUS each through a Schottky, so neither back-feeds the other.
    D2 = part("Device", "D_Schottky", "C8678", "Diode_SMD:D_SMA", "SS34")
    D2["A"] += V5_BUCK
    D2["K"] += V5
    D3 = part("Device", "D_Schottky", "C8678", "Diode_SMD:D_SMA", "SS34")
    D3["A"] += VBUS
    D3["K"] += V5
    C("10uF", V5, GND)

    # 5 V -> 3.3 V LDO (AP7361C, 1 A, 360 mV dropout — margin after the OR-ing diode)
    U2 = part("Regulator_Linear", "AP7361C-33E", "C500795")
    U2["VI"] += V5
    U2["VO"] += V3
    U2["GND"] += GND
    C("10uF", V5, GND)
    C("22uF/25V", V3, GND)

    # Quiet analog 3.3 V for MCP9600s, ADS1115, MCP6002
    FB1 = part("Device", "FerriteBead_Small", "C80165", "Inductor_SMD:L_0603_1608Metric", "220R@100MHz")
    FB1[1] += V3
    FB1[2] += V3A
    C("10uF", V3A, GND)
    C("100nF", V3A, GND)

    # Power-good LED on 3V3
    LED_PWR = Net("LED_PWR")
    R("1k", V3, LED_PWR)
    D4 = part("Device", "LED", "C2296", "LED_SMD:LED_0805_2012Metric", "PWR")
    D4["A"] += LED_PWR
    D4["K"] += GND

# ---------------------------------------------------------------------------
# USB-C (programming / serial via the S3's native USB)
    # PWR_FLAGs tell KiCad's ERC these rails are driven (by regulators/connectors).
    for net in (GND, VIN12, V5, V3A, VBUS):
        flg = Part("power", "PWR_FLAG")
        flg[1] += net

# ---------------------------------------------------------------------------
with Group("usb"):
    J2 = part("Connector", "USB_C_Receptacle_USB2.0_16P", "C165948",
              "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12")
    USB_DP_C, USB_DN_C = Net("USB_DP_CONN"), Net("USB_DN_CONN")
    USB_DP, USB_DN = Net("USB_DP"), Net("USB_DN")
    J2["A4 A9 B4 B9"] += VBUS
    J2["A1 A12 B1 B12 SH"] += GND
    J2["A6 B6"] += USB_DP_C
    J2["A7 B7"] += USB_DN_C
    R("5.1k", J2["A5"], GND)
    R("5.1k", J2["B5"], GND)
    for pin in ("A8", "B8"):
        J2[pin] += NC  # unused

    U3 = part("Power_Protection", "USBLC6-2SC6", "C2827654",
              "Package_TO_SOT_SMD:SOT-23-6")
    U3[1] += USB_DP_C   # I/O1
    U3[6] += USB_DP     # I/O1 (through)
    U3[3] += USB_DN_C   # I/O2
    U3[4] += USB_DN     # I/O2 (through)
    U3["VBUS"] += VBUS
    U3["GND"] += GND
    C("1uF", VBUS, GND)

# ---------------------------------------------------------------------------
# ESP32-S3-WROOM-1-N16R8
# ---------------------------------------------------------------------------
with Group("mcu"):
    U4 = part("RF_Module", "ESP32-S3-WROOM-1", "C2913202", value="ESP32-S3-WROOM-1-N16R8")
    U4["3V3"] += V3
    U4["GND"] += GND
    C("22uF/25V", V3, GND)
    C("10uF", V3, GND)
    C("100nF", V3, GND)

    EN = Net("EN")
    U4["EN"] += EN
    R("10k", V3, EN)
    C("1uF", EN, GND)
    SW1 = part("Switch", "SW_Push", "C318884", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "RESET")
    SW1[1] += EN
    SW1[2] += GND

    BOOT = Net("BOOT_IO0")
    U4["IO0"] += BOOT
    R("10k", V3, BOOT)
    SW2 = part("Switch", "SW_Push", "C318884", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "BOOT")
    SW2[1] += BOOT
    SW2[2] += GND

    U4["USB_D-"] += USB_DN
    U4["USB_D+"] += USB_DP

    # I2C bus: 3x MCP9600, ADS1115, display touch controller
    U4["IO8"] += SDA
    U4["IO9"] += SCL
    R("4.7k", V3, SDA)
    R("4.7k", V3, SCL)

    TP_INT, TP_RST = Net("TP_INT"), Net("TP_RST")
    U4["IO7"] += TP_INT
    U4["IO6"] += TP_RST

    ADS_RDY = Net("ADS_RDY")
    U4["IO5"] += ADS_RDY
    R("10k", V3, ADS_RDY)

    HEAT_PWM = Net("HEATER_PWM")
    U4["IO4"] += HEAT_PWM

    LCD_SCK, LCD_MOSI, LCD_MISO = Net("LCD_SCK"), Net("LCD_MOSI"), Net("LCD_MISO")
    LCD_CS, LCD_DC, LCD_RST, LCD_BL, SD_CS = (Net(n) for n in ("LCD_CS", "LCD_DC", "LCD_RST", "LCD_BL", "SD_CS"))
    U4["IO12"] += LCD_SCK
    U4["IO11"] += LCD_MOSI
    U4["IO13"] += LCD_MISO
    U4["IO10"] += LCD_CS
    U4["IO14"] += LCD_DC
    U4["IO21"] += LCD_RST
    U4["IO47"] += LCD_BL
    U4["IO15"] += SD_CS

    LED_STAT = Net("LED_STATUS")
    U4["IO48"] += LED_STAT
    LED_STAT_A = Net("LED_STATUS_A")
    R("1k", LED_STAT, LED_STAT_A)
    D5 = part("Device", "LED", "C2296", "LED_SMD:LED_0805_2012Metric", "STATUS")
    D5["A"] += LED_STAT_A
    D5["K"] += GND

    BUZ = Net("BUZZER")
    U4["IO2"] += BUZ

    # Expansion header: UART0 TX for boot logs + spare GPIO. RXD0 is left
    # unconnected (couldn't be routed without cutting the ground plane under
    # the module; native USB covers flashing and the console). J2 pin 4 is spare.
    TXD0 = Net("TXD0")
    U4["TXD0"] += TXD0
    U4["RXD0"] += NC
    spare = {n: Net(f"EXP_{n}") for n in ("IO1", "IO16", "IO17", "IO18", "IO38", "IO39")}
    for n, net in spare.items():
        U4[n] += net
    J3 = part("Connector_Generic", "Conn_01x10", "C2897377",
              "Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical", "EXPANSION")
    J3.fields["LCSC"] = ""  # plain 2.54 mm header; hand-fit or add an LCSC header part
    for i, net in enumerate([V3, GND, TXD0, NC, *spare.values()], start=1):
        J3[i] += net

    # Strapping / unused module pins: IO3, IO45, IO46 (strapping),
    # IO35-37 (octal PSRAM on N16R8), IO40-42 (spare, not broken out).
    for n in ("IO3", "IO45", "IO46", "IO35", "IO36", "IO37", "IO40", "IO41", "IO42"):
        U4[n] += NC

# ---------------------------------------------------------------------------
# Buzzer (magnetic, 3 V) on a low-side N-FET
# ---------------------------------------------------------------------------
with Group("buzzer"):
    BUZ_N = Net("BUZZER_N")
    Q3 = part("Transistor_FET", "AO3400A", "C20917", "Package_TO_SOT_SMD:SOT-23")
    Q3["G"] += BUZ
    Q3["S"] += GND
    Q3["D"] += BUZ_N
    R("100k", BUZ, GND)
    BZ1 = part("jlc", "MLT-5020", "C94598", "jlc:BUZ-SMD_L5.0-W5.5-P4.60", "MLT-5020")
    BZ1[1] += V3      # +
    BZ1[2] += BUZ_N   # -
    BZ1[3] += NC
    D6 = part("Device", "D", "C81598", "Diode_SMD:D_SOD-123", "1N4148W")
    D6["A"] += BUZ_N
    D6["K"] += V3

# ---------------------------------------------------------------------------
# Display header (off-board 3.5" ST7796 SPI + FT6336 touch). Pin order matches
# common MSP3521-style modules — verify against the module actually bought.
# ---------------------------------------------------------------------------
with Group("display"):
    DISP_VCC = Net("DISP_VCC")
    # The chosen 3.5" module has its own 3.3 V LDO and recommends 5 V on VCC
    # (at 3.3 V the backlight is dimmer). Its logic goes through a 74LVC245, so
    # 3.3 V signals are fine either way.
    R("0", V3, DISP_VCC, dnp=True, ref="R_DVCC3")   # fit instead for a 3.3 V-only module
    R("0", V5, DISP_VCC, ref="R_DVCC5")             # 5 V VCC (default)
    C("10uF", DISP_VCC, GND)
    J4 = part("Connector_Generic", "Conn_01x14", "C2905420",
              "Connector_PinSocket_2.54mm:PinSocket_1x14_P2.54mm_Vertical", "DISPLAY")
    for i, net in enumerate([DISP_VCC, GND, LCD_CS, LCD_RST, LCD_DC, LCD_MOSI, LCD_SCK,
                             LCD_BL, LCD_MISO, SCL, TP_RST, SDA, TP_INT, SD_CS], start=1):
        J4[i] += net

# ---------------------------------------------------------------------------
# Thermocouple channels: 3x MCP9600. Pins 6, 7 and 9 are tied to GND, as the
# MCP9600 datasheet requires (DS20005426F Table 3-1), so MCP9601 can no longer be fitted.
# Input network copied from Adafruit's MCP9600/MCP9601 breakouts.
# Address: ADDR=VDD -> 0x67; 10k/47k -> 0x66; 10k/22k -> 0x65.
# ---------------------------------------------------------------------------
with Group("thermocouples"):
    for ch, (addr, rlow) in enumerate([(0x67, None), (0x66, "47k"), (0x65, "22k")], start=1):
        U = part("kilnmonitor", "MCP960x", "C220851", value="MCP9600-E/MX")
        U["VDD"] += V3A
        U["GND"] += GND
        U["EP"] += GND
        U["SDA"] += SDA
        U["SCL"] += SCL
        C("100nF", V3A, GND)
        C("1uF", V3A, GND)

        ADDR = Net(f"TC{ch}_ADDR")
        U["ADDR"] += ADDR
        R("10k", V3A, ADDR)
        if rlow:
            R(rlow, ADDR, GND)

        for a in ("ALRT1", "ALRT2", "ALRT3", "ALRT4"):
            U[a] += NC
        # MCP9600: pins 6, 7, 9 "must be tied to Ground" (DS20005426F Table 3-1)
        U["VSENSE/GND(9600)"] += GND
        U["SC_ALRT/GND(9600)"] += GND
        U["OC_ALRT/GND(9600)"] += GND

        TCP, TCN = Net(f"TC{ch}_P"), Net(f"TC{ch}_N")         # at the jack
        VSN, TMN = Net(f"TC{ch}_PF"), Net(f"TC{ch}_NF")       # after ferrites
        INP, INN = Net(f"TC{ch}_VINP"), Net(f"TC{ch}_VINN")   # at the chip
        U["VIN+"] += INP
        U["VIN-"] += INN
        J = part("Connector_Generic", "Conn_01x02", "", "kilnmonitor:TC_Jack_Mini_PCB",
                 f"TC{ch} Type K")
        J.fields["Note"] = "Hand-solder mini Type-K PCB jack (e.g. Omega PCC-SMP-K); not a JLC part"
        J[1] += TCP
        J[2] += TCN
        for a, b in ((TCP, VSN), (TCN, TMN)):
            fb = part("Device", "FerriteBead_Small", "C80165", "Inductor_SMD:L_0603_1608Metric", "220R@100MHz")
            fb[1] += a
            fb[2] += b
        R("100", VSN, INP)
        R("100", TMN, INN)
        C("100nF", INP, INN)

        # Not fitted. The 0 ohm was the MCP9601 VSENSE link; pin 6 is now GND, so it
        # must never be fitted (it would short TC+ to ground). It stays only so the
        # board's reference numbers don't shift. The bias resistors below remain an
        # optional open-circuit detect network (DS20005426F Figure 6-9).
        R("0", VSN, GND, dnp=True)
        R("2M", VSN, V3A, dnp=True)
        R("2.49M", VSN, GND, dnp=True)
        R("487k", TMN, GND, dnp=True)

# ---------------------------------------------------------------------------
# O2 sensor (4-wire heated narrowband)
#   J5: 1 heater+ (12 V)  2 heater- (to FET)  3 signal  4 signal ground (VREF, isolated)
# ---------------------------------------------------------------------------
with Group("o2_sensor"):
    HTR_N, O2_SIG, O2_SGND = Net("HEATER_N"), Net("O2_SIG"), Net("O2_SGND")
    J5 = part("Connector_Generic", "Conn_01x04", "C144395",
              "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "O2 SENSOR")
    J5[1] += VIN12
    J5[2] += HTR_N
    J5[3] += O2_SIG
    J5[4] += O2_SGND

    for net in (O2_SIG, O2_SGND):
        esd = part("Device", "D_TVS", "C2827694", "Diode_SMD:D_SOD-323", "PESD5V0S1BA")
        esd[1] += net
        esd[2] += GND

    # Heater driver: low-side N-FET, gate pulled down so it is off during boot.
    Q2 = part("Transistor_FET", "IRF8721PBF-1", "C5155213", value="AO4406A")
    HTR_S, HTR_G = Net("HEATER_SHUNT"), Net("HEATER_GATE")
    Q2["D"] += HTR_N
    Q2["S"] += HTR_S
    Q2["G"] += HTR_G
    R("100", HEAT_PWM, HTR_G)
    R("10k", HTR_G, GND)
    D7 = part("Device", "D_Schottky", "C8678", "Diode_SMD:D_SMA", "SS34")
    D7["A"] += HTR_N
    D7["K"] += VIN12
    RS = part("Device", "R", "C5375467", "Resistor_SMD:R_2512_6332Metric", "20m 3W")
    RS[1] += HTR_S
    RS[2] += GND

    # VREF ~0.50 V for the sensor's signal ground: divider + MCP6002 half B
    U5 = part("Amplifier_Operational", "MCP6002-xSN", "C7377",
              "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "MCP6002T-I/SN")
    U5["V+"] += V3A
    U5["V-"] += GND
    C("100nF", V3A, GND)
    VREF_DIV, VREF_OUT = Net("VREF_DIV"), Net("VREF_OUT")
    R("56k", V3A, VREF_DIV)
    R("10k", VREF_DIV, GND)
    C("100nF", VREF_DIV, GND)
    U5[5] += VREF_DIV     # B +
    U5[6] += VREF_OUT     # B -
    U5[7] += VREF_OUT     # B out (follower)
    R("100", VREF_OUT, O2_SGND)
    C("1uF", O2_SGND, GND)

    # Signal: 10k + 100nF filter, 10M to VREF (reads 0 V when cold/open), half A follower
    O2_F, O2_BUF = Net("O2_SIG_F"), Net("O2_BUF")
    R("10k", O2_SIG, O2_F)
    C("100nF", O2_F, O2_SGND)
    R("10M", O2_F, O2_SGND)
    U5[3] += O2_F         # A +
    U5[2] += O2_BUF       # A -
    U5[1] += O2_BUF       # A out

    # ADS1115: AIN0-AIN1 differential O2, AIN2 heater current, AIN3 12 V monitor. ADDR=GND -> 0x48
    U6 = part("Analog_ADC", "ADS1115IDGS", "C37593", "Package_SO:TSSOP-10_3x3mm_P0.5mm", "ADS1115IDGSR")
    U6["VDD"] += V3A
    U6["GND"] += GND
    U6["ADDR"] += GND
    U6["SDA"] += SDA
    U6["SCL"] += SCL
    U6["ALERT/RDY"] += ADS_RDY
    C("100nF", V3A, GND)

    AIN0, AIN1, AIN2, AIN3 = Net("ADS_AIN0"), Net("ADS_AIN1"), Net("ADS_AIN2"), Net("ADS_AIN3")
    U6["AIN0"] += AIN0
    U6["AIN1"] += AIN1
    U6["AIN2"] += AIN2
    U6["AIN3"] += AIN3
    R("100", O2_BUF, AIN0)
    R("100", O2_SGND, AIN1)
    C("100nF", AIN0, AIN1)
    R("1k", HTR_S, AIN2)
    C("100nF", AIN2, GND)
    R("100k", VIN12, AIN3)
    R("10k", AIN3, GND)
    C("100nF", AIN3, GND)

# ---------------------------------------------------------------------------
# Mounting holes
# ---------------------------------------------------------------------------
with Group("mounting"):
    for _ in range(4):
        mh = Part("Mechanical", "MountingHole_Pad", footprint="MountingHole:MountingHole_3.2mm_M3_Pad_Via")
        mh.fields["LCSC"] = ""
        mh[1] += GND

# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ERC()
    generate_netlist(file_=str(HERE / "kilnmonitor_s3.net"))
    if "--sch" in sys.argv:
        from skidl import generate_schematic
        out = HERE / "schematic"
        generate_schematic(filepath=str(out), title="KilnMonitor S3",
                           auto_stub=True, flatness=0)
        # Project file + library tables so KiCad finds lib/kilnmonitor and lib/jlc.
        # Never overwrite an existing project file: it holds the PCB design
        # rules and net classes (see build_pcb.py).
        pro = out / "schematic.kicad_pro"
        if not pro.exists():
            pro.write_text('{"meta": {"filename": "schematic.kicad_pro", "version": 3}}\n')
        for table, kind, ext in (("sym-lib-table", "sym", ".kicad_sym"),
                                 ("fp-lib-table", "fp", ".pretty")):
            libs = "".join(
                f'  (lib (name "{n}")(type "KiCad")(uri "${{KIPRJMOD}}/../lib/{n}{ext}")(options "")(descr ""))\n'
                for n in ("kilnmonitor", "jlc"))
            (out / table).write_text(f"({kind}_lib_table\n  (version 7)\n{libs})\n")

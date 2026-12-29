"""First-pass component placement for the KilnMonitor S3 board.

Run with KiCad's bundled Python (it provides the pcbnew module):

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 build_pcb.py

It exports a netlist from schematic/schematic.kicad_sch, loads every footprint,
assigns nets, places parts per the floor plan below, draws the board outline
and writes schematic/schematic.kicad_pcb. Parts keep the schematic's UUID
paths, so "Update PCB from Schematic" and cross-probing work afterwards.

Re-running OVERWRITES the .kicad_pcb (and any routing in it). Once you start
routing by hand, stop using this script and use Update PCB from Schematic.

Coordinates are mm from the board's top-left corner, y pointing down.
Rotation is in degrees, counter-clockwise as seen from the top.

Floor plan (104.25 x 90 mm):
  top centre    ESP32-S3 module, antenna flush with the top edge
  top left      USB-C, ESD, reset button, module decoupling
  under module  display header J3, expansion header J2
  right edge    three Type-K jacks, an MCP9600 cluster beside each
  middle left   12 V -> 5 V buck, 5 V -> 3.3 V LDO
  bottom left   DC jack, fuse, reverse-polarity FET, TVS
  bottom centre heater MOSFET, shunt, O2 sensor connector J7
  bottom right  MCP6002 O2 buffer + ADS1115 (quiet analog corner)
"""
import subprocess
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netparse  # noqa: E402

SCH = HERE / "schematic" / "schematic.kicad_sch"
NET = HERE / "schematic" / "schematic-export.net"
OUT = HERE / "schematic" / "schematic.kicad_pcb"
SYS_FP = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
LOCAL_FP = {"kilnmonitor": HERE / "lib" / "kilnmonitor.pretty", "jlc": HERE / "lib" / "jlc.pretty"}

W, H = 104.25, 90.0         # board size, mm (TC jacks overhang the right edge by 4 mm)
OX, OY = 50.0, 50.0         # where the board's top-left corner sits on the KiCad sheet
HOLE = 4.0                  # mounting-hole inset from each edge

# ref: (x, y, rotation)
PLACE = {
    # ---- ESP32-S3 module and support (top) ----
    "U4": (34, 12.75, 0),          # module body top edge flush with board edge
    "C16": (23, 9, 90), "C15": (21, 9, 90), "C14": (18.8, 9, 90),   # 3V3 decoupling at pin 2
    "R5": (21, 13.5, 90), "C17": (23, 13.5, 90),                    # EN RC
    "SW1": (13.5, 9, 0),                                            # RESET
    "R6": (48, 20, 0), "SW2": (49, 24.5, 0),                        # BOOT (IO0)
    "D5": (56, 28, 0), "R10": (56, 31, 0),                          # status LED (IO48)
    "R7": (57, 19, 0), "R8": (57, 21, 0), "R9": (57, 23, 0),        # I2C + ADS_RDY pull-ups
    "BUZZER1": (48.5, 10, 0), "D6": (54, 10, 90),
    "Q2": (48.5, 15.5, 0), "R11": (53.5, 15.5, 90),
    # ---- USB-C (left edge, beside module pins 13/14) ----
    "J1": (4.5, 20, 270),
    "U3": (13.5, 20, 0),
    "R3": (13, 15, 0), "R4": (13, 25, 0), "C13": (17.5, 25, 90),
    "D3": (6, 30, 0),                                               # VBUS -> +5V OR-ing diode
    # ---- headers under the module ----
    "J3": (18, 31, 90),                                             # display, pin 1 at left
    "R_DVCC3": (12, 31, 0), "R_DVCC5": (12, 33.5, 0), "C18": (12, 36, 0),
    "J2": (20, 36.5, 90),                                           # expansion
    # ---- 5 V -> 3.3 V LDO and analog supply ----
    "U2": (42, 48, 0),
    "C8": (34, 46, 90), "C9": (34, 50, 90), "C10": (49.5, 46.5, 90),
    "D4": (49.5, 51, 90), "R2": (52.5, 51, 90),
    "FB1": (53.5, 46.5, 0), "C11": (57.5, 46.5, 90), "C12": (60, 46.5, 90),
    # ---- 12 V -> 5 V buck ----
    "C2": (10.5, 52.5, 0), "C1": (10.5, 55.5, 0), "C3": (10.5, 59.5, 0), "C4": (15.5, 57, 90),
    "U1": (20, 57, 0), "C5": (20, 53, 0),
    "L1": (27, 57, 0), "C6": (33.5, 55.5, 90), "C7": (36.5, 55.5, 90),
    "D2": (35, 61.5, 0),
    # ---- 12 V input (bottom left) ----
    "DC1": (11, 72, 0),            # plug opening faces the left edge
    "F1": (20.5, 72, 0), "Q1": (29.5, 72, 0), "R1": (29.5, 77.5, 0),
    "D1": (37, 72, 90),
    # ---- O2 heater driver (bottom centre) ----
    "J7": (49, 85.5, 0),           # pins 1-4 left to right: +12V, HEATER_N, O2_SIG, O2_SGND
    "Q3": (44, 79, 0), "R37": (43.5, 74, 0), "R38": (47.5, 74, 0),
    "R39": (36, 85, 0), "D9": (52.5, 78.5, 90),
    # ---- O2 analog front end + ADS1115 (bottom right) ----
    "D7": (62.5, 87, 0), "D8": (62.5, 84, 0),
    "R43": (67.5, 87, 0), "R44": (67.5, 84, 0), "C31": (67.5, 81, 0),
    "U8": (74, 82, 0), "C28": (74, 77.5, 0),
    "R40": (70, 75.5, 0), "R41": (70, 77.5, 0), "C29": (66.5, 77.5, 0),
    "R42": (78.5, 87, 0), "C30": (82, 87, 0),
    "U9": (84, 81, 90), "C32": (84, 75.5, 0),
    "R45": (79.5, 80, 90), "R46": (79.5, 84, 90), "C33": (79.5, 76, 90),
    "R47": (87.5, 76, 90), "C34": (89.5, 76, 90),
    "R48": (87.5, 80.5, 90), "R49": (89.5, 80.5, 90), "C35": (91.5, 80.5, 90),
    # ---- mounting holes ----
    "H1": (HOLE, HOLE, 0), "H2": (W - HOLE, HOLE, 0),
    "H3": (HOLE, H - HOLE, 0), "H4": (W - HOLE, H - HOLE, 0),
}

# Thermocouple channels: jack on the right edge, chip and filter just inside it.
# Jack pad 1 (TC+) lands at (92, Y); pad 2 (TC-) at (92, Y - 7.9).
TC = [  # Y, jack, U, C100n, C1u, Cfilt, FB+, FB-, R+, R-, R0(VSENSE), R2M, R2M49, R487k, ADDR refs
    (22, "J4", "U5", "C19", "C20", "C21", "FB2", "FB3", "R15", "R16", "R17", "R18", "R19", "R20", ["R14"]),
    (44, "J5", "U6", "C22", "C23", "C24", "FB4", "FB5", "R23", "R24", "R25", "R26", "R27", "R28", ["R21", "R22"]),
    (66, "J6", "U7", "C25", "C26", "C27", "FB6", "FB7", "R31", "R32", "R33", "R34", "R35", "R36", ["R29", "R30"]),
]
for Y, jk, u, cd, cb, cf, fbp, fbn, rp, rn, r0, r2m, r249, r487, addr in TC:
    PLACE.update({
        jk: (92, Y, 90),
        fbp: (85, Y, 0), fbn: (85, Y - 7.9, 0),
        rp: (81, Y, 0), rn: (81, Y - 7.9, 0),
        cf: (78, Y - 4, 90),
        # Rotated 180 deg so VIN+/VIN- (pins 2/4) face the jack; VDD (pin 8)
        # and VSENSE (pin 6) end up on the top edge, ADDR/SCL/SDA on the bottom.
        u: (72, Y - 4, 180),
        cd: (72, Y - 9, 0), cb: (68.5, Y - 9, 0),
        r0: (75.5, Y - 9, 0),
        r2m: (82.3, Y - 5.2, 0), r249: (82.3, Y - 2.7, 0), r487: (85.5, Y - 4, 0),
    })
    if len(addr) == 1:
        PLACE[addr[0]] = (72, Y + 1.8, 0)
    else:
        PLACE[addr[0]] = (70.5, Y + 1.8, 0)
        PLACE[addr[1]] = (74, Y + 1.8, 0)


# ---- JLCPCB standard 2-layer, 1.6 mm, 1 oz ----
# Hard limits are JLCPCB's capability; net classes add margin above them.
JLC = dict(track=0.127, clearance=0.127, drill=0.3, via=0.5, annular=0.13,
           hole_to_hole=0.5, hole_clearance=0.2, edge=0.3)
SILK_TEXT, SILK_THICK = 1.0, 0.15      # JLCPCB minimum legible silkscreen text

# name: (track, clearance, via dia, via drill, [net patterns])
NETCLASSES = {
    "Default":     (0.2, 0.2, 0.6, 0.3, []),
    "Power":       (0.5, 0.2, 0.6, 0.3, ["+5V", "+5V_BUCK", "+3V3", "+3V3A", "VBUS",
                                         "DISP_VCC", "Net-(U1-SW)"]),
    # 12 V input and the O2 heater loop: up to ~2 A
    "HighCurrent": (1.0, 0.3, 0.8, 0.4, ["+12V", "VIN_F", "Net-(DC1-Pad1)",
                                         "HEATER_N", "HEATER_SHUNT"]),
    # Full-speed USB: keep short and paired; impedance doesn't matter at 12 Mb/s
    "USB":         (0.3, 0.2, 0.6, 0.3, ["USB_DP", "USB_DN", "Net-(J1-D+-PadA6)",
                                         "Net-(J1-D--PadA7)"]),
}


def write_project_rules():
    """Write JLCPCB limits, net classes and router presets into schematic.kicad_pro.

    KiCad keeps these in the project file, not the .kicad_pcb. Only the keys
    below are touched; everything else in the project is preserved.
    """
    import json
    pro = OUT.with_suffix(".kicad_pro")
    p = json.loads(pro.read_text())
    ds = p["board"]["design_settings"]
    ds["rules"].update({
        "min_track_width": JLC["track"],
        "min_clearance": JLC["clearance"],
        "min_through_hole_diameter": JLC["drill"],
        "min_via_diameter": JLC["via"],
        "min_via_annular_width": JLC["annular"],
        "min_hole_to_hole": JLC["hole_to_hole"],
        "min_hole_clearance": JLC["hole_clearance"],
        "min_copper_edge_clearance": JLC["edge"],
        "min_text_height": SILK_TEXT,
        "min_text_thickness": SILK_THICK,
    })
    ds["track_widths"] = [0.0, 0.2, 0.3, 0.5, 1.0, 1.5]       # first entry = "use net class"
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0},
                            {"diameter": 0.6, "drill": 0.3},
                            {"diameter": 0.8, "drill": 0.4}]
    ns = p["net_settings"]
    default = next(c for c in ns["classes"] if c["name"] == "Default")
    classes, patterns = [], []
    for prio, (name, (tw, cl, vd, vdr, pats)) in enumerate(NETCLASSES.items()):
        c = dict(default)
        c.update(name=name, track_width=tw, clearance=cl, via_diameter=vd, via_drill=vdr)
        c["priority"] = 2147483647 if name == "Default" else prio
        if name == "USB":
            c.update(diff_pair_width=0.3, diff_pair_gap=0.2)
        classes.append(c)
        patterns += [{"netclass": name, "pattern": pat} for pat in pats]
    ns["classes"] = classes
    ns["netclass_patterns"] = patterns
    pro.write_text(json.dumps(p, indent=2) + "\n")


def add_ground_planes(board):
    """GND pour over the whole board on both layers (filled later, after the
    project rules are in place, so the fill honours them).

    Bottom (B.Cu) is meant to stay an almost unbroken reference plane; the top
    pour fills between parts and is stitched to it with vias during routing.
    The ESP32 footprint's own keep-out removes copper under the antenna.
    """
    gnd = board.FindNet("GND")
    inset = 0.0   # copper-to-edge clearance is enforced by the board rule
    outline = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((inset, inset), (W - inset, inset), (W - inset, H - inset), (inset, H - inset)):
        outline.Append(mm(x, y))
    outline.SetClosed(True)
    for layer, prio in ((pcbnew.B_Cu, 0), (pcbnew.F_Cu, 1)):
        z = pcbnew.ZONE(board)
        ls = pcbnew.LSET()
        ls.AddLayer(layer)
        z.SetLayerSet(ls)
        z.SetNet(gnd)
        z.SetZoneName(f"GND_{board.GetLayerName(layer).replace('.', '')}")
        z.Outline().AddOutline(outline)
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)   # SMD solid, through-hole relieved
        z.SetThermalReliefGap(pcbnew.FromMM(0.4))
        z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        board.Add(z)


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))


def load_fp(lib_name):
    lib, name = lib_name.split(":")
    path = LOCAL_FP.get(lib, SYS_FP / f"{lib}.pretty")
    fp = pcbnew.FootprintLoad(str(path), name)
    if fp is None:
        raise SystemExit(f"footprint not found: {lib_name}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def main():
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr",
                    "-o", str(NET), str(SCH)], check=True, capture_output=True)
    comps, nets = netparse.load(NET)

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    netinfo = {}
    for name in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        netinfo[name] = n

    missing = [r for r in comps if r not in PLACE]
    extra = [r for r in PLACE if r not in comps]
    if missing or extra:
        raise SystemExit(f"placement table mismatch. unplaced: {missing}  unknown: {extra}")

    for ref, d in sorted(comps.items()):
        fp = load_fp(d["footprint"])
        fp.SetReference(ref)
        fp.SetValue(d["value"])
        fp.SetPath(pcbnew.KIID_PATH(d["path"]))
        fp.SetSheetname(d["sheetname"].strip("/"))
        fp.SetSheetfile(d["fields"].get("Sheetfile", ""))
        for k in ("LCSC", "Description"):
            if d["fields"].get(k):
                fp.SetField(k, d["fields"][k])
                fp.GetField(k).SetVisible(False)
        if d["fields"].get("DNP") == "1":
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        x, y, rot = PLACE[ref]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(mm(x, y))
        # Small reference text (JLCPCB's minimum legible size) so labels fit
        # between 0603 parts; holes need none.
        reft = fp.Reference()
        if ref.startswith("H"):
            reft.SetVisible(False)
        elif not ref.startswith(("J", "U4", "DC", "SW")):
            reft.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(SILK_TEXT), pcbnew.FromMM(SILK_TEXT)))
            reft.SetTextThickness(pcbnew.FromMM(SILK_THICK))
        for pad in fp.Pads():
            # Thermal vias in the ESP32/QFN footprints are 0.2 mm; JLCPCB's
            # standard 2-layer minimum is 0.3 mm, so open them up.
            if 0 < pad.GetDrillSize().x < pcbnew.FromMM(0.3):
                pad.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.3), pcbnew.FromMM(0.3)))
                d_pad = max(pad.GetSize().x, pcbnew.FromMM(0.6))
                pad.SetSize(pcbnew.VECTOR2I(d_pad, d_pad))
            net = d["pins"].get(pad.GetNumber())
            if net:
                pad.SetNet(netinfo[net])
            elif ref.startswith("H"):      # mounting holes are tied to GND
                pad.SetNet(netinfo["GND"])
        board.Add(fp)

    rect = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECTANGLE)
    rect.SetStart(mm(0, 0))
    rect.SetEnd(mm(W, H))
    rect.SetLayer(pcbnew.Edge_Cuts)
    rect.SetWidth(pcbnew.FromMM(0.1))
    board.Add(rect)

    add_ground_planes(board)
    board.Save(str(OUT))
    write_project_rules()

    # Reload so the board picks up the project's rules and net classes, then
    # fill the pours. board.Save writes only the .kicad_pcb.
    board = pcbnew.LoadBoard(str(OUT))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(OUT))
    print(f"wrote {OUT.relative_to(HERE)}: {len(comps)} footprints, {len(nets)} nets, {W:g} x {H:g} mm")


if __name__ == "__main__":
    main()

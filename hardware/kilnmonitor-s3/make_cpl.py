"""Write the JLCPCB placement (CPL) file from the routed board.

JLCPCB places each part using its EasyEDA footprint, whose origin and 0-degree
orientation often differ from KiCad's. cpl_corrections.csv holds, per KiCad
footprint + LCSC part, the rotation and origin offset that map KiCad's footprint
onto EasyEDA's. They were found by matching pad numbers and positions against
the EasyEDA footprints (fetched with easyeda2kicad) on 2026-12-29.

Run with KiCad's bundled Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 make_cpl.py
-> fab/cpl_jlcpcb.csv (only parts listed in bom_jlcpcb.csv)
"""
import csv, math, re
from pathlib import Path
import pcbnew

HERE = Path(__file__).resolve().parent
board = pcbnew.LoadBoard(str(HERE / "schematic" / "schematic.kicad_pcb"))
mm = pcbnew.ToMM

lcsc_of = {}
for r in csv.DictReader(open(HERE / "bom_jlcpcb.csv")):
    for d in r["Designator"].split(","):
        lcsc_of[d.strip()] = r["LCSC Part #"]
corr = {(r["Footprint"], r["LCSC"]): (float(r["Rotation"]), float(r["OffsetX"]), float(r["OffsetY"]))
        for r in csv.DictReader(open(HERE / "cpl_corrections.csv"))}

def rot(a, p):  # KiCad convention: positive = counter-clockwise on screen, y axis down
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return (p[0] * c + p[1] * s, -p[0] * s + p[1] * c)

rows, missing = [], []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref not in lcsc_of:
        continue
    key = (str(fp.GetFPID().GetLibItemName()), lcsc_of[ref])
    if key not in corr:
        missing.append(ref)
        continue
    th, tx, ty = corr[key]
    phi = fp.GetOrientationDegrees()
    psi = (phi - th) % 360
    ox, oy = rot(psi, (tx, ty))
    x, y = mm(fp.GetPosition().x) - ox, mm(fp.GetPosition().y) - oy
    rows.append((ref, round(x, 4), round(-y, 4), "Top", round(psi, 2)))

if missing:
    raise SystemExit(f"No correction for {missing}: add their footprint/LCSC to cpl_corrections.csv")
key = lambda r: (re.sub(r"\d", "", r[0]), int(re.sub(r"\D", "", r[0]) or 0))
out = HERE / "fab" / "cpl_jlcpcb.csv"
out.parent.mkdir(exist_ok=True)
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    w.writerows(sorted(rows, key=key))
print(f"{len(rows)} parts -> {out}")

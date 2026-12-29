"""Build a JLCPCB assembly BOM (Comment, Designator, Footprint, LCSC Part #) from the netlist.

Usage: python make_bom.py [kilnmonitor_s3.net]  -> bom_jlcpcb.csv, bom_not_assembled.csv
Parts with DNP=1 or an empty LCSC field go to bom_not_assembled.csv instead.
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
net = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "kilnmonitor_s3.net"
s = net.read_text()

groups = defaultdict(list)
skipped = []
for blk in re.split(r"\n\s*\(comp\b", s.split("(components", 1)[1].split("(libparts", 1)[0])[1:]:
    ref = re.search(r'\(ref "([^"]+)"\)', blk).group(1)
    if ref.startswith("#"):
        continue
    val = re.search(r'\(value "([^"]*)"\)', blk).group(1)
    fp = re.search(r'\(footprint "([^"]*)"\)', blk).group(1).split(":")[-1]
    fields = dict(re.findall(r'\(field\s+\(name "([^"]+)"\)\s+"([^"]*)"\)', blk))
    lcsc, dnp = fields.get("LCSC", ""), fields.get("DNP", "") == "1"
    if dnp or not lcsc:
        skipped.append((ref, val, fp, lcsc, "DNP" if dnp else "no LCSC / hand-fit"))
    else:
        groups[(val, fp, lcsc)].append(ref)


def natural(r):
    m = re.match(r"([A-Za-z_]+)(\d*)", r)
    return (m.group(1), int(m.group(2) or 0))


with open(HERE / "bom_jlcpcb.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (val, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0])):
        w.writerow([val, ",".join(sorted(refs, key=natural)), fp, lcsc])

with open(HERE / "bom_not_assembled.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Value", "Footprint", "LCSC", "Reason"])
    for row in sorted(skipped, key=lambda r: natural(r[0])):
        w.writerow(row)

print(f"{sum(map(len, groups.values()))} assembled parts in {len(groups)} lines; {len(skipped)} not assembled")

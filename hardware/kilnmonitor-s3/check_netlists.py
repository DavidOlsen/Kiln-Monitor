"""Compare connectivity of two KiCad netlists (e.g. SKiDL output vs. a schematic export).

Usage: python check_netlists.py a.net b.net
Nets are compared as sets of (ref, pin) nodes, so net names don't matter.
Single-pin nets (unconnected pins) are ignored.
"""
import re
import sys


def nets(path):
    s = open(path).read()
    i = s.index("(nets")
    out = {}
    for blk in re.split(r"\(net\s*\n?\s*\(code", s[i:])[1:]:
        name = re.search(r'\(name "([^"]*)"\)', blk).group(1)
        nodes = frozenset(re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk))
        nodes = frozenset(n for n in nodes if not n[0].startswith("#"))  # PWR_FLAGs etc.
        if len(nodes) > 1:
            out[nodes] = name
    return out


a, b = nets(sys.argv[1]), nets(sys.argv[2])
only_a = [a[k] for k in a if k not in b]
only_b = [b[k] for k in b if k not in a]
print(f"{len(a)} nets vs {len(b)} nets")
print("only in first:", only_a)
print("only in second:", only_b)
sys.exit(1 if only_a or only_b else 0)

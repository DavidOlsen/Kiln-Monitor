"""Minimal parser for the SKiDL/KiCad netlist (kilnmonitor_s3.net)."""
import re
from pathlib import Path

def _tokens(s):
    return re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', s)

def _parse(tok, i=0):
    out = []
    while i < len(tok):
        t = tok[i]
        if t == "(":
            sub, i = _parse(tok, i + 1)
            out.append(sub)
        elif t == ")":
            return out, i + 1
        else:
            out.append(t[1:-1] if t.startswith('"') else t)
            i += 1
    return out, i

def _find(node, key):
    return [n for n in node if isinstance(n, list) and n and n[0] == key]

def _val(node, key):
    f = _find(node, key)
    return f[0][1] if f else None

def load(path):
    tree, _ = _parse(_tokens(Path(path).read_text()))
    exp = tree[0]
    comps = {}
    for c in _find(_find(exp, "components")[0], "comp"):
        ref = _val(c, "ref")
        sheet = _val(_find(c, "sheetpath")[0], "names").strip("/").rstrip("1") or "top"
        fields = {_val(f, "name"): (f[2] if len(f) > 2 else "") for f in _find(_find(c, "fields")[0], "field")} if _find(c, "fields") else {}
        for prop in _find(c, "property"):
            fields.setdefault(_val(prop, "name"), _val(prop, "value") or "")
        sp = _find(c, "sheetpath")[0]
        comps[ref] = dict(ref=ref, value=_val(c, "value"), footprint=_val(c, "footprint"),
                          sheet=sheet, fields=fields, pins={},
                          path=_val(sp, "tstamps") + (_val(c, "tstamps") or ""),
                          sheetname=_val(sp, "names"))
    nets = {}
    for n in _find(_find(exp, "nets")[0], "net"):
        name = _val(n, "name")
        nodes = [(_val(x, "ref"), _val(x, "pin")) for x in _find(n, "node")]
        nets[name] = nodes
        for ref, pin in nodes:
            if ref in comps:
                comps[ref]["pins"][pin] = name
    return comps, nets

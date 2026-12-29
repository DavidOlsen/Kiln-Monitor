"""Generates the project-local KiCad symbol (MCP960x) and footprint (TC jack placeholder).

Pin mapping taken from Adafruit's open-source MCP9600 and MCP9601 breakout schematics
(github.com/adafruit/Adafruit-MCP9600-PCB, Adafruit-MCP9601-PCB). Check against the
Microchip MCP960X datasheet (DS20005426) before ordering boards.
"""
import pathlib
HERE = pathlib.Path(__file__).parent

def pin(kind, x, y, rot, name, num, hide=False):
    h = "\n\t\t\t\t(hide yes)" if hide else ""
    return f'''\t\t\t(pin {kind} line
\t\t\t\t(at {x} {y} {rot})
\t\t\t\t(length 2.54){h}
\t\t\t\t(name "{name}" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "{num}" (effects (font (size 1.27 1.27))))
\t\t\t)'''

def prop(k, v, x, y, hide=False):
    h = " (hide yes)" if hide else ""
    return f'\t\t(property "{k}" "{v}" (at {x} {y} 0){h} (effects (font (size 1.27 1.27))))'

# MCP960x, MQFN-20 + EP. Pins 6/7/9 are VSENSE/SC_ALERT/OC_ALERT on MCP9601; on MCP9600
# they "must be tied to Ground" (DS20005426F Table 3-1), so they are passive here.
left  = [("passive","VIN+",2),("passive","VIN-",4),("passive","VSENSE/GND(9600)",6),("input","ADDR",16)]
right = [("bidirectional","SDA",20),("input","SCL",19),("open_collector","ALRT1",11),("open_collector","ALRT2",12),
         ("open_collector","ALRT3",14),("open_collector","ALRT4",15),("passive","SC_ALRT/GND(9600)",7),("passive","OC_ALRT/GND(9600)",9)]
gnds  = [1,3,5,10,13,17,18,21]
pins = [pin("power_in",0,15.24,270,"VDD",8)]
for i,(k,n,num) in enumerate(left):  pins.append(pin(k,-15.24,7.62-i*5.08,0,n,num))
for i,(k,n,num) in enumerate(right): pins.append(pin(k,15.24,8.89-i*2.54,180,n,num))
for i,num in enumerate(gnds): pins.append(pin("power_in",-8.89+i*2.54,-15.24,90,"GND" if num!=21 else "EP",num))
sym = f'''(kicad_symbol_lib
\t(version 20251024)
\t(generator "kilnmonitor_gen_lib")
\t(generator_version "10.0")
\t(symbol "MCP960x"
\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)
{prop("Reference","U",0,19.05)}
{prop("Value","MCP9600-E/MX",0,-19.05)}
{prop("Footprint","Package_DFN_QFN:QFN-20-1EP_5x5mm_P0.65mm_EP3.35x3.35mm_ThermalVias",0,-21.59,True)}
{prop("Datasheet","https://www.microchip.com/en-us/product/MCP9600",0,-24.13,True)}
{prop("Description","Thermocouple EMF to temperature converter, I2C. Fits MCP9600 or MCP9601 (MQFN-20 5x5).",0,0,True)}
\t\t(symbol "MCP960x_0_1"
\t\t\t(rectangle (start -12.7 12.7) (end 12.7 -12.7) (stroke (width 0.254) (type default)) (fill (type background)))
\t\t)
\t\t(symbol "MCP960x_1_1"
{chr(10).join(pins)}
\t\t)
\t)
)
'''
(HERE/"kilnmonitor.kicad_sym").write_text(sym)

# Miniature thermocouple PCB socket (the jack chosen for this board; drawing
# "Miniature PCB Socket", dimensions in mm). Footprint axes: pins along X
# (7.9 mm pitch), plug face toward +Y. Placed at 90 deg on the board, +Y faces
# the right-hand board edge.
#   body 16.6 (X) x 20.5 (Y); pins 4.25 from the rear, 16.25 behind the plug face
#   pins are round O1.3 mm (STEP model XE-1139-001), 3.7 mm below the body
#   -> 1.6 mm drill; oval 2.6 x 3.6 pads clear traces running past the pins
#   O2.7 screw hole through the body, centred between the pins, 6 mm behind the face
# Polarity from the STEP model: the TC- contact is the wider one (4.9 vs 4.4 mm
# strip, 5.1 vs 4.8 mm face slot). Seen from above with the plug face at +Y, TC-
# is at X=0 and TC+ at X=7.9, so pad 1 (TC+) is at X=7.9 and pad 2 (TC-) at X=0.
# 3D model: STEP origin is the plug-face centre, +x toward the face, body bottom
# at z=-4 -> KiCad rotate z=+90, offset (3.95, -16.25, 4) (KiCad 3D Y is up;
# checked by exporting the board to STEP: face at the edge, wide TC- contact on pad 2).
# Silk side lines stop 4.6 mm short of the plug face: the board edge sits 4 mm
# behind the face (case overhang), so silk past that would be off the board.
BX0, BX1 = 3.95 - 8.3, 3.95 + 8.3          # body sides
BY0, BY1 = -4.25, 16.25                    # rear, plug face
fp = f'''(footprint "TC_Jack_Mini_PCB"
\t(version 20241229)
\t(generator "kilnmonitor_gen_lib")
\t(layer "F.Cu")
\t(descr "Miniature thermocouple PCB socket, 2 pins 7.9 mm pitch, O2.7 mounting screw hole. Body 16.6 x 20.5 mm; pins 16.25 mm behind the plug face. Place the plug face at the board edge.")
\t(tags "thermocouple miniature socket type K")
\t(attr through_hole exclude_from_bom)
\t(property "Reference" "REF**" (at 3.95 -5.6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
\t(property "Value" "TC_Jack_K" (at 3.95 8 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
\t(fp_rect (start {BX0} {BY0}) (end {BX1} {BY1}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))
\t(fp_text user "PLUG FACE" (at 3.95 {BY1 - 1.2} 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
\t(fp_line (start {BX0 - 0.12} {BY0 - 0.12}) (end {BX1 + 0.12} {BY0 - 0.12}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
\t(fp_line (start {BX0 - 0.12} {BY0 - 0.12}) (end {BX0 - 0.12} {BY1 - 4.6}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
\t(fp_line (start {BX1 + 0.12} {BY0 - 0.12}) (end {BX1 + 0.12} {BY1 - 4.6}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
\t(fp_rect (start {BX0 - 0.25} {BY0 - 0.25}) (end {BX1 + 0.25} {BY1 + 0.25}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
\t(fp_text user "+" (at 7.9 2.6 0) (layer "F.SilkS") (effects (font (size 1.2 1.2) (thickness 0.18))))
\t(fp_text user "-" (at 0 2.6 0) (layer "F.SilkS") (effects (font (size 1.2 1.2) (thickness 0.18))))
\t(pad "1" thru_hole oval (at 7.9 0) (size 2.6 3.6) (drill 1.6) (layers "*.Cu" "*.Mask"))
\t(pad "2" thru_hole oval (at 0 0) (size 2.6 3.6) (drill 1.6) (layers "*.Cu" "*.Mask"))
\t(pad "" np_thru_hole circle (at 3.95 {BY1 - 6}) (size 2.7 2.7) (drill 2.7) (layers "*.Cu" "*.Mask"))
\t(model "${{KIPRJMOD}}/../lib/3d/XE-1139-001.step" (offset (xyz 3.95 -16.25 4)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 90)))
)
'''
(HERE/"kilnmonitor.pretty"/"TC_Jack_Mini_PCB.kicad_mod").write_text(fp)
old = HERE/"kilnmonitor.pretty"/"TC_Jack_Mini_PCB_PLACEHOLDER.kicad_mod"
if old.exists():
    old.unlink()
print("ok")

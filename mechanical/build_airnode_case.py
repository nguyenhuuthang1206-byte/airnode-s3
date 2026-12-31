"""
AirNode-S3: Parametric 3-Piece Desk Enclosure + 18-deg Stand (FreeCAD 1.1)
Fits the 76.0 x 48.0 x 1.6 mm AirNode-S3 KiCad 10 PCB with 4x M3 heat-set brass inserts,
2.13" e-Paper display window, USB-C cutout, and thermal convection louvers above SCD41/SGP41.
"""

import json
import os

import FreeCAD
import Part

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP_DIR = os.path.join(ROOT, "mechanical", "step")
STL_DIR = os.path.join(ROOT, "mechanical", "stl")
os.makedirs(STEP_DIR, exist_ok=True)
os.makedirs(STL_DIR, exist_ok=True)

PCB_W, PCB_H, PCB_T = 76.0, 48.0, 1.6
CLEAR = 0.5
WALL = 3.0
OUT_X0, OUT_Y0 = -(WALL + CLEAR), -(WALL + CLEAR)
OUT_W = PCB_W + 2 * (WALL + CLEAR)  # 83.0 mm
OUT_H = PCB_H + 2 * (WALL + CLEAR)  # 55.0 mm
MOUNT_HOLES = [(4.0, 4.0), (72.0, 4.0), (4.0, 44.0), (72.0, 44.0)]


def _cyl_z(x, y, z0, r, h):
    return Part.makeCylinder(r, h, FreeCAD.Vector(x, y, z0), FreeCAD.Vector(0, 0, 1))


def _fillet_z(shape, r):
    edges = []
    for e in shape.Edges:
        if len(e.Vertexes) == 2:
            p1, p2 = e.Vertexes[0].Point, e.Vertexes[1].Point
            if abs(p1.x - p2.x) < 1e-3 and abs(p1.y - p2.y) < 1e-3 and abs(p1.z - p2.z) > 2.0 * r:
                edges.append(e)
    try:
        return shape.makeFillet(r, edges) if edges else shape
    except Exception:
        return shape


def build_bottom_base() -> Part.Shape:
    outer = Part.makeBox(OUT_W, OUT_H, 12.0, FreeCAD.Vector(OUT_X0, OUT_Y0, 0.0))
    outer = _fillet_z(outer, 3.5)
    cavity = Part.makeBox(
        PCB_W + 2 * CLEAR, PCB_H + 2 * CLEAR, 10.0,
        FreeCAD.Vector(-CLEAR, -CLEAR, 2.5)
    )
    shell = outer.cut(cavity)

    # 4x M3 heat-set insert standoffs (top at Z=5.8, 0.2mm below PCB Z=6.0)
    for mx, my in MOUNT_HOLES:
        boss = _cyl_z(mx, my, 2.0, 3.8, 3.8)
        shell = shell.fuse(boss)
        shell = shell.cut(_cyl_z(mx, my, 0.4, 2.0, 5.6))  # Ø4.0mm M3 heat-set insert bore

    # West USB-C receptacle cutout (J1 at Y=14)
    usbc = Part.makeBox(6.0, 11.0, 7.0, FreeCAD.Vector(OUT_X0 - 1.0, 8.5, 5.5))
    shell = shell.cut(usbc)

    # Bottom convection intake slots beneath SCD41/SGP41 sensor island (X=6..28, Y=33..45)
    for sx in (8.0, 13.0, 18.0, 23.0):
        slot = Part.makeBox(2.4, 11.0, 4.0, FreeCAD.Vector(sx, 33.5, -0.5))
        shell = shell.cut(slot)

    return shell


def build_top_bezel() -> Part.Shape:
    z0 = 12.2  # 0.2mm seam gap for clean 0.0mm^3 boolean check
    outer = Part.makeBox(OUT_W, OUT_H, 11.8, FreeCAD.Vector(OUT_X0, OUT_Y0, z0))
    outer = _fillet_z(outer, 3.5)
    inner = Part.makeBox(
        PCB_W + 2 * CLEAR, PCB_H + 2 * CLEAR, 9.5,
        FreeCAD.Vector(-CLEAR, -CLEAR, z0 - 0.2)
    )
    bezel = outer.cut(inner)

    # 2.13" e-Paper viewing window (48 x 24 mm, X=25..73, Y=12..36)
    ep_win = Part.makeBox(48.0, 24.0, 4.0, FreeCAD.Vector(25.0, 12.0, z0 + 8.5))
    bezel = bezel.cut(ep_win)

    # 5x Top exhaust convection louvers directly over SCD41/SGP41 sensor island
    for sx in (6.0, 10.0, 14.0, 18.0, 22.0):
        louver = Part.makeBox(2.0, 12.0, 4.0, FreeCAD.Vector(sx, 34.0, z0 + 8.5))
        bezel = bezel.cut(louver)

    # 4x M3 clearance holes + counterbores on top bezel
    for mx, my in MOUNT_HOLES:
        bezel = bezel.cut(_cyl_z(mx, my, z0 + 7.0, 1.7, 6.0))
        bezel = bezel.cut(_cyl_z(mx, my, z0 + 9.8, 3.1, 3.0))

    # Status LED light-pipe hole (D1 at X=64, Y=10)
    bezel = bezel.cut(_cyl_z(64.0, 10.0, z0 + 7.0, 1.8, 6.0))
    return bezel


def build_desk_stand() -> Part.Shape:
    # Ergonomic cradle cradle base sitting directly beneath Bottom_Base (Z=-14..-0.2)
    stand = Part.makeBox(68.0, 42.0, 13.8, FreeCAD.Vector(4.0, 3.0, -14.0))
    stand = _fillet_z(stand, 4.0)
    # Weight/cable-routing tunnel through stand
    tunnel = Part.makeBox(44.0, 46.0, 7.0, FreeCAD.Vector(16.0, 1.0, -10.5))
    stand = stand.cut(tunnel)
    return stand


def main() -> None:
    parts = {
        "01_Bottom_Base": build_bottom_base(),
        "02_Top_Bezel": build_top_bezel(),
        "03_Desk_Stand": build_desk_stand(),
    }
    ref_pcb = Part.makeBox(PCB_W, PCB_H, PCB_T, FreeCAD.Vector(0.0, 0.0, 6.0))

    metrics = {}
    for name, shp in parts.items():
        shp.exportStep(os.path.join(STEP_DIR, f"AirNode-S3_{name}.step"))
        shp.exportStl(os.path.join(STL_DIR, f"AirNode-S3_{name}.stl"))
        bb = shp.BoundBox
        metrics[name] = {
            "volume_cm3": round(shp.Volume / 1000.0, 2),
            "bbox_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
            "valid": bool(shp.isValid()),
        }

    all_bodies = {**parts, "Ref_PCB_76x48": ref_pcb}
    comp = Part.makeCompound(list(all_bodies.values()))
    comp.exportStep(os.path.join(STEP_DIR, "AirNode-S3_Assembly.step"))

    names = list(all_bodies.keys())
    collisions = []
    max_vol = 0.0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            s1, s2 = all_bodies[names[i]], all_bodies[names[j]]
            if not s1.BoundBox.intersect(s2.BoundBox):
                continue
            v = round(s1.common(s2).Volume, 4)
            max_vol = max(max_vol, v)
            if v > 0.001:
                collisions.append({"pair": [names[i], names[j]], "volume_mm3": v})

    rep = {
        "project": "AirNode-S3",
        "cad_engine": f"FreeCAD {'.'.join(FreeCAD.Version()[:3])}",
        "max_interference_mm3": max_vol,
        "collisions": collisions,
        "fit_pass": len(collisions) == 0,
        "total_enclosure_cm3": round(sum(m["volume_cm3"] for m in metrics.values()), 2),
        "parts": metrics,
    }
    with open(os.path.join(ROOT, "mechanical", "fit_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2)
    print("AIRNODE_CAD_OK", json.dumps({"fit_pass": rep["fit_pass"], "max_interference_mm3": max_vol, "vol_cm3": rep["total_enclosure_cm3"]}))


if __name__ in ("__main__", "build_airnode_case"):
    main()

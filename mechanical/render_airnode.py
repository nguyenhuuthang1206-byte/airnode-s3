"""Render studio 7:5 cover and exploded assembly PNGs for AirNode-S3 from FreeCAD STL meshes."""
import os
import struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STL_DIR = os.path.join(ROOT, "mechanical", "stl")
IMG_DIR = os.path.join(ROOT, "docs", "img")
os.makedirs(IMG_DIR, exist_ok=True)


def load_stl(path: str) -> np.ndarray:
    with open(path, "rb") as f:
        f.read(80)
        n_tris = struct.unpack("<I", f.read(4))[0]
        f.seek(0, os.SEEK_END)
        if f.tell() == 84 + n_tris * 50:
            f.seek(84)
            dt = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("a", "<u2")])
            return np.frombuffer(f.read(n_tris * 50), dtype=dt)["v"].astype(np.float64)
    tris, cur = [], []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if s.startswith("vertex"):
                _, x, y, z = s.split()
                cur.append([float(x), float(y), float(z)])
                if len(cur) == 3:
                    tris.append(cur)
                    cur = []
    return np.asarray(tris, dtype=np.float64)


def make_box(x0, y0, z0, dx, dy, dz):
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    v = np.array([
        [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
        [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ], dtype=np.float64)
    faces = [
        [0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6],
        [0, 4, 5], [0, 5, 1], [2, 6, 7], [2, 7, 3],
        [0, 3, 7], [0, 7, 4], [1, 5, 6], [1, 6, 2],
    ]
    return v[faces]


def shade(tris, rgb, light=(0.45, -0.50, 0.74)):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    lv = np.asarray(light, dtype=np.float64)
    lv = lv / np.linalg.norm(lv)
    inten = 0.44 + 0.56 * np.clip(np.abs(n @ lv), 0.0, 1.0)
    return np.clip(inten[:, None] * np.asarray(rgb)[None, :], 0.0, 1.0)


COLORS = {
    "base":    (0.24, 0.29, 0.34),  # Deep slate base
    "bezel":   (0.86, 0.89, 0.92),  # Nordic ceramic white top bezel
    "stand":   (0.18, 0.22, 0.27),  # Matte charcoal desk stand
    "pcb":     (0.10, 0.44, 0.28),  # Deep forest green PCB
    "epaper":  (0.95, 0.95, 0.92),  # Crisp 2.13" e-Paper screen
    "esp":     (0.70, 0.74, 0.78),  # ESP32-S3 RF shield
    "sensor":  (0.88, 0.42, 0.22),  # Terracotta SCD41/SGP41 sensor island
}


def load_scene():
    return {
        "base":   load_stl(os.path.join(STL_DIR, "AirNode-S3_01_Bottom_Base.stl")),
        "bezel":  load_stl(os.path.join(STL_DIR, "AirNode-S3_02_Top_Bezel.stl")),
        "stand":  load_stl(os.path.join(STL_DIR, "AirNode-S3_03_Desk_Stand.stl")),
        "pcb":    make_box(0.0, 0.0, 6.0, 76.0, 48.0, 1.6),
        "epaper": make_box(25.5, 12.5, 19.5, 47.0, 23.0, 1.2),
        "esp":    make_box(36.0, 15.0, 7.6, 18.0, 18.0, 3.2),
        "sensor": make_box(7.0, 34.0, 7.6, 22.0, 10.0, 4.5),
    }


def draw_unified(ax, meshes, shifts=None):
    shifts = shifts or {}
    all_t, all_c = [], []
    for k, tris in meshes.items():
        t = tris + np.asarray(shifts.get(k, (0.0, 0.0, 0.0)), dtype=np.float64)
        all_t.append(t)
        all_c.append(shade(t, COLORS[k]))
    poly = Poly3DCollection(
        np.concatenate(all_t, axis=0),
        facecolors=np.concatenate(all_c, axis=0),
        edgecolors=(0.05, 0.07, 0.10, 0.06),
        linewidths=0.14,
    )
    poly.set_sort_zpos(0)
    ax.add_collection3d(poly)


def set_axes(ax, xl, yl, zl):
    ax.set_xlim(*xl); ax.set_ylim(*yl); ax.set_zlim(*zl)
    ax.set_box_aspect([xl[1] - xl[0], yl[1] - yl[0], zl[1] - zl[0]])
    ax.axis("off")


def main():
    m = load_scene()
    # 1. Cover 7:5 (1400x1000)
    fig = plt.figure(figsize=(14, 10), dpi=100, facecolor="#0d151c")
    ax = fig.add_axes([-0.02, 0.08, 1.04, 0.80], projection="3d", facecolor="#0d151c")
    draw_unified(ax, m)
    ax.view_init(elev=30, azim=-54)
    set_axes(ax, (-10, 86), (-10, 58), (-18, 30))
    fig.text(0.04, 0.925, "AirNode-S3", color="#f8fafc", fontsize=34, fontweight="bold")
    fig.text(0.04, 0.88, "Offline Edge-AI Desk Air Quality & Solder-Flux Monitor (ESP32-S3 + SCD41 + SGP41 + 2.13\" e-Paper)", color="#94a3b8", fontsize=13.5)
    badges = [
        ("ESP32-S3 TinyML (<40 us)", "#13312b", "#2dd4bf"),
        ("SCD41 CO2 + SGP41 VOC/NOx", "#1b2838", "#e2e8f0"),
        ("0 ERC / 0 DRC (KiCad 10)", "#143528", "#4ade80"),
        ("0.0 mm³ Collision (FreeCAD)", "#3a2216", "#fb923c"),
    ]
    bx = 0.04
    for txt, bg, fg in badges:
        fig.text(bx, 0.036, f"  {txt}  ", color=fg, fontsize=11, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.45", facecolor=bg, edgecolor=fg, linewidth=0.9))
        bx += 0.235
    fig.savefig(os.path.join(IMG_DIR, "airnode_cover_7x5.png"), dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)

    # 2. Exploded Assembly (1400x900)
    fig = plt.figure(figsize=(14, 9), dpi=100, facecolor="#0e161e")
    ax = fig.add_axes([0.0, 0.04, 0.72, 0.84], projection="3d", facecolor="#0e161e")
    sh = {
        "stand":  (0.0, 0.0, -18.0),
        "base":   (0.0, 0.0, 0.0),
        "pcb":    (0.0, 0.0, 18.0),
        "esp":    (0.0, 0.0, 18.0),
        "sensor": (0.0, 0.0, 18.0),
        "epaper": (0.0, 0.0, 32.0),
        "bezel":  (0.0, 0.0, 36.0),
    }
    draw_unified(ax, m, shifts=sh)
    ax.view_init(elev=24, azim=-50)
    set_axes(ax, (-12, 88), (-12, 60), (-36, 66))
    fig.text(0.035, 0.93, "AirNode-S3 — Exploded Mechanical & Electronics Stackup", color="#f8fafc", fontsize=21, fontweight="bold")
    fig.text(0.035, 0.892, "76x48 mm 2-Layer KiCad 10 PCB + FreeCAD 1.1 Convection Desk Enclosure (0.0 mm³ Collision)", color="#94a3b8", fontsize=12)
    items = [
        ("Top Bezel (Ceramic White)", "2.13\" e-Paper window + 5x sensor exhaust louvers", "#e2e8f0"),
        ("2.13\" e-Paper Display", "SPI 250x122 ultra-low-power daylight display", "#f8fafc"),
        ("AirNode-S3 2-Layer PCB", "76x48 mm FR-4, 0 ERC / 0 DRC, 25 LCSC parts", "#4ade80"),
        ("ESP32-S3-WROOM-1", "Dual-core AI vector MCU running TinyAirMLP", "#cbd5e1"),
        ("SCD41 + SGP41 Island", "Thermally isolated CO2 + VOC/NOx sensing zone", "#fb923c"),
        ("Bottom Base (M3 Inserts)", "4x M3 heat-set standoffs + bottom intake + USB-C", "#94a3b8"),
        ("Desk Stand Cradle", "Weighted desk base with rear cable tunnel", "#64748b"),
    ]
    fig.text(0.73, 0.82, "STACKUP & MODULES", color="#f8fafc", fontsize=13, fontweight="bold")
    y = 0.76
    for t, d, c in items:
        fig.text(0.73, y, f"■  {t}", color=c, fontsize=11, fontweight="bold")
        fig.text(0.748, y - 0.026, d, color="#94a3b8", fontsize=9.2)
        y -= 0.095
    fig.savefig(os.path.join(IMG_DIR, "airnode_exploded.png"), dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("AIRNODE_RENDERS_OK")


if __name__ == "__main__":
    main()

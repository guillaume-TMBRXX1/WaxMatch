"""Outils de géométrie : profils 2D, extrusion, texte, export STL."""

from __future__ import annotations

import math

import numpy as np
import trimesh
from manifold3d import CrossSection, FillRule, Manifold, OpType

CIRCLE_SEG = 96


def circle(r: float, n: int = CIRCLE_SEG, x: float = 0.0, y: float = 0.0) -> CrossSection:
    return CrossSection.circle(r, n).translate((x, y))


def ring(r_out: float, r_in: float, n: int = 256) -> CrossSection:
    return circle(r_out, n) - circle(r_in, n)


def rect(w: float, h: float, x: float = 0.0, y: float = 0.0, angle_deg: float = 0.0) -> CrossSection:
    cs = CrossSection.square((w, h), center=True)
    if angle_deg:
        cs = cs.rotate(angle_deg)
    return cs.translate((x, y))


def polys(contours: list[np.ndarray]) -> CrossSection:
    """Plusieurs contours disjoints (orientés au besoin) en une seule section."""
    fixed = []
    for c in contours:
        c = np.asarray(c, dtype=float)
        x, y = c[:, 0], c[:, 1]
        if 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
            c = c[::-1]
        fixed.append(c)
    return CrossSection(fixed, FillRule.Positive)


def oriented_rects(cx, cy, angles, w: float, h: float) -> CrossSection:
    """Rectangles w (radial) × h (tangentiel) centrés en (cx, cy), tournés de angles (rad)."""
    cx, cy, angles = map(np.asarray, (cx, cy, angles))
    base = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    c, s = np.cos(angles), np.sin(angles)
    out = []
    for i in range(len(cx)):
        rot = np.array([[c[i], -s[i]], [s[i], c[i]]])
        out.append(base @ rot.T + (cx[i], cy[i]))
    return polys(out)


def text(s: str, size: float, x: float = 0.0, y: float = 0.0, angle_deg: float = 0.0) -> CrossSection:
    """Texte centré en (x, y), en contours fermés (police DejaVu Sans Bold)."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    if not s.strip():
        return CrossSection()
    tp = TextPath((0, 0), s, size=size, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    contours = [p for p in tp.to_polygons(closed_only=True) if len(p) >= 3]
    cs = CrossSection([np.asarray(p, dtype=float) for p in contours], FillRule.EvenOdd)
    (x0, y0, x1, y1) = cs.bounds()
    cs = cs.translate((-(x0 + x1) / 2, -(y0 + y1) / 2))
    if angle_deg:
        cs = cs.rotate(angle_deg)
    return cs.translate((x, y))


def arc_text(s: str, size: float, radius: float, center_deg: float = 90.0) -> CrossSection:
    """Texte disposé sur un arc (lisible de l'extérieur), centré sur center_deg."""
    if not s:
        return CrossSection()
    widths = [max(size * 0.35, text(ch, size).bounds()[2] - text(ch, size).bounds()[0]) if ch != " " else size * 0.4
              for ch in s]
    gap = size * 0.12
    total = sum(widths) + gap * (len(s) - 1)
    ang = math.radians(center_deg) + (total / 2) / radius
    out = CrossSection()
    for ch, w in zip(s, widths):
        mid = ang - (w / 2) / radius
        if ch != " ":
            out += text(ch, size).rotate(math.degrees(mid) - 90).translate(
                (radius * math.cos(mid), radius * math.sin(mid)))
        ang -= (w + gap) / radius
    return out


def extrude(cs: CrossSection, h: float, z: float = 0.0) -> Manifold:
    return cs.extrude(h).translate((0, 0, z))


def union(parts: list[Manifold]) -> Manifold:
    parts = [p for p in parts if not p.is_empty()]
    return Manifold.batch_boolean(parts, OpType.Add) if parts else Manifold()


def cylinder(r: float, h: float, x: float = 0, y: float = 0, z: float = 0, n: int = CIRCLE_SEG) -> Manifold:
    return extrude(circle(r, n, x, y), h, z)


def box(sx, sy, sz, x=0.0, y=0.0, z=0.0) -> Manifold:
    """Pavé de coin bas (x, y, z) − centré en x/y si demandé par l'appelant."""
    return Manifold.cube((sx, sy, sz)).translate((x, y, z))


def to_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                           faces=np.asarray(mesh.tri_verts), process=False)


def save_stl(m: Manifold, path) -> trimesh.Trimesh:
    tm = to_trimesh(m)
    tm.export(str(path))
    return tm

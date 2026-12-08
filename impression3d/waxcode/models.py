"""Modèles 3D : supports (disques) et lecteurs.

Repère commun : centre du disque en (0, 0), dessus de la platine en z = 0. La
tête de lecture est sur l'axe +x. Le disque tourne dans le sens horaire (vu de
dessus) : les cases défilent donc sous la tête dans l'ordre des angles croissants
(sens trigonométrique, dans le repère du disque).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

from . import geometry as g

# ---------------------------------------------------------------------------
# Disque optique en spirale (WaxCode-S)
# ---------------------------------------------------------------------------


@dataclass
class OpticalDiscSpec:
    name: str = "disque_optique_45t"
    diameter: float = 175.0
    thickness: float = 2.0
    label_r: float = 21.0  # zone d'étiquette (posée sur le moyeu de r = 20)
    groove_w: float = 1.0  # sillon de guidage que suit la pointe
    groove_d: float = 0.7
    turn_pitch: float = 6.4  # écart entre deux tours de spirale
    row_offsets: tuple = (1.6, 3.2, 4.8)  # horloge, bit A, bit B (vers le centre)
    hole_r: float = 0.9  # taille radiale d'un trou (parois de 0,65 mm entre rangs)
    hole_t: float = 1.2  # taille tangentielle d'un trou
    slot_pitch: float = 2.4  # pas des cases, mesuré sur le rang le plus intérieur
    rim_w: float = 1.5
    rim_h: float = 1.0
    center_d: float = 7.3
    drive_r: float = 13.0
    drive_d: float = 3.3
    lead_in: int = 12
    title: str = ""

    @property
    def R(self) -> float:
        return self.diameter / 2


@dataclass
class SpiralLayout:
    spec: OpticalDiscSpec
    r0: float  # rayon du sillon à θ = 0 (première case)
    theta_end: float
    slot_theta: np.ndarray  # angle de chaque case
    r_lock: float

    def r_groove(self, theta):
        return self.r0 - self.spec.turn_pitch * np.asarray(theta) / (2 * math.pi)

    @property
    def n_slots(self) -> int:
        return len(self.slot_theta)


def spiral_layout(spec: OpticalDiscSpec) -> SpiralLayout:
    r_edge = spec.R - spec.rim_w - 2.0  # début de l'amorce du sillon
    r0 = r_edge - 1.2
    r_lock = spec.label_r + 1.0
    rB = spec.row_offsets[-1]
    g_min = r_lock + 1.3 + rB
    theta_end = (r0 - g_min) * 2 * math.pi / spec.turn_pitch
    th = np.linspace(0, theta_end, 200_000)
    r_in = r0 - spec.turn_pitch * th / (2 * math.pi) - rB
    s = np.concatenate([[0], np.cumsum(0.5 * (r_in[1:] + r_in[:-1]) * np.diff(th))])
    n = int(s[-1] // spec.slot_pitch)
    slot_theta = np.interp((np.arange(n) + 0.5) * spec.slot_pitch, s, th)
    return SpiralLayout(spec, r0, theta_end, slot_theta, r_lock)


def _groove_path(lay: SpiralLayout) -> np.ndarray:
    """Ligne médiane du sillon : amorce, spirale, sortie, puis sillon fermé."""
    sp = lay.spec
    r_edge = lay.r0 + 1.2
    pts = []
    # amorce : un demi-tour du bord vers le début des données
    for t in np.linspace(-math.pi, 0, 200, endpoint=False):
        f = (t + math.pi) / math.pi
        r = r_edge + (lay.r0 - r_edge) * (3 * f**2 - 2 * f**3)
        pts.append((r, t))
    n = int(lay.theta_end * lay.r0 / 0.4) + 2
    for t in np.linspace(0, lay.theta_end, n):
        pts.append((float(lay.r_groove(t)), t))
    g_end = float(lay.r_groove(lay.theta_end))
    for t in np.linspace(0, math.pi, 200)[1:]:
        f = t / math.pi
        pts.append((g_end + (lay.r_lock - g_end) * (3 * f**2 - 2 * f**3), lay.theta_end + t))
    return np.array(pts)


def _band(path: np.ndarray, w: float) -> np.ndarray:
    r, t = path[:, 0], path[:, 1]
    outer = np.c_[(r + w / 2) * np.cos(t), (r + w / 2) * np.sin(t)]
    inner = np.c_[(r - w / 2) * np.cos(t), (r - w / 2) * np.sin(t)]
    return np.vstack([outer, inner[::-1]])


def optical_disc(spec: OpticalDiscSpec, slots: list[tuple[int, int]]) -> tuple[Manifold, SpiralLayout, dict]:
    lay = spiral_layout(spec)
    if len(slots) > lay.n_slots:
        raise ValueError(f"{len(slots)} cases demandées, {lay.n_slots} disponibles")
    th = lay.slot_theta
    rg = lay.r_groove(th)
    # au-delà des données : horloge seule (le lecteur s'arrête au CRC)
    a = np.array([s[0] for s in slots] + [0] * (lay.n_slots - len(slots)), dtype=bool)
    b = np.array([s[1] for s in slots] + [0] * (lay.n_slots - len(slots)), dtype=bool)

    holes = CrossSection()
    for off, mask in zip(spec.row_offsets, (np.ones_like(a), a, b)):
        r = rg - off
        sel = np.nonzero(mask)[0]
        if len(sel):
            holes += g.oriented_rects(r[sel] * np.cos(th[sel]), r[sel] * np.sin(th[sel]), th[sel],
                                      spec.hole_r, spec.hole_t)

    plate = g.circle(spec.R, 512) - g.circle(spec.center_d / 2, 48) - g.circle(spec.drive_d / 2, 32, spec.drive_r, 0)
    disc = g.extrude(plate - holes, spec.thickness)

    path = _groove_path(lay)
    groove = g.extrude(CrossSection([_band(path, spec.groove_w)]), spec.groove_d + 0.01,
                       spec.thickness - spec.groove_d)
    lock = g.extrude(g.ring(lay.r_lock + spec.groove_w / 2, lay.r_lock - spec.groove_w / 2, 256),
                     spec.groove_d + 0.01, spec.thickness - spec.groove_d)
    disc = disc - groove - lock

    rim = g.extrude(g.ring(spec.R, spec.R - spec.rim_w, 512), spec.rim_h, spec.thickness)
    disc = disc + rim

    # étiquette gravée : titre en arc, sens de rotation, format
    engr = 0.45
    label = CrossSection()
    if spec.title:
        label += g.arc_text(spec.title[:28], 2.6, spec.label_r - 4.0, 90)
    label += g.arc_text("WAXCODE-S", 2.2, spec.label_r - 4.0, 270 - 0)
    label += g.text("↻", 4.5, -11.5, 0)
    if not label.is_empty():
        disc = disc - g.extrude(label, engr + 0.01, spec.thickness - engr)

    info = {
        "type": "optique-spirale",
        "diametre_mm": spec.diameter,
        "epaisseur_mm": spec.thickness,
        "tours": round(lay.theta_end / (2 * math.pi), 2),
        "cases": lay.n_slots,
        "cases_utilisees": len(slots),
        "rayon_debut_mm": round(lay.r0, 2),
        "rayon_fin_mm": round(float(lay.r_groove(lay.theta_end)), 2),
        "rayon_sillon_ferme_mm": lay.r_lock,
    }
    return disc, lay, info


# ---------------------------------------------------------------------------
# Disque magnétique en boucle (WaxCode-L)
# ---------------------------------------------------------------------------


@dataclass
class MagneticDiscSpec:
    name: str = "disque_magnetique_boucle"
    diameter: float = 125.0
    thickness: float = 3.6
    skin: float = 0.6  # plastique entre aimant et capteur
    magnet_d: float = 3.0
    magnet_h: float = 2.0
    pocket_clear: float = 0.3
    n_slots: int = 36
    r_index: float = 24.0
    r_data: tuple = (29.0, 34.0, 39.0, 44.0, 49.0)  # bit 4 (poids fort) ... bit 0
    r_clock: float = 54.0
    center_d: float = 7.3
    drive_r: float = 13.0
    drive_d: float = 3.3
    title: str = ""

    @property
    def pause_z(self) -> float:
        return self.skin + self.magnet_h + 0.2


def magnetic_disc(spec: MagneticDiscSpec, codes: list[int]) -> tuple[Manifold, dict]:
    assert len(codes) == spec.n_slots
    R = spec.diameter / 2
    pocket_r = (spec.magnet_d + spec.pocket_clear) / 2
    pocket_h = spec.pause_z - spec.skin
    pockets = CrossSection()
    count = 0
    for k, code in enumerate(codes):
        ang = 2 * math.pi * k / spec.n_slots
        radii = [spec.r_clock] + [r for bit, r in enumerate(spec.r_data) if (code >> (4 - bit)) & 1]
        if k == 0:
            radii.append(spec.r_index)
        for r in radii:
            pockets += g.circle(pocket_r, 32, r * math.cos(ang), r * math.sin(ang))
            count += 1

    plate = g.circle(R, 384) - g.circle(spec.center_d / 2, 48) - g.circle(spec.drive_d / 2, 32, spec.drive_r, 0)
    disc = g.extrude(plate, spec.thickness) - g.extrude(pockets, pocket_h, spec.skin)

    # dessus « vinyle » : microsillons décoratifs, sans rapport avec les données
    deco = CrossSection()
    r = 22.0
    while r < R - 2.5:
        deco += g.ring(r + 0.25, r - 0.25, 256)
        r += 1.25
    top = spec.thickness - 0.3
    disc = disc - g.extrude(deco, 0.31, top)
    label = g.circle(19.5, 128) - g.circle(spec.center_d / 2 + 1, 48) - g.circle(spec.drive_d / 2 + 1, 32, spec.drive_r, 0)
    if spec.title:
        label = label - g.arc_text(spec.title[:20], 2.4, 15.5, 90)
    label = label - g.text("A", 3.0, 0, -9.5)  # face A, aimants pôle repère vers le haut
    disc = disc - g.extrude(g.circle(20.5, 128) - g.circle(spec.center_d / 2, 48), 0.31, top) + g.extrude(label, 0.3, top)

    info = {
        "type": "magnetique-boucle",
        "diametre_mm": spec.diameter,
        "epaisseur_mm": spec.thickness,
        "cases": spec.n_slots,
        "aimants": count,
        "aimant": f"néodyme Ø{spec.magnet_d:g} × {spec.magnet_h:g} mm",
        "pause_impression_z_mm": round(spec.pause_z, 2),
    }
    return disc, info


# ---------------------------------------------------------------------------
# Lecteurs
# ---------------------------------------------------------------------------

DISC_Z = 10.0  # dessous du disque, au-dessus de la platine


def _stepper_cut() -> CrossSection:
    """Passage d'axe et vis d'un moteur pas à pas 28BYJ-48, axe en (0, 0)."""
    return g.circle(5.0, 48) + g.circle(2.1, 24, 17.5, -8) + g.circle(2.1, 24, -17.5, -8)


def _plate(x0, x1, y0, y1, r=10.0) -> CrossSection:
    return g.rect(x1 - x0 - 2 * r, y1 - y0 - 2 * r, (x0 + x1) / 2, (y0 + y1) / 2).offset(
        r, JoinType.Round, circular_segments=48)


def _legs(x0, x1, y0, y1, h=24.0) -> Manifold:
    pts = [(x0 + 9, y0 + 9), (x1 - 9, y0 + 9), (x0 + 9, y1 - 9), (x1 - 9, y1 - 9)]
    return g.union([g.cylinder(6, h, x, y, -4 - h) for x, y in pts])


def hub(radius: float = 20.0, height: float = 9.0) -> Manifold:
    """Moyeu entraîné par l'axe en D du moteur ; centreur et ergot d'entraînement."""
    body = g.cylinder(radius, height, z=DISC_Z - height, n=128)
    d_socket = g.circle(2.6, 32) ^ g.rect(3.2, 6.0)
    body = body - g.extrude(d_socket, 6.0, DISC_Z - height - 0.01)
    spindle = g.cylinder(3.5, 4.0, z=DISC_Z, n=48) + g.cylinder(3.0, 1.0, z=DISC_Z + 4.0, n=48)
    pin = g.cylinder(1.5, 2.5, 13.0, 0, DISC_Z, n=24)
    return body + spindle + pin


def optical_reader(disc_spec: OpticalDiscSpec) -> dict[str, Manifold]:
    x0, x1, y0, y1 = -95.0, 125.0, -95.0, 95.0
    plate_cs = _plate(x0, x1, y0, y1) - _stepper_cut()
    led_x = [26 + 10.5 * i for i in range(7)]
    for x in led_x:
        plate_cs -= g.circle(2.6, 32, x, 0)
    base = g.extrude(plate_cs, 4.0, -4.0) + _legs(x0, x1, y0, y1)

    # potence des deux tiges Ø4 qui guident le chariot (tête toujours radiale)
    rod_z, rod_y = 24.0, 8.0
    post = g.box(14, 32, rod_z + 8, 108, -16, 0)
    for y in (-rod_y, rod_y):
        post -= g.cylinder(2.0, 12.5, 0, 0, 0, n=32).rotate((0, 90, 0)).translate((107.9, y, rod_z))
    post -= g.box(14.2, 6, 10, 107.9, -3, rod_z - 5)  # passage des fibres
    base = base + post

    # barre lumineuse : boîte creuse, à imprimer en PLA naturel (diffuseur)
    bar_len = led_x[-1] - led_x[0] + 14
    bx = led_x[0] - 7
    bar = g.box(bar_len, 10, 8.4, bx, -5, 0) - g.box(bar_len - 2.4, 7.6, 7.6, bx + 1.2, -3.8, -0.01)

    # chariot : glisse sur les tiges ; pointe libre dans le sillon ; 3 fibres optiques Ø1
    off = disc_spec.row_offsets
    top_disc = DISC_Z + disc_spec.thickness
    car = g.box(22, 26, 10, -7, -13, rod_z - 5)
    car += g.box(8.0, 8.4, rod_z - 5 - (top_disc + 0.4) + 0.01, -6.6, -4.2, top_disc + 0.4)
    for y in (-rod_y, rod_y):
        car -= g.cylinder(2.25, 22.2, 0, 0, 0, n=32).rotate((0, 90, 0)).translate((-7.1, y, rod_z))
    fibres = [(-off[0], 0.0), (-off[1], 2.4), (-off[2], -2.4)]  # horloge, A (1 case en avance), B (1 case en retard)
    for fx, fy in fibres:
        car -= g.cylinder(0.58, 20, fx, fy, top_disc, n=20)
    car -= g.cylinder(0.55, 20, 0.0, 0.0, top_disc, n=20)  # pointe (corde à piano Ø0,8)
    head_parts = {"socle_optique": base, "barre_lumineuse": bar, "chariot": car,
                  "moyeu_optique": hub(20.0, 9.0)}
    return head_parts


def magnetic_reader(disc_spec: MagneticDiscSpec) -> dict[str, Manifold]:
    x0, x1, y0, y1 = -75.0, 75.0, -75.0, 75.0
    plate_cs = _plate(x0, x1, y0, y1) - _stepper_cut()
    radii = sorted([disc_spec.r_index, *disc_spec.r_data, disc_spec.r_clock])
    for r in radii:
        plate_cs -= g.rect(1.8, 3.6, r, 0)
    base = g.extrude(plate_cs, 4.0, -4.0) + _legs(x0, x1, y0, y1)
    top = DISC_Z - 0.4
    ridge = g.box(radii[-1] - radii[0] + 7, 9, top, radii[0] - 3.5, -4.5, 0)
    for r in radii:
        ridge -= g.box(3.2, 4.4, 1.71, r - 1.6, -2.2, top - 1.7)  # capteur à effet Hall couché, face vers le haut
        ridge -= g.box(1.8, 3.6, top + 1, r - 0.9, -1.8, -0.5)  # pattes
    return {"socle_magnetique": base + ridge, "moyeu_magnetique": hub(18.0, 9.0)}


def place_on_bed(m: Manifold) -> Manifold:
    (xa, ya, za, xb, yb, zb) = m.bounding_box()
    return m.translate((0, 0, -za))

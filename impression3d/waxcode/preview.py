"""Aperçus PNG en vue de dessus des disques (les rendus 3D sont faits par rendu/)."""

from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

from . import models  # noqa: E402

INK = "#1d1d1f"
PAPER = "#f5f3ee"
ACCENT = "#c8553d"


def _rects(cx, cy, ang, w, h):
    base = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    out = []
    for x, y, a in zip(cx, cy, ang):
        c, s = math.cos(a), math.sin(a)
        out.append(base @ np.array([[c, s], [-s, c]]) + (x, y))
    return out


def optical_top(spec, lay, slots, path) -> None:
    th = lay.slot_theta
    rg = lay.r_groove(th)
    n = len(slots)
    a = np.array([s[0] for s in slots] + [0] * (lay.n_slots - n), bool)
    b = np.array([s[1] for s in slots] + [0] * (lay.n_slots - n), bool)
    fig, axes = plt.subplots(1, 2, figsize=(14, 7), facecolor=PAPER)
    for ax, zoom in zip(axes, (False, True)):
        ax.set_facecolor(PAPER)
        ax.add_patch(plt.Circle((0, 0), spec.R, color=INK))
        ax.add_patch(plt.Circle((0, 0), spec.label_r, color="#3a3a3c"))
        for off, mask, col in zip(spec.row_offsets, (np.ones_like(a), a, b), ("#9ad1ff", "#ffffff", "#ffd479")):
            r = rg - off
            sel = np.nonzero(mask)[0]
            ax.add_collection(PolyCollection(_rects(r[sel] * np.cos(th[sel]), r[sel] * np.sin(th[sel]), th[sel],
                                                    spec.hole_r, spec.hole_t), facecolor=col, edgecolor="none"))
        p = models._groove_path(lay)
        ax.plot(p[:, 0] * np.cos(p[:, 1]), p[:, 0] * np.sin(p[:, 1]), color=ACCENT, lw=0.6 if not zoom else 2)
        ax.add_patch(plt.Circle((0, 0), lay.r_lock, fill=False, color=ACCENT, lw=0.6))
        ax.add_patch(plt.Circle((0, 0), spec.center_d / 2, color=PAPER))
        ax.add_patch(plt.Circle((spec.drive_r, 0), spec.drive_d / 2, color=PAPER))
        ax.set_aspect("equal")
        ax.axis("off")
        if zoom:
            x0 = lay.r0 - 16
            ax.set_xlim(x0, x0 + 20)
            ax.set_ylim(-4, 12)
            ax.set_title("Détail : sillon (rouge), horloge (bleu), bit A (blanc), bit B (jaune)", color=INK)
        else:
            m = spec.R + 3
            ax.set_xlim(-m, m)
            ax.set_ylim(-m, m)
            ax.set_title(f"{spec.name} — Ø{spec.diameter:g} mm, {lay.n_slots} cases, {n} utilisées", color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor=PAPER)
    plt.close(fig)


def magnetic_top(spec, codes, path) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 7.5), facecolor=PAPER)
    R = spec.diameter / 2
    ax.add_patch(plt.Circle((0, 0), R, color="#2c2c2e"))
    for r in np.arange(22, R - 2.5, 1.25):
        ax.add_patch(plt.Circle((0, 0), r, fill=False, color="#48484a", lw=0.4))
    for k, code in enumerate(codes):
        ang = 2 * math.pi * k / spec.n_slots
        rows = [(spec.r_clock, "#9ad1ff")] + [(r, "#ff9f6e") for bit, r in enumerate(spec.r_data) if (code >> (4 - bit)) & 1]
        if k == 0:
            rows.append((spec.r_index, "#7ee081"))
        for r, col in rows:
            ax.add_patch(plt.Circle((r * math.cos(ang), r * math.sin(ang)), spec.magnet_d / 2, color=col))
    ax.add_patch(plt.Circle((0, 0), spec.center_d / 2, color=PAPER))
    ax.add_patch(plt.Circle((spec.drive_r, 0), spec.drive_d / 2, color=PAPER))
    ax.plot([0, R + 2], [0, 0], color=ACCENT, lw=1, ls="--")
    ax.text(R + 3, 1, "capteurs", color=ACCENT, fontsize=9)
    ax.set_title(f"{spec.name} — {spec.n_slots} cases, aimants cachés (bleu horloge, orange données, vert départ)",
                 color=INK, fontsize=9)
    ax.set_aspect("equal")
    ax.axis("off")
    m = R + 14
    ax.set_xlim(-R - 3, m)
    ax.set_ylim(-R - 3, R + 3)
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor=PAPER)
    plt.close(fig)

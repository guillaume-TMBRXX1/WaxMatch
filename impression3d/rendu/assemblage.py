"""Exporte les pièces des lecteurs dans le repère d'assemblage (rendu/asm/) pour les rendus."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fabriquer import MAG_SPEC, OPTICAL_MODELS  # noqa: E402
from waxcode import geometry as g, models  # noqa: E402

out = HERE / "asm"
out.mkdir(exist_ok=True)
parts = {**models.optical_reader(OPTICAL_MODELS["disque_optique_45t"]), **models.magnetic_reader(MAG_SPEC)}
for k, m in parts.items():
    g.save_stl(m, out / f"{k}.stl")
g.save_stl(g.union([g.cylinder(2, 110, 0, 0, 0, 32).rotate((0, 90, 0)).translate((8, y, 24)) for y in (-8, 8)]),
           out / "tiges.stl")
g.save_stl(g.cylinder(0.4, 25, 0, 0, 11.4, 16), out / "pointe.stl")

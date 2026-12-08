#!/usr/bin/env python3
"""Fabrique les modèles 3D WaxCode.

    python fabriquer.py demo                     # modèles de démonstration (mélodies libres)
    python fabriquer.py son.flac --titre "..."   # disques gravés avec la mélodie d'un son
        [--debut 30 --duree 60]                  # extrait à transcrire (secondes)
    python fabriquer.py lecteurs                 # pièces des lecteurs seulement

Sortie dans sortie/<nom>/ : STL, aperçus PNG, écoute MP3, MIDI, fiche JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from waxcode import format as fmt  # noqa: E402
from waxcode import geometry as g  # noqa: E402
from waxcode import melody, models, preview  # noqa: E402

OPTICAL_MODELS = {
    "disque_optique_45t": models.OpticalDiscSpec(name="disque_optique_45t", diameter=175.0),
    "disque_optique_mini": models.OpticalDiscSpec(name="disque_optique_mini", diameter=120.0),
}
MAG_SPEC = models.MagneticDiscSpec()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "son"


def build_optical(spec: models.OpticalDiscSpec, notes, tick_ms: int, out: Path) -> dict:
    lay = models.spiral_layout(spec)
    cap = fmt.max_events_for_slots(lay.n_slots, spec.lead_in)
    lo, hi = 36, 36 + fmt.PITCH_SPAN - 1
    notes = melody.fit_range(notes, lo, hi)
    pitches = [x.pitch for x in notes if x.pitch is not None]
    base = max(0, min(pitches) - 1) if pitches else 60
    base = min(base, 127 - fmt.PITCH_SPAN)
    kept, events = [], []
    for x in notes:  # garde le plus de notes entières possible
        ev = fmt.notes_to_events([x], base)
        if len(events) + len(ev) > cap:
            break
        kept.append(x)
        events += ev
    payload = fmt.payload_bits(events, tick_ms, base)
    slots = fmt.spiral_slots(payload, spec.lead_in)
    assert fmt.decode_spiral(slots + [(0, 0)] * 4)[2] == events  # aller-retour vérifié
    disc, lay, info = models.optical_disc(spec, slots)
    out.mkdir(parents=True, exist_ok=True)
    tm = g.save_stl(disc, out / f"{spec.name}.stl")
    preview.optical_top(spec, lay, slots, out / f"{spec.name}.png")
    melody.render_audio(kept, tick_ms, str(out / f"{spec.name}_ecoute"))
    melody.write_midi(kept, tick_ms, str(out / f"{spec.name}.mid"))
    info.update({
        "capacite_evenements": cap,
        "evenements": len(events),
        "notes_gravees": len(kept),
        "notes_totales": len(notes),
        "duree_musique_s": round(melody.total_ticks(kept) * tick_ms / 1000, 1),
        "tic_ms": tick_ms,
        "note_de_base_midi": base,
        "triangles": len(tm.faces),
        "etanche": bool(tm.is_watertight),
    })
    return info


def build_magnetic(spec: models.MagneticDiscSpec, notes, tick_ms: int, out: Path) -> dict:
    notes = melody.fit_range(notes, fmt.LOOP_BASE + 1, fmt.LOOP_BASE + 30)
    codes = fmt.notes_to_loop(notes, spec.n_slots)
    disc, info = models.magnetic_disc(spec, codes)
    out.mkdir(parents=True, exist_ok=True)
    tm = g.save_stl(disc, out / f"{spec.name}.stl")
    preview.magnetic_top(spec, codes, out / f"{spec.name}.png")
    # ce qui est réellement gravé (boucle tronquée à n_slots)
    played, left = [], spec.n_slots
    for x in notes:
        if left <= 0:
            break
        t = min(x.ticks, left)
        played.append(fmt.Note(x.pitch, t))
        left -= t
    melody.render_audio(played * 2, tick_ms, str(out / f"{spec.name}_ecoute"))
    info.update({"tic_ms_conseille": tick_ms, "codes": codes, "triangles": len(tm.faces),
                 "etanche": bool(tm.is_watertight)})
    return info


def build_readers(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    parts = {**models.optical_reader(OPTICAL_MODELS["disque_optique_45t"]), **models.magnetic_reader(MAG_SPEC)}
    info = {}
    for name, m in parts.items():
        if name == "chariot":  # à imprimer à l'envers : bloc sur le plateau, doigt vers le haut
            m = m.rotate((180, 0, 0))
        tm = g.save_stl(models.place_on_bed(m), out / f"{name}.stl")
        ext = tm.bounding_box.extents
        info[name] = {"dimensions_mm": [round(float(v), 1) for v in ext], "etanche": bool(tm.is_watertight)}
    return info


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="« demo », « lecteurs » ou un fichier audio (FLAC, WAV, MP3)")
    ap.add_argument("--titre", default="")
    ap.add_argument("--debut", type=float, default=0.0, help="début de l'extrait (s)")
    ap.add_argument("--duree", type=float, default=None, help="durée de l'extrait (s)")
    ap.add_argument("--sortie", default=str(HERE / "sortie"))
    ap.add_argument("--modeles", default="disque_optique_45t,disque_optique_mini,disque_magnetique_boucle")
    a = ap.parse_args()
    root = Path(a.sortie)
    wanted = a.modeles.split(",")

    if a.source == "lecteurs":
        print(json.dumps(build_readers(root / "lecteurs"), indent=2, ensure_ascii=False))
        return

    if a.source == "demo":
        title = a.titre or "Ode a la joie"
        sets = {"optique": (melody.ODE * 4, 300), "boucle": (melody.CLAIR, 250)}
        out = root / "demo"
    else:
        tr = melody.transcribe(a.source, a.debut, a.duree)
        title = a.titre or Path(a.source).stem
        print(f"Transcription : {len(tr.notes)} notes, tempo ≈ {tr.bpm:.0f} BPM, tic = {tr.tick_ms} ms")
        loop = []  # boucle : les 36 premiers tics à la croche (2 tics de double croche = 1 case)
        for x in tr.notes:
            loop.append(fmt.Note(x.pitch, max(1, round(x.ticks / 2))))
        sets = {"optique": (tr.notes, tr.tick_ms), "boucle": (loop, tr.tick_ms * 2)}
        out = root / slug(title)

    report = {"titre": title}
    for name, spec in OPTICAL_MODELS.items():
        if name in wanted:
            notes, tick = sets["optique"]
            report[name] = build_optical(replace(spec, title=title), notes, tick, out)
    if MAG_SPEC.name in wanted:
        notes, tick = sets["boucle"]
        report[MAG_SPEC.name] = build_magnetic(replace(MAG_SPEC, title=title), notes, tick, out)
    (out / "fiche.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "codes"} if isinstance(v, dict) else v
                      for k, v in report.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

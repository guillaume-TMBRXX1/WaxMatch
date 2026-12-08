"""Formats de données WaxCode : ce que contiennent les disques.

Deux formats :

* WaxCode-S (disques optiques en spirale) : un flux de bits lu pendant que la
  tête suit la spirale. Chaque case porte un trou d'horloge et deux bits (rangs A
  et B). Le lecteur range les notes en mémoire et les joue à leur propre tempo.
* WaxCode-L (disque magnétique en boucle) : une case = un temps. Le disque se joue
  en temps réel pendant qu'il tourne, comme une boîte à musique.

Le détail est dans FORMAT.md.
"""

from __future__ import annotations

from dataclasses import dataclass

VERSION = 1
DURATIONS = (1, 2, 3, 4, 6, 8, 12, 16)  # en tics (un tic = une double croche par défaut)
PITCH_REST = 0
PITCH_TIE = 63  # prolonge la note précédente (au-delà de 16 tics)
PITCH_SPAN = 62  # codes 1..62 = base_note + code - 1

SYNC = [(1, 1)] * 8 + [(0, 1)]  # 8 cases « 11 » puis « 01 » : début des données
EVENT_BITS = 9
HEADER_BITS = 4 + 8 + 7 + 12
CRC_BITS = 16


@dataclass
class Note:
    pitch: int | None  # note MIDI, None = silence
    ticks: int


def crc16(bits: list[int]) -> int:
    """CRC-16/CCITT-FALSE calculé bit à bit sur la suite de bits."""
    crc = 0xFFFF
    for b in bits:
        top = (crc >> 15) & 1
        crc = (crc << 1) & 0xFFFF
        if top ^ b:
            crc ^= 0x1021
    return crc


def _push(bits: list[int], value: int, width: int) -> None:
    if value < 0 or value >= 1 << width:
        raise ValueError(f"{value} ne tient pas sur {width} bits")
    bits.extend((value >> (width - 1 - i)) & 1 for i in range(width))


def notes_to_events(notes: list[Note], base_note: int) -> list[tuple[int, int]]:
    """Découpe les notes en événements (code de hauteur, index de durée)."""
    events: list[tuple[int, int]] = []
    for n in notes:
        if n.ticks <= 0:
            continue
        code = PITCH_REST if n.pitch is None else n.pitch - base_note + 1
        if code != PITCH_REST and not 1 <= code <= PITCH_SPAN:
            raise ValueError(f"note {n.pitch} hors de la plage de la base {base_note}")
        left = n.ticks
        first = True
        while left > 0:
            d = max(x for x in DURATIONS if x <= left)
            events.append((code if first or code == PITCH_REST else PITCH_TIE, DURATIONS.index(d)))
            left -= d
            first = False
    return events


def payload_bits(events: list[tuple[int, int]], tick_ms: int, base_note: int) -> list[int]:
    tick_units = max(1, min(255, round(tick_ms / 4)))
    bits: list[int] = []
    _push(bits, VERSION, 4)
    _push(bits, tick_units, 8)
    _push(bits, base_note, 7)
    _push(bits, len(events), 12)
    for code, d in events:
        _push(bits, code, 6)
        _push(bits, d, 3)
    _push(bits, crc16(bits), CRC_BITS)
    return bits


def spiral_slots(payload: list[int], lead_in: int = 12) -> list[tuple[int, int]]:
    """Cases (bit A, bit B) de la spirale : amorce, synchro, données."""
    if len(payload) % 2:
        payload = payload + [0]
    slots = [(0, 0)] * lead_in + list(SYNC)
    slots += [(payload[i], payload[i + 1]) for i in range(0, len(payload), 2)]
    return slots


def max_events_for_slots(n_slots: int, lead_in: int = 12) -> int:
    data_bits = 2 * (n_slots - lead_in - len(SYNC) - 2)
    return max(0, (data_bits - HEADER_BITS - CRC_BITS) // EVENT_BITS)


def decode_spiral(slots: list[tuple[int, int]]) -> tuple[int, int, list[tuple[int, int]]]:
    """Décodeur de référence (le même algorithme que le micrologiciel)."""
    for i in range(len(slots) - len(SYNC) + 1):
        if slots[i : i + len(SYNC)] == SYNC:
            start = i + len(SYNC)
            break
    else:
        raise ValueError("synchro introuvable")
    bits = [b for s in slots[start:] for b in s]
    pos = 0

    def take(w: int) -> int:
        nonlocal pos
        v = 0
        for _ in range(w):
            v = (v << 1) | bits[pos]
            pos += 1
        return v

    if take(4) != VERSION:
        raise ValueError("version inconnue")
    tick_ms = take(8) * 4
    base = take(7)
    n = take(12)
    events = [(take(6), take(3)) for _ in range(n)]
    body = bits[:pos]
    if take(CRC_BITS) != crc16(body):
        raise ValueError("CRC faux")
    return tick_ms, base, events


# --- WaxCode-L (boucle magnétique) -------------------------------------------

LOOP_REST = 31
LOOP_HOLD = 0
LOOP_BASE = 54  # code 1 = MIDI 55 (sol 3), code 30 = MIDI 84 (do 6)


def notes_to_loop(notes: list[Note], n_slots: int) -> list[int]:
    """Une case par tic : code 1..30 = note, 0 = tenue (aucun aimant), 31 = silence.

    La tenue prolonge l'état en cours, son ou silence : c'est le code le plus
    fréquent, d'où le choix de 0 (aucun aimant à poser)."""
    codes: list[int] = []
    for n in notes:
        for k in range(n.ticks):
            if k > 0:
                codes.append(LOOP_HOLD)  # tenue : garde le son ou le silence en cours
            elif n.pitch is None:
                codes.append(LOOP_REST)
            else:
                codes.append(n.pitch - LOOP_BASE)
    codes = codes[:n_slots]
    if len(codes) < n_slots:
        codes += [LOOP_REST] + [LOOP_HOLD] * (n_slots - len(codes) - 1)
    for c in codes:
        if not 0 <= c <= 31:
            raise ValueError("note hors plage pour la boucle magnétique")
    return codes

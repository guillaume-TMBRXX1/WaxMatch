"""Mélodies : démos libres de droits, transcription d'un fichier audio, écoute de contrôle."""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import wave
from dataclasses import dataclass

import numpy as np

from .format import Note

NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n(spec: str) -> Note:
    """« E4:2 » = mi 4 pendant 2 tics, « R:4 » = silence."""
    name, ticks = spec.split(":")
    if name == "R":
        return Note(None, int(ticks))
    acc = name[1] if name[1] in "#b" else ""
    octave = int(name[1 + len(acc):])
    pitch = 12 * (octave + 1) + NAMES[name[0]] + (1 if acc == "#" else -1 if acc == "b" else 0)
    return Note(pitch, int(ticks))


def _seq(s: str) -> list[Note]:
    return [n(x) for x in s.split()]


# Beethoven, « Ode à la joie » (domaine public) — un tic = une croche
ODE = _seq("E5:2 E5:2 F5:2 G5:2 G5:2 F5:2 E5:2 D5:2 C5:2 C5:2 D5:2 E5:2 E5:3 D5:1 D5:4 "
           "E5:2 E5:2 F5:2 G5:2 G5:2 F5:2 E5:2 D5:2 C5:2 C5:2 D5:2 E5:2 D5:3 C5:1 C5:4 "
           "D5:2 D5:2 E5:2 C5:2 D5:2 E5:1 F5:1 E5:2 C5:2 D5:2 E5:1 F5:1 E5:2 D5:2 C5:2 D5:2 G4:4 "
           "E5:2 E5:2 F5:2 G5:2 G5:2 F5:2 E5:2 D5:2 C5:2 C5:2 D5:2 E5:2 D5:3 C5:1 C5:4")

# « Au clair de la lune » (traditionnel) — boucle de 36 tics pour le disque magnétique
CLAIR = _seq("C5:2 C5:2 C5:2 D5:2 E5:4 D5:4 C5:2 E5:2 D5:2 D5:2 C5:12")


@dataclass
class Transcription:
    notes: list[Note]
    tick_ms: int
    bpm: float


def transcribe(path: str, start: float = 0.0, duration: float | None = None, ticks_per_beat: int = 4,
               fmin: str = "C2", fmax: str = "C7", min_note_ms: float = 70.0) -> Transcription:
    """Extrait la mélodie dominante (monophonique) d'un fichier audio (FLAC, WAV, MP3…)."""
    import librosa

    y, sr = librosa.load(path, sr=22050, mono=True, offset=start, duration=duration)
    if len(y) == 0:
        raise ValueError("extrait vide")
    hop = 256
    f0, voiced, prob = librosa.pyin(y, fmin=librosa.note_to_hz(fmin), fmax=librosa.note_to_hz(fmax),
                                    sr=sr, frame_length=2048, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0][: len(f0)]
    voiced = voiced & (prob > 0.3) & (rms > 0.02 * rms.max())
    midi = np.where(voiced, np.round(librosa.hz_to_midi(np.nan_to_num(f0, nan=1.0))), -1).astype(int)
    # lissage : médiane glissante sur ~70 ms pour supprimer les sauts isolés
    k = 7
    pad = np.pad(midi, k // 2, mode="edge")
    midi = np.array([int(np.median(pad[i : i + k])) for i in range(len(midi))])

    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(np.atleast_1d(tempo)[0]) or 100.0
    while bpm < 70:
        bpm *= 2
    while bpm > 160:
        bpm /= 2
    tick_s = 60.0 / bpm / ticks_per_beat
    frame_s = hop / sr

    # attaques : coupent aussi deux notes répétées de même hauteur
    onsets = set(librosa.onset.onset_detect(y=y, sr=sr, hop_length=hop, backtrack=False).tolist())

    # segments de hauteur constante
    segs: list[tuple[int, int, int]] = []
    i = 0
    while i < len(midi):
        j = i + 1
        while j < len(midi) and midi[j] == midi[i] and j not in onsets:
            j += 1
        segs.append((midi[i], i, j))
        i = j
    min_frames = int(min_note_ms / 1000 / frame_s)
    merged: list[list[int]] = []
    for p, a, b in segs:
        if b - a < min_frames and merged:
            merged[-1][2] = b  # trop court : absorbé par le précédent
        elif merged and merged[-1][0] == p and a not in onsets:
            merged[-1][2] = b
        else:
            merged.append([p, a, b])

    notes: list[Note] = []
    t_q = 0
    for p, a, b in merged:
        end_q = round(b * frame_s / tick_s)
        ticks = end_q - t_q
        if ticks <= 0:
            continue
        pitch = None if p < 0 else int(p)
        if notes and pitch is None and notes[-1].pitch is None:
            notes[-1].ticks += ticks
        else:
            notes.append(Note(pitch, ticks))
        t_q = end_q
    while notes and notes[0].pitch is None:
        notes.pop(0)
    while notes and notes[-1].pitch is None:
        notes.pop()
    return Transcription(notes, int(round(tick_s * 1000)), bpm)


def fit_range(notes: list[Note], lo: int, hi: int) -> list[Note]:
    """Transpose par octaves pour entrer dans [lo, hi], puis replie les notes qui dépassent."""
    pitches = [x.pitch for x in notes if x.pitch is not None]
    if not pitches:
        return notes
    shift = 0
    if min(pitches) < lo or max(pitches) > hi:  # ne transpose que si nécessaire
        med = int(np.median(pitches))
        shift = 12 * round(((lo + hi) // 2 - med) / 12)
    out = []
    for x in notes:
        if x.pitch is None:
            out.append(Note(None, x.ticks))
            continue
        p = x.pitch + shift
        while p < lo:
            p += 12
        while p > hi:
            p -= 12
        out.append(Note(p, x.ticks))
    return out


def total_ticks(notes: list[Note]) -> int:
    return sum(x.ticks for x in notes)


def render_audio(notes: list[Note], tick_ms: int, path: str, sr: int = 22050) -> str:
    """Ce que jouera le lecteur (onde carrée adoucie, comme un petit haut-parleur).

    Écrit un MP3 si ffmpeg est installé, sinon un WAV. Renvoie le chemin écrit."""
    out = []
    for x in notes:
        nsamp = int(sr * x.ticks * tick_ms / 1000)
        if x.pitch is None:
            out.append(np.zeros(nsamp))
            continue
        f = 440.0 * 2 ** ((x.pitch - 69) / 12)
        t = np.arange(nsamp) / sr
        tone = sum(np.sin(2 * math.pi * f * h * t) / h for h in (1, 3, 5))
        env = np.minimum(1, t / 0.005) * np.exp(-t * 2.5)
        env[-min(len(env), 200):] *= np.linspace(1, 0, min(len(env), 200))
        out.append(0.3 * tone * env)
    audio = np.concatenate(out) if out else np.zeros(1)
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    wav = str(path) + ".wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    if shutil.which("ffmpeg"):
        mp3 = str(path) + ".mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-b:a", "96k", mp3], check=True)
        os.remove(wav)
        return mp3
    return wav


def write_midi(notes: list[Note], tick_ms: int, path: str) -> None:
    import mido

    mid = mido.MidiFile(ticks_per_beat=480)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=tick_ms * 1000 * 4))  # 1 noire = 4 tics
    per_tick = 120
    wait = 0
    for x in notes:
        if x.pitch is None:
            wait += x.ticks * per_tick
            continue
        tr.append(mido.Message("note_on", note=x.pitch, velocity=90, time=wait))
        tr.append(mido.Message("note_off", note=x.pitch, velocity=0, time=x.ticks * per_tick))
        wait = 0
    mid.save(path)

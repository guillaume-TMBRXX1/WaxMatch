"""Vérifie que le décodeur C++ relit exactement ce que l'encodeur Python grave."""
import subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from waxcode import format as fmt, melody

notes = melody.fit_range(melody.ODE * 2, 36, 97)
base = min(x.pitch for x in notes if x.pitch) - 1
events = fmt.notes_to_events(notes, base)
slots = fmt.spiral_slots(fmt.payload_bits(events, 300, base)) + [(0, 0)] * 6
# ce que voient les fibres au passage k : A de la case k+1, B de la case k-1
raw = [(slots[k + 1][0] if k + 1 < len(slots) else 0, slots[k - 1][1] if k else 0) for k in range(len(slots))]
with tempfile.TemporaryDirectory() as t:
    vec = Path(t) / "v.txt"; vec.write_text("".join(f"{a} {b}\n" for a, b in raw))
    exe = Path(t) / "t"
    subprocess.run(["g++", "-std=c++17", "-Wall", f"-I{HERE.parent / 'lecteur_optique'}", str(HERE / "test_decoder.cpp"), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe), str(vec)], capture_output=True, text=True).stdout.split("\n")
got = [tuple(map(int, l.split())) for l in out if l and not l.startswith("tick")]
want = [(c, fmt.DURATIONS[d]) for c, d in events]
print(out[-2])
assert got == want, "événements différents"
assert "crc=ok" in out[-2]
# un bit retourné doit être détecté par le CRC
bad = list(raw); i = len(bad) // 2; bad[i] = (1 - bad[i][0], bad[i][1])
with tempfile.TemporaryDirectory() as t:
    vec = Path(t) / "v.txt"; vec.write_text("".join(f"{a} {b}\n" for a, b in bad))
    exe = Path(t) / "t"
    subprocess.run(["g++", "-std=c++17", f"-I{HERE.parent / 'lecteur_optique'}", str(HERE / "test_decoder.cpp"), "-o", str(exe)], check=True)
    r = subprocess.run([str(exe), str(vec)], capture_output=True, text=True)
assert r.returncode == 1, "erreur non détectée"
print(f"OK : {len(want)} événements relus à l'identique, bit corrompu détecté")

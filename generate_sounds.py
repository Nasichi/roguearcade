"""Generate the sound effects for Roguearcade.

Run once to create all WAVs in assets/sounds/ (like generate_sprites.py).

Every sound is synthesized from tones and filtered noise with the standard
library only: build a list of float samples in [-1, 1] with ``tone`` /
``noise``, combine them with ``mix`` / ``seq``, and ``save`` it.
"""

import math
import random
import struct
import wave
from pathlib import Path

RATE = 22050
OUT = Path("assets/sounds")
OUT.mkdir(parents=True, exist_ok=True)


def save(samples, name: str) -> None:
    peak = max(1e-9, max(abs(s) for s in samples))
    scale = 0.9 / peak if peak > 0.9 else 1.0
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, s * scale)) * 32767)) for s in samples))
    print(f"  {name}.wav ({len(samples) / RATE:.2f}s)")


def _envelope(i: int, n: int, attack: float, decay: float) -> float:
    """Linear attack, then exponential decay (``decay`` = fraction of length)."""
    t = i / RATE
    if t < attack:
        return t / attack
    return math.exp(-(i / n) / max(1e-3, decay) * 3)


def tone(freq, dur, shape="sine", attack=0.005, decay=0.5, slide=1.0, vibrato=0.0):
    """A tone gliding from *freq* to *freq* × *slide* over *dur* seconds."""
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        f = freq * (slide ** (i / n))
        if vibrato:
            f *= 1 + vibrato * math.sin(2 * math.pi * 7 * i / RATE)
        phase += f / RATE
        p = phase % 1.0
        if shape == "sine":
            v = math.sin(2 * math.pi * p)
        elif shape == "square":
            v = 1.0 if p < 0.5 else -1.0
        elif shape == "saw":
            v = 2 * p - 1
        else:  # triangle
            v = 4 * abs(p - 0.5) - 1
        out.append(v * _envelope(i, n, attack, decay))
    return out


def noise(dur, lowpass=0.5, attack=0.002, decay=0.4, seed=1):
    """White noise through a one-pole low-pass (lower = darker)."""
    rng = random.Random(seed)
    n = int(RATE * dur)
    out, last = [], 0.0
    for i in range(n):
        last += lowpass * (rng.uniform(-1, 1) - last)
        out.append(last * _envelope(i, n, attack, decay))
    return out


def mix(*parts):
    """Sum (samples, gain) pairs, all starting at time 0."""
    n = max(len(p) for p, _ in parts)
    out = [0.0] * n
    for samples, gain in parts:
        for i, s in enumerate(samples):
            out[i] += s * gain
    return out


def seq(*parts):
    """Play (samples, start_seconds, gain) parts on one timeline."""
    n = max(int(start * RATE) + len(p) for p, start, _ in parts)
    out = [0.0] * n
    for samples, start, gain in parts:
        o = int(start * RATE)
        for i, s in enumerate(samples):
            out[o + i] += s * gain
    return out


def make_sounds():
    # Combat
    save(mix((noise(0.16, lowpass=0.25, attack=0.03, decay=0.5), 0.7),
             (tone(420, 0.16, "sine", attack=0.03, slide=0.5), 0.15)), "swing")
    save(mix((noise(0.09, lowpass=0.4, decay=0.3, seed=2), 0.8),
             (tone(160, 0.09, "sine", slide=0.5), 0.6)), "hit")
    save(mix((noise(0.14, lowpass=0.7, decay=0.3, seed=3), 0.5),
             (tone(900, 0.14, "square", slide=1.6, decay=0.4), 0.25),
             (tone(180, 0.12, "sine", slide=0.5), 0.6)), "crit")
    save(mix((tone(600, 0.14, "triangle", slide=0.3, decay=0.5), 0.6),
             (noise(0.12, lowpass=0.3, decay=0.3, seed=4), 0.4)), "kill")
    save(mix((tone(220, 0.2, "square", slide=0.55, decay=0.5), 0.4),
             (noise(0.2, lowpass=0.2, decay=0.4, seed=5), 0.6)), "player_hurt")
    save(mix((noise(0.6, lowpass=0.12, attack=0.004, decay=0.45, seed=6), 1.0),
             (tone(70, 0.5, "sine", slide=0.5, decay=0.5), 0.8)), "explosion")

    # Loot and progression
    save(seq((tone(880, 0.07, "triangle", decay=0.6), 0, 0.5),
             (tone(1320, 0.1, "triangle", decay=0.6), 0.05, 0.5)), "pickup")
    save(seq((tone(520, 0.08, "square", decay=0.5), 0, 0.25),
             (tone(780, 0.14, "square", decay=0.6), 0.06, 0.25),
             (noise(0.08, lowpass=0.5, decay=0.2, seed=7), 0, 0.3)), "equip")
    notes = [523, 659, 784, 1047]
    save(seq(*[(tone(f, 0.22, "triangle", decay=0.7), i * 0.08, 0.45)
               for i, f in enumerate(notes)]), "level_up")
    save(tone(1200, 0.04, "square", decay=0.3), "ui_click")

    # Abilities
    save(mix((noise(0.45, lowpass=0.18, attack=0.05, decay=0.6, seed=8), 0.8),
             (tone(180, 0.45, "saw", attack=0.05, slide=0.6), 0.25)), "fireball")
    save(mix((noise(0.35, lowpass=0.9, decay=0.35, seed=9), 0.6),
             (tone(1400, 0.3, "square", slide=0.4, vibrato=0.2), 0.2)), "lightning")
    save(mix((noise(0.22, lowpass=0.35, attack=0.02, decay=0.4, seed=10), 0.7),
             (tone(300, 0.22, "sine", slide=2.2), 0.4)), "dash")
    save(mix((tone(1600, 0.5, "sine", slide=0.5, decay=0.6), 0.35),
             (tone(2100, 0.5, "sine", slide=0.45, decay=0.5), 0.2),
             (noise(0.5, lowpass=0.6, decay=0.5, seed=11), 0.35)), "nova")
    save(mix((tone(110, 0.6, "saw", attack=0.1, slide=1.5, vibrato=0.05), 0.35),
             (tone(165, 0.6, "sine", attack=0.1, slide=1.5), 0.35)), "summon")
    save(mix((tone(700, 0.18, "triangle", slide=1.8, decay=0.5), 0.5),
             (noise(0.15, lowpass=0.5, decay=0.3, seed=12), 0.2)), "cast")

    # World
    chime = [784, 988, 1175]
    save(seq(*[(tone(f, 0.6, "sine", decay=0.5), i * 0.07, 0.35)
               for i, f in enumerate(chime)]), "landmark")
    save(seq((noise(0.1, lowpass=0.8, decay=0.2, seed=13), 0, 0.5),
             (tone(1800, 0.5, "triangle", decay=0.4), 0.0, 0.3),
             (tone(2400, 0.4, "sine", decay=0.4), 0.02, 0.2)), "forge")
    save(mix((tone(70, 1.2, "saw", attack=0.15, decay=0.6, slide=0.7, vibrato=0.08), 0.6),
             (tone(105, 1.2, "square", attack=0.15, decay=0.6, slide=0.7), 0.2),
             (noise(1.2, lowpass=0.08, attack=0.1, decay=0.6, seed=14), 0.7)), "boss_roar")
    save(mix((noise(2.0, lowpass=0.05, attack=0.6, decay=0.8, seed=16), 1.0),
             (tone(220, 2.0, "sine", attack=0.6, decay=0.8, slide=1.4, vibrato=0.1), 0.15)),
         "wind")
    save(mix((noise(0.5, lowpass=0.15, decay=0.4, seed=17), 1.0),
             (tone(120, 0.45, "square", slide=0.4, decay=0.4), 0.3),
             (tone(900, 0.2, "triangle", slide=0.3, decay=0.3), 0.15)), "eruption")
    save(mix((tone(55, 0.5, "saw", attack=0.1, decay=0.6, vibrato=0.2), 0.5),
             (tone(82, 0.5, "sine", attack=0.1, decay=0.6, slide=0.8), 0.4)), "rift")
    save(seq((noise(1.4, lowpass=0.1, decay=0.7, seed=15), 0, 1.0),
             (tone(90, 1.3, "saw", slide=0.3, decay=0.7), 0, 0.4),
             (tone(523, 0.4, "triangle", decay=0.7), 0.5, 0.3),
             (tone(784, 0.6, "triangle", decay=0.7), 0.65, 0.3)), "boss_death")


if __name__ == "__main__":
    print("Generating sounds...")
    make_sounds()
    print("Done!")

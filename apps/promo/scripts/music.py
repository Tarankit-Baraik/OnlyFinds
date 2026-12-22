"""Original 45 s instrumental for the promo, synthesised from scratch (no samples, no licences).

96 BPM, D minor (Dm - Bb - F - C), one chord per bar; one bar = 2.5 s = 60 frames at 24 fps, so every scene cut
in src/Promo.tsx lands on a downbeat. Writes public/audio/music.mp3 (needs ffmpeg on PATH).

    python scripts/music.py
"""

import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 48_000
BPM = 96
BEAT = 60 / BPM
BAR = 4 * BEAT
LEN = 45.0
N = int(LEN * SR)
rng = np.random.default_rng(7)

# sections, in bars (must match T in src/Promo.tsx)
DROP, SPACE, LIGHTSPEED, GROOVE, OUTRO = 2, 4, 6, 7, 15
# UI moments that get a Foley tick (seconds)
TYPE_START, TYPE_STEP, TYPED = 1.0, 1.6 / 24, len("wireless gaming headset")
CLICKS = [18.45, 24.55, 28.05]
CUTS = [5, 10, 17.5, 20, 22.5, 25, 27.5, 30, 32.5, 35, 37.5]

CHORDS = [  # pad voicing, bass root, arp tones
    ([50, 57, 62, 65, 69], 38, [62, 65, 69, 74]),  # Dm
    ([46, 53, 58, 62, 65], 34, [58, 62, 65, 70]),  # Bb
    ([48, 53, 57, 60, 65], 41, [60, 65, 69, 72]),  # F
    ([48, 52, 55, 60, 64], 36, [60, 64, 67, 72]),  # C
]
MOTIF = [  # lead (note, start beat, length beats) per chord
    [(69, 0, 1.5), (72, 1.5, 1), (74, 2.5, 1.5)],
    [(74, 0, 1), (72, 1, 0.5), (70, 1.5, 2.5)],
    [(69, 0, 1.5), (72, 1.5, 1), (77, 2.5, 1.5)],
    [(76, 0, 1), (74, 1, 0.5), (72, 1.5, 2.5)],
]
ARP = [0, 2, 1, 3, 2, 0, 3, 1, 0, 2, 1, 3, 2, 3, 1, 2]


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def t_(dur):
    return np.arange(int(dur * SR)) / SR


def lp(x, f, order=2):
    return sosfilt(butter(order, min(f, SR / 2 - 100), "low", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, "high", fs=SR, output="sos"), x)


def bp(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def add(bus, x, at):
    i = int(at * SR)
    if i >= len(bus):
        return
    x = x[: len(bus) - i]
    bus[i : i + len(x)] += x


def saw(f, t, detune=0.0):
    ph = (f * (1 + detune) * t + rng.random()) % 1
    return 2 * ph - 1


def adsr(n, a, d, s, r):
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    env = np.full(n, s, float)
    env[:a] = np.linspace(0, 1, a) if a else 1
    env[a : a + d] = np.linspace(1, s, len(env[a : a + d]))
    if r:
        env[-r:] *= np.linspace(1, 0, min(r, n))
    return env


# ---------- instruments ----------

def kick():
    t = t_(0.45)
    f = 44 + 120 * np.exp(-t / 0.035)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.22)
    click = hp(rng.standard_normal(len(t)), 3000) * np.exp(-t / 0.004) * 0.25
    return np.tanh(1.6 * (body + click))


def clap():
    t = t_(0.35)
    n = bp(rng.standard_normal(len(t)), 900, 3200)
    env = sum(np.exp(-np.clip(t - d, 0, None) / 0.008) * (t >= d) for d in (0, 0.011, 0.022)) * 0.5
    env += np.exp(-np.clip(t - 0.03, 0, None) / 0.12) * (t >= 0.03)
    return n * env * 0.6


def hat(open_=False):
    t = t_(0.25 if open_ else 0.06)
    return hp(rng.standard_normal(len(t)), 7500) * np.exp(-t / (0.09 if open_ else 0.018)) * 0.25


def pad(notes, dur):
    t = t_(dur)
    x = sum(saw(hz(m), t, d) for m in notes for d in (-0.006, 0, 0.007))
    return lp(x, 1800) * adsr(len(t), 0.4, 0.5, 0.8, 0.6) / (len(notes) * 3)


def bass(root, dur):
    t = t_(dur)
    f = hz(root)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.tanh(3 * np.sin(2 * np.pi * f * t))
    return x * adsr(len(t), 0.005, 0.1, 0.85, 0.05) * 0.55


def pluck(m, vel):
    t = t_(0.45)
    x = 0.6 * saw(hz(m), t) + 0.4 * np.sign(np.sin(2 * np.pi * hz(m) * t * 1.0015))
    env = np.exp(-t / 0.16)
    # bright attack that closes: blend of a bright and a dark copy
    bright, dark = lp(x, 6000), lp(x, 900)
    w = np.exp(-t / 0.05)
    return (bright * w + dark * (1 - w)) * env * vel * 0.18


def lead(m, dur):
    t = t_(dur + 0.3)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / 0.4, 0, 1)
    ph = np.cumsum(hz(m) * vib) / SR
    x = 0.5 * (2 * (ph % 1) - 1) + 0.5 * np.sin(2 * np.pi * ph * 2.0)
    return lp(x, 3200) * adsr(len(t), 0.02, 0.2, 0.7, 0.3) * 0.16


def riser(dur):
    t = t_(dur)
    n = rng.standard_normal(len(t))
    out = np.zeros_like(n)
    blocks = 48
    for k in range(blocks):  # stepped band-pass sweep, steps hidden by the noise
        a, b = k * len(t) // blocks, (k + 1) * len(t) // blocks
        c = 300 * (6000 / 300) ** (k / blocks)
        out[a:b] = bp(n[max(0, a - 2000) : b], c * 0.7, c * 1.3)[-(b - a) :]
    tone = np.sin(2 * np.pi * np.cumsum(200 * 4 ** (t / dur)) / SR) * 0.15
    return (out + tone) * (t / dur) ** 2 * 0.5


def impact():
    t = t_(2.5)
    boom = np.sin(2 * np.pi * np.cumsum(30 + 40 * np.exp(-t / 0.15)) / SR) * np.exp(-t / 0.9)
    crash = hp(rng.standard_normal(len(t)), 4000) * np.exp(-t / 0.8) * 0.18
    return np.tanh(1.4 * boom) * 0.8 + crash


def whoosh():
    t = t_(0.5)
    n = rng.standard_normal(len(t))
    env = np.sin(np.pi * t / 0.5) ** 2
    return (lp(n, 2500) - lp(n, 400)) * env * 0.12


def thock():
    t = t_(0.05)
    return (bp(rng.standard_normal(len(t)), 1500, 4500) * np.exp(-t / 0.006) * 0.25
            + np.sin(2 * np.pi * 170 * t) * np.exp(-t / 0.012) * 0.35)


def tap():
    t = t_(0.3)
    return sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, d in ((2100, 0.08), (3170, 0.05), (5200, 0.03))) * 0.12


# ---------- arrangement ----------

drums, music, fx = np.zeros(N), np.zeros(N), np.zeros(N)
kicks = []
K, C = kick(), clap()

for b in range(int(np.ceil(LEN / BAR))):
    t0 = b * BAR
    notes, root, tones = CHORDS[b % 4]
    music_gain = 0.45 if b < DROP else 1.0
    add(music, pad(notes, BAR + 0.6) * music_gain, t0)
    if b >= DROP:
        for q in range(8):  # eighth-note bass, ducked by the kick
            add(music, bass(root, BEAT / 2 - 0.01) * (1 if q % 2 else 0.8), t0 + q * BEAT / 2)
    elif b < DROP:
        add(music, bass(root, BAR) * 0.5, t0)
    if b >= DROP - 1 and b < OUTRO + 2:  # arp: enters quietly a bar before the drop
        vel_bar = 0.5 if b < DROP else (0.7 if SPACE <= b < GROOVE else 1.0)
        for i, k in enumerate(ARP):
            vel = vel_bar * (1.0 if i in (0, 3, 6, 10) else 0.6)
            add(music, pluck(tones[k] + (12 if b >= 11 and i % 4 == 2 else 0), vel), t0 + i * BEAT / 4)
    if 11 <= b < 15 or b >= OUTRO:
        for m, st, ln in MOTIF[b % 4]:
            add(music, lead(m, ln * BEAT), t0 + st * BEAT)

    # drums: four on the floor in the drop and groove, half-time in space, roll into lightspeed
    full = DROP <= b < SPACE or GROOVE <= b < OUTRO + 1
    if full or b == SPACE + 1:
        for q in range(4):
            if full or q in (0, 2):
                add(drums, K, t0 + q * BEAT)
                kicks.append(t0 + q * BEAT)
    if full:
        for q in (1, 3):
            add(drums, C, t0 + q * BEAT)
        for e in range(8):
            add(drums, hat(open_=e % 2 == 1 and e in (3, 7)), t0 + e * BEAT / 2 + (0 if e % 2 == 0 else 0.012))
        if b >= GROOVE + 2:
            for e in range(16):
                if e % 2:
                    add(drums, hat() * 0.5, t0 + e * BEAT / 4)
    if b == LIGHTSPEED:  # snare roll, 8ths then 16ths then 32nds
        t = t0
        for step, count in ((BEAT / 2, 4), (BEAT / 4, 4), (BEAT / 8, 8)):
            for _ in range(count):
                add(drums, C * (0.25 + 0.75 * (t - t0) / BAR), t)
                t += step

# sidechain pump on the music bus
g = np.ones(N)
tt = np.arange(N) / SR
for k in kicks:
    i = int(k * SR)
    seg = tt[i : i + int(0.4 * SR)] - k
    g[i : i + len(seg)] = np.minimum(g[i : i + len(seg)], 1 - 0.55 * np.exp(-seg / 0.11))
music *= g

# filter automation: muffled hook, open at the drop, close for space, sweep open into lightspeed
dark_, bright_ = lp(music, 700), music
open_ = np.interp(tt, [0, DROP * BAR - 0.4, DROP * BAR, SPACE * BAR, SPACE * BAR + 1.2, LIGHTSPEED * BAR, GROOVE * BAR],
                  [0.05, 0.3, 1.0, 1.0, 0.35, 0.45, 1.0])
music = dark_ * (1 - open_) + bright_ * open_

# Foley and transitions
for i in range(TYPED):
    add(fx, thock() * (0.8 + 0.4 * rng.random()), TYPE_START + i * TYPE_STEP)
for c in CLICKS:
    add(fx, tap(), c)
for c in CUTS:
    add(fx, whoosh(), c - 0.3)
add(fx, riser(DROP * BAR - 1.0) * 0.8, 1.0)
add(fx, riser(BAR * 1.2), GROOVE * BAR - BAR * 1.2)
add(fx, riser(BAR * 0.8) * 0.7, OUTRO * BAR - BAR * 0.8)
for at, gain in ((DROP * BAR, 1.0), (GROOVE * BAR, 1.1), (OUTRO * BAR, 1.0)):
    add(fx, impact() * gain, at)

# stereo: music gets a short ping-pong delay and a synthetic hall
def hall(x, secs=2.2, mix=0.22):
    ir_t = t_(secs)
    ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t / (secs / 5))
    ir = lp(ir, 5000)
    wet = fftconvolve(x, ir)[: len(x)]
    return x + mix * wet / np.abs(wet).max() * np.abs(x).max()


d = int(BEAT * 0.75 * SR)
L = hall(music + 0.6 * drums + fx)
R = L.copy()
dl = np.zeros(N)
dl[d:] = music[:-d] * 0.28
L, R = L + dl, R + np.concatenate([np.zeros(d), dl[:-d]]) * 0.8 + dl * 0.2

mix = np.stack([L, R], 1)
fade = np.clip((LEN - tt) / 1.8, 0, 1)[:, None]
mix = np.tanh(1.2 * mix / np.abs(mix).max()) * fade
mix = mix / np.abs(mix).max() * 0.89

out = Path(__file__).resolve().parent.parent / "public" / "audio"
out.mkdir(parents=True, exist_ok=True)
pcm = (mix * 32767).astype("<i2").tobytes()
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                "-c:a", "libmp3lame", "-b:a", "256k", str(out / "music.mp3")], input=pcm, check=True)
print("wrote", out / "music.mp3")

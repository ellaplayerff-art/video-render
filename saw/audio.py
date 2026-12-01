import math, random, struct, wave, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing as T
SR = 44100; FPS = T.FPS; DUR = T.END / FPS; N = int(SR * DUR)
random.seed(3)
buf = [0.0] * N

def add(start, samples):
    s0 = int(start * SR)
    for i, v in enumerate(samples):
        j = s0 + i
        if 0 <= j < N:
            buf[j] += v

def click(f, amp=0.5, tone=2600):
    # stone click: short decaying noise + ping
    n = int(0.07 * SR); out = []; lp = 0.0
    for i in range(n):
        e = math.exp(-i / (0.008 * SR))
        lp = lp * 0.6 + random.uniform(-1, 1) * 0.4
        out.append(amp * e * (0.6 * lp + 0.4 * math.sin(2 * math.pi * tone * i / SR)))
    add(f / FPS, out)

def knock(f, amp=0.55, tone=180):
    n = int(0.15 * SR)
    add(f / FPS, [amp * math.exp(-i / (0.03 * SR)) * math.sin(2 * math.pi * tone * i / SR) for i in range(n)])

def thump(f, amp=0.6):
    n = int(0.3 * SR); out = []; lp = 0.0
    for i in range(n):
        lp = lp * 0.97 + random.uniform(-1, 1) * 0.03
        out.append(amp * math.exp(-i / (0.07 * SR)) * (math.sin(2 * math.pi * 90 * i / SR) + 4 * lp))
    add(f / FPS, out)

def whimper(t, dur=0.5, f0=900, f1=600, amp=0.18):
    n = int(dur * SR); ph = 0.0; out = []
    for i in range(n):
        x = i / n; fr = f0 + (f1 - f0) * x + 25 * math.sin(2 * math.pi * 7 * i / SR)
        ph += 2 * math.pi * fr / SR
        env = math.sin(math.pi * x) ** 1.5
        out.append(amp * env * (math.sin(ph) + 0.3 * math.sin(2 * ph)))
    add(t, out)

def chime(f, amp=0.2):
    n = int(1.6 * SR)
    for fr in (1318.5, 1975.5, 2637.0):
        add(f / FPS, [amp / 3 * math.exp(-i / (0.5 * SR)) * math.sin(2 * math.pi * fr * i / SR) for i in range(n)])

# story sounds
whimper(0.2, 0.55, 950, 650); whimper(0.95, 0.45, 850, 600, 0.15); whimper(1.6, 0.4, 800, 620, 0.12); whimper(2.3, 0.35, 780, 600, 0.1)
for f in T.PEB: click(f, 0.28 + random.uniform(-.06, .06), random.uniform(2800, 3600))
for f in T.RING: click(f, 0.38 + random.uniform(-.08, .08), random.uniform(2000, 3000))
for k in range(0, T.WALL_DUR, 3): knock(T.WALL + k, 0.4, random.uniform(140, 200))
for f in (T.BAND, T.DOOR, T.DOORTOP, T.WINF): knock(f, 0.45, random.uniform(160, 230))
for f in (T.WING, T.BARS, T.BARS + 1): click(f, 0.25, 3600)
thump(T.CAP_LAND, 0.55)
for f in T.DOTS: click(f, 0.18, random.uniform(4000, 5200))
click(T.LAMP, 0.3, 3000); knock(T.LAMP + 1, 0.3, 300)
chime(T.LIGHTS, 0.28)
whimper((T.EYES - 1) / FPS, 0.25, 1000, 1400, 0.12)
whimper((T.WALK1 + 4) / FPS, 0.25, 1100, 1500, 0.1); whimper((T.WALK1 + 14) / FPS, 0.25, 1150, 1550, 0.09)

# soft music pad (Cmaj7 -> Am7 -> Fmaj7 -> G), gentle tremolo
chords = [(261.6, 329.6, 392.0, 493.9), (220.0, 261.6, 329.6, 392.0), (174.6, 220.0, 261.6, 329.6), (196.0, 246.9, 293.7, 392.0)]
for i in range(N):
    t = i / SR; c = chords[int(t / 2.5) % 4]
    v = sum(math.sin(2 * math.pi * f * t) for f in c) / 4
    env = min(1, t / 1.0) * min(1, (DUR - t) / 0.8)
    buf[i] += 0.07 * env * v * (0.85 + 0.15 * math.sin(2 * math.pi * 0.5 * t))
    # music box notes every 0.625 s
for k in range(int(DUR / 0.625)):
    t = k * 0.625; c = chords[int(t / 2.5) % 4]; fr = c[k % 4] * 2
    n = int(0.6 * SR)
    add(t, [0.05 * math.exp(-i / (0.15 * SR)) * math.sin(2 * math.pi * fr * i / SR) for i in range(n)])

peak = max(abs(x) for x in buf) or 1
g = 0.9 / peak
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "audio.wav", "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x * g)) * 32767)) for x in buf))

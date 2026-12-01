import math, random, struct, wave, sys
SR = 44100; DUR = 10.0; N = int(SR * DUR); FPS = 12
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
whimper(0.2, 0.55, 950, 650); whimper(0.95, 0.45, 850, 600, 0.15); whimper(1.5, 0.35, 800, 620, 0.12)
for i in range(28):
    click(27 + int(i * 0.72), 0.35 + random.uniform(-.08, .08), random.uniform(2200, 3200))
for f in (47, 49, 51, 52, 54, 56): knock(f, 0.45, random.uniform(150, 220))
for f in (57, 58): click(f, 0.25, 3600)
thump(80, 0.5)
chime(90, 0.25)
whimper(8.4, 0.25, 1000, 1400, 0.12); whimper(9.1, 0.25, 1100, 1500, 0.1)

# soft music pad (Cmaj7 -> Am7 -> Fmaj7 -> G), gentle tremolo
chords = [(261.6, 329.6, 392.0, 493.9), (220.0, 261.6, 329.6, 392.0), (174.6, 220.0, 261.6, 329.6), (196.0, 246.9, 293.7, 392.0)]
for i in range(N):
    t = i / SR; c = chords[int(t / 2.5) % 4]
    v = sum(math.sin(2 * math.pi * f * t) for f in c) / 4
    env = min(1, t / 1.0) * min(1, (DUR - t) / 0.8)
    buf[i] += 0.07 * env * v * (0.85 + 0.15 * math.sin(2 * math.pi * 0.5 * t))
    # music box notes every 0.625 s
for k in range(16):
    t = k * 0.625; c = chords[int(t / 2.5) % 4]; fr = c[k % 4] * 2
    n = int(0.6 * SR)
    add(t, [0.05 * math.exp(-i / (0.15 * SR)) * math.sin(2 * math.pi * fr * i / SR) for i in range(n)])

peak = max(abs(x) for x in buf) or 1
g = 0.9 / peak
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "audio.wav", "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x * g)) * 32767)) for x in buf))

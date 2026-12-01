# self-made sound bed for the pump Short (no samples): usage python3 audio_pump.py events.json out.wav
import json, math, random, struct, sys, wave
ev = json.load(open(sys.argv[1])); FPS = ev["fps"]; DUR = ev["end"] / FPS
SR = 44100; N = int(SR * DUR); buf = [0.0] * N; random.seed(5)
def add(t, smp):
    s0 = int(t * SR)
    for i, v in enumerate(smp):
        j = s0 + i
        if 0 <= j < N: buf[j] += v
def T(f): return (f - 1) / FPS
def click(f, amp=0.4, tone=2600, dec=0.008):
    n = int(0.08 * SR); lp = 0.0; out = []
    for i in range(n):
        e = math.exp(-i / (dec * SR)); lp = lp * 0.6 + random.uniform(-1, 1) * 0.4
        out.append(amp * e * (0.6 * lp + 0.4 * math.sin(2 * math.pi * tone * i / SR)))
    add(T(f), out)
def knock(f, amp=0.5, tone=170):
    add(T(f), [amp * math.exp(-i / (0.035 * SR)) * math.sin(2 * math.pi * tone * i / SR) for i in range(int(0.18 * SR))])
def stone(f, amp=0.45):
    n = int(0.12 * SR); lp = 0.0; out = []; tone = random.uniform(500, 900)
    for i in range(n):
        lp = lp * 0.85 + random.uniform(-1, 1) * 0.15
        out.append(amp * math.exp(-i / (0.02 * SR)) * (2.2 * lp + 0.4 * math.sin(2 * math.pi * tone * i / SR)))
    add(T(f), out)
def moo(t, dur=0.9, f0=150, f1=115, amp=0.28, happy=False):
    n = int(dur * SR); ph = 0.0; out = []
    for i in range(n):
        x = i / n; fr = (f0 + (f1 - f0) * x) * (1 + (0.25 * math.sin(math.pi * x) if happy else 0)) + 3 * math.sin(2 * math.pi * 5 * i / SR)
        ph += 2 * math.pi * fr / SR
        env = min(1, x * 6) * min(1, (1 - x) * 3)
        v = sum(math.sin(k * ph) / k ** 1.1 * (1.6 if 3 <= k <= 6 else 1) for k in range(1, 12))
        out.append(amp * env * v * 0.35)
    add(t, out)
def squeak(f, amp=0.15):
    n = int(0.35 * SR); ph = 0.0; out = []
    for i in range(n):
        x = i / n; fr = 900 + 500 * math.sin(math.pi * x); ph += 2 * math.pi * fr / SR
        out.append(amp * math.sin(math.pi * x) * (math.sin(ph) + 0.4 * math.sin(2.01 * ph)))
    add(T(f), out)
def chime(f, amp=0.22):
    n = int(1.8 * SR)
    for fr in (1046.5, 1568.0, 2093.0):
        add(T(f), [amp / 3 * math.exp(-i / (0.6 * SR)) * math.sin(2 * math.pi * fr * i / SR) for i in range(n)])
def slurp(f, amp=0.2):
    n = int(0.25 * SR); lp = 0.0; out = []
    for i in range(n):
        x = i / n; lp = lp * 0.9 + random.uniform(-1, 1) * 0.1
        out.append(amp * math.sin(math.pi * x) * (3 * lp + 0.3 * math.sin(2 * math.pi * (300 + 400 * x) * i / SR)))
    add(T(f), out)
# story
for t in (0.15, 1.3): moo(t, 0.8, 140, 105, 0.26)
for f in ev.get("moo_sad", [])[1:]: moo(T(f), 0.6, 135, 110, 0.18)
for f in ev["stones"]: stone(f, 0.3 + random.uniform(-0.06, 0.06))
for f in ev["lid"]: knock(f, 0.45, random.uniform(150, 210))
for k in range(0, 10, 2): click(ev["pump"] + k, 0.3, 1800, 0.012)
for f in ev["roof_frame"]: knock(f, 0.4, random.uniform(140, 220))
for f in ev["shingles"]: click(f, 0.22, random.uniform(2400, 3400))
w0 = T(ev["water"])
squeak(ev["water"] - 6); squeak(ev["water"] - 1)
# water pour: filtered noise with slow flutter, then fill
lp = 0.0; lp2 = 0.0
for i in range(int(w0 * SR), N):
    t = i / SR; x = t - w0
    env = min(1, x / 0.3) * (1 - 0.35 * min(1, max(0, x - 2.5) / 2.0))
    lp = lp * 0.75 + random.uniform(-1, 1) * 0.25; lp2 = lp2 * 0.97 + lp * 0.03
    buf[i] += env * (0.12 * lp + 0.25 * lp2) * (0.85 + 0.15 * math.sin(2 * math.pi * 7 * t))
for f in [ev["splash"]] + [ev["splash"] + k for k in (5, 11, 19)]: click(f, 0.15, random.uniform(1200, 1800), 0.02)
moo(T(ev["cow_look"]), 0.35, 180, 230, 0.14)
for f in ev["steps"]: knock(f, 0.18, 90)
moo(T(ev["happy"]), 0.7, 150, 170, 0.22, happy=True)
for f in ev["drink"]: slurp(f)
chime(ev["window"])
# soft music pad (F - Dm - Bb - C), music box
chords = [(174.6, 220.0, 261.6, 349.2), (146.8, 220.0, 293.7, 349.2), (116.5, 233.1, 293.7, 349.2), (130.8, 261.6, 329.6, 392.0)]
for i in range(N):
    t = i / SR; c = chords[int(t / 3.0) % 4]
    v = sum(math.sin(2 * math.pi * f_ * t) for f_ in c) / 4
    env = min(1, t / 1.5) * min(1, (DUR - t) / 1.2)
    buf[i] += 0.06 * env * v * (0.85 + 0.15 * math.sin(2 * math.pi * 0.4 * t))
for k in range(int(DUR / 0.75)):
    t = k * 0.75; c = chords[int(t / 3.0) % 4]; fr = c[(k * 3) % 4] * 2
    add(t, [0.045 * math.exp(-i / (0.18 * SR)) * math.sin(2 * math.pi * fr * i / SR) for i in range(int(0.7 * SR))])
peak = max(abs(x) for x in buf) or 1; g = 0.89 / peak
with wave.open(sys.argv[2], "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x * g)) * 32767)) for x in buf))
print("audio", DUR)

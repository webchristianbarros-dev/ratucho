"""RATAZANA — sons do jogo sintetizados (44,1 kHz, 16 bits) -> SourceArt/Audio/*.wav

Roda com qualquer Python que tenha numpy (ex.: o do Blender):
  blender -b --python-exit-code 1 --python Tools/Audio/synth_sfx.py
Tiros com estalo + estrondo grave + cauda, marcadores de acerto, impactos e uma música de ação em loop.
"""
import os, wave
import numpy as np

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "SourceArt", "Audio")
rng = np.random.default_rng(7)


def t(d):
    return np.arange(int(d * SR)) / SR


def env_exp(n, k):
    return np.exp(-np.arange(n) / SR * k)


def noise(d):
    return rng.uniform(-1, 1, int(d * SR))


def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.zeros_like(x); s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s; y[i] = s
    return y


def highpass(x, fc):
    return x - lowpass(x, fc)


def sweep(f0, f1, d, shape=2.0):
    n = int(d * SR); k = np.linspace(0, 1, n) ** (1 / shape)
    f = f0 + (f1 - f0) * k
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def mix(*parts):
    n = max(len(p) for p in parts); y = np.zeros(n)
    for p in parts:
        y[:len(p)] += p
    return y


def echo(x, delay, gain, taps=3):
    y = np.concatenate([x, np.zeros(int(delay * SR * taps))])
    for k in range(1, taps + 1):
        o = int(delay * SR * k); y[o:o + len(x)] += x * gain ** k
    return y


def save(name, x, peak=0.95):
    os.makedirs(OUT, exist_ok=True)
    x = np.tanh(x * 1.2)                                     # saturação leve: soa "cheio"
    x = x / max(1e-6, np.abs(x).max()) * peak
    fade = min(len(x), int(0.004 * SR)); x[-fade:] *= np.linspace(1, 0, fade)
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print("[SFX]", name, round(len(x) / SR, 2), "s")


def gunshot(crack_d, crack_f, thump_f0, thump_f1, thump_d, tail_d, tail_fc, crack_gain=1.0, thump_gain=1.0, tail_gain=0.5):
    n = noise(crack_d) * env_exp(int(crack_d * SR), 70)
    crack = highpass(n, crack_f) * crack_gain
    thump = sweep(thump_f0, thump_f1, thump_d, 0.5) * env_exp(int(thump_d * SR), 14) * thump_gain
    tail = lowpass(noise(tail_d), tail_fc) * env_exp(int(tail_d * SR), 9) * tail_gain
    attack = noise(0.006) * 1.4
    return mix(attack, crack, thump, tail)


def main():
    # ---------------- tiros
    save("SW_Fire_Pistol", echo(gunshot(0.07, 1800, 180, 60, 0.18, 0.35, 1600, 1.0, 1.1, 0.55), 0.09, 0.22, 2))
    save("SW_Fire_Rifle", echo(gunshot(0.09, 1400, 140, 40, 0.32, 0.9, 1100, 1.2, 1.4, 0.8), 0.16, 0.3, 3))
    boom = mix(sweep(90, 35, 0.6, 0.4) * env_exp(int(0.6 * SR), 6) * 1.5, lowpass(noise(0.5), 600) * env_exp(int(0.5 * SR), 8),
               np.concatenate([np.zeros(int(0.05 * SR)), highpass(noise(0.25), 900) * env_exp(int(0.25 * SR), 18) * 0.6]))
    save("SW_Fire_Ketchup", mix(lowpass(noise(0.03), 3000) * 1.2, sweep(240, 70, 0.12, 0.5) * env_exp(int(0.12 * SR), 25), boom * 0.0))
    save("SW_Explosion", boom)
    # metralhadora de gosma: "pá" curto e grave com estalo molhado
    goo = mix(gunshot(0.035, 2200, 220, 90, 0.08, 0.12, 2000, 0.9, 0.9, 0.3), sweep(900, 300, 0.05) * env_exp(int(0.05 * SR), 50) * 0.35)
    save("SW_Fire_Goo", goo)
    # ---------------- acertos
    tick = mix(np.sin(2 * np.pi * 2600 * t(0.06)) * env_exp(int(0.06 * SR), 70), np.sin(2 * np.pi * 5200 * t(0.04)) * env_exp(int(0.04 * SR), 90) * 0.4,
               highpass(noise(0.01), 4000) * 0.5)
    save("SW_HitMarker", tick, 0.8)
    ding = mix(*[np.sin(2 * np.pi * f * t(0.45)) * env_exp(int(0.45 * SR), 7 + i * 3) * g for i, (f, g) in enumerate(((1975, 1.0), (3950, 0.45), (2960, 0.3), (5920, 0.15)))])
    save("SW_Headshot", mix(tick * 0.8, ding), 0.85)
    chime = mix(np.sin(2 * np.pi * 1318 * t(0.18)) * env_exp(int(0.18 * SR), 12),
                np.concatenate([np.zeros(int(0.09 * SR)), np.sin(2 * np.pi * 1760 * t(0.35)) * env_exp(int(0.35 * SR), 7)]),
                np.concatenate([np.zeros(int(0.09 * SR)), np.sin(2 * np.pi * 2637 * t(0.3)) * env_exp(int(0.3 * SR), 9) * 0.4]))
    save("SW_Kill", chime, 0.85)
    save("SW_HitRat", mix(lowpass(noise(0.08), 1800) * env_exp(int(0.08 * SR), 40), sweep(300, 120, 0.09) * env_exp(int(0.09 * SR), 30) * 0.7))
    save("SW_HitWorld", mix(lowpass(noise(0.07), 2500) * env_exp(int(0.07 * SR), 55), highpass(noise(0.03), 3000) * env_exp(int(0.03 * SR), 90) * 0.6), 0.7)
    save("SW_Death", mix(sweep(700, 120, 0.5, 0.7) * env_exp(int(0.5 * SR), 5) * 0.6, lowpass(noise(0.4), 900) * env_exp(int(0.4 * SR), 10) * 0.6))
    music()


def music(bpm=150, bars=16):
    """Loop de ação: bumbo/caixa/chimbal, baixo pulsante e um riff de sintetizador (lá menor)."""
    beat = 60 / bpm; L = int(bars * 4 * beat * SR); y = np.zeros(L)

    def put(x, at):
        i = int(at * SR); j = min(L, i + len(x))
        if i < L:
            y[i:j] += x[:j - i]
    kick = sweep(150, 45, 0.25, 0.4) * env_exp(int(0.25 * SR), 16) * 1.0
    snare = mix(highpass(noise(0.18), 1500) * env_exp(int(0.18 * SR), 22) * 0.55, np.sin(2 * np.pi * 190 * t(0.1)) * env_exp(int(0.1 * SR), 30) * 0.4)
    hat = highpass(noise(0.04), 7000) * env_exp(int(0.04 * SR), 90) * 0.22
    notes = {"A2": 110.0, "C3": 130.8, "D3": 146.8, "E3": 164.8, "G2": 98.0, "F2": 87.3}
    prog = ["A2", "A2", "F2", "G2"]
    lead = [440, 523.3, 659.3, 523.3, 587.3, 659.3, 784, 659.3]
    for b in range(bars):
        root = notes[prog[(b // 2) % 4]] if b % 2 == 0 else notes[prog[(b // 2) % 4]]
        for q in range(4):
            at = (b * 4 + q) * beat
            put(kick, at)
            if q in (1, 3):
                put(snare, at)
            for e in range(2):
                put(hat, at + e * beat / 2)
            # baixo em colcheias (serra filtrada)
            for e in range(2):
                f = root * (2 if e == 1 else 1); d = beat / 2 * 0.9
                ph = np.cumsum(np.full(int(d * SR), f)) / SR
                saw = 2 * (ph - np.floor(ph + 0.5))
                put(lowpass(saw, 700) * env_exp(int(d * SR), 6) * 0.45, at + e * beat / 2)
        if b >= 4:
            # riff em semicolcheias a partir do 5º compasso (entra a "doideira")
            for s in range(8):
                f = lead[(s + b) % len(lead)] * (0.5 if prog[(b // 2) % 4] in ("F2", "G2") and s % 2 else 1.0)
                d = beat / 2 * 0.8
                ph = np.cumsum(np.full(int(d * SR), f)) / SR
                sq = np.sign(np.sin(2 * np.pi * ph)) * 0.5 + 0.5 * np.sin(2 * np.pi * ph)
                put(lowpass(sq, 2600) * env_exp(int(d * SR), 9) * 0.16, b * 4 * beat + s * beat / 2)
    save("SW_Music_Match", y, 0.8)


main()

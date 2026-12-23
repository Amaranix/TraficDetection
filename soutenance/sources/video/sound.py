"""Bande son de la vidéo : musique d'ambiance synthétisée (Am-F-C-G) + bruitages aux instants enregistrés. Écrit film_audio.wav."""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, oaconvolve, sosfilt

SR = 44100
SCR = Path(__file__).parent
rng = np.random.default_rng(7)


def t_(d):
    return np.arange(int(d * SR)) / SR


def note_hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def lowpass(x, f):
    return sosfilt(butter(2, f, "low", fs=SR, output="sos"), x)


def bandpass(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


# ------------------------------------------------------------------ musique
def music(duration):
    bpm = 84
    beat = 60 / bpm
    bar = 4 * beat
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G
    n = int(duration * SR) + SR
    pad = np.zeros(n)
    arp = np.zeros(n)
    bass = np.zeros(n)
    kick = np.zeros(n)
    chord_len = 2 * bar
    k = 0
    while k * chord_len < duration + chord_len:
        start = int(k * chord_len * SR)
        if start >= n:
            break
        notes = chords[k % 4]
        tt = t_(chord_len + 1.5)
        env = np.minimum(1, tt / 1.2) * np.exp(-np.maximum(0, tt - chord_len) / 0.6)
        for m in notes:
            for det in (-0.08, 0.08):
                f = note_hz(m + 12 + det)
                pad_note = np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) + 0.12 * np.sin(6 * np.pi * f * tt)
                seg = pad_note * env
                end = min(n, start + len(seg))
                pad[start:end] += seg[: end - start]
        fb = note_hz(notes[0] - 12)
        bt = t_(chord_len)
        bseg = np.sin(2 * np.pi * fb * bt) * np.minimum(1, bt / 0.05) * np.exp(-bt / 3.0)
        end = min(n, start + len(bseg))
        bass[start:end] += bseg[: end - start]
        # arpège en croches : fondamentale, quinte, octave, tierce
        pattern = [notes[0] + 24, notes[2] + 12, notes[0] + 36, notes[1] + 24, notes[2] + 24, notes[1] + 24, notes[0] + 36, notes[2] + 12]
        for i in range(16):
            s0 = start + int(i * beat / 2 * SR)
            f = note_hz(pattern[i % 8])
            at = t_(0.9)
            pl = (np.sin(2 * np.pi * f * at) + 0.3 * np.sin(4 * np.pi * f * at)) * np.exp(-at / 0.22) * np.minimum(1, at / 0.004)
            end = min(n, s0 + len(pl))
            if s0 < n:
                arp[s0:end] += pl[: end - s0] * (0.9 if i % 2 == 0 else 0.6)
        for i in range(0, 8, 2):  # pulsation douce sur les temps 1 et 3
            s0 = start + int(i * beat * SR)
            kt = t_(0.35)
            kk = np.sin(2 * np.pi * (45 + 60 * np.exp(-kt / 0.03)) * kt) * np.exp(-kt / 0.12)
            end = min(n, s0 + len(kk))
            if s0 < n:
                kick[s0:end] += kk[: end - s0]
        k += 1
    pad = lowpass(pad, 1800)
    arp = lowpass(arp, 3500)
    mix = 0.10 * pad + 0.11 * arp + 0.22 * bass + 0.20 * kick
    # réverbération : réponse impulsionnelle de bruit décroissant
    ir_t = t_(2.2)
    ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.55)
    ir = lowpass(ir, 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    wet = oaconvolve(0.10 * pad + 0.11 * arp, ir)[: len(mix)]
    left = mix + 0.45 * wet
    right = mix + 0.45 * np.roll(wet, int(0.013 * SR))
    st = np.stack([left, right])[:, : int(duration * SR)]
    fade = np.ones(st.shape[1])
    fi, fo = int(2.5 * SR), int(5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    return 0.45 * st * fade  # musique en fond, sous les bruitages


# ------------------------------------------------------------------ bruitages
def sfx(kind):
    if kind == "click":
        tt = t_(0.05)
        return 0.22 * (np.sin(2 * np.pi * 1700 * tt) * np.exp(-tt / 0.008) + 0.4 * bandpass(rng.standard_normal(len(tt)), 2000, 6000) * np.exp(-tt / 0.004))
    if kind == "key":
        tt = t_(0.03)
        return 0.04 * bandpass(rng.standard_normal(len(tt)), 2500, 7000) * np.exp(-tt / 0.005)
    if kind == "pop":
        tt = t_(0.12)
        f = 520 + 380 * np.minimum(1, tt / 0.05)
        return 0.09 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.04)
    if kind == "whoosh":
        tt = t_(0.8)
        noise = rng.standard_normal(len(tt))
        env = np.sin(np.pi * np.minimum(1, tt / 0.8)) ** 2
        lo = lowpass(noise, 1200)
        hi = bandpass(noise, 1500, 5000)
        mixw = lo * env + 0.5 * hi * env * np.linspace(0.2, 1, len(tt))
        return 0.32 * mixw / np.max(np.abs(mixw))
    if kind == "flip":
        tt = t_(0.09)
        clack = bandpass(rng.standard_normal(len(tt)), 1500, 6000) * np.exp(-tt / 0.006)
        thump = np.sin(2 * np.pi * 190 * tt) * np.exp(-tt / 0.025)
        return 0.16 * (0.7 * clack + thump)
    if kind == "chime":
        tt = t_(1.6)
        out = np.zeros(len(tt))
        for f, d in ((880.0, 0.0), (1318.5, 0.11)):
            s = int(d * SR)
            tn = tt[: len(tt) - s]
            out[s:] += (np.sin(2 * np.pi * f * tn) + 0.25 * np.sin(2 * np.pi * 2.76 * f * tn)) * np.exp(-tn / 0.45) * np.minimum(1, tn / 0.003)
        return 0.13 * out
    raise ValueError(kind)


def main():
    ev = json.loads((SCR / "film_events.json").read_text(encoding="utf-8"))
    duration = ev["duration"]
    mixed = music(duration)
    cache = {}
    last = {}
    for t, kind in ev["events"]:
        if kind == "key" and t - last.get("key", -1) < 0.05:
            continue
        last[kind] = t
        s = cache.setdefault(kind, sfx(kind)) if kind not in ("key", "click") else sfx(kind)  # petites variations
        i = int(t * SR)
        end = min(mixed.shape[1], i + len(s))
        if i >= mixed.shape[1]:
            continue
        pan = 0.5 if kind in ("whoosh", "chime", "pop") else 0.5 + 0.08 * rng.standard_normal()
        mixed[0, i:end] += s[: end - i] * (1 - pan) * 2
        mixed[1, i:end] += s[: end - i] * pan * 2
    peak = np.max(np.abs(mixed))
    mixed = mixed / peak * 0.89
    pcm = (mixed.T * 32767).astype(np.int16)
    with wave.open(str(SCR / "film_audio.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"audio {duration:.1f} s, {len(ev['events'])} événements, pic avant normalisation {peak:.2f}")
    assert abs(pcm.shape[0] / SR - duration) < 0.1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        (SCR / "film_events.json").exists() or (SCR / "film_events.json").write_text(json.dumps({"duration": 20, "events": [[1, "whoosh"], [2, "click"], [3, "pop"], [4, "flip"], [5, "chime"], [6, "key"]]}))
    main()

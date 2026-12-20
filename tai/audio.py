"""Narration (offline Kokoro voice, Apache 2.0), original background music and sound cues. No API needed.
Without the voice model in .voice/, videos still get music and cues."""
import re, subprocess, wave
import numpy as np
from .data import CFG, ROOT

SR = 24000
NAMES = {"SPXUSD": "the S and P 500", "NSXUSD": "the Nasdaq 100", "XAUUSD": "gold", "BTCUSD": "bitcoin", "NIFTY": "Nifty futures", "EURUSD": "euro dollar", "GBPUSD": "pound dollar",
         "USDJPY": "dollar yen", "AUDUSD": "Aussie dollar", "USDCAD": "dollar Canadian", "USDCHF": "dollar Swiss franc", "NZDUSD": "Kiwi dollar"}
_tts = None


def speakable(s):
    s = re.sub(r"(\d+)\.0\b", r"\1", s)
    return s.replace("ATR", "A.T.R.").replace("(CRT)", "").replace("SMA", "S.M.A.").replace("-candle", " candle").replace("(mirror for sells)", "and the mirror image for sells")


def say(text):
    global _tts
    m = ROOT / ".voice"
    if not (m / "model.int8.onnx").exists(): return np.zeros(0, np.float32)
    if _tts is None:
        import sherpa_onnx as so
        k = so.OfflineTtsKokoroModelConfig(model=str(m / "model.int8.onnx"), voices=str(m / "voices.bin"), tokens=str(m / "tokens.txt"), data_dir=str(m / "espeak-ng-data"))
        _tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=k, num_threads=2)))
    a = np.asarray(_tts.generate(speakable(text), sid=CFG.get("voice", 1), speed=1.0).samples, np.float32)
    on = np.flatnonzero(np.abs(a) > .01)
    if not len(on): raise RuntimeError("The voice model produced no speech: check the sherpa-onnx version in requirements.txt")
    return a[max(0, on[0] - 600):on[-1] + 1800]


def tone(freqs, gap=.11, dur=.5, amp=.16):
    out = np.zeros(int(SR * (gap * len(freqs) + dur)), np.float32); t = np.arange(int(SR * dur)) / SR
    for i, f in enumerate(freqs):
        k = int(i * gap * SR); out[k:k + len(t)] += amp * np.sin(2 * np.pi * f * t) * np.exp(-t * 9) * np.minimum(t / .005, 1)
    return out


ENTRY, WIN, LOSS = tone([659, 880]), tone([523, 659, 784]), tone([330, 247])


def music(n):
    """Slow four-chord pad with a light plucked note on each beat."""
    out = np.zeros(n + SR * 8, np.float32); bar = 4 * SR; t = np.arange(bar + SR) / SR
    env = np.minimum(t / 1.2, 1) * np.minimum((t[-1] - t) / 1.2, 1)
    for b in range(n // bar + 1):
        ch = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)][b % 4]
        out[b * bar:b * bar + len(t)] += sum(np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 1.004 * t) for f in ch).astype(np.float32) * env * .018
        for q in range(4):
            p = tone([ch[(q * 2) % 3] * 2], dur=.8, amp=.03); k = b * bar + q * SR; out[k:k + len(p)] += p
    return out[:n]


def mux(video, cues, seconds, out):
    n = int(seconds * SR); bg = music(n); voice = np.zeros(n, np.float32); fx = np.zeros(n, np.float32)
    for at, clip, speech in cues:
        k = int(at * SR); c = clip[:max(0, n - k)]; (voice if speech else fx)[k:k + len(c)] += c
    hop = SR // 10; talk = np.array([np.abs(voice[i:i + hop]).max() > .01 for i in range(0, n, hop)], float)
    duck = np.convolve(np.pad(talk, 4, mode="edge"), np.ones(9) / 9, "valid")
    bg *= np.interp(np.arange(n), np.arange(len(duck)) * hop, 1 - .6 * duck)
    f = SR; bg[:f] *= np.linspace(0, 1, f); bg[-2 * f:] *= np.linspace(1, 0, 2 * f)
    mix = voice * (.75 / max(np.abs(voice).max(), .01)) + fx + bg; mix *= min(1, .95 / np.abs(mix).max())
    w = str(video) + ".wav"
    with wave.open(w, "wb") as h:
        h.setnchannels(1); h.setsampwidth(2); h.setframerate(SR); h.writeframes((mix * 32767).astype("<i2").tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", w, "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out)], check=True)

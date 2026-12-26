"""
Local procedural audio generator (Layer 1).
==========================================

Pure-stdlib synth (wave + math, no ffmpeg, no numpy): renders a short musical
WAV from the prompt. Mood, scale, tempo and instrumentation are chosen from
prompt keywords and a deterministic hash — a calm pad, a minor-key piece, a
lo-fi beat, an epic progression, etc. Melody + bass, with optional soft
percussion, ADSR envelopes and light harmonics.

Offline, deterministic, dependency-free. A real text-to-audio backend (local
MusicGen/AudioCraft server or a remote API) can supersede this via
core.media.audio_backend.
"""
import os, math, wave, uuid, random
from array import array

from .image_gen import OUT

RATE = 22050

# Scale degrees (semitone offsets within an octave).
_SCALES = {
    "major":  [0, 2, 4, 5, 7, 9, 11],
    "minor":  [0, 2, 3, 5, 7, 8, 10],
    "penta":  [0, 2, 4, 7, 9],
    "pentam": [0, 3, 5, 7, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
}

# Keyword -> (scale, bpm, root_semitone_from_A3, percussion, pad)
_MOODS = {
    "calm":   ("penta", 70, -5, False, True),
    "ambient":("penta", 60, -7, False, True),
    "dark":   ("minor", 80, -9, False, True),
    "sad":    ("minor", 72, -5, False, True),
    "happy":  ("major", 120, 0, True, False),
    "epic":   ("minor", 100, -12, True, True),
    "lofi":   ("pentam", 78, -7, True, True),
    "beat":   ("pentam", 110, -9, True, False),
    "chill":  ("dorian", 84, -5, False, True),
    "meditat":("penta", 56, -12, False, True),
    "mandala":("penta", 60, -12, False, True),
    "cosmic": ("dorian", 68, -9, False, True),
}


def _freq(semitone):
    return 220.0 * (2.0 ** (semitone / 12.0))   # relative to A3 = 220 Hz


def _mood(prompt, rng):
    low = prompt.lower()
    for kw, cfg in _MOODS.items():
        if kw in low:
            return cfg
    scale = rng.choice(list(_SCALES.keys()))
    bpm = rng.choice([72, 84, 96, 108, 120])
    return (scale, bpm, rng.choice([-12, -9, -7, -5, 0]), rng.random() < 0.5, rng.random() < 0.5)


def _adsr(i, n):
    a = max(1, int(n * 0.04))
    r = max(1, int(n * 0.25))
    if i < a:
        return i / a
    if i > n - r:
        return max(0.0, (n - i) / r)
    return 0.72


def _add_note(buf, start, freq, dur, vol):
    n = int(dur * RATE)
    total = len(buf)
    two_pi = 2.0 * math.pi
    for i in range(n):
        idx = start + i
        if idx >= total:
            break
        t = i / RATE
        env = _adsr(i, n)
        s = (math.sin(two_pi * freq * t)
             + 0.30 * math.sin(two_pi * 2 * freq * t)
             + 0.14 * math.sin(two_pi * 3 * freq * t))
        buf[idx] += vol * env * s


def _add_perc(buf, start, dur, vol, rng):
    """Short filtered-noise hit (soft kick/snare feel)."""
    n = int(dur * RATE)
    total = len(buf)
    prev = 0.0
    for i in range(n):
        idx = start + i
        if idx >= total:
            break
        env = max(0.0, 1.0 - i / n) ** 2
        white = rng.uniform(-1.0, 1.0)
        prev = 0.5 * prev + 0.5 * white      # low-pass -> thuddier
        buf[idx] += vol * env * prev


def render_track(prompt, seconds=10):
    """Render a procedural music WAV for `prompt`. Returns (filename, path)."""
    prompt = (prompt or "untitled").strip() or "untitled"
    rng = random.Random(prompt)
    scale_name, bpm, root, perc, pad = _mood(prompt, rng)
    scale = _SCALES[scale_name]

    total = int(seconds * RATE)
    buf = array("d", [0.0]) * total

    beat = 60.0 / bpm           # seconds per beat
    step = beat / 2.0           # eighth notes
    nsteps = max(1, int(seconds / step))

    # Bass: root/fifth on the downbeats, one octave down.
    for s in range(0, nsteps, 4):
        deg = rng.choice([0, 0, 4])
        semi = root - 12 + scale[deg % len(scale)]
        _add_note(buf, int(s * step * RATE), _freq(semi), beat * 1.8, 0.33)

    # Pad: a sustained chord underneath for atmosphere.
    if pad:
        for deg in (0, 2, 4):
            semi = root + scale[deg % len(scale)]
            _add_note(buf, 0, _freq(semi), seconds, 0.12)

    # Melody: stepwise walk over the scale, occasional rests.
    deg = rng.randint(0, len(scale) - 1)
    octave = 12
    for s in range(nsteps):
        if rng.random() < 0.22:
            continue                       # rest
        deg = max(0, min(len(scale) - 1, deg + rng.choice([-2, -1, -1, 1, 1, 2])))
        semi = root + octave + scale[deg]
        dur = step * rng.choice([1, 1, 2])
        _add_note(buf, int(s * step * RATE), _freq(semi), dur, 0.26)

    # Percussion: soft hits on the beat.
    if perc:
        for s in range(0, nsteps, 2):
            _add_perc(buf, int(s * step * RATE), 0.16, 0.5, rng)

    # Normalize to 90% full scale.
    peak = 1.0
    for v in buf:
        av = v if v >= 0 else -v
        if av > peak:
            peak = av
    gain = 0.9 / peak
    pcm = array("h", bytes(2 * total))
    for i in range(total):
        pcm[i] = int(max(-32767, min(32767, buf[i] * gain * 32767)))

    name = "%s.wav" % uuid.uuid4().hex
    path = os.path.join(OUT, name)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return name, path

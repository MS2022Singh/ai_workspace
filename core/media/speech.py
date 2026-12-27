"""
Local speech I/O (offline).
==========================

Text-to-speech via pyttsx3 (uses the OS voices — SAPI5 on Windows, NSSpeech on
macOS, espeak on Linux; no model download, no network). Speech-to-text via
faster-whisper when installed (downloads a small model once, runs on CPU).

Both degrade gracefully: if the engine isn't installed, a clear one-line
install hint is returned instead of failing. No paid service, nothing leaves
the device.
"""
import os, uuid

from .image_gen import OUT

_whisper_cache = {}


def tts_to_file(text):
    """Synthesize `text` to a WAV in workspace_downloads. Returns a result dict."""
    text = (text or "").strip()
    if not text:
        return {"status": "error", "result": "Enter text to synthesize."}
    try:
        import pyttsx3
    except Exception:
        return {"status": "queued",
                "result": "Offline text-to-speech needs pyttsx3 (uses your system voices, no download). "
                          "Install it with: pip install pyttsx3"}
    name = "%s.wav" % uuid.uuid4().hex
    path = os.path.join(OUT, name)
    try:
        engine = pyttsx3.init()
        engine.save_to_file(text, path)
        engine.runAndWait()
        try:
            engine.stop()
        except Exception:
            pass
    except Exception as exc:
        return {"status": "error", "result": "TTS engine error: %s" % str(exc)[:160]}
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return {"status": "error",
                "result": "The voice engine produced no audio (no system voice available on this device)."}
    return {"status": "ok", "url": "/downloads/" + name, "filename": name,
            "kind": "audio", "backend": "pyttsx3"}


def transcribe_file(path):
    """Transcribe an audio file with faster-whisper. Returns a result dict."""
    if not os.path.exists(path):
        return {"status": "error", "result": "Audio file not found."}
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return {"status": "queued",
                "result": "Local speech-to-text needs faster-whisper. Install it with: "
                          "pip install faster-whisper  (it downloads a small model on first use; "
                          "runs on CPU)."}
    model_name = os.environ.get("AIWS_WHISPER_MODEL", "base")
    try:
        model = _whisper_cache.get(model_name)
        if model is None:
            model = WhisperModel(model_name, device="cpu", compute_type="int8")
            _whisper_cache[model_name] = model
        segments, info = model.transcribe(path)
        text = " ".join(s.text.strip() for s in segments).strip()
        return {"status": "ok", "result": text or "(no speech detected)",
                "backend": "faster-whisper:" + model_name,
                "lang": getattr(info, "language", None)}
    except Exception as exc:
        return {"status": "error", "result": "Transcription failed: %s" % str(exc)[:180]}

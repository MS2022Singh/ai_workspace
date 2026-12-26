"""
AI Workspace OS - Local LLM Engine
==================================
Local-only inference via Ollama (through litellm). No cloud calls are made
from this module. Model selection is DYNAMIC: instead of a single hard-coded
model, the engine discovers which models are actually installed in Ollama and
picks the best fit for the task, then falls back gracefully with a clear,
actionable message if nothing is available.

Design (functional, one responsibility per function):
    _ollama_base()        -> resolve the local Ollama host (env override)
    list_local_models()   -> models actually pulled in Ollama (cached)
    _parse_size_b()       -> best-effort parameter size from a model tag
    _rank_model()         -> score one model for a task (higher = better)
    select_model()        -> choose the best installed model for a task
    _build_messages()     -> assemble the chat message list
    _timeout()            -> resolve completion timeout
    generate_response()   -> orchestrate selection + completion (public API)
    get_status()          -> health snapshot for the UI / a status endpoint

Environment overrides (all optional, all strictly local):
    AIWS_OLLAMA_HOST   base URL, default http://localhost:11434
    AIWS_LLM_MODEL     pin an exact model (e.g. ollama/llama3.2:3b); skips auto
    AIWS_LLM_FALLBACK  fallback model id used only if nothing is installed
    AIWS_LLM_TIMEOUT   completion timeout in seconds (default 300)
"""

import os
import re
import json
import time
import urllib.request

import litellm

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Last-resort fallback only; the engine prefers whatever is actually installed.
FALLBACK_MODEL = os.environ.get("AIWS_LLM_FALLBACK", "ollama/llama3.2:3b")

# How long (seconds) to trust a discovered model list before re-querying Ollama.
_MODEL_CACHE_TTL = 30
_model_cache = {"at": 0.0, "models": []}

# Family preference when several general models are installed (earlier = better).
_GENERAL_FAMILIES = ["llama", "qwen", "mistral", "mixtral", "gemma", "phi"]
# Substrings that mark a coding-specialised model.
_CODE_HINTS = ["coder", "codellama", "deepseek-coder", "starcoder", "code"]
# Substrings that mark a reasoning / chain-of-thought model. These emit huge
# hidden <think> streams and are far too slow on CPU for interactive chat, so
# they are never auto-selected (a user may still pin one via the switcher).
_REASONING_HINTS = ["deepseek-r1", "qwq", "marco-o1", "o1-", "-o1", "reasoning", "-r1", ":r1"]

# The 7 Prompt Methodologies from MASTER_BLUEPRINT.md (preserved verbatim).
PROMPT_MODES = {
    "genius": "Break down the concept using advanced analogies, real-world applications, counterexamples, and multiple perspectives. Test the user's understanding with expert-level questions.",
    "skill_master": "Assume you are a master of this skill with 20+ years of experience. Reverse-engineer the process and build a day-by-day plan to reach that level using only free resources.",
    "mental_blocks": "Analyze this like a cognitive scientist. Identify root causes, behavioral patterns, and design a habit loop to eliminate the issue.",
    "clarity": "Explain step-by-step using metaphors, visual imagery, and real-world examples. Create a mental shortcut or framework to remember it forever.",
    "phd": "Teach this from first principles, explain all foundational theories, include historical evolution, and provide key papers/books for further study. Write in full, detailed paragraphs. Do NOT use bullet points.",
    "mental_frameworks": "Build a custom mental model or decision framework that simplifies how to approach, evaluate, and improve over time like a pro.",
    "brain_30d": "Design a practical 30-day brain upgrade program including high-IQ routines, mind-expanding prompts, memory techniques, and strategic rest."
}

# ---------------------------------------------------------------------------
# Ollama discovery (local-only, proxy-bypassed)
# ---------------------------------------------------------------------------

def _ollama_base():
    """Resolve the local Ollama base URL. Never points at a cloud host."""
    return os.environ.get("AIWS_OLLAMA_HOST", "http://localhost:11434").rstrip("/")


def list_local_models(force=False):
    """Return models actually pulled in Ollama, e.g.
    ["ollama/llama3.2:3b", "ollama/qwen2.5-coder:7b"].

    Cached for a few seconds. Returns [] if Ollama is unreachable; it never
    raises, so callers can treat [] as "nothing available right now".
    """
    now = time.time()
    if (not force and _model_cache["models"]
            and (now - _model_cache["at"]) < _MODEL_CACHE_TTL):
        return list(_model_cache["models"])

    models = []
    try:
        req = urllib.request.Request(
            _ollama_base() + "/api/tags",
            headers={"Accept": "application/json"},
        )
        # Bypass any configured proxy for the localhost call.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for item in data.get("models", []):
            name = item.get("name") or item.get("model")
            if name:
                models.append(name if name.startswith("ollama/") else "ollama/" + name)
    except Exception:
        models = []

    if models:
        _model_cache["at"] = now
        _model_cache["models"] = list(models)
    return models


# ---------------------------------------------------------------------------
# Model selection
# ---------------------------------------------------------------------------

def _parse_size_b(name):
    """Best-effort parameter size in billions parsed from a tag:
    'qwen2.5-coder:7b' -> 7.0, 'llama3.2:3b' -> 3.0, '1.5b' -> 1.5, else 0.0.
    """
    match = re.search(r"(\d+(?:\.\d+)?)\s*b\b", name.lower())
    return float(match.group(1)) if match else 0.0


def _rank_model(name, task):
    """Score an installed model for a task; higher is better. Deterministic."""
    low = name.lower()
    is_code = task == "code"
    is_coder_model = any(hint in low for hint in _CODE_HINTS)

    score = 0.0
    # Match the model type to the task type first (this dominates).
    if is_code and is_coder_model:
        score += 1000.0
    elif not is_code and not is_coder_model:
        score += 500.0
    # General-family preference breaks ties among same-type models.
    for i, fam in enumerate(_GENERAL_FAMILIES):
        if fam in low:
            score += (len(_GENERAL_FAMILIES) - i) * 10.0
            break
    # Capability by size, lightly weighted so it only breaks remaining ties.
    score += _parse_size_b(low)
    # Never auto-pick a reasoning model for interactive use (too slow on CPU).
    if any(h in low for h in _REASONING_HINTS):
        score -= 5000.0
    return score


def select_model(task=None):
    """Choose a model id. Precedence:
    1. AIWS_LLM_MODEL env pin (explicit user choice).
    2. Best-ranked model among those actually installed in Ollama.
    3. FALLBACK_MODEL (may be uninstalled; completion surfaces a clear error).
    """
    pinned = os.environ.get("AIWS_LLM_MODEL")
    if pinned:
        return pinned if pinned.startswith("ollama/") else "ollama/" + pinned

    installed = list_local_models()
    if installed:
        return sorted(installed, key=lambda m: _rank_model(m, task), reverse=True)[0]
    return FALLBACK_MODEL


# ---------------------------------------------------------------------------
# Completion
# ---------------------------------------------------------------------------

def _build_messages(prompt, system_prompt, mode):
    """Assemble the chat messages, injecting a prompt methodology if selected."""
    if not system_prompt:
        system_prompt = ("You are the AI Workspace OS. You are calm, highly competent, "
                         "and technically precise. Answer accurately and cite sources "
                         "when applicable.")
    if mode in PROMPT_MODES:
        system_prompt += "\n\nRESPONSE FRAMEWORK (%s):\n%s" % (mode.upper(), PROMPT_MODES[mode])
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]


def _timeout():
    """Completion timeout in seconds (long, to allow slow CPU generation)."""
    try:
        return int(os.environ.get("AIWS_LLM_TIMEOUT", "180"))
    except (TypeError, ValueError):
        return 180


def _max_tokens():
    """Cap generation length so a slow CPU run can't spin for minutes."""
    try:
        return int(os.environ.get("AIWS_LLM_MAX_TOKENS", "800"))
    except (TypeError, ValueError):
        return 800


def generate_response(prompt, system_prompt=None, mode="default", task=None, model=None):
    """Public entry point. Dynamically selects a local model (unless `model`
    is passed) and runs the completion through litellm/Ollama.

    Backward compatible with the previous signature
    generate_response(prompt, system_prompt, mode). Returns the text, or a
    clear, actionable error string. Never raises.
    """
    chosen = model or select_model(task)
    messages = _build_messages(prompt, system_prompt, mode)
    try:
        response = litellm.completion(
            model=chosen,
            messages=messages,
            api_base=_ollama_base(),
            timeout=_timeout(),
            max_tokens=_max_tokens(),
        )
        return response.choices[0].message.content
    except Exception as exc:
        installed = list_local_models(force=True)
        if not installed:
            return ("[LLM ERROR] No local models are available and Ollama could not "
                    "be reached.\nStart it with `ollama serve`, then pull a model, "
                    "e.g. `ollama pull llama3.2:3b`.")
        tag = chosen.split("/", 1)[-1]
        available = ", ".join(m.split("/", 1)[-1] for m in installed)
        return ("[LLM ERROR] %s\nModel '%s' may not be installed. Installed: %s\n"
                "Pull it with `ollama pull %s`, or set AIWS_LLM_MODEL to one you have."
                % (str(exc), tag, available, tag))


def generate_stream(prompt, system_prompt=None, mode="default", task=None, model=None):
    """Yield the response incrementally as text deltas, for live streaming to
    the UI. Yields a clear error string once on failure. Never raises."""
    chosen = model or select_model(task)
    messages = _build_messages(prompt, system_prompt, mode)
    try:
        stream = litellm.completion(
            model=chosen,
            messages=messages,
            api_base=_ollama_base(),
            timeout=_timeout(),
            max_tokens=_max_tokens(),
            stream=True,
        )
        for chunk in stream:
            try:
                delta = chunk.choices[0].delta.content
            except Exception:
                delta = None
            if delta:
                yield delta
    except Exception as exc:
        installed = list_local_models(force=True)
        tag = chosen.split("/", 1)[-1]
        if not installed:
            yield "[LLM ERROR] Ollama unreachable. Run `ollama serve`, then pull a model."
        else:
            available = ", ".join(m.split("/", 1)[-1] for m in installed)
            yield ("[LLM ERROR] %s\nModel '%s' may not be installed. Installed: %s"
                   % (str(exc), tag, available))


def get_status():
    """Health snapshot suitable for the UI or a /api/llm/status endpoint."""
    installed = list_local_models(force=True)
    return {
        "ollama_host": _ollama_base(),
        "reachable": bool(installed),
        "installed_models": installed,
        "selected_default": select_model(None),
        "selected_code": select_model("code"),
        "fallback": FALLBACK_MODEL,
    }

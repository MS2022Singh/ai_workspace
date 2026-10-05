import os
import litellm
from core.prompts.mode_manager import get_system_prompt

# ─── Small/fast models that don't freeze the system ───
# These are ~2GB and run on CPU in 10-30s for typical prompts.
MODEL_MAP = {
    # Use fastest small model for everything by default
    "auto":             "ollama/llama3.2:3b",
    "skill_master":     "ollama/llama3.2:3b",
    "clarity":          "ollama/llama3.2:3b",
    "mental_block":     "ollama/llama3.2:3b",
    "brain_upgrade":    "ollama/llama3.2:3b",
    "business":         "ollama/llama3.2:3b",
    "phd":              "ollama/llama3.2:3b",       # smaller reasoning model
    "genius":           "ollama/llama3.2:3b",
    "mental_framework": "ollama/llama3.2:3b",
    "research":         "ollama/llama3.2:3b",
    "code":             "ollama/qwen2.5-coder:7b",   # code needs bigger, but user-invoked only
    "coding":           "ollama/qwen2.5-coder:7b",
    "debate":           "ollama/llama3.2:3b",
}

DEFAULT_MODEL = "ollama/llama3.2:3b"

# Hard cap on tokens to prevent runaway generation
MAX_TOKENS = 1024


async def generate_response(user_input: str, mode: str = "auto", context: str = "", model_override: str = None):
    """Local-only LLM call, optimized for CPU-bound systems."""
    system_prompt = get_system_prompt(mode)
    if context and context.strip():
        system_prompt += (
            "\n\n=== VERIFIED CONTEXT ===\n"
            + context[:2000]  # cap context size to prevent huge prompts
            + "\n=== END ==="
        )
    else:
        system_prompt += (
            "\n\n[NO VERIFIED CONTEXT PROVIDED — Do not cite any source. "
            "Say: 'I couldn't verify this from an authoritative source.']"
        )

    model = model_override or MODEL_MAP.get(mode, DEFAULT_MODEL)

    try:
        resp = await litellm.acompletion(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input}
            ],
            timeout=180,
            temperature=0.7,
            max_tokens=MAX_TOKENS,
        )
        return resp.choices[0].message.content
    except Exception as e:
        return f"[LLM ERROR] {str(e)[:200]}\nModel: {model}\nTry: ollama serve"

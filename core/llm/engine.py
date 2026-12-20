import os
import litellm

# Default to the smallest, fastest local model
DEFAULT_MODEL = "ollama/llama3.2:3b"

# The 7 Prompt Methodologies from MASTER_BLUEPRINT.md
PROMPT_MODES = {
    "genius": "Break down the concept using advanced analogies, real-world applications, counterexamples, and multiple perspectives. Test the user's understanding with expert-level questions.",
    "skill_master": "Assume you are a master of this skill with 20+ years of experience. Reverse-engineer the process and build a day-by-day plan to reach that level using only free resources.",
    "mental_blocks": "Analyze this like a cognitive scientist. Identify root causes, behavioral patterns, and design a habit loop to eliminate the issue.",
    "clarity": "Explain step-by-step using metaphors, visual imagery, and real-world examples. Create a mental shortcut or framework to remember it forever.",
    "phd": "Teach this from first principles, explain all foundational theories, include historical evolution, and provide key papers/books for further study. Write in full, detailed paragraphs. Do NOT use bullet points.",
    "mental_frameworks": "Build a custom mental model or decision framework that simplifies how to approach, evaluate, and improve over time like a pro.",
    "brain_30d": "Design a practical 30-day brain upgrade program including high-IQ routines, mind-expanding prompts, memory techniques, and strategic rest."
}

def generate_response(prompt, system_prompt=None, mode="default"):
    if not system_prompt:
        system_prompt = "You are the AI Workspace OS. You are calm, highly competent, and technically precise. Answer accurately and cite sources when applicable."
    
    # Inject the Prompt Methodology if a mode is selected
    if mode in PROMPT_MODES:
        system_prompt += f"\n\nRESPONSE FRAMEWORK ({mode.upper()}):\n{PROMPT_MODES[mode]}"
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt}
    ]
    
    try:
        response = litellm.completion(
            model=DEFAULT_MODEL,
            messages=messages,
            timeout=300 # 5 minutes to allow for slow CPU generation
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"[LLM ERROR] {str(e)}\nTry running `ollama serve` if not already running."

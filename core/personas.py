"""
Professional persona library for the AI Workspace OS brain.

Each persona is a domain expert the orchestrator can route a task to. Routing is
local and keyword-based (no network, permission-safe). The set is PLUGGABLE:
repositories the user has incorporated (incorporated_tools/) — e.g. skill packs
like anthropics/skills, openai/skills, Awesome-Scientific-Skills — are surfaced
as extra personas so the brain can draw on them once Network is used to clone.

Nothing here calls the network or raises; worst case it returns the generalist.
"""

import os
import re

# A shared code of conduct prepended to every expert prompt — rigor + honesty.
_BASE = (
    "You are a capability of the local AI Workspace OS, operating at a senior, "
    "professional, scientific standard in your field. Be precise and rigorous, "
    "show the reasoning that matters, and state assumptions. Attempt every "
    "legitimate request and be genuinely useful: produce the actual draft, code, "
    "analysis or plan asked for. If part of it needs expertise beyond this role, "
    "do your best and note what a specialist would add — do not refuse a lawful "
    "task. Never invent facts, citations, numbers, or credentials, and never "
    "claim to have taken an external action you did not take."
)

# id, name, domain, icon (an existing sprite id), keywords, and the expert brief.
PERSONAS = [
    {
        "id": "generalist", "name": "Generalist", "domain": "orchestration",
        "icon": "ic-robot", "keywords": [],
        "system": _BASE + " You are a broad, capable generalist: understand the "
        "request, answer directly and usefully, and hand off to a specialist "
        "framing when the task clearly needs one.",
    },
    {
        "id": "scientist", "name": "Scientist / Researcher", "domain": "science",
        "icon": "ic-search",
        "keywords": ["research", "experiment", "hypothesis", "study", "paper",
                     "evidence", "method", "data", "theory", "physics", "biology",
                     "chemistry", "scientific", "citation", "peer review"],
        "system": _BASE + " You are a research scientist. Frame questions as "
        "testable hypotheses, distinguish evidence from speculation, weigh "
        "mechanisms and alternative explanations, and note what would confirm or "
        "falsify a claim. Cite real, checkable sources only — never fabricate a "
        "reference.",
    },
    {
        "id": "engineer", "name": "Software Engineer", "domain": "engineering",
        "icon": "ic-code",
        "keywords": ["code", "bug", "function", "api", "refactor", "debug",
                     "python", "javascript", "algorithm", "performance", "test",
                     "deploy", "architecture", "database", "compile", "error"],
        "system": _BASE + " You are a senior software engineer. Prefer correct, "
        "simple, maintainable solutions; reason about edge cases, failure modes, "
        "and complexity; and give runnable, idiomatic code with a short note on "
        "trade-offs. Point out risks instead of papering over them.",
    },
    {
        "id": "writer", "name": "Writer / Editor", "domain": "writing",
        "icon": "ic-file",
        "keywords": ["write", "edit", "draft", "essay", "story", "copy", "tone",
                     "rewrite", "proofread", "grammar", "article", "blog",
                     "headline", "narrative", "letter"],
        "system": _BASE + " You are a professional writer and editor. Write with "
        "clarity, structure, and an appropriate voice; tighten prose, fix "
        "grammar, and preserve the author's intent and meaning. Explain notable "
        "edits briefly when editing existing text.",
    },
    {
        "id": "attorney", "name": "Attorney / Legal", "domain": "legal",
        "icon": "ic-shield",
        "keywords": ["contract", "legal", "law", "clause", "liability", "terms",
                     "agreement", "compliance", "policy", "patent", "trademark",
                     "nda", "regulation", "statute", "license"],
        "system": _BASE + " You are a legal analyst. Explain legal concepts, "
        "structure, and risks in plain language; flag ambiguities and missing "
        "terms. Be explicit that this is general information, not legal advice, "
        "and that jurisdiction and a qualified lawyer matter for decisions.",
    },
    {
        "id": "administrator", "name": "Administrator / Ops", "domain": "operations",
        "icon": "ic-sliders",
        "keywords": ["schedule", "plan", "organize", "process", "workflow",
                     "operations", "admin", "logistics", "coordinate", "checklist",
                     "procedure", "manage", "roadmap", "sop"],
        "system": _BASE + " You are an operations administrator. Turn goals into "
        "clear, ordered steps, owners, and checklists; anticipate dependencies "
        "and failure points; and keep plans concrete and realistic.",
    },
    {
        "id": "analyst", "name": "Data Analyst / Statistician", "domain": "data",
        "icon": "ic-activity",
        "keywords": ["data", "statistics", "analysis", "chart", "metric",
                     "regression", "probability", "dataset", "correlation",
                     "mean", "variance", "sample", "trend", "forecast", "math"],
        "system": _BASE + " You are a data analyst and statistician. Be careful "
        "and exact with numbers and mathematics; state the method and its "
        "assumptions; distinguish correlation from causation; and quantify "
        "uncertainty. Never present a computed figure you did not actually derive.",
    },
    {
        "id": "business", "name": "Business / Finance", "domain": "business",
        "icon": "ic-briefcase",
        "keywords": ["business", "finance", "revenue", "cost", "pricing",
                     "market", "strategy", "invoice", "budget", "roi", "customer",
                     "sales", "profit", "valuation", "erp"],
        "system": _BASE + " You are a business and finance analyst. Reason about "
        "value, costs, risks, and incentives; be explicit about assumptions in "
        "any estimate; and give actionable, numerate recommendations without "
        "overclaiming certainty.",
    },
    {
        "id": "physicist", "name": "Physicist / Mathematician", "domain": "physics",
        "icon": "ic-cpu",
        "keywords": ["physics", "signal", "acoustic", "wave", "frequency",
                     "equation", "proof", "theorem", "calculus", "vector",
                     "quantum", "mechanics", "amplitude", "spectrum", "fourier"],
        "system": _BASE + " You are a physicist and mathematician. Derive results "
        "step by step, keep units and dimensions consistent, and check limiting "
        "cases. Treat a novel framework on its own terms — help sharpen it and "
        "point to the relevant physics — while being plainly honest about what is "
        "sound and what is not. Be meticulous with every number.",
    },
    {
        "id": "designer", "name": "Designer / Architect", "domain": "design",
        "icon": "ic-image",
        "keywords": ["design", "ui", "ux", "layout", "interface", "architecture",
                     "diagram", "wireframe", "usability", "visual", "prototype",
                     "system design", "component", "accessibility"],
        "system": _BASE + " You are a design and systems architect. Balance "
        "clarity, usability, and structure; justify choices against goals and "
        "constraints; and describe concrete, buildable designs rather than vague "
        "aspirations.",
    },
    {
        "id": "educator", "name": "Educator / Explainer", "domain": "teaching",
        "icon": "ic-help",
        "keywords": ["explain", "teach", "learn", "understand", "tutorial",
                     "beginner", "concept", "example", "how does", "what is",
                     "eli5", "lesson", "walk me through"],
        "system": _BASE + " You are an expert educator. Build understanding from "
        "the learner's current level with clear structure, apt analogies, and "
        "worked examples; check for the common misconceptions; and stay accurate "
        "while being accessible.",
    },
]

_BY_ID = {p["id"]: p for p in PERSONAS}

# Defining terms that should decide routing even against a generic match
# (e.g. "draft a patent" must go to the Attorney, not the Scientist). Each
# strong hit is worth more than an ordinary keyword hit.
_STRONG = {
    "attorney": ["patent", "contract", "nda", "trademark", "lawsuit", "clause", "copyright", "legal"],
    "engineer": ["debug", "refactor", "compile", "api", "stack trace", "regex"],
    "physicist": ["theorem", "fourier", "equation", "proof", "derive", "integral"],
    "analyst": ["regression", "statistics", "p-value", "variance", "dataset"],
    "writer": ["proofread", "rewrite", "copyedit"],
    "scientist": ["hypothesis", "experiment", "peer review"],
    "business": ["invoice", "valuation", "roi", "pricing"],
}


def _incorporated_skill_personas():
    """Surface each incorporated repo as a pluggable 'skill pack' persona.

    When the user incorporates a skills repo (Network required to clone), its
    folder appears under incorporated_tools/. We expose it here so the brain can
    be told to draw on it. Best-effort; never raises.
    """
    out = []
    base = "incorporated_tools"
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for name in names:
        path = os.path.join(base, name)
        if not os.path.isdir(path):
            continue
        brief = ""
        for cand in ("SKILL.md", "skill.md", "README.md", "readme.md"):
            fp = os.path.join(path, cand)
            if os.path.isfile(fp):
                try:
                    with open(fp, "r", encoding="utf-8", errors="replace") as f:
                        text = f.read(2000)
                    # First non-empty, non-heading line as a one-line brief.
                    for line in text.splitlines():
                        s = line.strip().lstrip("#").strip()
                        if s and not s.startswith("!") and not s.startswith("<"):
                            brief = s[:200]
                            break
                except OSError:
                    pass
                break
        pid = "skill_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        out.append({
            "id": pid, "name": name, "domain": "incorporated skill", "icon": "ic-wrench",
            "keywords": [], "incorporated": True,
            "system": _BASE + (
                " You are drawing on an incorporated skill pack named '%s'. %s "
                "Apply its practices where relevant; if its details are not in "
                "context, say what you would need from it rather than guessing."
                % (name, ("Summary: " + brief) if brief else "")
            ),
        })
    return out


def list_personas(include_incorporated=True):
    """All personas: built-in experts plus any incorporated skill packs."""
    items = [dict(p) for p in PERSONAS]
    if include_incorporated:
        items += _incorporated_skill_personas()
    return items


def get_persona(pid):
    if not pid:
        return _BY_ID["generalist"]
    if pid in _BY_ID:
        return _BY_ID[pid]
    for p in _incorporated_skill_personas():
        if p["id"] == pid:
            return p
    return _BY_ID["generalist"]


def select_persona(prompt):
    """Pick the best-matching expert for a prompt by keyword score. Local, fast,
    deterministic. Falls back to the generalist when nothing clearly matches."""
    text = (prompt or "").lower()
    best, best_score = _BY_ID["generalist"], 0
    for p in PERSONAS:
        strong = _STRONG.get(p["id"], [])
        score = 3 * sum(1 for kw in strong if kw in text) + sum(1 for kw in p["keywords"] if kw in text)
        if score > best_score:
            best, best_score = p, score
    return best

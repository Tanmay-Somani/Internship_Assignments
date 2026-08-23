"""
Placeholder seam for swapping the deterministic rule-based generator and/or
critics for a real Groq-hosted LLM call (solution-agnostic infrastructure).

NOT wired into the pipeline yet and never imported at runtime. To plug in a
real model later:

  1. Put GROQ_API_KEY = "<key>" in critic_mvp/config.py (or .env).
  2. Implement the HTTP call inside call_groq() below (stdlib urllib is enough).
  3. In generator.py replace naive_agent() to build its conclusion text from
     call_groq(...), and/or in critics.py have Critic.critique() delegate its
     verdict to call_groq(...) instead of rule checks.

No call site needs restructuring for that swap — everything downstream
(calibration, collusion, reporting) consumes Scenario/CriticVerdict objects
and does not care who produced them.
"""

import json
import urllib.request


def call_groq(prompt: str, model: str = "llama-3.1-70b-versatile") -> str:
    """
    Placeholder for swapping the deterministic rule-based generator and/or
    critics for a real Groq-hosted LLM call. Not wired into the pipeline yet —
    call sites should be able to swap in this function later without
    restructuring the rest of the code.
    """
    try:
        from . import config
        key = getattr(config, "GROQ_API_KEY", None)
    except Exception:
        key = None
    if not key or key == "REPLACE_ME":
        raise NotImplementedError(
            "Add your GROQ_API_KEY in config.py and implement this call."
        )
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"]

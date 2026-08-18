"""
Optional LLM backend
----------------------
The rule-based extraction/classification stages work standalone with no
API key, which is what makes this prototype demoable anywhere. But the
whole pitch is "agentic AI" -- so this module adds real LLM call paths
you can switch on with your own API key: Anthropic (Claude) or Google
Gemini (which has a genuinely free tier, no credit card required, via
Google AI Studio).

Usage:
    export ANTHROPIC_API_KEY="your-key-here"      # Claude path
    # or
    export GEMINI_API_KEY="your-key-here"          # free Gemini path
    python3 run_pipeline.py --use-llm

If no key is set for either provider, run_pipeline.py automatically
falls back to the rule-based stages, so the prototype never breaks in a
demo for lack of a key.
"""

import os
import json


def llm_available():
    return bool(os.environ.get("ANTHROPIC_API_KEY")) or bool(os.environ.get("GEMINI_API_KEY"))


def active_provider():
    """Prefer Claude if both are set, otherwise use whichever is available."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    return None


def call_claude(system_prompt, user_prompt, model="claude-sonnet-4-6", max_tokens=1500):
    """Thin wrapper around the Anthropic API. Requires `pip install anthropic`."""
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from environment
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


GEMINI_MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]


def call_gemini(system_prompt, user_prompt, model=None, max_tokens=1500):
    """
    Thin wrapper around the Gemini API (free tier). Requires `pip install google-genai`.

    Google has been deprecating free-tier model names quickly (several changes
    in mid-2026 alone), so rather than hardcoding one model and breaking every
    time Google renames things, this tries a short list of current candidates
    in order and uses the first one that responds successfully.
    """
    from google import genai
    from google.genai import types

    client = genai.Client()  # reads GEMINI_API_KEY from environment

    candidates = [model] if model else GEMINI_MODEL_CANDIDATES
    last_error = None

    for candidate_model in candidates:
        try:
            response = client.models.generate_content(
                model=candidate_model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=max_tokens,
                ),
            )
            return response.text
        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(
        f"All Gemini model candidates failed. Last error: {last_error}. "
        f"Check https://ai.google.dev/gemini-api/docs/models for current free-tier model names."
    )


def call_llm(system_prompt, user_prompt, max_tokens=1500):
    """Routes to whichever provider has a key set."""
    provider = active_provider()
    if provider == "anthropic":
        return call_claude(system_prompt, user_prompt, max_tokens=max_tokens)
    elif provider == "gemini":
        return call_gemini(system_prompt, user_prompt, max_tokens=max_tokens)
    else:
        raise RuntimeError("No LLM API key found (ANTHROPIC_API_KEY or GEMINI_API_KEY)")


def llm_extract_statements(transcript_text):
    system_prompt = (
        "You extract discrete business process statements from messy SAP "
        "discovery workshop transcripts. Return ONLY a JSON array, no other "
        "text. Each item: {\"statement_id\": \"STMT-001\", \"statement_text\": "
        "\"...\", \"source_hint\": \"short quote or topic marker from the "
        "original text so it can be traced back\"}. Split any paragraph that "
        "mixes two distinct processes into separate statements. Skip "
        "meeting metadata (attendee lists, headers)."
    )
    raw = call_llm(system_prompt, transcript_text)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Model occasionally wraps in markdown fences despite instructions
        cleaned = raw.strip().strip("```json").strip("```").strip()
        return json.loads(cleaned)


def llm_classify_statement(statement_text, process_library):
    library_json = json.dumps(process_library, indent=2)
    system_prompt = (
        "You are classifying a business process statement from an SAP "
        "discovery workshop as FIT (standard S/4HANA functionality covers "
        "it) or GAP (it requires custom work), against the given standard "
        "process library. Return ONLY a JSON object, no other text: "
        "{\"status\": \"FIT\" or \"GAP\", \"confidence\": 0-1 float, "
        "\"matched_process_id\": \"...\" or null, \"reasoning\": \"one or two "
        "sentences explaining the call, including if it's a partial fit "
        "with a documented exception\"}."
    )
    user_prompt = (
        f"Standard process library:\n{library_json}\n\n"
        f"Statement to classify:\n{statement_text}"
    )
    raw = call_llm(system_prompt, user_prompt, max_tokens=400)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        cleaned = raw.strip().strip("```json").strip("```").strip()
        return json.loads(cleaned)

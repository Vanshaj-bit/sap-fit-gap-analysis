# Fit-Gap Automation Prototype

Turns messy SAP discovery inputs (workshop transcripts + custom ABAP code)
into a structured, traceable fit-gap workbook, matching the Explore phase
of SAP Activate.

## Web Frontend (recommended for the demo video)

Instead of running everything in the terminal, there's a Streamlit web UI
that wraps the same pipeline in a clickable browser interface — much better
for recording a demo.

Setup:
```
pip install streamlit pandas openpyxl scikit-learn
```

Run:
```
streamlit run app.py
```

This opens automatically in your browser (usually http://localhost:8501).
Check "Use sample data" in the sidebar, click **Run Analysis**, and you'll
see live metrics, a color-coded fit-gap table, the custom code analysis
table with risk signals, and a download button for the Excel workbook —
all without touching a terminal after the initial launch command.

## Setup (backend / terminal mode)

```
pip install pandas openpyxl scikit-learn
```

Optional, for real LLM-backed extraction/classification instead of the
rule-based fallback. Two provider options:

**Option A — Anthropic Claude (paid, requires credits):**
```
pip install anthropic
export ANTHROPIC_API_KEY="your-key-here"
```

**Option B — Google Gemini (free tier, no credit card required):**
```
pip install google-genai
export GEMINI_API_KEY="your-key-here"
```
Get a free key at https://aistudio.google.com — sign in with a Google
account, click "Get API key." No billing setup needed.

If both keys are set, Claude is used by default. Either path is
auto-detected — no code changes needed to switch providers.

## Run

Rule-based mode (no API key needed, works out of the box):
```
python3 run_pipeline.py
```

LLM-backed mode (requires ANTHROPIC_API_KEY):
```
python3 run_pipeline.py --use-llm
```

Custom inputs:
```
python3 run_pipeline.py --transcript your_transcript.txt --abap-dir your_abap_folder
```

Output: `fit_gap_output.xlsx` with three tabs — Fit-Gap Analysis (color-coded),
Summary, and Custom Code Analysis.

## Pipeline stages

1. **extraction.py** — splits discovery transcript into discrete process
   statements, keeping line-number references for traceability.
2. **classification.py** — TF-IDF similarity match against a standard
   S/4HANA process library, flags explicit custom-build language as GAP
   regardless of similarity score.
3. **abap_analysis.py** — static-heuristic scan of custom ABAP code:
   infers business domain, flags risk signals (hardcoded values, BAPIs
   called directly bypassing standard frameworks), checks for overlap
   with standard functionality rather than assuming custom = gap.
4. **report_generator.py** — assembles everything into the final Excel
   workbook.
5. **llm_backend.py** — optional real Claude-backed extraction/classification,
   auto-falls-back to rule-based if no API key is set.

## Known limitations (be upfront about these)

- Rule-based classification uses text similarity, not true semantic
  understanding — the LLM mode is the intended real path.
- Standard process library is a small illustrative set (7 entries), not
  a full SAP Best Practices reference.
- ABAP analysis is heuristic/regex-based, not a true parser — it triages
  and flags for human review, it does not replace an ABAP developer.
- No handling yet for a paragraph that mixes two distinct processes in
  rule-based mode (the LLM mode handles this better).

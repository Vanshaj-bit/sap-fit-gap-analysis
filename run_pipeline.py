"""
End-to-end pipeline: transcript + custom code -> extraction -> classification
-> ABAP analysis -> fit-gap workbook

Usage:
    python3 run_pipeline.py
    python3 run_pipeline.py --use-llm
    python3 run_pipeline.py --transcript my_transcript.txt --abap-dir my_abap_folder

If --use-llm is passed but no ANTHROPIC_API_KEY is set in the environment,
this automatically falls back to the rule-based stages rather than failing,
so the prototype is always demoable.
"""

import argparse
from extraction import load_transcript, extract_process_statements
from classification import classify_statements
from abap_analysis import analyze_abap_files
from report_generator import load_json, build_workbook
from llm_backend import llm_available, llm_extract_statements, llm_classify_statement


def run(transcript_path="sample_transcript.txt",
        library_path="standard_process_library.json",
        abap_dir="sample_abap",
        output_path="fit_gap_output.xlsx",
        use_llm=False):

    process_library = load_json(library_path)

    use_llm_actual = use_llm and llm_available()
    if use_llm and not llm_available():
        print("--use-llm was passed but no ANTHROPIC_API_KEY found in environment.")
        print("Falling back to rule-based extraction/classification.\n")

    print(f"Mode: {'LLM-backed (Claude)' if use_llm_actual else 'Rule-based (no API key required)'}")
    print("=" * 60)

    print("\nSTAGE 1: Extraction")
    print("-" * 50)
    transcript = load_transcript(transcript_path)

    if use_llm_actual:
        statements = llm_extract_statements(transcript)
    else:
        statements = extract_process_statements(transcript)
    print(f"Extracted {len(statements)} process statements from {transcript_path}")

    print("\nSTAGE 2: Classification")
    print("-" * 50)
    if use_llm_actual:
        classified = []
        for s in statements:
            result = llm_classify_statement(s["statement_text"], process_library)
            classified.append({**s, **result})
    else:
        classified = classify_statements(statements, process_library)

    for c in classified:
        conf = c.get("confidence", "n/a")
        status = c.get("status", "UNKNOWN")
        print(f"  {c.get('statement_id', '?')}: {status} (confidence {conf})")

    print("\nSTAGE 3: Custom Code (ABAP) Analysis")
    print("-" * 50)
    abap_results = analyze_abap_files(abap_dir, process_library)
    for r in abap_results:
        print(f"  {r['filename']}: domain={r['inferred_domain']}, "
              f"complexity={r['structural_signals']['complexity_estimate']}, "
              f"risk_signals={len(r['risk_signals'])}")

    print("\nSTAGE 4: Fit-Gap Workbook Generation")
    print("-" * 50)
    build_workbook(classified, output_path, abap_results=abap_results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the fit-gap prototype pipeline")
    parser.add_argument("--transcript", default="sample_transcript.txt")
    parser.add_argument("--library", default="standard_process_library.json")
    parser.add_argument("--abap-dir", default="sample_abap")
    parser.add_argument("--output", default="fit_gap_output.xlsx")
    parser.add_argument("--use-llm", action="store_true",
                         help="Use real Claude API calls instead of rule-based logic (requires ANTHROPIC_API_KEY)")
    args = parser.parse_args()

    run(transcript_path=args.transcript,
        library_path=args.library,
        abap_dir=args.abap_dir,
        output_path=args.output,
        use_llm=args.use_llm)

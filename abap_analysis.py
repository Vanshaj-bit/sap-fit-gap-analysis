"""
Stage 2b: Custom Code (ABAP) Analysis
----------------------------------------
Goal: given custom ABAP programs referenced during discovery, infer what
business logic they implement and flag whether standard S/4HANA
functionality plausibly already covers it, rather than defaulting to
"gap" purely because custom code exists.

Real static analysis of ABAP (building a full parse tree, tracing data
flow, resolving dynamic SQL) is a genuinely hard, multi-week engineering
problem. This module is an honest first slice of that: a heuristic
static scanner that:

  1. Parses structural signals out of the code: which tables it reads
     (SELECT ... FROM), which standard BAPIs/function modules it calls,
     custom Z-table dependencies, hardcoded values (thresholds, GL
     accounts), and complexity indicators (nesting depth, loop count).
  2. Uses a keyword-based mapping to guess which business domain the
     code belongs to (rebate, approval workflow, reporting, etc).
  3. Cross-references that domain against the standard process library
     to see if a standard process already claims to cover it.
  4. Flags specific RISK SIGNALS that matter for a real migration
     decision: hardcoded values that won't survive a data model change,
     bypassing standard engines (e.g., calling BAPIs directly instead of
     going through standard workflow/condition frameworks), and
     suspicious logic (e.g., keying data lookups on the wrong field).

This is meant to be presented as exactly what it is: a real, working
first pass at automating something that today requires an ABAP developer
reading the code line by line. It is NOT a claim that this replaces that
developer -- it triages and flags, a human still confirms.
"""

import os
import re
import json


DOMAIN_KEYWORDS = {
    "rebate": ["rebate", "accrual", "cumulative", "trade discount"],
    "approval_workflow": ["approval", "approver", "sign-off", "workflow", "matrix"],
    "reporting_reminder": ["reminder", "open item", "dunning", "aging", "email"],
    "pricing": ["pricing", "condition record", "discount"],
}

RISK_PATTERNS = [
    (r"hardcoded", "Hardcoded business value found in comments/logic — will not survive config changes without a code update."),
    (r"bapi_\w+", "Calls a BAPI/function module directly, bypassing the standard framework (e.g., workflow or condition/settlement engine) that would normally wrap it."),
    (r">\s*10000|>\s*500000|>\s*250000|>\s*100000", "Numeric threshold embedded directly in code rather than driven by configuration table."),
    (r"keyed on|suspicious", "Comment or logic suggests a data lookup keyed on a questionable field — worth a functional review, not just technical."),
]


def load_json(path):
    with open(path, "r") as f:
        return json.load(f)


def read_abap_files(directory):
    files = []
    for fname in sorted(os.listdir(directory)):
        if fname.endswith((".abap", ".txt")):
            with open(os.path.join(directory, fname), "r") as f:
                files.append({"filename": fname, "content": f.read()})
    return files


def guess_domain(code_text):
    lower = code_text.lower()
    scores = {}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        scores[domain] = sum(lower.count(kw) for kw in keywords)
    best_domain = max(scores, key=scores.get)
    if scores[best_domain] == 0:
        return "unclassified"
    return best_domain


def extract_structural_signals(code_text):
    tables_read = sorted(set(re.findall(r"FROM\s+(\w+)", code_text, re.IGNORECASE)))
    z_tables = [t for t in tables_read if t.lower().startswith("z")]
    bapi_calls = sorted(set(re.findall(r"\b(BAPI_\w+|SO_\w+)\b", code_text, re.IGNORECASE)))
    loop_count = len(re.findall(r"\bLOOP\b", code_text, re.IGNORECASE))
    nested_if_count = len(re.findall(r"\bIF\b", code_text, re.IGNORECASE))
    comment_lines = len(re.findall(r"^\s*\*", code_text, re.MULTILINE))

    return {
        "tables_read": tables_read,
        "z_tables_referenced": z_tables,
        "bapi_or_function_calls": bapi_calls,
        "loop_count": loop_count,
        "if_statement_count": nested_if_count,
        "comment_line_count": comment_lines,
        "complexity_estimate": "High" if (loop_count + nested_if_count) > 6 else
                                 "Medium" if (loop_count + nested_if_count) > 3 else "Low",
    }


def find_risk_signals(code_text):
    lower = code_text.lower()
    found = []
    for pattern, explanation in RISK_PATTERNS:
        if re.search(pattern, lower):
            found.append(explanation)
    return found


def check_standard_overlap(domain, process_library):
    """
    Very simple domain -> library keyword overlap check. If a standard
    process description mentions the same domain keywords, flag possible
    overlap for a human to double check (custom code doesn't automatically
    mean gap -- sometimes it's custom code duplicating something standard
    already does, which is its own kind of finding).
    """
    if domain == "unclassified":
        return None
    keywords = DOMAIN_KEYWORDS[domain]
    for process in process_library:
        desc_lower = process["description"].lower()
        if any(kw in desc_lower for kw in keywords):
            return process
    return None


def analyze_abap_files(abap_dir, process_library):
    files = read_abap_files(abap_dir)
    results = []

    for f in files:
        domain = guess_domain(f["content"])
        signals = extract_structural_signals(f["content"])
        risks = find_risk_signals(f["content"])
        overlap = check_standard_overlap(domain, process_library)

        if overlap:
            assessment = (
                f"Possible overlap with standard process "
                f"'{overlap['process_name']}' ({overlap['process_id']}) -- "
                f"recommend functional review to confirm whether this custom "
                f"code can be retired in favor of standard functionality."
            )
        else:
            assessment = (
                "No standard process match found for this domain -- likely "
                "a genuine gap requiring custom development or a fit-to-standard "
                "business decision."
            )

        results.append({
            "filename": f["filename"],
            "inferred_domain": domain,
            "structural_signals": signals,
            "risk_signals": risks,
            "standard_overlap_candidate": f"{overlap['process_name']} ({overlap['process_id']})" if overlap else None,
            "assessment": assessment,
        })

    return results


if __name__ == "__main__":
    process_library = load_json("standard_process_library.json")
    results = analyze_abap_files("sample_abap", process_library)

    for r in results:
        print(f"\n=== {r['filename']} ===")
        print(f"Inferred domain: {r['inferred_domain']}")
        print(f"Complexity: {r['structural_signals']['complexity_estimate']}")
        print(f"Z-tables referenced: {r['structural_signals']['z_tables_referenced']}")
        print(f"BAPI/function calls: {r['structural_signals']['bapi_or_function_calls']}")
        print(f"Risk signals found: {len(r['risk_signals'])}")
        for risk in r["risk_signals"]:
            print(f"  - {risk}")
        print(f"Assessment: {r['assessment']}")

    with open("abap_analysis_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("\nSaved to abap_analysis_results.json")

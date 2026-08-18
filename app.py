"""
Streamlit frontend for the fit-gap prototype.

Run with:
    streamlit run app.py

This wraps the existing pipeline (extraction -> classification -> ABAP
analysis -> workbook generation) in an interactive UI, so the demo shows
a real product surface instead of a terminal.
"""

import streamlit as st
import pandas as pd
import os
import tempfile

from extraction import extract_process_statements
from classification import classify_statements
from abap_analysis import analyze_abap_files, read_abap_files
from report_generator import load_json, build_workbook
from llm_backend import llm_available

st.set_page_config(page_title="Fit-Gap Analysis Prototype", layout="wide")

st.title("SAP Fit-Gap Analysis — Prototype")
st.caption("Discovery transcript + custom ABAP code → structured, traceable fit-gap workbook")

# --- Sidebar: inputs ---
st.sidebar.header("Inputs")

use_sample = st.sidebar.checkbox("Use sample data", value=True)

if use_sample:
    transcript_text = open("sample_transcript.txt").read()
    abap_dir = "sample_abap"
    st.sidebar.success("Loaded sample discovery transcript + 2 ABAP programs")
else:
    uploaded_transcript = st.sidebar.file_uploader("Discovery transcript (.txt)", type=["txt"])
    uploaded_abap = st.sidebar.file_uploader("Custom ABAP files", type=["abap", "txt"], accept_multiple_files=True)
    transcript_text = uploaded_transcript.read().decode("utf-8") if uploaded_transcript else None
    abap_dir = None
    if uploaded_abap:
        abap_dir = tempfile.mkdtemp()
        for f in uploaded_abap:
            with open(os.path.join(abap_dir, f.name), "wb") as out:
                out.write(f.read())

st.sidebar.divider()
llm_mode = st.sidebar.toggle("Use LLM-backed extraction/classification", value=False,
                              disabled=not llm_available(),
                              help="Requires ANTHROPIC_API_KEY set in environment")
if not llm_available():
    st.sidebar.caption("Set ANTHROPIC_API_KEY or GEMINI_API_KEY (free) to enable this mode")

run_button = st.sidebar.button("Run Analysis", type="primary", use_container_width=True)

process_library = load_json("standard_process_library.json")

# --- Main area ---
if not run_button:
    st.info("Configure inputs in the sidebar, then click **Run Analysis**.")
    with st.expander("Preview: discovery transcript"):
        st.text(transcript_text if transcript_text else "No transcript loaded")
    with st.expander("Preview: standard process library"):
        st.dataframe(pd.DataFrame(process_library), use_container_width=True)

else:
    if not transcript_text or not abap_dir:
        st.error("Please provide both a transcript and ABAP files (or use sample data).")
        st.stop()

    with st.spinner("Running extraction..."):
        if llm_mode:
            from llm_backend import llm_extract_statements
            statements = llm_extract_statements(transcript_text)
        else:
            statements = extract_process_statements(transcript_text)

    with st.spinner("Running classification..."):
        if llm_mode:
            from llm_backend import llm_classify_statement
            classified = []
            for s in statements:
                result = llm_classify_statement(s["statement_text"], process_library)
                classified.append({**s, **result})
        else:
            classified = classify_statements(statements, process_library)

    with st.spinner("Analyzing custom ABAP code..."):
        abap_results = analyze_abap_files(abap_dir, process_library)

    # --- Summary metrics ---
    total = len(classified)
    fit_count = sum(1 for c in classified if c.get("status") == "FIT")
    gap_count = total - fit_count

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Processes analyzed", total)
    col2.metric("Fit", fit_count)
    col3.metric("Gap", gap_count)
    col4.metric("Custom code files scanned", len(abap_results))

    st.divider()

    # --- Fit-Gap table ---
    st.subheader("Fit-Gap Analysis")
    df = pd.DataFrame(classified)
    display_cols = ["statement_id", "statement_text", "status", "confidence",
                     "matched_process_name" if "matched_process_name" in df.columns else "matched_process_id",
                     "classification_reason" if "classification_reason" in df.columns else "reasoning"]
    display_cols = [c for c in display_cols if c in df.columns]

    def highlight_status(row):
        color = "#d9ead3" if row["status"] == "FIT" else "#f4cccc"
        return [f"background-color: {color}"] * len(row)

    st.dataframe(
        df[display_cols].style.apply(highlight_status, axis=1),
        use_container_width=True,
        height=320,
    )

    # --- ABAP analysis table ---
    st.subheader("Custom Code (ABAP) Analysis")
    abap_rows = []
    for r in abap_results:
        s = r["structural_signals"]
        abap_rows.append({
            "File": r["filename"],
            "Inferred Domain": r["inferred_domain"],
            "Complexity": s["complexity_estimate"],
            "Z-Tables": ", ".join(s["z_tables_referenced"]) or "none",
            "Risk Signals": len(r["risk_signals"]),
            "Assessment": r["assessment"],
        })
    st.dataframe(pd.DataFrame(abap_rows), use_container_width=True)

    with st.expander("View detailed risk signals per file"):
        for r in abap_results:
            st.markdown(f"**{r['filename']}**")
            if r["risk_signals"]:
                for risk in r["risk_signals"]:
                    st.markdown(f"- {risk}")
            else:
                st.markdown("- No risk signals detected")

    # --- Download ---
    st.divider()
    output_path = "fit_gap_output_ui.xlsx"
    build_workbook(classified, output_path, abap_results=abap_results)
    with open(output_path, "rb") as f:
        st.download_button(
            "Download Fit-Gap Workbook (.xlsx)",
            data=f,
            file_name="fit_gap_output.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )

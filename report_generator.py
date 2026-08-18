"""
Stage 3: Document Generation
------------------------------
Goal: assemble the classified statements into the standard fit-gap workbook
format that SAP consultants actually use, with every row traceable back to
its source (transcript line reference).

This is deliberately a plain data table (not a financial model), so we write
values directly with openpyxl rather than formulas.
"""

import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

FIT_FILL = PatternFill(start_color="D9EAD3", end_color="D9EAD3", fill_type="solid")   # light green
GAP_FILL = PatternFill(start_color="F4CCCC", end_color="F4CCCC", fill_type="solid")   # light red
HEADER_FILL = PatternFill(start_color="434343", end_color="434343", fill_type="solid")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF")
BODY_FONT = Font(name="Arial", size=10)


def load_json(path):
    with open(path, "r") as f:
        return json.load(f)


def build_workbook(classified_statements, output_path, abap_results=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Fit-Gap Analysis"

    headers = [
        "Statement ID",
        "Process Statement (from discovery)",
        "Fit / Gap",
        "Confidence",
        "Matched Standard Process",
        "Classification Rationale",
        "Source Reference (traceability)",
    ]
    ws.append(headers)

    for col_num, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")

    for row in classified_statements:
        ws.append([
            row["statement_id"],
            row["statement_text"],
            row["status"],
            row["confidence"],
            f"{row['matched_process_name']} ({row['matched_process_id']})" if row["matched_process_id"] else "No match",
            row["classification_reason"],
            row["source_lines"],
        ])

    # Color-code fit/gap rows and set font/wrap for readability
    for row_num in range(2, ws.max_row + 1):
        status_value = ws.cell(row=row_num, column=3).value
        fill = FIT_FILL if status_value == "FIT" else GAP_FILL
        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.fill = fill
            cell.font = BODY_FONT
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    # Column widths tuned for readability
    widths = [12, 55, 10, 11, 32, 45, 16]
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    ws.freeze_panes = "A2"

    # Summary sheet
    summary_ws = wb.create_sheet("Summary")
    total = len(classified_statements)
    fit_count = sum(1 for r in classified_statements if r["status"] == "FIT")
    gap_count = total - fit_count

    summary_ws.append(["Metric", "Value"])
    summary_ws.append(["Total processes analyzed", total])
    summary_ws.append(["Fit (standard covers it)", fit_count])
    summary_ws.append(["Gap (needs custom work / review)", gap_count])
    summary_ws.append(["Fit %", f"{(fit_count/total*100):.0f}%" if total else "n/a"])

    for cell in summary_ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    summary_ws.column_dimensions["A"].width = 34
    summary_ws.column_dimensions["B"].width = 16

    # Custom Code (ABAP) Analysis sheet
    if abap_results:
        abap_ws = wb.create_sheet("Custom Code Analysis")
        abap_headers = [
            "File", "Inferred Domain", "Complexity", "Z-Tables Referenced",
            "BAPI/Function Calls", "Risk Signals", "Assessment",
        ]
        abap_ws.append(abap_headers)
        for cell in abap_ws[1]:
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = Alignment(wrap_text=True, vertical="center")

        for r in abap_results:
            signals = r["structural_signals"]
            abap_ws.append([
                r["filename"],
                r["inferred_domain"],
                signals["complexity_estimate"],
                ", ".join(signals["z_tables_referenced"]) or "none",
                ", ".join(signals["bapi_or_function_calls"]) or "none",
                "; ".join(r["risk_signals"]) or "none",
                r["assessment"],
            ])

        for row_num in range(2, abap_ws.max_row + 1):
            for col_num in range(1, len(abap_headers) + 1):
                cell = abap_ws.cell(row=row_num, column=col_num)
                cell.font = BODY_FONT
                cell.alignment = Alignment(wrap_text=True, vertical="top")

        abap_widths = [24, 18, 12, 22, 26, 45, 45]
        for i, width in enumerate(abap_widths, start=1):
            abap_ws.column_dimensions[get_column_letter(i)].width = width
        abap_ws.freeze_panes = "A2"

    wb.save(output_path)
    print(f"Workbook saved to {output_path}")
    print(f"Total: {total} | Fit: {fit_count} | Gap: {gap_count}")
    if abap_results:
        print(f"ABAP files analyzed: {len(abap_results)}")


if __name__ == "__main__":
    classified = load_json("classified_statements.json")
    build_workbook(classified, "fit_gap_output.xlsx")

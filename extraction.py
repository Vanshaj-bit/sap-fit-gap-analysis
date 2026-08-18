"""
Stage 1: Extraction
--------------------
Goal: take a messy, unstructured discovery transcript and pull out discrete,
atomic business process statements, each tagged with a source reference so we
can trace it back later (this traceability is what we promised in the email).

Approach for this prototype:
  - Workshop transcripts are naturally organized as one topic per paragraph
    (people talk about one process, pause, move to the next).
  - We split on blank lines to get paragraphs, drop non-content lines
    (headers, attendee lists), and treat each remaining paragraph as one
    candidate process statement.
  - We keep the paragraph's position (line numbers) as the source reference.

NOTE: In a production version, this rule-based splitter would be replaced by
an LLM call: "Given this transcript, extract each discrete business process
being described, and output a clean one-sentence statement of what the process
does today." The LLM handles cases where a paragraph mixes two processes, or a
process description spans multiple paragraphs, which this simple version does
not. Keeping this deterministic for the prototype makes it easy to demo without
depending on an API key, and easy to explain exactly why it made each call.
"""

import re
import json


def load_transcript(path):
    with open(path, "r") as f:
        return f.read()


def is_metadata_line(line):
    """Filter out headers / attendee lines that aren't process content."""
    metadata_markers = ["discovery workshop", "attendees", "consultant notes"]
    lower = line.lower()
    return any(marker in lower for marker in metadata_markers)


def extract_process_statements(transcript_text):
    """
    Split the transcript into paragraphs, filter out metadata, and return a
    list of dicts: { statement, source_lines, paragraph_index }
    """
    lines = transcript_text.split("\n")

    # Group lines into paragraphs separated by blank lines, tracking line numbers
    paragraphs = []
    current_para_lines = []
    current_para_start = None

    for i, line in enumerate(lines, start=1):
        if line.strip() == "":
            if current_para_lines:
                paragraphs.append((current_para_start, i - 1, current_para_lines))
                current_para_lines = []
                current_para_start = None
        else:
            if current_para_start is None:
                current_para_start = i
            current_para_lines.append(line)

    if current_para_lines:
        paragraphs.append((current_para_start, len(lines), current_para_lines))

    statements = []
    para_index = 0
    for start_line, end_line, para_lines in paragraphs:
        # Skip metadata paragraphs (headers/attendees)
        if any(is_metadata_line(l) for l in para_lines):
            continue

        raw_text = " ".join(l.strip() for l in para_lines)
        # Clean up whitespace
        clean_text = re.sub(r"\s+", " ", raw_text).strip()

        if len(clean_text) < 20:
            continue  # too short to be a real process statement

        para_index += 1
        statements.append({
            "statement_id": f"STMT-{para_index:03d}",
            "statement_text": clean_text,
            "source_lines": f"lines {start_line}-{end_line}",
        })

    return statements


if __name__ == "__main__":
    transcript = load_transcript("sample_transcript.txt")
    statements = extract_process_statements(transcript)

    print(f"Extracted {len(statements)} discrete process statements:\n")
    for s in statements:
        print(f"[{s['statement_id']}] ({s['source_lines']})")
        print(f"  {s['statement_text']}\n")

    with open("extracted_statements.json", "w") as f:
        json.dump(statements, f, indent=2)
    print("Saved to extracted_statements.json")

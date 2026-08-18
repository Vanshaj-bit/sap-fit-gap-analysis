"""
Stage 2: Classification
------------------------
Goal: for each extracted process statement, decide FIT (standard S/4HANA
functionality covers it) or GAP (it doesn't), with a confidence score rather
than a blind binary call, plus which standard process it matched against.

Approach for this prototype:
  - TF-IDF vectorize both the extracted statement text and each standard
    process library entry's description.
  - Compute cosine similarity between the statement and every library entry.
  - Take the best-matching library entry as the candidate match.
  - Two extra signals push toward GAP regardless of similarity score:
      1. explicit "custom" language ("custom report", "Z-program",
         "Z-transaction", "custom approval matrix") -- these are strong
         real-world signals in SAP discovery conversations that something
         is bespoke, not standard.
      2. similarity score below a threshold, meaning nothing in the
         standard library closely matches what was described.

NOTE: In production this is where the harder ABAP-analysis agent would plug
in -- instead of just looking for the word "custom" in a sentence, it would
actually inspect the linked Z-program/Z-transaction code to confirm whether
it duplicates standard functionality or does something genuinely unique.
That's future work; here we approximate it with a text signal.
"""

import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

CUSTOM_SIGNAL_TERMS = [
    "custom report", "z-program", "z-transaction", "custom approval",
    "custom program", "custom logic", "z program", "z transaction",
    "built specifically", "our it team built"
]

SIMILARITY_THRESHOLD = 0.12  # below this, nothing in the library plausibly matches


def load_json(path):
    with open(path, "r") as f:
        return json.load(f)


def has_custom_signal(text):
    lower = text.lower()
    return any(term in lower for term in CUSTOM_SIGNAL_TERMS)


def classify_statements(statements, process_library):
    library_texts = [p["description"] for p in process_library]
    statement_texts = [s["statement_text"] for s in statements]

    vectorizer = TfidfVectorizer(stop_words="english")
    all_texts = statement_texts + library_texts
    tfidf_matrix = vectorizer.fit_transform(all_texts)

    n_statements = len(statement_texts)
    statement_vectors = tfidf_matrix[:n_statements]
    library_vectors = tfidf_matrix[n_statements:]

    similarity_matrix = cosine_similarity(statement_vectors, library_vectors)

    results = []
    for i, statement in enumerate(statements):
        sims = similarity_matrix[i]
        best_idx = sims.argmax()
        best_score = float(sims[best_idx])
        best_match = process_library[best_idx]

        custom_flag = has_custom_signal(statement["statement_text"])

        if custom_flag:
            status = "GAP"
            reason = (
                f"Statement contains explicit custom-build language "
                f"(matched signal term), overriding similarity score."
            )
        elif best_score >= SIMILARITY_THRESHOLD:
            status = "FIT"
            reason = (
                f"Matches standard process '{best_match['process_name']}' "
                f"({best_match['process_id']}) with similarity {best_score:.2f}."
            )
        else:
            status = "GAP"
            reason = (
                f"No standard process library entry matched closely "
                f"(best similarity {best_score:.2f}, below threshold "
                f"{SIMILARITY_THRESHOLD})."
            )

        results.append({
            **statement,
            "status": status,
            "confidence": round(best_score, 3),
            "matched_process_id": best_match["process_id"] if best_score > 0 else None,
            "matched_process_name": best_match["process_name"] if best_score > 0 else None,
            "classification_reason": reason,
        })

    return results


if __name__ == "__main__":
    statements = load_json("extracted_statements.json")
    process_library = load_json("standard_process_library.json")

    classified = classify_statements(statements, process_library)

    for c in classified:
        print(f"[{c['statement_id']}] -> {c['status']} (confidence {c['confidence']})")
        print(f"  Statement: {c['statement_text'][:90]}...")
        print(f"  Matched: {c['matched_process_name']} ({c['matched_process_id']})")
        print(f"  Reason: {c['classification_reason']}\n")

    with open("classified_statements.json", "w") as f:
        json.dump(classified, f, indent=2)
    print("Saved to classified_statements.json")

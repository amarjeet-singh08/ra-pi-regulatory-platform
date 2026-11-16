"""Gap Analysis engine, text similarity scoring, and dynamic metrics aggregation.
Compares regulatory requirements with dossier evidence using transparent, conservative logic.
"""

from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import numpy as np

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except ImportError:
    TfidfVectorizer = None
    cosine_similarity = None


def compute_evidence_similarity(
    requirement_text: str,
    evidence_text: str
) -> Tuple[float, str]:
    """Compute TF-IDF cosine similarity between requirement text and dossier evidence statement.
    
    Returns:
        (similarity_score_between_0_and_1, explainable_reason)
    """
    if not requirement_text or not evidence_text or not requirement_text.strip() or not evidence_text.strip():
        return 0.0, "Empty requirement or evidence text"

    if TfidfVectorizer is None:
        # Fallback word-overlap similarity if scikit-learn is unavailable
        words_r = set(requirement_text.lower().split())
        words_e = set(evidence_text.lower().split())
        overlap = len(words_r & words_e) / max(len(words_r | words_e), 1)
        return float(round(overlap, 3)), f"Word overlap ratio: {overlap:.2f} (TF-IDF unavailable)"

    try:
        vectorizer = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b")
        tfidf_matrix = vectorizer.fit_transform([requirement_text, evidence_text])
        score = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
        score = round(max(0.0, min(1.0, score)), 3)

        if score >= 0.45:
            reason = f"Substantial textual overlap (similarity: {score:.2f}); potential relevant evidence candidate"
        elif score >= 0.20:
            reason = f"Moderate terminology overlap (similarity: {score:.2f}); partial alignment"
        else:
            reason = f"Low lexical similarity (similarity: {score:.2f}); review dossier index manually"

        return score, reason
    except Exception as exc:
        return 0.0, f"Similarity computation error: {str(exc)}"


def compute_gap_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute exact, dynamic summary counts from the current working dataset.
    Never hard-codes any metrics.
    """
    if df.empty:
        return {
            "total_candidates": 0,
            "available_count": 0,
            "missing_count": 0,
            "needs_review_count": 0,
            "category_counts": {},
            "module_counts": {},
            "priority_counts": {},
            "potential_gaps_count": 0
        }

    total = len(df)
    status_series = df.get("Dossier_Status", pd.Series(["Needs review"] * total))
    available = int((status_series == "Available").sum())
    missing = int((status_series == "Missing").sum())
    needs_review = int((status_series == "Needs review").sum())

    # Gaps are Missing + Needs review (preliminary gap attention items)
    potential_gaps = missing + needs_review

    category_counts = {}
    if "Category" in df.columns:
        category_counts = df["Category"].value_counts().to_dict()

    module_counts = {}
    if "CTD_Module" in df.columns:
        module_counts = df["CTD_Module"].value_counts().to_dict()

    priority_counts = {}
    if "Priority" in df.columns:
        priority_counts = df["Priority"].value_counts().to_dict()

    return {
        "total_candidates": total,
        "available_count": available,
        "missing_count": missing,
        "needs_review_count": needs_review,
        "potential_gaps_count": potential_gaps,
        "category_counts": category_counts,
        "module_counts": module_counts,
        "priority_counts": priority_counts
    }


def evaluate_against_gold_standard(
    working_df: pd.DataFrame,
    gold_df: pd.DataFrame
) -> Dict[str, Any]:
    """Compare predictions against gold standard benchmark if verified ground truth is supplied.
    Strictly avoids fabricating accuracy or benchmark metrics.
    """
    if gold_df is None or gold_df.empty:
        return {
            "calculated": False,
            "message": "Validation metrics not calculated: no manually verified gold-standard dataset supplied."
        }

    # Check for genuine verified ground-truth rows
    required_cols = ["Requirement_Text", "Expected_Category"]
    if not all(col in gold_df.columns for col in required_cols):
        return {
            "calculated": False,
            "message": "Validation metrics not calculated: gold-standard file is missing required columns."
        }

    # Filter out template placeholder rows
    valid_gold = gold_df[
        (gold_df["Expected_Category"].str.strip() != "") &
        (gold_df["Expected_Category"].str.strip().str.lower() != "needs review") &
        (gold_df.get("Verified_By", "").str.strip().str.lower() != "unassigned")
    ]

    if valid_gold.empty:
        return {
            "calculated": False,
            "message": "Validation metrics not calculated: no manually verified gold-standard dataset supplied (only unassigned template placeholders present)."
        }

    # If genuine rows exist, perform actual comparison
    matches = 0
    total_evaluated = 0

    for _, gold_row in valid_gold.iterrows():
        g_text = str(gold_row["Requirement_Text"]).strip().lower()
        g_cat = str(gold_row["Expected_Category"]).strip()

        # Find matching row in working_df by text containment
        matched_work = working_df[
            working_df["Requirement_Text"].str.lower().str.contains(g_text[:30], regex=False, na=False)
        ]
        if not matched_work.empty:
            pred_cat = matched_work.iloc[0].get("Category", "")
            if pred_cat == g_cat:
                matches += 1
            total_evaluated += 1

    if total_evaluated == 0:
        return {
            "calculated": False,
            "message": "Validation metrics not calculated: no matching requirement texts between gold standard and current dataset."
        }

    accuracy = round(matches / total_evaluated, 3)
    return {
        "calculated": True,
        "total_evaluated": total_evaluated,
        "correct_predictions": matches,
        "accuracy": accuracy,
        "message": f"Actual calculated category accuracy against {total_evaluated} verified samples: {accuracy * 100:.1f}%"
    }

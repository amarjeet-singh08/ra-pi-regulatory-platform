"""CTD (Common Technical Document) Module Mapping Logic.
Provides explainable, conservative suggestions mapping regulatory requirements to CTD Modules 1-5.
"""

from typing import Tuple
import re

MODULE_2_CUES = [
    "module 2", "overall summary", "clinical overview", "non-clinical overview",
    "nonclinical overview", "quality overall summary", "qos", "executive summary",
    "ctd summary", "overviews and summaries"
]


def suggest_ctd_module(category: str, text: str = "") -> Tuple[str, str, str]:
    """Suggest the relevant CTD Module based on requirement category and text context.
    
    Returns:
        (suggested_module, strength, reason)
        where suggested_module is one of: Module 1, Module 2, Module 3, Module 4, Module 5, Needs review.
    """
    text_lower = (text or "").lower()

    # Rule 1: Check for explicit Module 2 summary / overview cues
    for cue in MODULE_2_CUES:
        if cue in text_lower:
            return (
                "Module 2",
                "High",
                f"Text explicitly references CTD summary/overview cues ('{cue}')"
            )

    # Rule 2: Quality / CMC mapping
    if category == "Quality/CMC":
        return (
            "Module 3",
            "High",
            "Quality/CMC requirements map to CTD Module 3 (Quality: Drug Substance & Drug Product)"
        )

    # Rule 3: Clinical mapping
    if category == "Clinical":
        return (
            "Module 5",
            "High",
            "Clinical protocols, bioequivalence, and study reports map to CTD Module 5 (Clinical Study Reports)"
        )

    # Rule 4: Non-clinical mapping
    if category == "Non-clinical":
        return (
            "Module 4",
            "High",
            "Non-clinical toxicology and safety pharmacology map to CTD Module 4 (Non-clinical Study Reports)"
        )

    # Rule 5: Labelling mapping
    if category == "Labelling":
        # Regional labelling, package inserts, carton artworks belong to Module 1
        labelling_cues = ["carton", "insert", "label", "blister", "leaflet", "smpc", "pil", "prescribing", "artwork", "packaging"]
        if any(c in text_lower for c in labelling_cues):
            return (
                "Module 1",
                "Moderate",
                "Regional product labelling and packaging artwork map to CTD Module 1 (Administrative & Regional Info)"
            )
        return (
            "Needs review",
            "Low",
            "Labelling requirement scope is ambiguous; manual reviewer verification needed"
        )

    # Rule 6: GMP mapping
    if category == "GMP":
        # When related to manufacturing, facility, cleaning or validation -> Module 3
        mfg_cues = ["manufacturing", "cleaning", "facility", "process", "validation", "batch", "inspection", "production", "equipment"]
        if any(c in text_lower for c in mfg_cues):
            return (
                "Module 3",
                "Moderate",
                "GMP controls and facility manufacturing validation map to CTD Module 3 (Manufacture/Quality Controls)"
            )
        return (
            "Needs review",
            "Low",
            "GMP statement is broad; human review needed to confirm if Module 1 (Legal) or Module 3 (Quality)"
        )

    # Fallback for uncertain or undefined category
    return (
        "Needs review",
        "Low",
        "Uncertain or unclassified requirement category; requires manual RA determination"
    )

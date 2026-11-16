"""Transparent, explainable regulatory category classifier.
Classifies requirement statements into Quality/CMC, Clinical, Non-clinical, Labelling, GMP, or Needs review.
"""

from typing import Dict, List, Set, Tuple
import re

CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    "Quality/CMC": [
        "assay", "dissolution", "specification", "specifications", "stability",
        "shelf-life", "shelf life", "analytical method", "chromatographic", "hplc",
        "impurity", "impurities", "degradation", "active pharmaceutical ingredient",
        "drug substance", "drug product", "excipient", "excipients", "formulation",
        "batch formula", "batch analysis", "uniformity of dosage", "in-process controls",
        "physicochemical", "container closure", "packaging material", "finished product",
        "release limits", "degradation products", "potency", "moisture content", "polymorphism"
    ],
    "Clinical": [
        "clinical trial", "clinical study", "bioequivalence", "bioavailability",
        "pharmacokinetic", "pharmacokinetics", "pharmacodynamic", "human subjects",
        "healthy volunteers", "patients", "adverse events", "efficacy", "therapeutic equivalence",
        "reference listed drug", "rld", "cro", "informed consent", "ethics committee",
        "irb", "phase i", "phase ii", "phase iii", "phase iv", "in-vivo", "human study",
        "safety and efficacy", "plasma concentration", "cmax", "auc"
    ],
    "Non-clinical": [
        "non-clinical", "nonclinical", "toxicology", "toxicological", "toxicity",
        "safety pharmacology", "animal study", "animal studies", "mutagenicity",
        "carcinogenicity", "teratogenicity", "genotoxicity", "in vitro cytotoxicity",
        "single-dose toxicity", "repeated-dose", "rodent", "ld50", "preclinical"
    ],
    "Labelling": [
        "labelling", "labeling", "label", "package insert", "carton", "blister foil",
        "summary of product characteristics", "smpc", "patient information leaflet",
        "pil", "prescribing information", "warning statements", "contraindications",
        "dosage instructions", "storage conditions on label", "statutory warnings",
        "outer carton", "immediate container label", "artwork"
    ],
    "GMP": [
        "gmp", "cgmp", "good manufacturing practice", "cleaning validation",
        "facility qualification", "hvac", "air-handling", "air handling",
        "manufacturing site", "inspection compliance", "audit inspection",
        "site license", "deviation management", "contamination control",
        "equipment qualification", "qualification certificate"
    ]
}


def classify_requirement(text: str) -> Tuple[str, str, str]:
    """Classify a regulatory requirement text into an allowed category.
    
    Returns:
        (category, strength, reason)
        where category is one of: Quality/CMC, Clinical, Non-clinical, Labelling, GMP, Needs review
        and strength is: High, Moderate, or Low
    """
    if not text or len(text.strip()) == 0:
        return "Needs review", "Low", "Empty or unprovided requirement text"

    text_lower = text.lower()
    category_scores: Dict[str, List[str]] = {}

    for cat, keywords in CATEGORY_KEYWORDS.items():
        matched = []
        for kw in keywords:
            # Word boundary matching where appropriate
            if " " in kw or "-" in kw:
                if kw in text_lower:
                    matched.append(kw)
            else:
                if re.search(r"\b" + re.escape(kw) + r"\b", text_lower):
                    matched.append(kw)
        if matched:
            category_scores[cat] = matched

    if not category_scores:
        return "Needs review", "Low", "No regulatory category keywords detected; manual review required"

    # Sort categories by count of matched keywords
    sorted_cats = sorted(category_scores.items(), key=lambda item: len(item[1]), reverse=True)
    top_cat, top_matches = sorted_cats[0]
    top_count = len(top_matches)

    # Check for conflict/tie between top two categories
    if len(sorted_cats) > 1:
        second_cat, second_matches = sorted_cats[1]
        second_count = len(second_matches)
        if top_count == second_count:
            return (
                "Needs review",
                "Low",
                f"Conflicting signals between {top_cat} ({', '.join(top_matches[:2])}) and {second_cat} ({', '.join(second_matches[:2])})"
            )

    # Assign confidence/strength based on match density
    if top_count >= 3:
        strength = "High"
    elif top_count >= 1:
        strength = "Moderate"
    else:
        strength = "Low"

    reason = f"Matched keywords: {', '.join(top_matches[:4])}"
    return top_cat, strength, reason

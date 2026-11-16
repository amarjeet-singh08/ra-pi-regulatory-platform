"""Candidate requirement extractor for regulatory documents.
Identifies regulatory obligation statements using transparent modal cue matching and quality filters.
"""

from typing import Any, Dict, List, Set, Tuple
import re
from src.pdf_processor import clean_text, split_into_sentences

# Transparent, explainable regulatory requirement cues
REQUIREMENT_CUES = [
    "shall",
    "must",
    "should",
    "required",
    "requirement",
    "requirements",
    "mandatory",
    "submit",
    "submission",
    "include",
    "demonstrate",
    "provide",
    "complies",
    "comply",
    "compliance",
    "furnish",
    "specified",
    "specification",
    "verified",
    "validate",
    "validated"
]

CUE_REGEX = re.compile(r"\b(" + "|".join(REQUIREMENT_CUES) + r")\b", re.IGNORECASE)


def is_candidate_requirement(sentence: str) -> Tuple[bool, List[str]]:
    """Determine whether a sentence qualifies as a candidate requirement based on transparent cues.
    
    Returns:
        (is_candidate, list_of_matched_cues)
    """
    if not sentence or len(sentence.strip()) < 25:
        return False, []

    # Quality check: ensure sentence has enough alphabetic content and words
    words = sentence.split()
    if len(words) < 5:
        return False, []

    # Filter out header/footer noise, page numbers, copyright stamps
    if re.match(r"^(?:page\s+\d+|copyright\s+\d+|all\s+rights\s+reserved|table\s+of\s+contents)", sentence, re.IGNORECASE):
        return False, []

    # Check for modal and obligation cues
    matches = CUE_REGEX.findall(sentence)
    if matches:
        unique_cues = sorted(list({m.lower() for m in matches}))
        return True, unique_cues

    return False, []


def extract_candidate_requirements(
    pages_data: List[Dict[str, Any]],
    source_filename: str = "document.pdf",
    authority_name: str = "Configured Regulatory Scope",
    id_prefix: str = "REQ-EXT"
) -> List[Dict[str, Any]]:
    """Extract, deduplicate, and assemble candidate requirements from page-level data.
    
    Args:
        pages_data: List of dicts with 'page_number', 'text', and 'section'
        source_filename: Name of the originating document
        authority_name: Selected authority or scope
        id_prefix: Prefix for generated requirement identifiers
        
    Returns:
        List of candidate requirement dictionaries with page provenance.
    """
    candidate_records: List[Dict[str, Any]] = []
    seen_normalized_texts: Set[str] = set()
    counter = 1

    for page_item in pages_data:
        page_num = page_item.get("page_number", 1)
        raw_page_text = page_item.get("text", "")
        page_section = page_item.get("section", "Not detected")

        sentences = split_into_sentences(raw_page_text)
        for sentence in sentences:
            is_candidate, cues = is_candidate_requirement(sentence)
            if not is_candidate:
                continue

            # Deduplication key based on normalized alphanumeric content
            norm_key = re.sub(r"[^a-z0-9]", "", sentence.lower())
            if norm_key in seen_normalized_texts:
                continue
            seen_normalized_texts.add(norm_key)

            candidate_id = f"{id_prefix}-{counter:03d}"
            counter += 1

            record = {
                "Requirement_ID": candidate_id,
                "Authority": authority_name,
                "Document": source_filename,
                "Document_Version_or_Date": "Uploaded Document",
                "Section": page_section,
                "Page": str(page_num),
                "Requirement_Text": sentence,
                "Category": "Needs review",       # To be populated by classifier
                "CTD_Module": "Needs review",     # To be populated by ctd_mapping
                "Source_File": source_filename,
                "Source_URL": "Not provided",
                "Source_Type": "Uploaded Regulatory Source",
                "Is_Illustrative": False,
                "Extraction_Method": f"Regulatory Cue Matching ({', '.join(cues)})",
                "Matched_Cues": cues,
            }
            candidate_records.append(record)

    return candidate_records

"""Data loading, validation, and schema management for regulatory intelligence and gap analysis."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd

REQUIRED_REGULATORY_COLUMNS = [
    "Requirement_ID",
    "Authority",
    "Document",
    "Document_Version_or_Date",
    "Section",
    "Page",
    "Requirement_Text",
    "Category",
    "CTD_Module",
    "Source_File",
    "Source_URL",
    "Source_Type",
    "Is_Illustrative",
    "Extraction_Method",
]

REQUIRED_CHECKLIST_COLUMNS = [
    "Requirement_ID",
    "Evidence_Description",
    "Dossier_Status",
    "Priority",
    "Reviewer_Notes",
]

VALID_CATEGORIES = ["Quality/CMC", "Clinical", "Non-clinical", "Labelling", "GMP", "Needs review"]
VALID_CTD_MODULES = ["Module 1", "Module 2", "Module 3", "Module 4", "Module 5", "Needs review"]
VALID_STATUSES = ["Available", "Missing", "Needs review"]
VALID_PRIORITIES = ["High", "Medium", "Low"]


def get_default_data_dir() -> Path:
    """Return the absolute path to the data directory."""
    return Path(__file__).resolve().parent.parent / "data"


def load_regulatory_requirements(csv_path: Optional[Path] = None) -> Tuple[pd.DataFrame, Optional[str]]:
    """Load and validate the regulatory requirements dataset.
    
    Returns:
        (DataFrame, None) on success, or (Empty DataFrame, error_message) on failure.
    """
    path = csv_path or (get_default_data_dir() / "regulatory_requirements.csv")
    if not path.exists():
        return pd.DataFrame(columns=REQUIRED_REGULATORY_COLUMNS), f"Regulatory requirements file not found at: {path}"

    try:
        df = pd.read_csv(path, dtype=str).fillna("Not provided")
        missing_cols = [c for c in REQUIRED_REGULATORY_COLUMNS if c not in df.columns]
        if missing_cols:
            return pd.DataFrame(columns=REQUIRED_REGULATORY_COLUMNS), f"Missing required columns: {', '.join(missing_cols)}"

        # Normalize illustrative boolean if needed
        if "Is_Illustrative" in df.columns:
            df["Is_Illustrative"] = df["Is_Illustrative"].apply(
                lambda x: True if str(x).strip().lower() in ["true", "1", "yes"] else False
            )

        return df, None
    except Exception as exc:
        return pd.DataFrame(columns=REQUIRED_REGULATORY_COLUMNS), f"Failed to parse regulatory CSV: {str(exc)}"


def load_dossier_checklist(csv_path: Optional[Path] = None) -> Tuple[pd.DataFrame, Optional[str]]:
    """Load and validate the hypothetical dossier checklist dataset.
    
    Returns:
        (DataFrame, None) on success, or (Empty DataFrame, error_message) on failure.
    """
    path = csv_path or (get_default_data_dir() / "demo_dossier_checklist.csv")
    if not path.exists():
        return pd.DataFrame(columns=REQUIRED_CHECKLIST_COLUMNS), f"Dossier checklist file not found at: {path}"

    try:
        df = pd.read_csv(path, dtype=str).fillna("Not provided")
        missing_cols = [c for c in REQUIRED_CHECKLIST_COLUMNS if c not in df.columns]
        if missing_cols:
            return pd.DataFrame(columns=REQUIRED_CHECKLIST_COLUMNS), f"Missing required columns in checklist: {', '.join(missing_cols)}"

        # Standardize status values
        df["Dossier_Status"] = df["Dossier_Status"].apply(
            lambda s: s.strip() if s.strip() in VALID_STATUSES else "Needs review"
        )
        return df, None
    except Exception as exc:
        return pd.DataFrame(columns=REQUIRED_CHECKLIST_COLUMNS), f"Failed to parse checklist CSV: {str(exc)}"


def load_gold_standard_template(csv_path: Optional[Path] = None) -> Tuple[pd.DataFrame, Optional[str]]:
    """Load the gold standard evaluation template if available."""
    path = csv_path or (get_default_data_dir() / "gold_standard_template.csv")
    if not path.exists():
        return pd.DataFrame(), f"Gold standard template not found at: {path}"
    try:
        df = pd.read_csv(path, dtype=str).fillna("")
        return df, None
    except Exception as exc:
        return pd.DataFrame(), f"Failed to read gold standard template: {str(exc)}"


def merge_requirements_with_checklist(
    req_df: pd.DataFrame,
    chk_df: pd.DataFrame
) -> pd.DataFrame:
    """Merge regulatory requirements with dossier checklist data into a comprehensive working table."""
    if req_df.empty:
        return pd.DataFrame()

    merged = pd.merge(
        req_df,
        chk_df,
        on="Requirement_ID",
        how="left"
    )

    # Defaults for unmapped rows
    if "Dossier_Status" in merged.columns:
        merged["Dossier_Status"] = merged["Dossier_Status"].fillna("Needs review")
    else:
        merged["Dossier_Status"] = "Needs review"

    if "Evidence_Description" in merged.columns:
        merged["Evidence_Description"] = merged["Evidence_Description"].fillna("No dossier evidence linked")
    else:
        merged["Evidence_Description"] = "No dossier evidence linked"

    if "Priority" in merged.columns:
        merged["Priority"] = merged["Priority"].fillna("Medium")
    else:
        merged["Priority"] = "Medium"

    if "Reviewer_Notes" in merged.columns:
        merged["Reviewer_Notes"] = merged["Reviewer_Notes"].fillna("Awaiting manual assessment")
    else:
        merged["Reviewer_Notes"] = "Awaiting manual assessment"

    return merged

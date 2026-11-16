"""Unit tests for classification rules and CTD module mapping."""

import pytest
from src.classifier import classify_requirement
from src.ctd_mapping import suggest_ctd_module


def test_quality_cmc_classification():
    text = "The dissolution specification limits and HPLC assay methods must be validated for finished tablets."
    cat, strength, reason = classify_requirement(text)
    assert cat == "Quality/CMC"
    assert "dissolution" in reason or "assay" in reason
    
    ctd, ctd_strength, ctd_reason = suggest_ctd_module(cat, text)
    assert ctd == "Module 3"
    assert "Quality" in ctd_reason


def test_clinical_classification():
    text = "Comparative bioequivalence study reports in healthy human subjects must be submitted for the solid oral formulation."
    cat, strength, reason = classify_requirement(text)
    assert cat == "Clinical"
    assert "bioequivalence" in reason or "human subjects" in reason
    
    ctd, ctd_strength, ctd_reason = suggest_ctd_module(cat, text)
    assert ctd == "Module 5"
    assert "Clinical" in ctd_reason


def test_nonclinical_classification():
    text = "Single-dose and repeated-dose toxicological safety pharmacology animal study data should be provided."
    cat, strength, reason = classify_requirement(text)
    assert cat == "Non-clinical"
    
    ctd, ctd_strength, ctd_reason = suggest_ctd_module(cat, text)
    assert ctd == "Module 4"
    assert "Non-clinical" in ctd_reason


def test_labelling_classification():
    text = "The carton package insert and blister foil text shall include product name, expiry date, and statutory warnings."
    cat, strength, reason = classify_requirement(text)
    assert cat == "Labelling"
    
    ctd, ctd_strength, ctd_reason = suggest_ctd_module(cat, text)
    assert ctd == "Module 1"
    assert "Administrative" in ctd_reason or "labelling" in ctd_reason.lower()


def test_gmp_classification():
    text = "The manufacturing site must hold a valid Good Manufacturing Practice (GMP) compliance certificate and cleaning validation report."
    cat, strength, reason = classify_requirement(text)
    assert cat == "GMP"
    
    ctd, ctd_strength, ctd_reason = suggest_ctd_module(cat, text)
    assert ctd == "Module 3"


def test_module_2_overview_detection():
    text = "A Quality Overall Summary (QOS) summarizing drug substance and finished product control strategies must be included."
    cat, strength, reason = classify_requirement(text)
    ctd, ctd_strength, ctd_reason = suggest_ctd_module(cat, text)
    assert ctd == "Module 2"
    assert "overview" in ctd_reason.lower() or "summary" in ctd_reason.lower()


def test_uncertain_and_empty_fallback_to_needs_review():
    # Empty text
    cat, strength, reason = classify_requirement("")
    assert cat == "Needs review"
    ctd, _, _ = suggest_ctd_module(cat, "")
    assert ctd == "Needs review"

    # Ambiguous text without domain cues
    text_ambiguous = "The general administrative filing protocol should be updated in according to schedule."
    cat_amb, _, _ = classify_requirement(text_ambiguous)
    assert cat_amb == "Needs review"

"""Unit tests for PDF and TXT document ingestion and text processing."""

from pathlib import Path
import pytest
from src.pdf_processor import (
    clean_text,
    extract_pages_from_pdf,
    extract_pages_from_txt,
    is_probable_heading,
    process_document,
    split_into_sentences,
)
from src.requirement_extractor import extract_candidate_requirements, is_candidate_requirement


@pytest.fixture
def sample_pdf_path():
    return Path(__file__).resolve().parent.parent / "data" / "raw_regulatory_documents" / "sample_oral_guidance.pdf"


@pytest.fixture
def scanned_pdf_path():
    return Path(__file__).resolve().parent.parent / "data" / "raw_regulatory_documents" / "scanned_simulation.pdf"


@pytest.fixture
def sample_txt_path():
    return Path(__file__).resolve().parent.parent / "data" / "raw_regulatory_documents" / "sample_oral_guidance.txt"


def test_pdf_page_numbering_and_provenance(sample_pdf_path):
    """Verify that multi-page PDFs extract page by page and retain 1-based page numbers."""
    pages_data, metadata, error = extract_pages_from_pdf(sample_pdf_path, filename="sample_oral_guidance.pdf")
    
    assert error is None
    assert metadata["total_pages"] == 3
    assert len(pages_data) == 3
    assert pages_data[0]["page_number"] == 1
    assert pages_data[1]["page_number"] == 2
    assert pages_data[2]["page_number"] == 3
    assert "Finished product specification" in pages_data[0]["text"]
    assert "bioequivalence" in pages_data[1]["text"].lower()


def test_scanned_pdf_shows_warning(scanned_pdf_path):
    """Verify that a scanned or empty PDF displays an explicit warning and does not fabricate text."""
    pages_data, metadata, error = extract_pages_from_pdf(scanned_pdf_path, filename="scanned_simulation.pdf")
    
    assert error is not None
    assert "No extractable text found" in error
    assert "OCR" in error
    assert metadata.get("is_scanned_or_empty") is True
    assert len(pages_data) == 0


def test_txt_processing(sample_txt_path):
    """Verify TXT ingestion extracts valid text and structure."""
    pages_data, metadata, error = extract_pages_from_txt(sample_txt_path, filename="sample_oral_guidance.txt")
    
    assert error is None
    assert len(pages_data) == 1
    assert pages_data[0]["page_number"] == 1
    assert "GUIDANCE FOR INDUSTRY" in pages_data[0]["text"]


def test_candidate_requirement_cues_and_page_retention(sample_pdf_path):
    """Verify that candidate requirements retain their source file and page numbers."""
    pages_data, _, _ = extract_pages_from_pdf(sample_pdf_path, filename="sample_oral_guidance.pdf")
    candidates = extract_candidate_requirements(pages_data, source_filename="sample_oral_guidance.pdf")
    
    assert len(candidates) > 0
    for cand in candidates:
        assert cand["Source_File"] == "sample_oral_guidance.pdf"
        assert cand["Page"] in ["1", "2", "3"]
        assert cand["Requirement_Text"]
        assert len(cand["Matched_Cues"]) > 0


def test_invalid_file_format():
    """Verify that unsupported file formats are rejected with an informative error."""
    pages_data, metadata, error = process_document(b"fake data", "document.docx")
    assert error is not None
    assert "Unsupported file format" in error

"""PDF and TXT document processing with page-level provenance tracking.
Extracts clean text page-by-page from regulatory documents, preserving exact one-based page numbers.
"""

from io import BytesIO
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB upload safeguard limit


class DocumentProcessingError(Exception):
    """Custom exception raised when document ingestion or parsing fails."""
    pass


def is_probable_heading(line: str) -> bool:
    """Determine if a text line is likely a section heading."""
    line = line.strip()
    if not line or len(line) > 90 or len(line) < 3:
        return False
    # Common patterns: '1.0 Introduction', 'SECTION 3.2.P', 'Part II: Quality', 'Chapter 4', 'Annexure I'
    heading_patterns = [
        r"^(?:section|chapter|part|module|annex|annexure|guideline|schedule)\s+[\w\d\.\-]+",
        r"^(?:\d+\.)+\s+[A-Z]",
        r"^[A-Z0-9\.\-\s]{3,60}$",
        r"^(?:quality|clinical|non-clinical|labelling|labeling|gmp|stability|specifications|manufacture)\b",
    ]
    for pattern in heading_patterns:
        if re.search(pattern, line, re.IGNORECASE):
            return True
    return False


def clean_text(text: str) -> str:
    """Normalize whitespace and control characters in extracted text."""
    if not text:
        return ""
    # Normalize unicode spaces and hyphens
    text = re.sub(r"[\r\t\f\v]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    text = re.sub(r"[ ]{2,}", " ", text)
    return text.strip()


def split_into_sentences(text: str) -> List[str]:
    """Split clean text into sentence segments, protecting common scientific/regulatory abbreviations."""
    if not text:
        return []

    # Protect abbreviations by temporarily swapping their periods for a placeholder.
    # The placeholder keeps the original characters (and their case), so the
    # restored sentence is identical to the source apart from whitespace.
    # The leading \b stops words such as "paragraph." matching an abbreviation.
    dot_placeholder = "__DOT__"
    abbreviations = [
        r"e\.g\.", r"i\.e\.", r"etc\.", r"vs\.", r"al\.", r"fig\.", r"tab\.",
        r"no\.", r"vol\.", r"ref\.", r"approx\.", r"dr\.", r"mr\.", r"ms\.",
        r"min\.", r"max\.", r"u\.s\.", r"w\.h\.o\.", r"c\.d\.s\.c\.o\."
    ]
    abbreviation_regex = re.compile(r"\b(?:" + "|".join(abbreviations) + r")", re.IGNORECASE)
    protected = abbreviation_regex.sub(lambda m: m.group(0).replace(".", dot_placeholder), text)

    # Decimal numbers protection (e.g. 95.0%, 30.5 mg)
    protected = re.sub(r"(\d+)\.(\d+)", r"\1__DECIMAL__\2", protected)

    # Split on sentence boundaries: period, exclamation, question mark followed by space or newline
    raw_sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])", protected)

    restored_sentences = []
    for s in raw_sentences:
        s = s.strip()
        if not s:
            continue
        # Restore decimals and abbreviation periods exactly as they appeared
        s = s.replace("__DECIMAL__", ".").replace(dot_placeholder, ".")
        # Final cleanup
        s = re.sub(r"\s+", " ", s).strip()
        if len(s) >= 15:  # Filter out trivial fragments
            restored_sentences.append(s)

    return restored_sentences


def extract_pages_from_pdf(
    file_input: Union[bytes, BytesIO, Path, str],
    filename: str = "document.pdf",
    max_size_bytes: int = MAX_FILE_SIZE_BYTES
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Optional[str]]:
    """Extract page-by-page text from a PDF file using PyMuPDF.
    
    Returns:
        (pages_list, metadata_dict, error_message)
    """
    if fitz is None:
        return [], {}, "PyMuPDF (`pymupdf`/`fitz`) library is not available in the Python environment."

    try:
        # Load document
        if isinstance(file_input, (bytes, bytearray)):
            if len(file_input) > max_size_bytes:
                return [], {}, f"File exceeds maximum allowed size of {max_size_bytes // (1024 * 1024)} MB."
            doc = fitz.open(stream=file_input, filetype="pdf")
        elif isinstance(file_input, BytesIO):
            data = file_input.getvalue()
            if len(data) > max_size_bytes:
                return [], {}, f"File exceeds maximum allowed size of {max_size_bytes // (1024 * 1024)} MB."
            doc = fitz.open(stream=data, filetype="pdf")
        else:
            path = Path(file_input)
            if not path.exists():
                return [], {}, f"File not found: {path}"
            if path.stat().st_size > max_size_bytes:
                return [], {}, f"File exceeds maximum allowed size of {max_size_bytes // (1024 * 1024)} MB."
            doc = fitz.open(str(path))

        total_pages = len(doc)
        if total_pages == 0:
            doc.close()
            return [], {}, "Uploaded PDF has 0 pages or is corrupted."

        pages_data = []
        total_text_len = 0
        current_section = "Not detected"

        for page_idx in range(total_pages):
            page_num = page_idx + 1  # 1-based page number
            page = doc.load_page(page_idx)
            raw_text = page.get_text("text") or ""
            clean_page_text = clean_text(raw_text)
            total_text_len += len(clean_page_text)

            # Detect section heading on page if any
            lines = clean_page_text.split("\n")
            page_section = current_section
            for line in lines:
                if is_probable_heading(line):
                    current_section = line.strip()
                    page_section = current_section
                    break

            pages_data.append({
                "page_number": page_num,
                "text": clean_page_text,
                "section": page_section,
                "char_count": len(clean_page_text),
            })

        doc.close()

        # Check for scanned or empty PDF
        if total_text_len < 50:
            metadata = {
                "filename": filename,
                "total_pages": total_pages,
                "total_characters": total_text_len,
                "is_scanned_or_empty": True
            }
            error_msg = (
                f"No extractable text found in '{filename}' (total text extracted: {total_text_len} characters). "
                "This prototype does not support OCR for scanned image-only PDFs. Please upload a machine-readable, searchable PDF or a TXT document."
            )
            return [], metadata, error_msg

        metadata = {
            "filename": filename,
            "total_pages": total_pages,
            "total_characters": total_text_len,
            "is_scanned_or_empty": False
        }
        return pages_data, metadata, None

    except Exception as exc:
        return [], {}, f"Error reading PDF '{filename}': {str(exc)}"


def extract_pages_from_txt(
    file_input: Union[bytes, BytesIO, Path, str],
    filename: str = "document.txt",
    max_size_bytes: int = MAX_FILE_SIZE_BYTES
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Optional[str]]:
    """Extract text from a plain TXT file, preserving synthetic page batches (e.g. 500 words/page) or single page.
    
    Returns:
        (pages_list, metadata_dict, error_message)
    """
    try:
        if isinstance(file_input, (bytes, bytearray)):
            if len(file_input) > max_size_bytes:
                return [], {}, f"File exceeds maximum allowed size of {max_size_bytes // (1024 * 1024)} MB."
            raw_text = file_input.decode("utf-8", errors="replace")
        elif isinstance(file_input, BytesIO):
            data = file_input.getvalue()
            if len(data) > max_size_bytes:
                return [], {}, f"File exceeds maximum allowed size of {max_size_bytes // (1024 * 1024)} MB."
            raw_text = data.decode("utf-8", errors="replace")
        else:
            path = Path(file_input)
            if not path.exists():
                return [], {}, f"File not found: {path}"
            raw_text = path.read_text(encoding="utf-8", errors="replace")

        clean_content = clean_text(raw_text)
        if len(clean_content) < 10:
            return [], {}, f"The text file '{filename}' is empty or contains insufficient content."

        # Detect section
        lines = clean_content.split("\n")
        section = "Not detected"
        for line in lines:
            if is_probable_heading(line):
                section = line.strip()
                break

        pages_data = [{
            "page_number": 1,
            "text": clean_content,
            "section": section,
            "char_count": len(clean_content)
        }]

        metadata = {
            "filename": filename,
            "total_pages": 1,
            "total_characters": len(clean_content),
            "is_scanned_or_empty": False
        }
        return pages_data, metadata, None

    except Exception as exc:
        return [], {}, f"Error reading TXT file '{filename}': {str(exc)}"


def process_document(
    file_bytes_or_path: Union[bytes, BytesIO, Path, str],
    filename: str
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Optional[str]]:
    """Ingest either PDF or TXT file, enforce extension and size limits, and extract page-level text."""
    fname_lower = filename.lower()
    if fname_lower.endswith(".pdf"):
        return extract_pages_from_pdf(file_bytes_or_path, filename=filename)
    elif fname_lower.endswith(".txt"):
        return extract_pages_from_txt(file_bytes_or_path, filename=filename)
    else:
        return [], {}, f"Unsupported file format '{filename}'. Only machine-readable PDF (.pdf) and text (.txt) files are supported."

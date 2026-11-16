"""Authoritative regulatory source registry and availability checker.

Manages official regulatory sources (CDSCO, ICH, EMA, FDA), provenance metadata,
and network availability checks for Dossier Review.
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.request

# Authoritative source registry catalogue
OFFICIAL_SOURCES: List[Dict[str, str]] = [
    {
        "id": "SRC-CDSCO-NEWDRUGS",
        "source": "CDSCO New Drugs Approval & Guidance",
        "authority": "Central Drugs Standard Control Organization (CDSCO)",
        "jurisdiction": "India",
        "version_date": "Active Portal",
        "source_status": "Official source link",
        "document_type": "Official portal",
        "url": "https://cdsco.gov.in/opencms/opencms/en/Drugs/New-Drugs/",
        "notes": "Official portal for new drug applications, clinical trial approvals, and committee recommendations."
    },
    {
        "id": "SRC-CDSCO-GUIDANCE",
        "source": "CDSCO Regulatory Guidance Documents Directory",
        "authority": "Central Drugs Standard Control Organization (CDSCO)",
        "jurisdiction": "India",
        "version_date": "Active Directory",
        "source_status": "Official source link",
        "document_type": "Guidance directory",
        "url": "https://cdsco.mohfw.gov.in/opencms/opencms/en/Acts-and-rules/Guidance-documents/",
        "notes": "Statutory guidance documents and checklists issued under Drugs and Cosmetics Rules."
    },
    {
        "id": "SRC-CDSCO-CTD-2010",
        "source": "Guidance for Industry: CTD for Registration of Drugs in India",
        "authority": "Central Drugs Standard Control Organization (CDSCO)",
        "jurisdiction": "India",
        "version_date": "28 October 2010",
        "source_status": "Historical document",
        "document_type": "Technical Guidance Document",
        "url": "https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadGazette_NotificationsFiles/CTD%20Guidance%20Final.pdf",
        "notes": "Historical CDSCO guidance establishing CTD structure in India. Older document; verify current amendments."
    },
    {
        "id": "SRC-ICH-CTD",
        "source": "ICH Common Technical Document (CTD) Specifications",
        "authority": "International Council for Harmonisation (ICH)",
        "jurisdiction": "International (Harmonised)",
        "version_date": "ICH M4 Hierarchy",
        "source_status": "Official source link",
        "document_type": "CTD Standard Specification",
        "url": "https://admin.ich.org/page/ctd",
        "notes": "Global harmonised standard: Module 1 is region-specific; Modules 2-5 are common technical modules."
    },
    {
        "id": "SRC-EMA-ICH-M4",
        "source": "EMA ICH M4 CTD Organisation Guideline",
        "authority": "European Medicines Agency (EMA)",
        "jurisdiction": "European Union (Reference)",
        "version_date": "CPMP/ICH/2887/99",
        "source_status": "Official source link",
        "document_type": "Scientific Guideline",
        "url": "https://www.ema.europa.eu/en/scientific-guidelines/ich-m-4-common-technical-document-registration-pharmaceuticals-human-use-organisation-ctd",
        "notes": "EU guidance on organising Common Technical Documents for human medicinal products."
    },
    {
        "id": "SRC-FDA-DRUG-GUIDANCE",
        "source": "FDA Guidance Documents for Drug Applications",
        "authority": "U.S. Food and Drug Administration (FDA)",
        "jurisdiction": "United States (Reference)",
        "version_date": "CDER Guidance Index",
        "source_status": "Official source link",
        "document_type": "Guidance Directory",
        "url": "https://www.fda.gov/drugs/development-approval-process-drugs/guidance-documents-drug-applications",
        "notes": "FDA CDER guidance documents on Chemistry, Manufacturing, and Controls (CMC), pharmacology, and clinical data."
    },
    {
        "id": "SRC-FDA-SEARCH",
        "source": "FDA Industry Guidance Search Database",
        "authority": "U.S. Food and Drug Administration (FDA)",
        "jurisdiction": "United States (Reference)",
        "version_date": "Active Search Portal",
        "source_status": "Official source link",
        "document_type": "Search Database",
        "url": "https://www.fda.gov/industry/industry-notices-and-guidance-documents",
        "notes": "Searchable database of FDA final and draft guidance documents for industry."
    }
]

# Cache file path for check results
_CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "source_check_cache.json"


def get_official_sources() -> List[Dict[str, str]]:
    """Return a copy of the authoritative source registry."""
    return [dict(s) for s in OFFICIAL_SOURCES]


def generate_search_query_url(domain: str, query: str) -> str:
    """Generate a clean Google discovery search URL targeting official domains.
    
    Search results are discovery aids only, not official regulatory evidence.
    """
    import urllib.parse
    clean_domain = domain.strip().lower()
    clean_query = query.strip()
    full_query = f"site:{clean_domain} {clean_query}".strip()
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(full_query)}"


def check_source_availability(timeout_sec: float = 3.0) -> Dict[str, Any]:
    """Execute an honest, user-triggered availability and reachability check of official sources.
    
    Checks HTTP connectivity and response code for each registered official source URL.
    Does not claim to verify whether statutory regulations have been amended or superseded.
    
    Args:
        timeout_sec: Maximum timeout in seconds per endpoint check.
        
    Returns:
        Structured dictionary with check timestamp, counts, and per-source reachability results.
    """
    check_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    results = []
    reachable_count = 0
    unreachable_count = 0

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DossierReviewAcademic/1.0"
    }

    for src in OFFICIAL_SOURCES:
        url = src["url"]
        item_result = {
            "source": src["source"],
            "authority": src["authority"],
            "jurisdiction": src["jurisdiction"],
            "url": url,
            "checked_at": check_time,
            "status": "Not checked",
            "http_code": None,
            "last_modified": "Not reported",
            "details": ""
        }

        try:
            req = urllib.request.Request(url, headers=headers, method="HEAD")
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                code = resp.getcode()
                item_result["http_code"] = code
                item_result["status"] = f"Reachable (HTTP {code})"
                last_mod = resp.headers.get("Last-Modified")
                if last_mod:
                    item_result["last_modified"] = last_mod
                etag = resp.headers.get("ETag")
                item_result["details"] = f"HTTP response received (ETag: {etag or 'None'}). Availability confirmed."
                reachable_count += 1
        except urllib.error.HTTPError as http_err:
            item_result["http_code"] = http_err.code
            if http_err.code in (403, 405):
                # Many government portals block HEAD requests; test GET with small stream
                try:
                    get_req = urllib.request.Request(url, headers=headers, method="GET")
                    with urllib.request.urlopen(get_req, timeout=timeout_sec) as get_resp:
                        code = get_resp.getcode()
                        item_result["http_code"] = code
                        item_result["status"] = f"Reachable (HTTP {code})"
                        item_result["details"] = "Verified via GET stream."
                        reachable_count += 1
                        results.append(item_result)
                        continue
                except Exception:
                    pass
            item_result["status"] = f"Not reachable (HTTP {http_err.code})"
            item_result["details"] = f"Server returned HTTP {http_err.code}: {http_err.reason}"
            unreachable_count += 1
        except urllib.error.URLError as url_err:
            item_result["status"] = "Not reachable"
            item_result["details"] = f"Connection error: {str(url_err.reason)}"
            unreachable_count += 1
        except Exception as exc:
            item_result["status"] = "Not reachable"
            item_result["details"] = f"Request error: {str(exc)}"
            unreachable_count += 1

        results.append(item_result)

    summary = {
        "checked_at": check_time,
        "total_sources": len(OFFICIAL_SOURCES),
        "reachable_count": reachable_count,
        "unreachable_count": unreachable_count,
        "results": results
    }

    # Save to local cache safely
    try:
        _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _CACHE_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    except Exception:
        pass

    return summary


# Alias for backward compatibility with test suites
check_source_updates = check_source_availability


def get_cached_source_check() -> Optional[Dict[str, Any]]:
    """Retrieve previously cached source check results, if present."""
    if _CACHE_PATH.exists():
        try:
            return json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None

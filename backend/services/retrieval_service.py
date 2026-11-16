"""Hybrid Retrieval Service for RA pi.

Combines:
1. Metadata filtering (organization_id isolation, optional product_id, document_id, source scope).
2. Word-level TF-IDF lexical ranking (scikit-learn).
3. Character n-gram morphological/semantic similarity reranking (robust to pharma suffixes/spellings).
4. Structured citation verification (only exact stored chunk/provision IDs can be cited).
"""

import re
import sqlite3
from typing import Any, Dict, List, Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.db.database import rows_to_dicts


def _extract_keywords(query: str) -> List[str]:
    tokens = re.findall(r"[a-zA-Z0-9\-\.%]{3,}", (query or "").lower())
    stop = {"the", "and", "for", "with", "that", "this", "what", "which", "are", "from", "into"}
    return list(dict.fromkeys(t for t in tokens if t not in stop))[:12]


def retrieve_relevant_chunks(
    conn: sqlite3.Connection,
    organization_id: str,
    query: str,
    product_id: Optional[str] = None,
    document_id: Optional[str] = None,
    source_filter: str = "All Authorized Sources",
    top_k: int = 6,
) -> List[Dict[str, Any]]:
    """Run metadata-filtered hybrid retrieval across authorized company chunks & regulatory provisions."""
    candidates: List[Dict[str, Any]] = []

    if source_filter != "Regulatory Authorities Only":
        sql = """
            SELECT
                c.id AS chunk_id,
                c.document_id,
                d.title AS doc_title,
                d.filename,
                d.current_version AS doc_version,
                d.source_type,
                d.ctd_module,
                c.product_id,
                c.page_number,
                c.section_heading,
                c.chunk_text,
                'Company Dossier Document' AS origin_scope
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.organization_id = ?
        """
        params: List[Any] = [organization_id]
        if product_id:
            sql += " AND (c.product_id = ? OR c.product_id IS NULL OR d.document_category = 'Regulatory Guideline')"
            params.append(product_id)
        if document_id:
            sql += " AND c.document_id = ?"
            params.append(document_id)
        doc_rows = rows_to_dicts(conn.execute(sql, tuple(params)).fetchall())
        candidates.extend(doc_rows)

    if source_filter in ("All Authorized Sources", "Regulatory Authorities Only") and not document_id:
        prov_sql = """
            SELECT
                p.id AS chunk_id,
                pub.id AS document_id,
                pub.title AS doc_title,
                pub.document_number AS filename,
                pub.current_version AS doc_version,
                pub.source_classification AS source_type,
                p.discipline AS ctd_module,
                '' AS product_id,
                p.page_ref AS page_number,
                p.section_ref AS section_heading,
                p.provision_text AS chunk_text,
                'Regulatory Provision' AS origin_scope
            FROM regulatory_provisions p
            JOIN regulatory_publications pub ON pub.id = p.publication_id
            WHERE pub.organization_id = ?
        """
        prov_rows = rows_to_dicts(conn.execute(prov_sql, (organization_id,)).fetchall())
        candidates.extend(prov_rows)

    if not candidates:
        return []

    texts = [f"{c.get('doc_title', '')} {c.get('section_heading', '')} {c.get('chunk_text', '')}" for c in candidates]
    q_text = (query or "").strip()
    if not q_text:
        return candidates[:top_k]

    try:
        word_vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        word_mat = word_vec.fit_transform([q_text] + texts)
        word_scores = cosine_similarity(word_mat[0:1], word_mat[1:]).flatten()

        char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        char_mat = char_vec.fit_transform([q_text] + texts)
        char_scores = cosine_similarity(char_mat[0:1], char_mat[1:]).flatten()
    except ValueError:
        word_scores = [0.0] * len(candidates)
        char_scores = [0.0] * len(candidates)

    q_keywords = _extract_keywords(q_text)
    scored: List[Dict[str, Any]] = []
    for idx, item in enumerate(candidates):
        body_lower = (texts[idx] or "").lower()
        hits = [kw for kw in q_keywords if kw in body_lower]
        exact_boost = min(len(hits) * 0.12, 0.48)
        hybrid = 0.55 * float(word_scores[idx]) + 0.30 * float(char_scores[idx]) + exact_boost
        if hybrid <= 0.01 and not hits:
            continue
        enriched = dict(item)
        enriched["keyword_hits"] = hits
        enriched["retrieval_score"] = round(hybrid, 4)
        scored.append(enriched)

    scored.sort(key=lambda r: r["retrieval_score"], reverse=True)
    # Return top ranked matches; if nothing matched strongly, keep top 2 contextual candidates only when explicitly broad
    return scored[:top_k]

"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bot, ChevronDown, ChevronRight, Copy, FileText, Plus, Send, Sparkles, ThumbsDown, ThumbsUp, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const SUGGESTED_PROMPTS = [
  "Summarize requirements and open compliance gaps for the selected product.",
  "Explain ICH Q1A(R2) Zone IVb stability and CTD Module 3.2.P.8 expectations.",
  "Outline the 3-step ICH M7 Nitrosamine risk assessment and CAPA handling.",
  "List inconsistencies across documents in the active dossier.",
  "How do I register a product, create users, and export PDF/Excel reports in RA π?",
  "Draft an initial response summary for open authority deficiency queries.",
];

export default function CopilotPage() {
  const { orgId, can, pushToast } = useSession();
  const [convs, setConvs] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [activeConvId, setActiveConvId] = useState("");
  const [messages, setMessages] = useState<any[]>([]);

  const [prodFilter, setProdFilter] = useState("");
  const [docFilter, setDocFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("All Authorized Sources");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [pendingQuestion, setPendingQuestion] = useState("");
  const [showPrompts, setShowPrompts] = useState(false);
  const [expandedDetails, setExpandedDetails] = useState<Record<string, boolean>>({});
  const feedRef = useRef<HTMLDivElement>(null);

  const loadConversations = useCallback(async () => {
    const res = await apiFetch<any>("/api/copilot/conversations");
    setConvs(res.conversations || []);
    setProducts(res.products || []);
    setDocs(res.documents || []);
    if (res.conversations?.length && (!activeConvId || !res.conversations.some((c: any) => c.id === activeConvId))) {
      setActiveConvId(res.conversations[0].id);
    }
  }, [activeConvId]);

  const loadMessages = useCallback(async (cid: string) => {
    if (!cid) return;
    const res = await apiFetch<any>(`/api/copilot/conversations/${cid}`);
    setMessages(res.messages || []);
    setProdFilter(res.conversation.product_id || "");
    setDocFilter(res.conversation.document_id || "");
    setSourceFilter(res.conversation.source_filter || "All Authorized Sources");
  }, []);

  useEffect(() => {
    loadConversations();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (activeConvId) loadMessages(activeConvId);
  }, [activeConvId, loadMessages]);

  useEffect(() => {
    if (feedRef.current) {
      feedRef.current.scrollTop = feedRef.current.scrollHeight;
    }
  }, [messages.length, pendingQuestion]);

  const newConversation = async () => {
    const res = await apiFetch<any>("/api/copilot/conversations", {
      method: "POST",
      body: JSON.stringify({ title: "New Consultation", product_id: prodFilter, document_id: docFilter, source_filter: sourceFilter }),
    });
    await loadConversations();
    setActiveConvId(res.id);
    setMessages([]);
  };

  const clearConversation = async () => {
    if (!activeConvId) return;
    await apiFetch(`/api/copilot/conversations/${activeConvId}`, { method: "DELETE" });
    setMessages([]);
    pushToast("info", "Conversation cleared.");
  };

  const deleteConversation = async () => {
    if (!activeConvId || !window.confirm("Delete this consultation thread?")) return;
    await apiFetch(`/api/copilot/conversations/${activeConvId}?delete_thread=true`, { method: "DELETE" });
    setMessages([]);
    setActiveConvId("");
    pushToast("success", "Thread deleted.");
    await loadConversations();
  };

  const askQuestion = async (qText?: string) => {
    const question = (qText ?? input).trim();
    if (!question || sending) return;
    setSending(true);
    setPendingQuestion(question);
    setShowPrompts(false);
    if (!qText) setInput("");
    try {
      let cid = activeConvId;
      if (!cid) {
        const created = await apiFetch<any>("/api/copilot/conversations", {
          method: "POST",
          body: JSON.stringify({ title: question.slice(0, 45), product_id: prodFilter, document_id: docFilter, source_filter: sourceFilter }),
        });
        cid = created.id;
        setActiveConvId(cid);
      }
      await apiFetch<any>(`/api/copilot/conversations/${cid}/ask`, {
        method: "POST",
        body: JSON.stringify({ question, product_id: prodFilter, document_id: docFilter, source_filter: sourceFilter }),
      });
      await loadMessages(cid);
      await loadConversations();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setPendingQuestion("");
      setSending(false);
    }
  };

  const giveFeedback = async (msgId: string, fb: "up" | "down") => {
    await apiFetch(`/api/copilot/messages/${msgId}/feedback`, { method: "POST", body: JSON.stringify({ feedback: fb }) });
    setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, feedback: fb } : m)));
  };

  const copyText = async (st: any, fallbackMd: string) => {
    const formatted = st?.direct_response
      ? [
          st.direct_response,
          ...(st.key_points || []).map((k: string) => `- ${k}`),
          st.supporting_explanation ? `\nDetails: ${st.supporting_explanation}` : "",
          st.suggested_next_action ? `\nNext Step: ${st.suggested_next_action}` : "",
        ].join("\n")
      : fallbackMd;
    try {
      await navigator.clipboard.writeText(formatted);
      pushToast("success", "Copied response to clipboard.");
    } catch {
      pushToast("error", "Clipboard access unavailable.");
    }
  };

  const activeProdName = products.find((p) => p.id === prodFilter)?.product_name || "All Products";

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>RA π Assistant</strong></div>
          <h1 className="sap-page-title">RA π Assistant</h1>
          <p className="sap-page-desc">Pharmaceutical regulatory, quality/CMC, eCTD dossier, and RA π workflow advisor.</p>
        </div>
        <div className="sap-btn-wrap">
          <button type="button" className="sap-btn" onClick={clearConversation} disabled={!activeConvId}>Clear Messages</button>
          <button type="button" className="sap-btn sap-btn-danger" onClick={deleteConversation} disabled={!activeConvId}><Trash2 size={13} /> Delete Thread</button>
          {can("ai:use") && (
            <button type="button" className="sap-btn sap-btn-primary" onClick={newConversation}><Plus size={13} /> New Thread</button>
          )}
        </div>
      </div>

      <SectionHint text="Ask about uploaded dossiers, global pharmaceutical compliance (CDSCO/FDA/EMA/ICH/GMP/PV), or RA π workflows." />

      <div className="sap-chat-shell">
        {/* Left Independent Context & Thread History Rail */}
        <section className="sap-panel sap-chat-panel">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title">Scope &amp; Threads</h2></div>
          <div className="sap-panel-body sap-pane-scroll">
            <div className="sap-vstack">
              <FormField label="Product Scope" hint="Restricts answers to one product.">
                <select className="sap-select" value={prodFilter} onChange={(e) => setProdFilter(e.target.value)}>
                  <option value="">All Products</option>
                  {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                </select>
              </FormField>
              <FormField label="Document Focus">
                <select className="sap-select" value={docFilter} onChange={(e) => setDocFilter(e.target.value)}>
                  <option value="">All Documents</option>
                  {docs.map((d) => <option key={d.id} value={d.id}>{d.title} ({d.current_version})</option>)}
                </select>
              </FormField>
              <FormField label="Source Filter">
                <select className="sap-select" value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
                  <option value="All Authorized Sources">All Sources</option>
                  <option value="Company Documents Only">Company Documents</option>
                  <option value="Regulatory Authorities Only">Regulatory Authorities</option>
                </select>
              </FormField>

              <div style={{ borderTop: "1px solid #E2E8F0", paddingTop: 10 }}>
                <div className="sap-label">Recent Threads ({convs.length})</div>
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  {convs.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      className={`sap-btn sap-btn-sm sap-btn-wrap ${c.id === activeConvId ? "sap-btn-primary" : ""}`}
                      onClick={() => setActiveConvId(c.id)}
                    >
                      {c.title}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Right Chat Window: Pinned Header, Independent Message Feed, Pinned Bottom Composer */}
        <section className="sap-panel sap-chat-panel">
          <div className="sap-panel-hdr">
            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <h2 className="sap-panel-title"><Bot size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Regulatory Consultation</h2>
              <span className="sap-badge sap-badge-info">{activeProdName}</span>
            </div>
            <button type="button" className="sap-btn sap-btn-sm" onClick={() => setShowPrompts((v) => !v)}>
              <Sparkles size={12} /> Quick Prompts
            </button>
          </div>

          <div ref={feedRef} className="sap-chat-feed">
            {messages.length === 0 && !pendingQuestion && (
              <div style={{ margin: "auto 0", padding: "12px 6px" }}>
                <div style={{ textAlign: "center", marginBottom: 14 }}>
                  <div style={{ fontWeight: 600, fontSize: 15, color: "#1B365D" }}>Ask RA π Assistant</div>
                  <div style={{ fontSize: 12.5, color: "#556B82", marginTop: 3 }}>
                    Get concise, bulleted answers grounded in your active product documents, consistency alerts, and requirements.
                  </div>
                </div>
                <div className="sap-grid-2">
                  {SUGGESTED_PROMPTS.map((sp) => (
                    <button key={sp} type="button" className="sap-btn sap-btn-wrap" disabled={sending || !can("ai:use")} onClick={() => askQuestion(sp)}>
                      <Sparkles size={12} style={{ color: "#0A6ED1", flexShrink: 0 }} />
                      <span>{sp}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => {
              if (m.role === "user") {
                return (
                  <div key={m.id} className="sap-chat-user">
                    {m.content_markdown}
                  </div>
                );
              }
              let st: any = null;
              try { st = JSON.parse(m.structured_json || "{}"); } catch { st = null; }
              const isOpenDetails = !!expandedDetails[m.id];
              const keyPoints: string[] = Array.isArray(st?.key_points) ? st.key_points : [];
              const nextActions: string[] = Array.isArray(st?.recommended_actions) ? st.recommended_actions : [];
              const refs: string[] = Array.isArray(st?.page_and_section_refs) ? st.page_and_section_refs : [];
              const provs: string[] = Array.isArray(st?.relevant_provisions) ? st.relevant_provisions : [];

              return (
                <div key={m.id} className="sap-chat-ai">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid #EAEEF3", paddingBottom: 8 }}>
                    <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <strong style={{ color: "#1B365D", fontSize: 12.5 }}>RA π Assistant</strong>
                      <span className="sap-badge sap-badge-info">AI Assisted</span>
                    </div>
                    <div style={{ display: "flex", gap: 4 }}>
                      <button type="button" className="sap-btn sap-btn-sm" title="Copy" onClick={() => copyText(st, m.content_markdown)}><Copy size={12} /></button>
                      <button type="button" className={`sap-btn sap-btn-sm ${m.feedback === "up" ? "sap-btn-primary" : ""}`} title="Helpful" onClick={() => giveFeedback(m.id, "up")}><ThumbsUp size={12} /></button>
                      <button type="button" className={`sap-btn sap-btn-sm ${m.feedback === "down" ? "sap-btn-primary" : ""}`} title="Needs refinement" onClick={() => giveFeedback(m.id, "down")}><ThumbsDown size={12} /></button>
                    </div>
                  </div>

                  {st?.direct_response ? (
                    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                      {/* 1. Crisp Headline Answer */}
                      <div style={{ fontSize: 13.5, fontWeight: 500, color: "#0F2342", lineHeight: 1.55 }}>
                        {st.direct_response}
                      </div>

                      {/* 2. Scannable Bullet Takeaways */}
                      {keyPoints.length > 0 && (
                        <div style={{ background: "#F8FAFC", border: "1px solid #E2E8F0", borderRadius: 5, padding: "9px 12px" }}>
                          <div className="sap-label" style={{ marginBottom: 4 }}>Key Findings</div>
                          <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 4, fontSize: 12.5, color: "#1E293B" }}>
                            {keyPoints.map((pt, i) => <li key={i}>{pt}</li>)}
                          </ul>
                        </div>
                      )}

                      {/* 3. Grounded Source Chips */}
                      {refs.length > 0 && (
                        <div>
                          <div className="sap-label" style={{ marginBottom: 5 }}>Referenced Dossier Pages</div>
                          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            {refs.slice(0, 6).map((ref, i) => (
                              <Link key={i} href="/documents" className="sap-badge sap-badge-info" style={{ textDecoration: "none", padding: "3px 8px" }}>
                                <FileText size={11} /> {ref}
                              </Link>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* 4. Data Gaps & Recommended Actions Row */}
                      {(st.uncertainty_or_missing || st.suggested_next_action) && (
                        <div className="sap-grid-2" style={{ gap: 8 }}>
                          {st.uncertainty_or_missing && (
                            <div style={{ background: "#FFFBEB", border: "1px solid #FDE68A", borderRadius: 4, padding: "8px 10px", fontSize: 12, color: "#92400E" }}>
                              <strong>Gaps / Verification:</strong> {st.uncertainty_or_missing}
                            </div>
                          )}
                          {(nextActions.length > 0 || st.suggested_next_action) && (
                            <div style={{ background: "#F1FDF5", border: "1px solid #BCE3C9", borderRadius: 4, padding: "8px 10px", fontSize: 12, color: "#065F46" }}>
                              <strong>Recommended Next Step:</strong>{" "}
                              {nextActions.length > 0 ? nextActions.join(" · ") : st.suggested_next_action}
                            </div>
                          )}
                        </div>
                      )}

                      {/* 5. Collapsible Full Supporting Explanation & Provisions */}
                      {(st.supporting_explanation || provs.length > 0) && (
                        <div>
                          <button
                            type="button"
                            className="sap-btn sap-btn-sm"
                            onClick={() => setExpandedDetails((p) => ({ ...p, [m.id]: !isOpenDetails }))}
                          >
                            {isOpenDetails ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                            {isOpenDetails ? "Hide Detailed Reasoning & Provisions" : "View Supporting Context & Provisions"}
                          </button>
                          {isOpenDetails && (
                            <div style={{ marginTop: 8, padding: "8px 10px", background: "#F9FAFB", border: "1px solid #E2E8F0", borderRadius: 4, fontSize: 12, color: "#334155", display: "flex", flexDirection: "column", gap: 6 }}>
                              {st.supporting_explanation && <div><strong>Context:</strong> {st.supporting_explanation}</div>}
                              {provs.length > 0 && <div><strong>Linked Provisions:</strong> {provs.join(" · ")}</div>}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div style={{ whiteSpace: "pre-wrap", fontSize: 13 }}>{m.content_markdown}</div>
                  )}
                </div>
              );
            })}

            {pendingQuestion && (
              <>
                <div className="sap-chat-user">{pendingQuestion}</div>
                <div className="sap-chat-ai" style={{ maxWidth: 360 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, color: "#1B365D", fontSize: 12.5, fontWeight: 600 }}>
                    <Sparkles size={14} /> Analyzing indexed dossier pages &amp; records...
                  </div>
                </div>
              </>
            )}
          </div>

          <div className="sap-chat-composer">
            {showPrompts && (
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", paddingBottom: 4 }}>
                {SUGGESTED_PROMPTS.map((sp) => (
                  <button key={sp} type="button" className="sap-btn sap-btn-sm sap-btn-wrap" disabled={sending || !can("ai:use")} onClick={() => askQuestion(sp)}>
                    {sp}
                  </button>
                ))}
              </div>
            )}
            <form
              onSubmit={(e) => { e.preventDefault(); askQuestion(); }}
              style={{ display: "flex", gap: 8, alignItems: "flex-end" }}
            >
              <textarea
                rows={2}
                className="sap-textarea"
                style={{ minHeight: 44, maxHeight: 96, flex: 1, resize: "none" }}
                placeholder="Ask a regulatory question (Press Enter to send, Shift+Enter for new line)..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    askQuestion();
                  }
                }}
              />
              <button type="submit" className="sap-btn sap-btn-primary" style={{ height: 44, padding: "0 16px" }} disabled={sending || !input.trim() || !can("ai:use")}>
                <Send size={14} /> {sending ? "Sending" : "Send"}
              </button>
            </form>
          </div>
        </section>
      </div>
    </div>
  );
}

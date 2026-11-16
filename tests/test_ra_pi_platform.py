"""Comprehensive end-to-end integration test suite for RA pi Enterprise Platform."""

from io import BytesIO
import openpyxl
import pymupdf
from fastapi.testclient import TestClient

from backend.main import app


def _login(client: TestClient, username: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"username": username, "password": password, "organization_id": "ORG-001"})
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}", "X-Org-Id": "ORG-001"}


def test_clean_startup_brand_logos_single_admin_and_zero_default_data():
    with TestClient(app) as client:
        # 1. Replaced logo assets & ASWS badge
        emblem = client.get("/assets/ra-pi-emblem.png")
        asws = client.get("/assets/asws-logo.png")
        fav = client.get("/assets/favicon.ico")
        assert emblem.status_code == 200 and emblem.content.startswith(b"\x89PNG")
        assert asws.status_code == 200 and asws.content.startswith(b"\x89PNG")
        assert fav.status_code == 200 and len(fav.content) > 100
        g_ver = client.get("/google22504b085a3a0792.html")
        if g_ver.status_code == 200:
            assert g_ver.text.strip() == "google-site-verification: google22504b085a3a0792.html"

        # 2. Unauthenticated shell bootstrap does not expose users or secrets
        boot_anon = client.get("/api/shell/bootstrap").json()
        assert boot_anon["authenticated"] is False
        assert boot_anon["actor"] is None
        assert boot_anon["users"] == []
        assert boot_anon["runtime"]["app_name"] == "RA π"
        for hidden_key in ("openrouter_key_preview", "openrouter_model", "openrouter_base_url", "database_engine"):
            assert hidden_key not in boot_anon["runtime"]

        # 3. Protected APIs enforce authentication
        assert client.get("/api/workspace").status_code == 401
        assert client.get("/api/products").status_code == 401
        assert client.post("/api/auth/login", json={"username": "AS WORKSTATION", "password": "wrong"}).status_code == 401

        # 4. Single Administrator account: AS WORKSTATION / AS@WS
        admin_hdr = _login(client, "AS WORKSTATION", "AS@WS")
        users_res = client.get("/api/admin/users", headers=admin_hdr)
        assert users_res.status_code == 200
        assert len(users_res.json()["users"]) == 1
        assert users_res.json()["users"][0]["username"] == "AS WORKSTATION"
        assert "password_hash" not in users_res.json()["users"][0]

        # 5. Clean empty workspace: 0 default sample products, docs, dossiers, tasks, or requirements
        ws = client.get("/api/workspace", headers=admin_hdr).json()
        assert ws["kpis"]["active_products"] == 0
        assert ws["kpis"]["open_dossier_assessments"] == 0
        assert ws["kpis"]["documents_requiring_verification"] == 0
        assert ws["kpis"]["pending_requirement_reviews"] == 0
        assert ws["product_portfolio"] == []
        assert ws["recent_documents"] == []


def test_admin_user_provisioning_rbac_products_upload_security_and_reports(monkeypatch):
    with TestClient(app) as client:
        admin_hdr = _login(client, "AS WORKSTATION", "AS@WS")

        # 1. Administrator provisions role-scoped user accounts
        for uname, fname, pw, rid in [
            ("ra.head", "Dr. Kavita Rao", "HeadPass@1", "ROLE-RA-HEAD"),
            ("ra.reviewer", "Rohan Verma", "RevPass@1", "ROLE-RA-REV"),
            ("ra.viewer", "Neha Sinha", "ViewPass@1", "ROLE-VIEWER"),
        ]:
            cr = client.post(
                "/api/admin/users",
                headers=admin_hdr,
                json={"username": uname, "full_name": fname, "password": pw, "role_id": rid},
            )
            assert cr.status_code == 200, cr.text

        head_hdr = _login(client, "ra.head", "HeadPass@1")
        rev_hdr = _login(client, "ra.reviewer", "RevPass@1")
        view_hdr = _login(client, "ra.viewer", "ViewPass@1")

        # Non-admins strictly blocked from Admin user management & Audit trails
        assert client.get("/api/admin/users", headers=head_hdr).status_code == 403
        assert client.post("/api/admin/users", headers=rev_hdr, json={
            "username": "x", "full_name": "x", "password": "abcd", "role_id": "ROLE-ADMIN"
        }).status_code == 403

        # 2. Facility & user-defined Product ID + CTD Jurisdiction
        site = client.post("/api/products/sites", headers=head_hdr, json={
            "site_code": "MFG-01", "name": "ASWS Pharma Formulation Unit I", "country": "India", "city": "Baddi"
        })
        assert site.status_code == 200, site.text
        site_id = site.json()["id"]

        assert client.post("/api/products", headers=view_hdr, json={
            "product_id": "DENY-1", "product_code": "DENY-1", "product_name": "Deny", "generic_name": "X",
            "dosage_form": "Tablet", "strength": "10 mg", "api_name": "X", "api_manufacturer": "Y"
        }).status_code == 403

        empty_id = client.post("/api/products", headers=head_hdr, json={
            "product_id": "", "product_code": "", "product_name": "Missing ID Tablet",
            "generic_name": "X", "dosage_form": "Tablet", "strength": "10 mg",
            "api_name": "X", "api_manufacturer": "Y"
        })
        assert empty_id.status_code == 400

        prod_res = client.post("/api/products", headers=head_hdr, json={
            "product_id": "PRD-ATOR-20", "product_code": "PRD-ATOR-20",
            "product_name": "Atorvastatin 20 mg Coated Tablet", "generic_name": "Atorvastatin Calcium",
            "dosage_form": "Film-coated tablet", "strength": "20 mg", "api_name": "Atorvastatin",
            "api_manufacturer": "ASWS API Facility", "manufacturing_site_id": site_id,
            "regulatory_markets": ["India — CDSCO", "United States — US FDA"],
        })
        assert prod_res.status_code == 200, prod_res.text
        pid = prod_res.json()["id"]
        did = prod_res.json()["dossier_id"]

        jur = client.post(f"/api/ctd/dossiers/{did}/jurisdiction?jurisdiction_id=JUR-US", headers=head_hdr)
        assert jur.status_code == 200 and "FDA" in jur.json()["jurisdiction"]

        # 3. Upload security enforcement (magic-byte check, empty file, disallowed ext)
        spoof_pdf = client.post(
            "/api/documents/upload",
            headers=rev_hdr,
            files={"file": ("spoofed.pdf", b"MZ\x90\x00ThisIsAnExe", "application/pdf")},
            data={"title": "Spoofed Executable", "product_id": pid, "ctd_module": "Module 3"},
        )
        assert spoof_pdf.status_code == 400

        bad_ext = client.post(
            "/api/documents/upload",
            headers=rev_hdr,
            files={"file": ("../../run.bat", b"@echo off", "text/plain")},
            data={"title": "Script", "product_id": pid, "ctd_module": "Module 3"},
        )
        assert bad_ext.status_code == 400

        empty_up = client.post(
            "/api/documents/upload",
            headers=rev_hdr,
            files={"file": ("empty.txt", b"", "text/plain")},
            data={"title": "Empty", "product_id": pid, "ctd_module": "Module 3"},
        )
        assert empty_up.status_code == 400

        # Valid XLSX upload + v2.0 version + signed viewing/downloading
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Stability Summary"
        ws.append(["Timepoint", "Assay", "Dissolution"])
        ws.append(["12M Zone IVb", "98.8%", "93% at 30 min"])
        buf = BytesIO()
        wb.save(buf)

        up = client.post(
            "/api/documents/upload",
            headers=rev_hdr,
            files={"file": ("Atorva_Stability.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"title": "Atorvastatin Stability Workbook", "product_id": pid, "ctd_module": "Module 3"},
        )
        assert up.status_code == 200, up.text
        uj = up.json()
        assert uj["processing"]["file_format"] == "XLSX"
        assert len(uj["processing"]["stages"]) == 10
        doc_id = uj["id"]

        ver = client.post(
            f"/api/documents/{doc_id}/versions",
            headers=rev_hdr,
            files={"file": ("Atorva_Stability_v2.txt", b"Updated Zone IVb 24M stability assay limits 95.0%-105.0%.", "text/plain")},
            data={"change_summary": "Updated 24M stability conclusion"},
        )
        assert ver.status_code == 200 and ver.json()["new_version"] == "v2.0"

        det = client.get(f"/api/documents/{doc_id}", headers=rev_hdr).json()
        assert det["document"]["has_stored_file"] is True
        # Unsigned raw request must be rejected with 401
        assert client.get(f"/api/documents/{doc_id}/file?org_id=ORG-001").status_code == 401
        # Signed link serves bytes with nosniff header
        signed_dl = det["document"]["file_download_url"]
        dl = client.get(signed_dl)
        assert dl.status_code == 200
        assert b"95.0%-105.0%" in dl.content
        assert dl.headers.get("x-content-type-options") == "nosniff"
        assert "attachment" in dl.headers.get("content-disposition", "")

        # 4. Requirements extraction, human verification & hybrid evidence match
        ext = client.post("/api/requirements/extract", headers=rev_hdr, json={
            "product_id": pid,
            "source_name": "Stability Requirement",
            "raw_text": "Finished tablet assay limits must remain between 95.0% and 105.0% through 24M stability."
        })
        assert ext.status_code == 200 and ext.json()["extracted_count"] >= 1
        req_id = ext.json()["requirement_ids"][0]
        assert client.post(f"/api/requirements/{req_id}/review", headers=rev_hdr, json={
            "action": "Accepted", "reviewer_comments": "Verified in test"
        }).json()["review_status"] == "Accepted"

        ev = client.post("/api/evidence/assess", headers=rev_hdr, json={"requirement_id": req_id, "product_id": pid})
        assert ev.status_code == 200 and ev.json()["matched_doc_title"] != ""

        # 5. Official authorities catalog, change management, deficiencies & tasks
        hub = client.get("/api/regulatory/authorities", headers=rev_hdr).json()
        assert {"CDSCO", "ICH", "WHO", "US FDA", "EMA"}.issubset({a["code"] for a in hub["authorities"]})
        monkeypatch.setattr(
            "backend.routers.core_ops.check_source_availability",
            lambda timeout_sec=3.0: {
                "checked_at": "2026-11-16T00:00:00Z", "total_sources": 1, "reachable_count": 1,
                "results": [{"source": "CDSCO Portal", "authority": "CDSCO", "url": "https://cdsco.gov.in", "status": "Reachable", "http_code": 200}],
            },
        )
        assert client.post("/api/regulatory/check-sources", headers=rev_hdr).json()["results"][0]["reachable"] is True

        chg = client.post("/api/changes", headers=head_hdr, json={
            "product_id": pid, "change_category": "Packaging Change",
            "title": "Aluminum Foil Upgrade", "existing_state": "20 micron", "proposed_state": "25 micron",
            "reason": "Moisture barrier enhancement"
        }).json()["id"]
        assert client.post(f"/api/changes/{chg}/assess", headers=head_hdr).status_code == 200

        dq = client.post("/api/deficiencies", headers=head_hdr, json={
            "product_id": pid, "authority_name": "CDSCO", "letter_reference": "QRY-1",
            "letter_text": "1. Provide Zone IVb 24M dissolution stability tables."
        }).json()["created_ids"][0]
        assert client.post(f"/api/deficiencies/{dq}/draft", headers=head_hdr).status_code == 200

        wf = client.get("/api/workflow/overview", headers=rev_hdr).json()
        assert wf["audit_events"] == [] and wf["ai_runs"] == [] and wf["roles"] == []
        tid = wf["tasks"][0]["id"]
        assert client.post(f"/api/workflow/tasks/{tid}/transition", headers=view_hdr, json={"new_status": "Completed"}).status_code == 403
        assert client.post(f"/api/workflow/tasks/{tid}/transition", headers=head_hdr, json={"new_status": "Completed"}).status_code == 200

        # 6. Strict audit/report boundary + all 9 reports w/ ASWS attribution & signed links
        assert len(client.get("/api/reports/types", headers=head_hdr).json()["report_types"]) == 8
        assert client.get("/api/reports/preview?report_type=audit-history", headers=head_hdr).status_code == 403

        rtypes = client.get("/api/reports/types", headers=admin_hdr).json()["report_types"]
        assert len(rtypes) == 9
        for rt in rtypes:
            rid = rt["id"]
            assert client.get(f"/api/reports/preview?report_type={rid}", headers=admin_hdr).status_code == 200
            pdf = client.get(f"/api/reports/export?report_type={rid}&format=pdf", headers=admin_hdr)
            xlsx = client.get(f"/api/reports/export?report_type={rid}&format=xlsx", headers=admin_hdr)
            assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
            assert xlsx.status_code == 200 and len(xlsx.content) > 1500
            if rid == "document-inventory":
                pdf_doc = pymupdf.open(stream=pdf.content, filetype="pdf")
                text_all = "\n".join(p.get_text("text") for p in pdf_doc)
                assert "Powered by AS WORKSTATION" in text_all
                pdf_uris = [lnk.get("uri", "") for p in pdf_doc for lnk in p.get_links() if lnk.get("uri")]
                assert any("sig=" in u and "/file" in u for u in pdf_uris)
                wb2 = openpyxl.load_workbook(BytesIO(xlsx.content))
                ws2 = wb2.active
                assert any(c.hyperlink and "sig=" in str(c.hyperlink.target or "") for row in ws2.iter_rows() for c in row)

        # 7. Login user dropdown, AS WORKSTATION organization option, AI domain guardrail & deletes
        unauth_boot = client.get("/api/shell/bootstrap").json()
        assert unauth_boot["developer_organization"] == "AS WORKSTATION"
        assert unauth_boot["organizations"] == [unauth_boot["organizations"][0]]
        assert unauth_boot["organizations"][0]["name"] == "AS WORKSTATION"
        unames = {u["username"] for u in unauth_boot["login_users"]}
        assert {"AS WORKSTATION", "ra.head", "ra.reviewer", "ra.viewer"}.issubset(unames)
        # Ensure zero sensitive credentials leak in unauthenticated bootstrap
        assert all("password_hash" not in u and "email" not in u for u in unauth_boot["login_users"])
        rev_id = next(u["id"] for u in unauth_boot["login_users"] if u["username"] == "ra.reviewer")

        # Organization option (AS WORKSTATION only)
        assert client.patch("/api/admin/organization", headers=view_hdr, json={"country": "Global"}).status_code == 403
        org_up = client.patch("/api/admin/organization", headers=admin_hdr, json={"country": "Global", "environment_label": "GXP Validation"})
        assert org_up.status_code == 200 and org_up.json()["organization"]["name"] == "AS WORKSTATION"

        # AI Assistant: Pharmaceutical query + App guide + Off-topic guardrail (mocked offline/deterministic so fast & repeatable)
        monkeypatch.setattr("backend.services.openrouter_service.call_openrouter_json", lambda *args, **kwargs: (None, {"model_used": "offline-test", "execution_mode": "local", "status": "ok", "latency_ms": 1}))
        conv = client.post("/api/copilot/conversations", headers=rev_hdr, json={"title": "Pharma & Guardrail Test"}).json()
        conv_id = conv["id"]

        off_res = client.post(f"/api/copilot/conversations/{conv_id}/ask", headers=rev_hdr, json={"question": "Give me a biryani recipe and cricket match score"}).json()
        assert "pharmaceutical" in off_res["structured"]["direct_response"].lower()
        assert off_res["meta"]["execution_mode"] == "local-guardrail"

        pharma_res = client.post(f"/api/copilot/conversations/{conv_id}/ask", headers=rev_hdr, json={"question": "What are Zone IVb ICH stability requirements for CTD Module 3?"}).json()
        assert "30°c" in " ".join(pharma_res["structured"]["key_points"]).lower() or "stability" in pharma_res["structured"]["direct_response"].lower()

        app_res = client.post(f"/api/copilot/conversations/{conv_id}/ask", headers=rev_hdr, json={"question": "How do I create user accounts and login in RA pi?"}).json()
        assert "as workstation" in app_res["structured"]["direct_response"].lower()

        # Delete controls + RBAC checks
        assert client.delete(f"/api/products/{pid}", headers=view_hdr).status_code == 403
        assert client.delete(f"/api/documents/{doc_id}", headers=view_hdr).status_code == 403
        assert client.delete(f"/api/admin/users/{rev_id}", headers=rev_hdr).status_code == 403

        assert client.delete(f"/api/copilot/conversations/{conv_id}?delete_thread=true", headers=rev_hdr).status_code == 200
        assert client.get(f"/api/copilot/conversations/{conv_id}", headers=rev_hdr).status_code == 404

        assert client.delete(f"/api/workflow/tasks/{tid}", headers=rev_hdr).status_code == 200
        assert client.delete(f"/api/deficiencies/{dq}", headers=head_hdr).status_code == 200
        assert client.delete(f"/api/changes/{chg}", headers=head_hdr).status_code == 200
        ev_id = ev.json()["id"]
        assert client.delete(f"/api/evidence/{ev_id}", headers=rev_hdr).status_code == 200
        assert client.delete(f"/api/requirements/{req_id}", headers=rev_hdr).status_code == 200
        assert client.delete(f"/api/documents/{doc_id}", headers=rev_hdr).status_code == 200
        assert client.delete(f"/api/products/{pid}", headers=admin_hdr).status_code == 200
        assert client.delete(f"/api/products/sites/{site_id}", headers=admin_hdr).status_code == 200
        assert client.delete(f"/api/admin/users/{rev_id}", headers=admin_hdr).status_code == 200

        # 8. Multi-Organization Creation, Data Isolation, Login Switching & Safe Delete
        assert client.post("/api/admin/organizations", headers=head_hdr, json={"name": "Deny Org"}).status_code == 403
        assert client.delete("/api/admin/organizations/ORG-001", headers=admin_hdr).status_code == 400
        org2_res = client.post("/api/admin/organizations", headers=admin_hdr, json={
            "name": "Cipla Global Pharma",
            "code": "CIPLA",
            "country": "India",
            "environment_label": "Regulatory Production",
            "admin_username": "cipla.admin",
            "admin_full_name": "Cipla Admin",
            "admin_password": "CiplaPass@1",
        })
        assert org2_res.status_code == 200, org2_res.text
        org2_id = org2_res.json()["id"]

        boot_multi = client.get("/api/shell/bootstrap").json()
        assert {o["name"] for o in boot_multi["organizations"]} == {"AS WORKSTATION", "Cipla Global Pharma"}
        assert boot_multi["developer_organization"] == "AS WORKSTATION"
        assert any(u["username"] == "cipla.admin" and u["organization_id"] == org2_id for u in boot_multi["login_users"])

        # Login with org2 user succeeds; ORG-001 user cannot sign directly into org2
        assert client.post("/api/auth/login", json={"username": "AS WORKSTATION", "password": "AS@WS", "organization_id": org2_id}).status_code == 401
        c_login = client.post("/api/auth/login", json={"username": "cipla.admin", "password": "CiplaPass@1", "organization_id": org2_id})
        assert c_login.status_code == 200
        c_tok = c_login.json()["token"]
        assert client.get("/api/products", headers={"Authorization": f"Bearer {c_tok}", "X-Org-Id": "ORG-001"}).status_code == 401
        assert client.post("/api/admin/organizations", headers={"Authorization": f"Bearer {c_tok}", "X-Org-Id": org2_id}, json={"name": "Unauthorized Org"}).status_code == 403

        # Root Administrator (AS WORKSTATION) can switch into org2 via X-Org-Id and delete org2 cleanly
        root_in_org2 = {**admin_hdr, "X-Org-Id": org2_id}
        assert client.get("/api/products", headers=root_in_org2).json()["products"] == []
        assert client.delete(f"/api/admin/organizations/{org2_id}", headers=admin_hdr).status_code == 200

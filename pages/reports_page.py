"""
AuditSphere – Assessment Report Center (Phase 6).

Provides an enterprise reporting workspace for generating publication-grade
A4 PDF audit documentation, verifying SHA-256 cryptographic hashes,
managing report version histories, evaluating assessment readiness,
and downloading formula-safe CSV audit data exports.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional
import streamlit as st
import pandas as pd

from services.assessment_service import get_assessment
from services.report_service import (
    CONFIDENTIALITY_LEVELS,
    REPORT_STATUSES,
    REPORT_TYPES,
    archive_report,
    create_assessment_snapshot,
    finalize_report,
    get_app_settings,
    get_assessment_reports,
    get_report_pdf_bytes,
    get_single_report,
    save_report_artifact,
    validate_report_readiness,
    verify_report_integrity,
    export_controls_to_csv,
    export_findings_to_csv,
    export_evidence_to_csv,
)
from services.report_generator import generate_pdf_report
from services.control_service import get_assessment_controls
from services.gap_engine import get_assessment_findings
from services.risk_service import get_assessment_risks
from services.risk_engine import export_risks_to_csv, sanitize_csv_cell
from services.remediation_service import get_assessment_remediations
from services.remediation_engine import export_remediations_to_csv
from services.evidence_manager import get_assessment_evidence


def render_reports_page() -> None:
    """Render the main Assessment Reports module."""
    asm_id = st.session_state.get("active_assessment_id")
    if not asm_id:
        st.info("Please select or create an active assessment workspace from the sidebar to access the Report Center.")
        return

    asm = get_assessment(asm_id)
    if not asm:
        st.error(f"Assessment ID {asm_id} could not be resolved.")
        return

    # Header
    st.markdown(
        f"""
        <div style="margin-bottom: 1.25rem;">
            <h1 style="font-size: 1.85rem; font-weight: 700; color: #751C35; margin-bottom: 0.2rem;">
                📑 Executive Dashboard & Report Center
            </h1>
            <div style="font-size: 0.95rem; color: #4B5563;">
                Generate publication-grade ISO/IEC 27001:2022 assessment reports, verify cryptographic artifact integrity, and export audit datasets for <strong>{asm.get('title')}</strong> ({asm.get('organization')}).
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Readiness Evaluation Callout
    readiness = validate_report_readiness(asm_id, report_type="Complete Assessment Report")
    with st.expander("🔍 Assessment Readiness & Audit Limitations Diagnostic", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Draft Report Readiness")
            if readiness["can_generate_draft"]:
                st.success(" Ready to generate Draft audit reports.")
            else:
                for err in readiness["blocking_errors"]:
                    st.error(f"• {err}")

            st.markdown("#### Formal Finalization Requirements")
            if readiness["can_generate_final"]:
                st.success(" Assessment meets criteria for formal 'Final' report publication.")
            else:
                for req in readiness["finalization_requirements"]:
                    st.warning(f"• {req}")

        with c2:
            st.markdown("#### Automated Audit Limitations")
            for lim in readiness["report_limitations"]:
                st.info(f"• {lim}")

            if readiness["informational_warnings"]:
                st.markdown("#### Advisory Warnings")
                for w in readiness["informational_warnings"]:
                    st.caption(f"• {w}")

    # Tabs
    tab1, tab2, tab3 = st.tabs([
        "📄 Generate New Report",
        "🗄️ Report History & Integrity",
        "📊 CSV & Data Exports"
    ])

    settings = get_app_settings()

    # =========================================================================
    # TAB 1: GENERATE NEW REPORT
    # =========================================================================
    with tab1:
        st.markdown("### Generate Audit Documentation")
        col_type, col_stat = st.columns([2, 1])

        with col_type:
            sel_report_type = st.selectbox(
                "Report Type",
                REPORT_TYPES,
                index=REPORT_TYPES.index("Complete Assessment Report") if "Complete Assessment Report" in REPORT_TYPES else 0,
                help="Select the scope and structure of the PDF document to compile."
            )

        with col_stat:
            sel_status = st.selectbox(
                "Publication Status",
                ["Draft", "Final"],
                index=0,
                help="'Draft' reports contain watermarks and limitation disclosures. 'Final' represents an issued baseline."
            )

        # Pre-fill intelligent title
        default_title = f"{asm.get('organization', 'Organization')} – {sel_report_type}"

        c_title, c_ver = st.columns([3, 1])
        with c_title:
            rep_title = st.text_input("Report Title", value=default_title)
        with c_ver:
            rep_version = st.text_input("Version", value="1.0", help="e.g. 1.0, 1.1, 2.0")

        c_prep, c_conf = st.columns(2)
        with c_prep:
            rep_prep = st.text_input(
                "Prepared By",
                value=asm.get("lead_assessor") or settings.get("default_preparer", "Lead Assessor")
            )
        with c_conf:
            default_conf = settings.get("default_confidentiality", "Confidential")
            conf_idx = CONFIDENTIALITY_LEVELS.index(default_conf) if default_conf in CONFIDENTIALITY_LEVELS else 0
            rep_conf = st.selectbox(
                "Confidentiality Classification",
                CONFIDENTIALITY_LEVELS,
                index=conf_idx,
            )

        # Optional section toggles for Complete Assessment Report
        ALL_SECTIONS = [
            "Executive Summary",
            "Control Assessments",
            "Audit Findings",
            "Risk Register",
            "Remediation Tracker",
            "Evidence Index",
            "Working Papers",
        ]
        selected_sections = None
        if sel_report_type == "Complete Assessment Report":
            selected_sections = st.multiselect(
                "Included Report Sections",
                options=ALL_SECTIONS,
                default=ALL_SECTIONS,
                help="Select optional sections to include. Audit Limitations & Disclaimers are always appended.",
            )

        # Limitation disclosure override
        default_lims = "\n".join([f"• {l}" for l in readiness["report_limitations"]])
        rep_lims = st.text_area(
            "Report Limitations & Audit Disclosures",
            value=default_lims,
            height=100,
            help="Documented constraints, unassessed controls, or operational boundaries incorporated into the report."
        )

        confirm_final = True
        if sel_status == "Final" and not readiness["can_generate_final"]:
            st.warning(
                "Assessment contains unassessed controls, open non-conformities, or incomplete testing. "
                "Finalizing this report requires explicit assessor acknowledgment that incomplete items are disclosed."
            )
            confirm_final = st.checkbox(
                "I confirm that all assessment limitations and incomplete items are accurately disclosed in this report.",
                value=False
            )

        st.markdown("<br/>", unsafe_allow_html=True)
        if st.button("🚀 Compile & Generate PDF Report", type="primary"):
            if not readiness["can_generate_draft"]:
                st.error("Cannot generate report: blocking errors detected.")
            elif sel_status == "Final" and not confirm_final:
                st.error("Please confirm the disclosure checkbox before generating a Final report.")
            elif sel_report_type == "Complete Assessment Report" and not selected_sections:
                st.error("Please select at least one section to include in the report.")
            else:
                with st.spinner("Capturing assessment snapshot and compiling ReportLab Platypus PDF..."):
                    try:
                        # 1. Capture snapshot
                        snapshot = create_assessment_snapshot(asm_id)

                        # 2. Render PDF bytes (applying configured accent color & sections)
                        pdf_bytes = generate_pdf_report(
                            snapshot=snapshot,
                            report_type=sel_report_type,
                            report_title=rep_title,
                            report_version=rep_version,
                            report_status=sel_status,
                            prepared_by=rep_prep,
                            confidentiality=rep_conf,
                            included_sections=selected_sections,
                            accent_color=settings.get("default_accent_color"),
                        )

                        # 3. Save to storage & database
                        new_rep = save_report_artifact(
                            assessment_id=asm_id,
                            report_type=sel_report_type,
                            report_title=rep_title,
                            pdf_bytes=pdf_bytes,
                            snapshot=snapshot,
                            prepared_by=rep_prep,
                            confidentiality=rep_conf,
                            report_status=sel_status,
                            report_version=rep_version,
                            included_sections=selected_sections,
                            report_limitations=rep_lims,
                        )

                        dl_fname = f"{new_rep['report_identifier']}_{sel_report_type.replace(' ', '_')}_v{rep_version}.pdf"
                        st.session_state["last_generated_report"] = {
                            "assessment_id": asm_id,
                            "report_identifier": new_rep["report_identifier"],
                            "report_version": new_rep["report_version"],
                            "sha256_hash": new_rep["sha256_hash"],
                            "pdf_bytes": pdf_bytes,
                            "pdf_filename": dl_fname,
                            "snapshot_json": json.dumps(snapshot, indent=2),
                            "snapshot_filename": f"{new_rep['report_identifier']}_snapshot.json",
                        }
                    except Exception as e:
                        st.error(f"Report generation failed: {e}")

        # Persist download buttons across reruns via session_state
        last_rep = st.session_state.get("last_generated_report")
        if last_rep and last_rep.get("assessment_id") == asm_id:
            st.success(
                f"Report ready: **{last_rep['report_identifier']}** (v{last_rep['report_version']}) "
                f"– Size: {len(last_rep['pdf_bytes']):,} bytes | SHA-256: `{last_rep['sha256_hash'][:16]}...`"
            )
            col_dl1, col_dl2 = st.columns(2)
            with col_dl1:
                st.download_button(
                    label="📥 Download Generated PDF Report",
                    data=last_rep["pdf_bytes"],
                    file_name=last_rep["pdf_filename"],
                    mime="application/pdf",
                    type="primary",
                    key="dl_last_pdf",
                )
            with col_dl2:
                st.download_button(
                    label="💾 Export Assessment Snapshot (JSON)",
                    data=last_rep["snapshot_json"],
                    file_name=last_rep["snapshot_filename"],
                    mime="application/json",
                    key="dl_last_snapshot",
                )

    # =========================================================================
    # TAB 2: REPORT HISTORY & INTEGRITY VERIFICATION
    # =========================================================================
    with tab2:
        st.markdown("### Generated Report History & Archive")

        c_f1, c_f2, c_f3 = st.columns([2, 1, 1])
        with c_f1:
            h_type_filter = st.selectbox("Filter by Report Type", ["All"] + REPORT_TYPES, key="h_type_filter")
        with c_f2:
            h_stat_filter = st.selectbox("Filter by Status", ["All", "Draft", "Final"], key="h_stat_filter")
        with c_f3:
            show_archived = st.checkbox("Include Archived", value=False, key="h_show_archived")

        reports = get_assessment_reports(
            assessment_id=asm_id,
            report_type=h_type_filter if h_type_filter != "All" else None,
            status_filter=h_stat_filter if h_stat_filter != "All" else None,
            include_archived=show_archived,
        )

        if not reports:
            st.info("No report artifacts found matching the selected filter criteria.")
        else:
            # Summary Table
            df_reps = pd.DataFrame([
                {
                    "ID": r["id"],
                    "Ref": r["report_identifier"],
                    "Report Title": r["report_title"],
                    "Type": r["report_type"],
                    "Version": f"v{r['report_version']}",
                    "Status": r["report_status"],
                    "Classification": r["confidentiality_classification"],
                    "Generated": r["generation_timestamp"][:16].replace("T", " "),
                    "Size": f"{r['file_size'] / 1024:.1f} KB",
                }
                for r in reports
            ])
            st.dataframe(df_reps, width="stretch", hide_index=True)

            st.markdown("#### Report Actions & Verification")
            rep_options = {f"#{r['id']} - {r['report_identifier']}: {r['report_title']} (v{r['report_version']} {r['report_status']})": r["id"] for r in reports}
            sel_rep_key = st.selectbox("Select Report to Inspect / Action", list(rep_options.keys()))
            selected_rep_id = rep_options[sel_rep_key]
            sel_rep = get_single_report(selected_rep_id)

            if sel_rep:
                with st.expander(f"Report Metadata: {sel_rep['report_identifier']}", expanded=True):
                    col_m1, col_m2 = st.columns(2)
                    with col_m1:
                        st.markdown(f"**Title:** {sel_rep['report_title']}")
                        st.markdown(f"**Type:** {sel_rep['report_type']}")
                        st.markdown(f"**Version:** v{sel_rep['report_version']} ({sel_rep['report_status']})")
                        st.markdown(f"**Classification:** {sel_rep['confidentiality_classification']}")
                        st.markdown(f"**Prepared By:** {sel_rep['prepared_by']}")
                    with col_m2:
                        st.markdown(f"**Snapshot Date:** {sel_rep['snapshot_timestamp']}")
                        st.markdown(f"**Generated At:** {sel_rep['generation_timestamp']}")
                        st.markdown(f"**File Size:** {sel_rep['file_size']:,} bytes")
                        st.markdown(f"**SHA-256 Digest:** `{sel_rep['sha256_hash']}`")

                    # Download Original PDF
                    try:
                        pdf_data, dl_name = get_report_pdf_bytes(selected_rep_id)
                        col_btn1, col_btn2, col_btn3, col_btn4 = st.columns(4)
                        with col_btn1:
                            st.download_button(
                                label="📥 Download PDF",
                                data=pdf_data,
                                file_name=dl_name,
                                mime="application/pdf",
                                key=f"dl_hist_{selected_rep_id}"
                            )
                        with col_btn2:
                            if st.button("🛡️ Verify Hash", key=f"verify_{selected_rep_id}"):
                                v_res = verify_report_integrity(selected_rep_id)
                                if v_res["is_valid"]:
                                    st.success(f"Verified: {v_res['message']}")
                                else:
                                    st.error(f"Mismatch: {v_res['message']}")
                        with col_btn3:
                            if sel_rep["report_status"] == "Draft":
                                if st.button(" Mark Final", key=f"final_{selected_rep_id}"):
                                    finalize_report(selected_rep_id, actor=sel_rep["prepared_by"])
                                    st.success("Report transitioned to Final.")
                                    st.rerun()
                        with col_btn4:
                            if not sel_rep.get("is_archived"):
                                if st.button("📦 Archive", key=f"archive_{selected_rep_id}"):
                                    archive_report(selected_rep_id, actor=sel_rep["prepared_by"])
                                    st.info("Report archived.")
                                    st.rerun()
                            else:
                                st.caption("Archived")

                    except Exception as e:
                        st.error(f"Error accessing report storage artifact: {e}")

    # =========================================================================
    # TAB 3: CSV & DATA EXPORTS
    # =========================================================================
    with tab3:
        st.markdown("### Export Assessment Datasets (CSV)")
        st.markdown(
            "Download sanitized tabular datasets formatted with formula injection protection (CWE-1236) "
            "for spreadsheet auditing, external SIEM intake, or board presentations."
        )

        col_e1, col_e2 = st.columns(2)

        with col_e1:
            st.markdown("#### 1. Security Control Assessments")
            ctrls = get_assessment_controls(asm_id)
            ctrl_csv = export_controls_to_csv(ctrls)
            st.download_button(
                label=f"📥 Download Controls CSV ({len(ctrls)} records)",
                data=ctrl_csv,
                file_name=f"{asm.get('organization', 'Audit')}_Controls_Assessment.csv",
                mime="text/csv",
                key="dl_ctrl_csv"
            )

            st.markdown("#### 2. Audit Findings Register")
            findings = get_assessment_findings(asm_id)
            fnd_csv = export_findings_to_csv(findings)
            st.download_button(
                label=f"📥 Download Findings CSV ({len(findings)} records)",
                data=fnd_csv,
                file_name=f"{asm.get('organization', 'Audit')}_Findings_Register.csv",
                mime="text/csv",
                key="dl_fnd_csv"
            )

            st.markdown("#### 3. Audit Evidence Index")
            evidence = get_assessment_evidence(asm_id)
            ev_csv = export_evidence_to_csv(evidence)
            st.download_button(
                label=f"📥 Download Evidence CSV ({len(evidence)} records)",
                data=ev_csv,
                file_name=f"{asm.get('organization', 'Audit')}_Evidence_Catalogue.csv",
                mime="text/csv",
                key="dl_ev_csv"
            )

        with col_e2:
            st.markdown("#### 4. Qualitative Risk Register")
            risks = get_assessment_risks(asm_id)
            risk_csv = export_risks_to_csv(risks)
            st.download_button(
                label=f"📥 Download Risk Register CSV ({len(risks)} records)",
                data=risk_csv,
                file_name=f"{asm.get('organization', 'Audit')}_Risk_Register.csv",
                mime="text/csv",
                key="dl_risk_csv"
            )

            st.markdown("#### 5. Remediation & Corrective Actions")
            from services.remediation_service import (
                get_remediation_controls,
                get_remediation_findings,
                get_remediation_risks,
                get_remediation_verifications,
            )
            rems = get_assessment_remediations(asm_id)
            f_map = {
                r["id"]: ", ".join(x.get("finding_identifier", "") for x in get_remediation_findings(r["id"]) if x.get("finding_identifier"))
                for r in rems
            }
            r_map = {
                r["id"]: ", ".join(x.get("risk_identifier", "") for x in get_remediation_risks(r["id"]) if x.get("risk_identifier"))
                for r in rems
            }
            c_map = {
                r["id"]: ", ".join(x.get("control_identifier", "") for x in get_remediation_controls(r["id"]) if x.get("control_identifier"))
                for r in rems
            }
            v_map = {}
            for r in rems:
                v_list = get_remediation_verifications(r["id"])
                v_map[r["id"]] = v_list[0].get("verification_result", "") if v_list else ""
            rem_csv = export_remediations_to_csv(
                rems,
                findings_map=f_map,
                risks_map=r_map,
                controls_map=c_map,
                verifications_map=v_map,
            )
            st.download_button(
                label=f"📥 Download Remediation CSV ({len(rems)} records)",
                data=rem_csv,
                file_name=f"{asm.get('organization', 'Audit')}_Remediation_Tracker.csv",
                mime="text/csv",
                key="dl_rem_csv"
            )

            st.markdown("#### 6. Complete Assessment Snapshot (JSON)")
            if st.button("Compile Full Snapshot JSON", key="btn_gen_json"):
                full_sn = create_assessment_snapshot(asm_id)
                st.session_state["last_snapshot_export"] = {
                    "assessment_id": asm_id,
                    "data": json.dumps(full_sn, indent=2),
                    "file_name": f"{asm.get('organization', 'Audit')}_Complete_Snapshot.json",
                }
            last_sn = st.session_state.get("last_snapshot_export")
            if last_sn and last_sn.get("assessment_id") == asm_id:
                st.download_button(
                    label="📥 Download Full Snapshot JSON",
                    data=last_sn["data"],
                    file_name=last_sn["file_name"],
                    mime="application/json",
                    key="dl_full_sn_json"
                )

"""
AuditSphere – Application & Reporting Settings (Phase 6).

Provides an enterprise configuration interface for:
- Default report preparer identity and confidentiality level
- Report styling accents and assessment timezone
- Local report storage diagnostics and artifact counts
- System architecture telemetry and environment metadata
- Educational simulation disclaimer and statutory notices
"""

from __future__ import annotations

import os
from pathlib import Path
import streamlit as st

from database import REPORT_STORAGE_DIR, EVIDENCE_STORAGE_DIR
from services.report_service import get_app_settings, update_app_settings, CONFIDENTIALITY_LEVELS


def render_settings_page() -> None:
    """Render the application configuration and settings workspace."""
    st.markdown(
        """
        <div style="margin-bottom: 1.25rem;">
            <h1 style="font-size: 1.85rem; font-weight: 700; color: #751C35; margin-bottom: 0.2rem;">
                ⚙️ System & Reporting Configuration
            </h1>
            <div style="font-size: 0.95rem; color: #4B5563;">
                Configure global reporting defaults, manage storage parameters, and inspect application architecture telemetry.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    settings = get_app_settings()

    # Form
    with st.form("settings_form"):
        st.markdown("### Reporting Defaults")
        c1, c2 = st.columns(2)

        with c1:
            prep_name = st.text_input(
                "Default Report Preparer",
                value=settings.get("default_preparer", "Lead Assessor"),
                help="Default name populated on generated PDF cover pages and signatory blocks."
            )
            timezone_options = [
                "UTC",
                "America/New_York",
                "America/Chicago",
                "America/Los_Angeles",
                "Europe/London",
                "Europe/Paris",
                "Asia/Kolkata",
                "Asia/Tokyo",
                "Australia/Sydney",
            ]
            current_tz = settings.get("default_timezone", "UTC")
            tz_index = timezone_options.index(current_tz) if current_tz in timezone_options else 0
            timezone_val = st.selectbox(
                "Assessment Local Timezone",
                timezone_options,
                index=tz_index,
                help="Timezone context utilized for audit timestamp displays."
            )

        with c2:
            conf_val = st.selectbox(
                "Default Confidentiality Classification",
                CONFIDENTIALITY_LEVELS,
                index=CONFIDENTIALITY_LEVELS.index(settings.get("default_confidentiality", "Confidential")) if settings.get("default_confidentiality") in CONFIDENTIALITY_LEVELS else 0,
                help="Default confidentiality marking applied to running headers and cover pages."
            )
            accent_col = st.color_picker(
                "Default Report Accent Color",
                value=settings.get("default_accent_color", "#751C35"),
                help="Primary theme accent color utilized for PDF headings and cover borders."
            )

        st.markdown("<hr style='margin: 1.25rem 0;' />", unsafe_allow_html=True)

        # Storage Diagnostics
        st.markdown("### Storage & Artifact Diagnostics")
        col_s1, col_s2 = st.columns(2)

        # Count stored reports
        report_files = list(REPORT_STORAGE_DIR.glob("**/*.pdf")) if REPORT_STORAGE_DIR.exists() else []
        report_disk_bytes = sum(f.stat().st_size for f in report_files if f.is_file())
        evidence_files = list(EVIDENCE_STORAGE_DIR.glob("**/*")) if EVIDENCE_STORAGE_DIR.exists() else []
        evidence_files = [f for f in evidence_files if f.is_file()]
        evidence_disk_bytes = sum(f.stat().st_size for f in evidence_files)

        with col_s1:
            st.markdown("**Report Storage Location:** `storage/reports`")
            st.markdown(f"**Stored PDF Reports:** `{len(report_files)}` files ({report_disk_bytes / 1024:.1f} KB)")

        with col_s2:
            st.markdown("**Evidence Storage Location:** `storage/evidence`")
            st.markdown(f"**Stored Evidence Files:** `{len(evidence_files)}` files ({evidence_disk_bytes / 1024:.1f} KB)")

        st.markdown("<hr style='margin: 1.25rem 0;' />", unsafe_allow_html=True)

        # System Architecture Telemetry
        st.markdown("### System Architecture Telemetry")
        c_t1, c_t2, c_t3 = st.columns(3)
        with c_t1:
            st.markdown("**Application Version:**<br/>`AuditSphere v0.6.0 (Phase 6)`", unsafe_allow_html=True)
            st.markdown("**Assessment Framework:**<br/>`ISO/IEC 27001:2022`", unsafe_allow_html=True)
        with c_t2:
            st.markdown("**Relational Database:**<br/>`SQLite 3 (WAL / Foreign Keys ON)`", unsafe_allow_html=True)
            st.markdown("**PDF Rendering Engine:**<br/>`ReportLab Platypus 5.1.1`", unsafe_allow_html=True)
        with c_t3:
            st.markdown("**Visual Framework:**<br/>`Streamlit & Plotly Express`", unsafe_allow_html=True)
            st.markdown("**CSV Sanitization:**<br/>`CWE-1236 Defense Enabled`", unsafe_allow_html=True)

        st.markdown("<br/>", unsafe_allow_html=True)
        submitted = st.form_submit_button("💾 Save Settings", type="primary")

        if submitted:
            new_settings = {
                "default_preparer": prep_name.strip(),
                "default_confidentiality": conf_val,
                "default_accent_color": accent_col,
                "default_timezone": timezone_val,
            }
            update_app_settings(new_settings)
            st.success("Application and reporting settings successfully updated.")
            st.rerun()

    # Prominent Educational Notice
    st.markdown("<br/>", unsafe_allow_html=True)
    st.markdown(
        """
        <div style="background-color: #FEF2F2; border: 1px solid #FCA5A5; border-radius: 8px; padding: 1rem 1.25rem;">
            <div style="font-weight: 700; color: #991B1B; font-size: 0.95rem; margin-bottom: 0.35rem;">
                🛡️ Educational Simulation & Non-Accreditation Notice
            </div>
            <div style="color: #7F1D1D; font-size: 0.85rem; line-height: 1.45;">
                AuditSphere is a portfolio-grade Governance, Risk and Compliance simulation application.
                It is engineered for academic research, education, and software portfolio demonstration.
                Conducting an assessment within this platform does <strong>not</strong> constitute an accredited certification audit,
                legal compliance verification, or official ISO/IEC 27001 conformity certification.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

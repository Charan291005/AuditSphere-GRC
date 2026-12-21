"""
Demonstration Report Generator for AuditSphere Phase 6.
Compiles and archives a formal Complete Assessment Report for FinCore Technologies (Assessment #2).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.report_service import (
    create_assessment_snapshot,
    save_report_artifact,
    verify_report_integrity,
    get_assessment_reports,
)
from services.report_generator import generate_pdf_report


def main() -> None:
    aid = 2
    print(f"Creating point-in-time assessment snapshot for Assessment #{aid}...")
    snapshot = create_assessment_snapshot(aid)

    print("Compiling Complete Assessment Report PDF via ReportLab Platypus...")
    pdf_bytes = generate_pdf_report(
        snapshot=snapshot,
        report_type="Complete Assessment Report",
        report_title="FinCore Technologies – Comprehensive ISO/IEC 27001:2022 Audit Report",
        report_version="1.0",
        report_status="Draft",
        prepared_by="Eleanor Vance, Lead Information Security Assessor",
        confidentiality="Confidential",
    )
    print(f"PDF generated successfully ({len(pdf_bytes):,} bytes).")

    print("Persisting report artifact and SHA-256 metadata...")
    rep = save_report_artifact(
        assessment_id=aid,
        report_type="Complete Assessment Report",
        report_title="FinCore Technologies – Comprehensive ISO/IEC 27001:2022 Audit Report",
        pdf_bytes=pdf_bytes,
        snapshot=snapshot,
        prepared_by="Eleanor Vance",
        confidentiality="Confidential",
        report_status="Draft",
        report_version="1.0",
        included_sections=[
            "Executive Summary",
            "Assessment Scope & Organizational Context",
            "ISO/IEC 27001:2022 Control Assessment",
            "Audit Findings & Non-Conformities",
            "3-Tier Risk Register & Heatmaps",
            "Corrective Action & Remediation Plan",
            "Evidence Inventory & Traceability Index",
            "Audit Methodology & Educational Limitations",
        ],
        report_limitations="Educational simulation platform. Not an accredited certification audit.",
    )

    report_id = rep["id"]
    report_ident = rep["report_identifier"]
    storage_path = rep["storage_path"]
    sha256 = rep["sha256_hash"]

    print(f"Report saved: {report_ident} (ID: {report_id})")
    print(f"Storage path: {storage_path}")
    print(f"SHA-256: {sha256}")

    print("Verifying cryptographic file integrity...")
    verification = verify_report_integrity(report_id)
    print(f"Integrity status: {verification['status']} (Valid: {verification['is_valid']})")


if __name__ == "__main__":
    main()

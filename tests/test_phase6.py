"""
AuditSphere – Phase 6 Automated Test Suite
Testing Executive Dashboard, Report Readiness Validation, Point-in-Time Snapshot Engine,
ReportLab PDF Compilation (all 7 report types), Cryptographic SHA-256 Integrity Verification,
Path Traversal Defense, Report Archival, Application Settings, and Formula-Safe CSV Exports.
"""

from __future__ import annotations

import io
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import pytest

import database
from database import REPORT_STORAGE_DIR
from services.assessment_service import archive_assessment, create_assessment
from services.control_service import (
    create_fincore_demo_assessment,
    get_assessment_controls,
    update_control_assessment,
)
from services.dashboard_service import get_dashboard_summary
from services.evidence_manager import upload_evidence
from services.gap_engine import create_finding, get_assessment_findings
from services.remediation_engine import export_remediations_to_csv, sanitize_csv_cell
from services.remediation_service import create_remediation, get_assessment_remediations
from services.report_generator import generate_pdf_report
from services.report_service import (
    CONFIDENTIALITY_LEVELS,
    REPORT_STATUSES,
    REPORT_TYPES,
    archive_report,
    create_assessment_snapshot,
    export_controls_to_csv,
    export_evidence_to_csv,
    export_findings_to_csv,
    finalize_report,
    generate_next_report_reference,
    get_app_settings,
    get_assessment_reports,
    get_report_pdf_bytes,
    get_safe_report_path,
    get_single_report,
    save_report_artifact,
    update_app_settings,
    validate_report_readiness,
    verify_report_integrity,
)
from services.risk_engine import export_risks_to_csv
from services.risk_service import create_risk, get_assessment_risks


@pytest.fixture
def temp_db():
    """Create an isolated, temporary SQLite database with all Phase 1-6 tables, triggers, and migrations."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    database.init_db(path)
    yield path
    try:
        os.remove(path)
    except OSError:
        pass


@pytest.fixture
def temp_storage():
    """Create a temporary storage root for isolated report file writing."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield Path(tmp_dir)


@pytest.fixture
def sample_assessment(temp_db):
    """Create an active test assessment."""
    res = create_assessment(
        title="Apex Financial Payment Core Assessment",
        organization="Apex Pay International",
        industry="Financial Services",
        standard="ISO/IEC 27001:2022",
        scope="Cloud payment processing core and customer data environment",
        lead_assessor="Lead Auditor Alex Rivera",
        assessment_date="2026-06-01",
        db_path=temp_db,
    )
    return res["id"] if isinstance(res, dict) else res


# =========================================================================
# 1. Application Settings & Diagnostics
# =========================================================================

def test_settings_persistence_and_defaults(temp_db):
    """Test retrieving seeded default settings and updating configuration keys."""
    settings = get_app_settings(db_path=temp_db)
    assert settings.get("default_preparer") == "Lead Assessor"
    assert settings.get("default_confidentiality") == "Confidential"
    assert settings.get("default_accent_color") == "#751C35"
    assert settings.get("default_timezone") == "UTC"

    # Update settings
    updated = update_app_settings(
        {
            "default_preparer": "Senior Security Consultant",
            "default_confidentiality": "Restricted",
            "default_accent_color": "#800020",
            "default_timezone": "Europe/London",
        },
        db_path=temp_db,
    )
    assert updated.get("default_preparer") == "Senior Security Consultant"
    assert updated.get("default_confidentiality") == "Restricted"
    assert updated.get("default_accent_color") == "#800020"
    assert updated.get("default_timezone") == "Europe/London"

    # Verify persistence in clean query
    fresh = get_app_settings(db_path=temp_db)
    assert fresh["default_preparer"] == "Senior Security Consultant"


# =========================================================================
# 2. Path Traversal & Sequential Reference Defense
# =========================================================================

def test_safe_report_path_defense(temp_storage):
    """Test that path resolution strictly rejects path traversal attempts."""
    # Valid relative filename
    safe_path = get_safe_report_path(
        assessment_id=42, storage_identifier="report_2026.pdf", base_dir=temp_storage
    )
    assert safe_path.name == "report_2026.pdf"
    assert safe_path.parent.name == "42"
    assert str(temp_storage.resolve()) in str(safe_path.resolve())

    # Traversal attempts
    with pytest.raises(ValueError, match="Path traversal characters not permitted"):
        get_safe_report_path(42, "../secret.pdf", base_dir=temp_storage)

    with pytest.raises(ValueError, match="Path traversal characters not permitted"):
        get_safe_report_path(42, "subdir/../../boot.ini", base_dir=temp_storage)

    with pytest.raises(ValueError, match="Path traversal characters not permitted"):
        get_safe_report_path(42, "/absolute/path/file.pdf", base_dir=temp_storage)

    with pytest.raises(ValueError, match="Path traversal characters not permitted"):
        get_safe_report_path(42, "C:\\Windows\\System32\\calc.exe", base_dir=temp_storage)


def test_sequential_report_identifier_generation(temp_db, sample_assessment):
    """Test sequential report identifier generation (RPT-001, RPT-002, etc.)."""
    ref1 = generate_next_report_reference(sample_assessment, db_path=temp_db)
    assert ref1 == "RPT-001"


# =========================================================================
# 3. Report Readiness Evaluation
# =========================================================================

def test_report_readiness_evaluation(temp_db, sample_assessment):
    """Test readiness evaluation rules and classification of audit limitations."""
    readiness = validate_report_readiness(sample_assessment, db_path=temp_db)

    assert isinstance(readiness, dict)
    assert "can_generate_draft" in readiness
    assert "can_generate_final" in readiness
    assert "blocking_errors" in readiness
    assert "finalization_requirements" in readiness
    assert "report_limitations" in readiness
    assert "informational_warnings" in readiness

    # Initially, draft is ready (title & org exist)
    assert readiness["can_generate_draft"] is True
    # Finalization has requirements because controls are unassessed
    assert readiness["can_generate_final"] is False
    assert any("not assessed" in r.lower() for r in readiness["finalization_requirements"])


# =========================================================================
# 4. Point-in-Time Snapshot Engine
# =========================================================================

def test_assessment_snapshot_creation_completeness(temp_db, sample_assessment):
    """Test point-in-time snapshot captures complete transactional state across modules."""
    snapshot = create_assessment_snapshot(sample_assessment, db_path=temp_db)

    assert isinstance(snapshot, dict)
    assert snapshot["assessment_id"] == sample_assessment
    assert "assessment" in snapshot
    assert "controls" in snapshot
    assert "control_metrics" in snapshot
    assert "findings" in snapshot
    assert "risks" in snapshot
    assert "heatmaps" in snapshot
    assert "remediations" in snapshot
    assert "management_attention" in snapshot

    # Verify all 3 risk tiers exist in heatmaps
    assert "inherent" in snapshot["heatmaps"]
    assert "residual" in snapshot["heatmaps"]
    assert "target" in snapshot["heatmaps"]


# =========================================================================
# 5. Report Artifact Persistence & Integrity Verification
# =========================================================================

def test_save_report_artifact_and_db_persistence(temp_db, sample_assessment, temp_storage):
    """Test creating a report record, persisting PDF bytes, and retrieving metadata."""
    pdf_content = b"%PDF-1.4 Mock PDF Content with cryptographic integrity for AuditSphere testing."
    snapshot = create_assessment_snapshot(sample_assessment, db_path=temp_db)

    res = save_report_artifact(
        assessment_id=sample_assessment,
        report_type="Executive Summary Report",
        report_title="Executive Summary 2026",
        pdf_bytes=pdf_content,
        snapshot=snapshot,
        prepared_by="Lead Auditor Alex",
        confidentiality="Confidential",
        report_status="Draft",
        report_version="1.0",
        included_sections=["Executive Summary", "Key Findings", "Risk Overview"],
        report_limitations="Simulation tool disclaimer.",
        storage_dir=temp_storage,
        db_path=temp_db,
    )

    report_id = res["id"] if isinstance(res, dict) else res
    assert report_id > 0

    # Retrieve single report
    rep = get_single_report(report_id, db_path=temp_db)
    assert rep is not None
    assert rep["report_identifier"] == "RPT-001"
    assert rep["report_type"] == "Executive Summary Report"
    assert rep["report_status"] == "Draft"
    assert rep["file_size"] == len(pdf_content)
    assert rep["sha256_hash"] is not None

    # Retrieve assessment reports list
    reports = get_assessment_reports(sample_assessment, db_path=temp_db)
    assert len(reports) == 1
    assert reports[0]["id"] == report_id

    # Retrieve raw PDF bytes
    read_bytes, filename = get_report_pdf_bytes(report_id, storage_dir=temp_storage, db_path=temp_db)
    assert read_bytes == pdf_content
    assert filename.endswith(".pdf")


def test_report_integrity_verification_sha256(temp_db, sample_assessment, temp_storage):
    """Test verifying cryptographic SHA-256 integrity: VALID, CORRUPTED, and MISSING."""
    pdf_content = b"%PDF-1.4 Authentic Report Content"
    snapshot = create_assessment_snapshot(sample_assessment, db_path=temp_db)

    res = save_report_artifact(
        assessment_id=sample_assessment,
        report_type="ISMS Gap Assessment Report",
        report_title="Gap Assessment 2026",
        pdf_bytes=pdf_content,
        snapshot=snapshot,
        prepared_by="Auditor",
        confidentiality="Internal",
        storage_dir=temp_storage,
        db_path=temp_db,
    )
    report_id = res["id"] if isinstance(res, dict) else res

    # 1. Authentic file -> VALID
    chk = verify_report_integrity(report_id, storage_dir=temp_storage, db_path=temp_db)
    assert chk["status"] == "VALID"
    assert chk["is_valid"] is True
    assert chk["expected_hash"] == chk["calculated_hash"]

    # 2. Tampered file -> CORRUPTED
    rep = get_single_report(report_id, db_path=temp_db)
    target_path = get_safe_report_path(sample_assessment, rep["storage_path"], base_dir=temp_storage)
    target_path.write_bytes(b"%PDF-1.4 Tampered Content")

    tampered_chk = verify_report_integrity(report_id, storage_dir=temp_storage, db_path=temp_db)
    assert tampered_chk["status"] == "CORRUPTED"
    assert tampered_chk["is_valid"] is False

    # 3. Deleted file -> MISSING
    target_path.unlink()
    missing_chk = verify_report_integrity(report_id, storage_dir=temp_storage, db_path=temp_db)
    assert missing_chk["status"] == "MISSING"
    assert missing_chk["is_valid"] is False


def test_report_finalization_and_archival(temp_db, sample_assessment, temp_storage):
    """Test report status transitions: Draft -> Final, and is_archived toggle."""
    pdf_content = b"%PDF-1.4 Finalizable report"
    snapshot = create_assessment_snapshot(sample_assessment, db_path=temp_db)

    res = save_report_artifact(
        assessment_id=sample_assessment,
        report_type="Audit Findings Report",
        report_title="Findings 2026",
        pdf_bytes=pdf_content,
        snapshot=snapshot,
        prepared_by="Lead Assessor",
        confidentiality="Restricted",
        report_status="Draft",
        report_version="1.0",
        storage_dir=temp_storage,
        db_path=temp_db,
    )
    report_id = res["id"] if isinstance(res, dict) else res

    rep = get_single_report(report_id, db_path=temp_db)
    assert rep["report_status"] == "Draft"

    # Finalize
    finalize_report(report_id, actor="Lead Auditor", db_path=temp_db)
    rep_final = get_single_report(report_id, db_path=temp_db)
    assert rep_final["report_status"] == "Final"

    # Archive
    archive_report(report_id, actor="Admin", db_path=temp_db)
    rep_archived = get_single_report(report_id, db_path=temp_db)
    assert rep_archived["is_archived"] == 1

    # Filtered listing
    active_reports = get_assessment_reports(sample_assessment, include_archived=False, db_path=temp_db)
    assert len(active_reports) == 0

    all_reports = get_assessment_reports(sample_assessment, include_archived=True, db_path=temp_db)
    assert len(all_reports) == 1


def test_cross_assessment_report_predecessor_trigger(temp_db, temp_storage):
    """Test database trigger preventing predecessor reports from a different assessment."""
    # Create two assessments
    a1 = create_assessment(
        title="Assessment One",
        organization="Org One",
        industry="Finance",
        scope="Cloud Core",
        lead_assessor="Lead Auditor",
        assessment_date="2026-01-01",
        db_path=temp_db,
    )["id"]
    a2 = create_assessment(
        title="Assessment Two",
        organization="Org Two",
        industry="Healthcare",
        scope="Health Data",
        lead_assessor="Lead Auditor",
        assessment_date="2026-01-01",
        db_path=temp_db,
    )["id"]

    # Save a report for a1
    res1 = save_report_artifact(
        assessment_id=a1,
        report_type="Executive Summary Report",
        report_title="A1 Report",
        pdf_bytes=b"%PDF-1.4 A1",
        snapshot={"assessment_id": a1},
        prepared_by="Lead",
        confidentiality="Internal",
        storage_dir=temp_storage,
        db_path=temp_db,
    )
    r1 = res1["id"] if isinstance(res1, dict) else res1

    # Attempt to save report for a2 with predecessor r1 from a1 -> trigger should reject
    with pytest.raises(sqlite3.IntegrityError, match="Cross-assessment violation"):
        with database.db_session(temp_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO reports (
                    report_identifier, assessment_id, report_type, report_title,
                    report_version, predecessor_report_id, report_status, prepared_by,
                    confidentiality_classification, snapshot_timestamp, generation_timestamp,
                    snapshot_data, storage_path, file_size, sha256_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "RPT-A2-001", a2, "Executive Summary Report", "A2 Report",
                    "2.0", r1, "Draft", "Lead", "Internal",
                    database.get_utc_now_iso(), database.get_utc_now_iso(),
                    "{}", "dummy.pdf", 10, "dummyhash"
                ),
            )


# =========================================================================
# 6. ReportLab PDF Compilation Engine (All 7 Report Types)
# =========================================================================

@pytest.mark.parametrize("report_type", REPORT_TYPES)
def test_pdf_report_compilation_all_seven_types(temp_db, sample_assessment, report_type):
    """Test generating valid A4 PDF byte stream for each of the 7 supported report types."""
    snapshot = create_assessment_snapshot(sample_assessment, db_path=temp_db)

    pdf_bytes = generate_pdf_report(
        snapshot=snapshot,
        report_type=report_type,
        report_title=f"Test {report_type}",
        report_version="1.0",
        prepared_by="Lead Auditor Alex",
        confidentiality="Confidential",
    )

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000
    # PDF magic number header
    assert pdf_bytes.startswith(b"%PDF-")


def test_pdf_report_with_empty_or_minimal_assessment(temp_db, sample_assessment):
    """Test PDF generation handles edge case of empty or zero-data assessment gracefully."""
    snapshot = create_assessment_snapshot(sample_assessment, db_path=temp_db)
    # Clear out findings, risks, and remediations
    snapshot["findings"] = []
    snapshot["risks"] = []
    snapshot["remediations"] = []

    pdf_bytes = generate_pdf_report(
        snapshot=snapshot,
        report_type="Complete Assessment Report",
        report_title="Minimal Complete Report",
        report_version="0.1",
        prepared_by="Auditor",
        confidentiality="Internal",
    )

    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000


# =========================================================================
# 7. Formula-Safe CSV Export Routines (CWE-1236 Defense)
# =========================================================================

def test_csv_export_routines_and_formula_defense():
    """Test CSV generation across modules with formula injection characters neutralized."""
    # Data containing formula injection attack vectors
    controls = [
        {
            "control_identifier": "=cmd|' /C calc'!A0",
            "clause": "5.1",
            "control_title": "@SUM(1+1)",
            "category": "Organizational",
            "status": "Partially Implemented",
            "control_owner": "+Admin",
            "assessment_observation": "-Observations starting with minus",
            "testing_notes": "Normal notes",
            "evidence_notes": "None",
            "recommendation": "Fix",
            "assessed_by": "Alex",
            "assessed_at": "2026-05-01",
        }
    ]

    findings = [
        {
            "finding_identifier": "=DDE(\"cmd\";\"/C calc\";\"__DdeLink__\")",
            "severity": "High",
            "finding_type": "Major Non-Conformity",
            "title": "+Attack Title",
            "criteria": "ISO 27001",
            "condition": "-Condition",
            "cause": "@Cause",
            "effect": "None",
            "recommendation": "Fix",
            "status": "Draft",
            "responsible_department": "IT",
            "supporting_evidence_references": "EVD-001",
        }
    ]

    evidence = [
        {
            "evidence_identifier": "=1+1",
            "title": "@Secret Document",
            "file_name": "+payload.csv",
            "evidence_type": "Policy",
            "source_department": "Sec",
            "collection_date": "2026-05-01",
            "review_status": "Reviewed - Adequate",
            "integrity_status": "Verified",
            "sha256_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        }
    ]

    risks = [
        {
            "risk_identifier": "=HYPERLINK(\"http://evil.com\")",
            "risk_title": "+Risk Title",
            "risk_description": "-Description",
            "risk_category": "Compliance",
            "risk_source": "@Internal",
            "threat": "Threat",
            "vulnerability": "Vuln",
            "existing_controls": "None",
            "inherent_likelihood": 4,
            "inherent_impact": 4,
            "inherent_score": 16,
            "inherent_severity": "High",
            "current_residual_score": 8,
            "current_residual_severity": "Medium",
            "target_residual_score": 4,
            "target_residual_severity": "Low",
            "risk_response_strategy": "Mitigate",
            "risk_owner": "CISO",
            "risk_status": "Assessed",
        }
    ]

    remediations = [
        {
            "remediation_identifier": "=cmd|' /C calc'!A0",
            "action_title": "+Action Title",
            "action_type": "Corrective",
            "root_cause_summary": "@Root Cause",
            "priority": "High",
            "responsible_owner": "-Owner",
            "status": "In Progress",
            "target_completion_date": "2026-12-31",
            "completion_percentage": 50,
        }
    ]

    # Test CSV outputs
    c_csv = export_controls_to_csv(controls)
    f_csv = export_findings_to_csv(findings)
    e_csv = export_evidence_to_csv(evidence)
    r_csv = export_risks_to_csv(risks)
    rem_csv = export_remediations_to_csv(remediations)

    for csv_str in [c_csv, f_csv, e_csv, r_csv, rem_csv]:
        assert isinstance(csv_str, str)
        # Verify formula characters are escaped with leading single quote
        lines = csv_str.splitlines()
        assert len(lines) >= 2  # Header + data line
        data_line = lines[1]
        assert "='cmd" in data_line or "'+Attack" in data_line or "'@Secret" in data_line or "'+Risk" in data_line or "'+Action" in data_line or "'=" in data_line


# =========================================================================
# 8. Executive Dashboard Summary Enrichment
# =========================================================================

def test_executive_dashboard_summary_enrichment(temp_db, sample_assessment):
    """Test dashboard summary includes Phase 6 executive enrichments: attention items, 3-tier risk comparison, deadlines."""
    summary = get_dashboard_summary(sample_assessment, db_path=temp_db)

    assert "management_attention" in summary
    assert "risk_comparison" in summary
    assert "upcoming_deadlines" in summary

    # Verify risk comparison structure
    rc = summary["risk_comparison"]
    assert "inherent" in rc
    assert "current_residual" in rc
    assert "target_residual" in rc

    # Verify attention items structure
    att = summary["management_attention"]
    assert "critical_residual_risks" in att
    assert "high_residual_risks" in att
    assert "open_critical_or_high_findings" in att
    assert "overdue_remediations" in att


# =========================================================================
# 9. Demonstration Assessment Complete Compilation (FinCore)
# =========================================================================

def test_fincore_demo_phase6_report_compilation(temp_db, temp_storage):
    """Test generating a Complete Assessment Report for the comprehensive FinCore demonstration dataset."""
    res_fincore = create_fincore_demo_assessment(temp_db)
    aid = res_fincore["assessment"]["id"] if isinstance(res_fincore, dict) else res_fincore
    snapshot = create_assessment_snapshot(aid, db_path=temp_db)

    assert "FinCore" in snapshot["assessment"]["organization"]
    assert len(snapshot["findings"]) >= 1
    assert len(snapshot["risks"]) >= 4
    assert len(snapshot["remediations"]) >= 3

    # Compile Complete Assessment Report PDF
    pdf_bytes = generate_pdf_report(
        snapshot=snapshot,
        report_type="Complete Assessment Report",
        report_title="FinCore Technologies - Comprehensive ISO 27001 Audit Report",
        report_version="1.0",
        prepared_by="Lead Assessor Eleanor Vance, CISA",
        confidentiality="Confidential",
    )

    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000  # Multi-page comprehensive report

    # Save to storage
    res_art = save_report_artifact(
        assessment_id=aid,
        report_type="Complete Assessment Report",
        report_title="FinCore Technologies Comprehensive Assessment Report",
        pdf_bytes=pdf_bytes,
        snapshot=snapshot,
        prepared_by="Eleanor Vance",
        confidentiality="Confidential",
        report_status="Draft",
        report_version="1.0",
        included_sections=[
            "Executive Summary",
            "Control Readiness Overview",
            "Audit Findings Register",
            "3-Tier Risk Register",
            "Corrective Action Plan",
            "Evidence Inventory",
            "Audit Methodology & Limitations",
        ],
        report_limitations="Educational simulated assessment.",
        storage_dir=temp_storage,
        db_path=temp_db,
    )

    rid = res_art["id"] if isinstance(res_art, dict) else res_art
    assert rid > 0

    # Verify cryptographic integrity
    ver = verify_report_integrity(rid, storage_dir=temp_storage, db_path=temp_db)
    assert ver["status"] == "VALID"
    assert ver["is_valid"] is True

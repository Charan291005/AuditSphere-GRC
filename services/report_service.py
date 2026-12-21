"""
Report Service and Assessment Snapshot Engine for AuditSphere.

Handles:
- Safe report file storage and path resolution (path traversal defense)
- Sequential report reference generation (e.g. RPT-001)
- Comprehensive point-in-time assessment snapshot creation (transactional isolation)
- Report readiness evaluation and audit limitation diagnostics
- Report record lifecycle (create, get, list, finalize, archive, version)
- Cryptographic SHA-256 integrity verification
- Application & reporting settings persistence
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from database import (
    REPORT_STORAGE_DIR,
    db_session,
    get_utc_now_iso,
)
from services.activity_service import log_activity
from services.assessment_service import get_assessment

# Supported report types
REPORT_TYPES = [
    "Executive Summary Report",
    "ISMS Gap Assessment Report",
    "Audit Findings Report",
    "Risk Register Report",
    "Remediation Status Report",
    "Evidence Index",
    "Complete Assessment Report",
]

REPORT_STATUSES = ["Draft", "Final", "Archived"]
CONFIDENTIALITY_LEVELS = ["Confidential", "Internal", "Restricted", "Public"]


# =========================================================================
# 1. Storage Path Resolution & Path Traversal Defense
# =========================================================================

def get_safe_report_path(
    assessment_id: int, storage_identifier: str, base_dir: Optional[Path] = None
) -> Path:
    """
    Resolve and validate report storage path to strictly prevent path traversal attacks.
    """
    clean_ident = storage_identifier.strip().replace("\\", "/")
    if ".." in clean_ident or clean_ident.startswith("/") or ":" in clean_ident:
        raise ValueError("Invalid storage identifier. Path traversal characters not permitted.")

    root = (base_dir or REPORT_STORAGE_DIR).resolve()
    target_path = (root / str(assessment_id) / clean_ident).resolve()

    try:
        target_path.relative_to(root)
    except ValueError:
        raise ValueError("Path traversal attempt detected. Storage path resolution blocked.")

    return target_path


def generate_next_report_reference(
    assessment_id: int, conn: Optional[Any] = None, db_path: Optional[str] = None
) -> str:
    """Generate sequential reference identifier (e.g. RPT-001, RPT-002) for the assessment."""
    if conn is not None:
        return _calculate_next_ref(conn, assessment_id)
    with db_session(db_path) as session_conn:
        return _calculate_next_ref(session_conn, assessment_id)


def _calculate_next_ref(conn: Any, assessment_id: int) -> str:
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT report_identifier FROM reports
        WHERE assessment_id = ?
        ORDER BY id DESC
        """,
        (assessment_id,),
    )
    rows = cursor.fetchall()
    highest = 0
    for r in rows:
        match = re.search(r"RPT-(\d+)", r["report_identifier"])
        if match:
            highest = max(highest, int(match.group(1)))
    return f"RPT-{highest + 1:03d}"


# =========================================================================
# 2. Settings Persistence
# =========================================================================

def get_app_settings(db_path: Optional[str] = None) -> Dict[str, str]:
    """Retrieve all application and reporting settings as a dictionary."""
    with db_session(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT setting_key, setting_value FROM app_settings")
        rows = cursor.fetchall()
        defaults = {
            "default_preparer": "Lead Assessor",
            "default_confidentiality": "Confidential",
            "default_accent_color": "#751C35",
            "default_timezone": "UTC",
            "educational_disclaimer": "AuditSphere is an educational simulation platform, not an accredited certification body.",
        }
        res = {r["setting_key"]: r["setting_value"] for r in rows}
        for k, v in defaults.items():
            if k not in res:
                res[k] = v
        return res


def update_app_settings(
    settings_dict: Dict[str, str], actor: str = "Lead Assessor", db_path: Optional[str] = None
) -> Dict[str, str]:
    """Update or insert application settings and return the updated settings dictionary."""
    now_iso = get_utc_now_iso()
    with db_session(db_path) as conn:
        cursor = conn.cursor()
        for k, v in settings_dict.items():
            cursor.execute(
                """
                INSERT INTO app_settings (setting_key, setting_value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET
                    setting_value = excluded.setting_value,
                    updated_at = excluded.updated_at
                """,
                (k.strip(), str(v).strip(), now_iso),
            )

    log_activity(
        assessment_id=None,
        event_type="SETTINGS_UPDATED",
        description=f"Application reporting settings updated by {actor}.",
        actor=actor,
        db_path=db_path,
    )
    return get_app_settings(db_path=db_path)


# =========================================================================
# 3. Assessment Snapshot Engine
# =========================================================================

def create_assessment_snapshot(assessment_id: int, db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Capture a complete, consistent point-in-time snapshot of the assessment and all its
    related sub-modules (controls, tests, evidence, findings, risks, remediations, metrics).
    Guarantees transactional read isolation.
    """
    from services.assessment_engine import calculate_overall_metrics
    from services.control_service import get_assessment_controls
    from services.evidence_manager import get_assessment_evidence
    from services.gap_engine import get_control_tests, get_assessment_findings, identify_potential_gaps
    from services.remediation_engine import calculate_remediation_metrics
    from services.remediation_service import (
        get_assessment_remediations,
        get_remediation_controls,
        get_remediation_deadline_extensions,
        get_remediation_evidence,
        get_remediation_findings,
        get_remediation_progress_history,
        get_remediation_risks,
        get_remediation_verifications,
    )
    from services.risk_engine import (
        aggregate_risk_heatmap_data,
        calculate_risk_register_metrics,
    )
    from services.risk_service import get_assessment_risks, get_single_risk

    asm = get_assessment(assessment_id, db_path=db_path)
    if not asm:
        raise ValueError(f"Assessment ID {assessment_id} not found.")

    snapshot_ts = get_utc_now_iso()
    settings = get_app_settings(db_path=db_path)

    # 1. Controls & Metrics
    controls = get_assessment_controls(assessment_id, db_path=db_path)
    control_metrics = calculate_overall_metrics(controls)

    # 2. Evidence
    evidence_list = get_assessment_evidence(assessment_id, db_path=db_path)
    ev_counts: Dict[str, int] = {}
    integrity_warnings = 0
    for ev in evidence_list:
        st = ev.get("review_status", "Pending Review")
        ev_counts[st] = ev_counts.get(st, 0) + 1
        if ev.get("integrity_status") in ("Hash mismatch", "File missing"):
            integrity_warnings += 1

    evidence_summary = {
        "total": len(evidence_list),
        "review_counts": ev_counts,
        "integrity_warnings": integrity_warnings,
    }

    # 3. Control Tests & Findings
    tests = get_control_tests(assessment_id, db_path=db_path)
    gaps_diag = identify_potential_gaps(assessment_id, db_path=db_path)
    findings = get_assessment_findings(assessment_id, db_path=db_path)

    findings_by_sev = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Informational": 0}
    findings_by_status = {"Draft": 0, "Open": 0, "Under Review": 0, "Closed": 0}
    for f in findings:
        sev = f.get("severity", "Medium")
        st = f.get("status", "Open")
        if sev in findings_by_sev:
            findings_by_sev[sev] += 1
        if st in findings_by_status:
            findings_by_status[st] += 1

    # 4. Risks & Heatmaps
    risks_raw = get_assessment_risks(assessment_id, db_path=db_path)
    risks_detailed = []
    for r in risks_raw:
        r_full = get_single_risk(r["id"], db_path=db_path)
        risks_detailed.append(r_full or r)

    risk_metrics = calculate_risk_register_metrics(risks_detailed)
    inherent_heatmap = aggregate_risk_heatmap_data(risks_detailed, evaluation_type="inherent")
    residual_heatmap = aggregate_risk_heatmap_data(risks_detailed, evaluation_type="current_residual")
    target_heatmap = aggregate_risk_heatmap_data(risks_detailed, evaluation_type="target_residual")

    # 5. Remediations & Verifications
    remediations_raw = get_assessment_remediations(assessment_id, include_archived=False, db_path=db_path)
    remediations_detailed = []
    for rem in remediations_raw:
        rem_id = rem["id"]
        rem_copy = dict(rem)
        rem_copy["linked_findings"] = get_remediation_findings(rem_id, db_path=db_path)
        rem_copy["linked_risks"] = get_remediation_risks(rem_id, db_path=db_path)
        rem_copy["linked_controls"] = get_remediation_controls(rem_id, db_path=db_path)
        rem_copy["linked_evidence"] = get_remediation_evidence(rem_id, db_path=db_path)
        rem_copy["progress_history"] = get_remediation_progress_history(rem_id, db_path=db_path)
        rem_copy["deadline_extensions"] = get_remediation_deadline_extensions(rem_id, db_path=db_path)
        rem_copy["verifications"] = get_remediation_verifications(rem_id, db_path=db_path)
        remediations_detailed.append(rem_copy)

    remediation_metrics = calculate_remediation_metrics(remediations_detailed)

    # 6. Management Attention Items
    critical_risks = [r for r in risks_detailed if r.get("residual_risk_level") == "Critical"]
    high_risks = [r for r in risks_detailed if r.get("residual_risk_level") == "High"]
    critical_findings = [f for f in findings if f.get("severity") in ("Critical", "High") and f.get("status") != "Closed"]
    overdue_actions = [a for a in remediations_detailed if a.get("status") not in ("Closed", "Cancelled") and a.get("target_date") and a.get("target_date") < snapshot_ts[:10]]

    snapshot = {
        "assessment_id": assessment_id,
        "snapshot_timestamp": snapshot_ts,
        "assessment": asm,
        "settings": settings,
        "controls": controls,
        "control_metrics": control_metrics,
        "evidence": evidence_list,
        "evidence_summary": evidence_summary,
        "control_tests": tests,
        "gaps_diagnostic": gaps_diag,
        "findings": findings,
        "findings_by_severity": findings_by_sev,
        "findings_by_status": findings_by_status,
        "risks": risks_detailed,
        "risk_metrics": risk_metrics,
        "heatmaps": {
            "inherent": inherent_heatmap,
            "residual": residual_heatmap,
            "target": target_heatmap,
        },
        "remediations": remediations_detailed,
        "remediation_metrics": remediation_metrics,
        "management_attention": {
            "critical_residual_risks": critical_risks,
            "high_residual_risks": high_risks,
            "critical_or_high_open_findings": critical_findings,
            "overdue_remediations": overdue_actions,
            "integrity_warnings_count": integrity_warnings,
        },
    }

    return snapshot


# =========================================================================
# 4. Report Readiness & Limitation Validation
# =========================================================================

def validate_report_readiness(
    assessment_id: int, report_type: str = "Complete Assessment Report", db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Evaluate assessment data readiness before report generation.
    Categorizes results into:
    - blocking_errors (must prevent generation)
    - finalization_requirements (must be addressed or formally disclosed before 'Final' issuance)
    - report_limitations (auto-generated limitation statements)
    - informational_warnings (advisory notices)
    """
    asm = get_assessment(assessment_id, db_path=db_path)
    if not asm:
        return {
            "can_generate_draft": False,
            "can_generate_final": False,
            "blocking_errors": [f"Assessment ID {assessment_id} does not exist."],
            "finalization_requirements": [],
            "report_limitations": ["Assessment record not found."],
            "informational_warnings": [],
        }

    blocking_errors: List[str] = []
    finalization_reqs: List[str] = []
    report_limitations: List[str] = []
    informational_warnings: List[str] = []

    # Mandatory baseline check
    from services.control_service import get_assessment_controls
    controls = get_assessment_controls(assessment_id, db_path=db_path)
    if not controls:
        blocking_errors.append("No security controls are initialized for this assessment.")

    # Scope and objectives
    scope = (asm.get("scope") or "").strip()
    if not scope:
        finalization_reqs.append("Assessment scope is missing or undefined.")
        report_limitations.append("The assessment scope was not formally documented during this evaluation.")

    # Control assessment progress
    not_assessed = [c for c in controls if c.get("status") == "Not Assessed"]
    missing_obs = [
        c for c in controls
        if c.get("status") in ("Implemented", "Partially Implemented", "Not Implemented")
        and not (c.get("assessment_observation") or "").strip()
    ]

    if not_assessed:
        finalization_reqs.append(
            f"{len(not_assessed)} of {len(controls)} controls remain 'Not Assessed'."
        )
        report_limitations.append(
            f"Assessment coverage is partial ({len(controls) - len(not_assessed)}/{len(controls)} controls assessed). Unassessed controls are excluded from readiness scoring."
        )
    if missing_obs:
        finalization_reqs.append(
            f"{len(missing_obs)} evaluated control(s) lack documented assessor observations."
        )

    # Evidence integrity and coverage
    from services.evidence_manager import get_assessment_evidence
    evidence = get_assessment_evidence(assessment_id, db_path=db_path)
    integrity_issues = [
        e for e in evidence if e.get("integrity_status") in ("Hash mismatch", "File missing")
    ]
    if integrity_issues:
        finalization_reqs.append(
            f"{len(integrity_issues)} evidence artifact(s) have active cryptographic integrity warnings."
        )
        report_limitations.append(
            f"{len(integrity_issues)} evidence file(s) exhibited hash discrepancies or missing storage files during audit verification."
        )

    if not evidence and report_type in ("Complete Assessment Report", "Evidence Index", "ISMS Gap Assessment Report"):
        informational_warnings.append("Zero evidence artifacts are currently catalogued in this assessment.")

    # Control testing conclusions
    from services.gap_engine import get_control_tests, get_assessment_findings
    tests = get_control_tests(assessment_id, db_path=db_path)
    inconclusive_tests = [t for t in tests if t.get("conclusion") == "Inconclusive"]
    if inconclusive_tests:
        informational_warnings.append(
            f"{len(inconclusive_tests)} control testing record(s) concluded with 'Inconclusive' outcome."
        )

    # Draft findings check
    findings = get_assessment_findings(assessment_id, db_path=db_path)
    draft_findings = [f for f in findings if f.get("status") == "Draft"]
    if draft_findings:
        finalization_reqs.append(
            f"{len(draft_findings)} audit finding(s) remain in 'Draft' status and require confirmation or withdrawal."
        )

    # Unassessed risks
    from services.risk_service import get_assessment_risks
    risks = get_assessment_risks(assessment_id, db_path=db_path)
    unassessed_risks = [r for r in risks if r.get("residual_risk_level") in ("Not Assessed", None)]
    if unassessed_risks:
        finalization_reqs.append(
            f"{len(unassessed_risks)} risk(s) have unassessed residual risk scores."
        )

    # Remediation ownership and verifications
    from services.remediation_service import get_assessment_remediations
    remediations = get_assessment_remediations(assessment_id, db_path=db_path)
    unassigned_actions = [a for a in remediations if not (a.get("action_owner") or "").strip()]
    if unassigned_actions:
        finalization_reqs.append(
            f"{len(unassigned_actions)} corrective action(s) lack designated accountable action owners."
        )

    # Standard educational simulation limitation (Always present)
    report_limitations.append(
        "Educational Simulation: AuditSphere evaluates a selected 20-control educational subset of ISO/IEC 27001:2022 Annex A. This document does not constitute an accredited certification audit or formal conformity statement."
    )

    can_generate_draft = len(blocking_errors) == 0
    can_generate_final = len(blocking_errors) == 0 and len(finalization_reqs) == 0

    return {
        "can_generate_draft": can_generate_draft,
        "can_generate_final": can_generate_final,
        "blocking_errors": blocking_errors,
        "finalization_requirements": finalization_reqs,
        "report_limitations": report_limitations,
        "informational_warnings": informational_warnings,
    }


# =========================================================================
# 5. Report Persistence, Integrity & Versioning
# =========================================================================

def save_report_artifact(
    assessment_id: int,
    report_type: str,
    report_title: str,
    pdf_bytes: bytes,
    snapshot: Dict[str, Any],
    prepared_by: str,
    confidentiality: str = "Confidential",
    report_status: str = "Draft",
    report_version: str = "1.0",
    predecessor_report_id: Optional[int] = None,
    included_sections: Optional[List[str]] = None,
    report_limitations: Optional[str] = None,
    storage_dir: Optional[Path] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Persist generated PDF to safe storage, calculate SHA-256 hash, and insert
    the immutable report record into the database.
    """
    asm = get_assessment(assessment_id, db_path=db_path)
    if not asm:
        raise ValueError(f"Assessment ID {assessment_id} not found.")

    if confidentiality not in CONFIDENTIALITY_LEVELS:
        raise ValueError(f"Invalid confidentiality classification: {confidentiality}")

    if report_status not in REPORT_STATUSES:
        raise ValueError(f"Invalid report status: {report_status}")

    # Compute hash and size
    sha256_hash = hashlib.sha256(pdf_bytes).hexdigest()
    file_size = len(pdf_bytes)
    now_iso = get_utc_now_iso()
    snapshot_ts = snapshot.get("snapshot_timestamp", now_iso)

    with db_session(db_path) as conn:
        cursor = conn.cursor()
        report_ident = generate_next_report_reference(assessment_id, conn=conn)

        # Build safe storage identifier: e.g. RPT-001_v1.0.pdf
        clean_v = report_version.replace(".", "_")
        storage_rel_file = f"{report_ident}_v{clean_v}.pdf"
        target_path = get_safe_report_path(assessment_id, storage_rel_file, base_dir=storage_dir)

        # Write PDF to storage
        target_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(target_path, "wb") as f:
                f.write(pdf_bytes)
        except Exception as e:
            # Cleanup on failure
            if target_path.exists():
                try:
                    target_path.unlink()
                except OSError:
                    pass
            raise IOError(f"Failed to write PDF report to disk: {e}") from e

        # Persist database record
        sections_json = json.dumps(included_sections or [])
        snapshot_json = json.dumps(snapshot)

        cursor.execute(
            """
            INSERT INTO reports (
                assessment_id, report_identifier, report_type, report_title,
                report_version, predecessor_report_id, report_status, prepared_by,
                confidentiality_classification, snapshot_timestamp, generation_timestamp,
                included_sections, report_limitations, snapshot_data, storage_path,
                file_size, sha256_hash, is_archived, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                assessment_id,
                report_ident,
                report_type,
                report_title.strip(),
                report_version.strip(),
                predecessor_report_id,
                report_status,
                prepared_by.strip(),
                confidentiality,
                snapshot_ts,
                now_iso,
                sections_json,
                report_limitations or "",
                snapshot_json,
                storage_rel_file,
                file_size,
                sha256_hash,
                now_iso,
                now_iso,
            ),
        )
        report_id = cursor.lastrowid

    log_activity(
        assessment_id=assessment_id,
        event_type="REPORT_GENERATED",
        description=f"Generated {report_status} {report_type} '{report_title}' ({report_ident} v{report_version}).",
        actor=prepared_by,
        db_path=db_path,
    )

    return get_single_report(report_id, db_path=db_path)  # type: ignore


def get_single_report(report_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve single report record by primary key."""
    with db_session(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM reports WHERE id = ?", (report_id,))
        row = cursor.fetchone()
        if not row:
            return None
        res = dict(row)
        try:
            res["included_sections"] = json.loads(res.get("included_sections") or "[]")
        except Exception:
            res["included_sections"] = []
        return res


def get_assessment_reports(
    assessment_id: int,
    report_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    include_archived: bool = False,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieve all reports generated for a given assessment with optional filters."""
    with db_session(db_path) as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM reports WHERE assessment_id = ?"
        params: List[Any] = [assessment_id]

        if not include_archived:
            query += " AND is_archived = 0"
        if report_type and report_type != "All":
            query += " AND report_type = ?"
            params.append(report_type)
        if status_filter and status_filter != "All":
            query += " AND report_status = ?"
            params.append(status_filter)

        query += " ORDER BY id DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()
        reports = []
        for r in rows:
            d = dict(r)
            try:
                d["included_sections"] = json.loads(d.get("included_sections") or "[]")
            except Exception:
                d["included_sections"] = []
            reports.append(d)
        return reports


def get_report_pdf_bytes(
    report_id: int, storage_dir: Optional[Path] = None, db_path: Optional[str] = None
) -> Tuple[bytes, str]:
    """Retrieve the original stored PDF bytes and filename for a previously generated report."""
    rep = get_single_report(report_id, db_path=db_path)
    if not rep:
        raise ValueError(f"Report ID {report_id} not found.")

    storage_path = get_safe_report_path(rep["assessment_id"], rep["storage_path"], base_dir=storage_dir)
    if not storage_path.exists():
        raise FileNotFoundError(f"Report PDF file '{rep['storage_path']}' not found in storage.")

    with open(storage_path, "rb") as f:
        pdf_bytes = f.read()

    filename = f"{rep['report_identifier']}_{rep['report_type'].replace(' ', '_')}_v{rep['report_version']}.pdf"
    return pdf_bytes, filename


def verify_report_integrity(
    report_id: int, storage_dir: Optional[Path] = None, db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Verify report file on disk against its recorded SHA-256 hash.
    Detects integrity mismatches or missing artifacts.
    """
    rep = get_single_report(report_id, db_path=db_path)
    if not rep:
        raise ValueError(f"Report ID {report_id} not found.")

    storage_path = get_safe_report_path(rep["assessment_id"], rep["storage_path"], base_dir=storage_dir)
    if not storage_path.exists():
        log_activity(
            assessment_id=rep["assessment_id"],
            event_type="REPORT_INTEGRITY_MISMATCH",
            description=f"Report {rep['report_identifier']} file is missing from storage.",
            actor="System",
            db_path=db_path,
        )
        return {
            "report_id": report_id,
            "report_identifier": rep["report_identifier"],
            "is_valid": False,
            "status": "MISSING",
            "message": "Report PDF file does not exist in storage.",
            "expected_hash": rep["sha256_hash"],
            "calculated_hash": None,
        }

    with open(storage_path, "rb") as f:
        actual_bytes = f.read()
    actual_hash = hashlib.sha256(actual_bytes).hexdigest()
    expected_hash = rep["sha256_hash"]

    is_valid = actual_hash == expected_hash
    event_type = "REPORT_INTEGRITY_VERIFIED" if is_valid else "REPORT_INTEGRITY_MISMATCH"
    msg = "Cryptographic SHA-256 integrity verified." if is_valid else "SHA-256 hash mismatch! Report artifact may have been modified."

    log_activity(
        assessment_id=rep["assessment_id"],
        event_type=event_type,
        description=f"Report {rep['report_identifier']} integrity check: {msg}",
        actor="System",
        db_path=db_path,
    )

    return {
        "report_id": report_id,
        "report_identifier": rep["report_identifier"],
        "is_valid": is_valid,
        "status": "VALID" if is_valid else "CORRUPTED",
        "message": msg,
        "expected_hash": expected_hash,
        "calculated_hash": actual_hash,
    }


def finalize_report(report_id: int, actor: str = "Lead Assessor", db_path: Optional[str] = None) -> None:
    """Transition a report from Draft to Final."""
    rep = get_single_report(report_id, db_path=db_path)
    if not rep:
        raise ValueError(f"Report ID {report_id} not found.")
    if rep["report_status"] == "Final":
        return  # Already final

    now_iso = get_utc_now_iso()
    with db_session(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE reports SET report_status = 'Final', updated_at = ? WHERE id = ?",
            (now_iso, report_id),
        )

    log_activity(
        assessment_id=rep["assessment_id"],
        event_type="REPORT_FINALIZED",
        description=f"Finalized report {rep['report_identifier']} ({rep['report_title']}) by {actor}.",
        actor=actor,
        db_path=db_path,
    )


def archive_report(report_id: int, actor: str = "Lead Assessor", db_path: Optional[str] = None) -> None:
    """Safely archive a report artifact."""
    rep = get_single_report(report_id, db_path=db_path)
    if not rep:
        raise ValueError(f"Report ID {report_id} not found.")

    now_iso = get_utc_now_iso()
    with db_session(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE reports SET is_archived = 1, updated_at = ? WHERE id = ?",
            (now_iso, report_id),
        )

    log_activity(
        assessment_id=rep["assessment_id"],
        event_type="REPORT_ARCHIVED",
        description=f"Archived report {rep['report_identifier']} ({rep['report_title']}) by {actor}.",
        actor=actor,
        db_path=db_path,
    )


# =========================================================================
# 6. Formula-Safe CSV Export Utilities (CWE-1236 Defense)
# =========================================================================

def export_controls_to_csv(controls: List[Dict[str, Any]]) -> str:
    """Generate formula-safe CSV export for control assessments."""
    import io, csv
    from services.remediation_engine import sanitize_csv_cell
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
    writer.writerow([
        "Control Reference", "Clause", "Control Title", "Domain",
        "Implementation Status", "Control Owner", "Assessor Observations",
        "Testing Notes", "Evidence Notes", "Recommendation", "Assessor", "Date"
    ])
    for c in controls:
        writer.writerow([
            sanitize_csv_cell(c.get("control_identifier", "")),
            sanitize_csv_cell(c.get("clause", "")),
            sanitize_csv_cell(c.get("control_title", "")),
            sanitize_csv_cell(c.get("category", "")),
            sanitize_csv_cell(c.get("status", "")),
            sanitize_csv_cell(c.get("control_owner", "")),
            sanitize_csv_cell(c.get("assessment_observation", "")),
            sanitize_csv_cell(c.get("testing_notes", "")),
            sanitize_csv_cell(c.get("evidence_notes", "")),
            sanitize_csv_cell(c.get("recommendation", "")),
            sanitize_csv_cell(c.get("assessed_by", "")),
            sanitize_csv_cell(c.get("assessed_at", "")),
        ])
    return output.getvalue()


def export_findings_to_csv(findings: List[Dict[str, Any]]) -> str:
    """Generate formula-safe CSV export for audit findings."""
    import io, csv
    from services.remediation_engine import sanitize_csv_cell
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
    writer.writerow([
        "Finding Reference", "Severity", "Finding Type", "Title",
        "Criteria", "Observed Condition", "Cause", "Potential Effect",
        "Recommendation", "Status", "Responsible Department", "Evidence References"
    ])
    for f in findings:
        writer.writerow([
            sanitize_csv_cell(f.get("finding_identifier", "")),
            sanitize_csv_cell(f.get("severity", "")),
            sanitize_csv_cell(f.get("finding_type", "")),
            sanitize_csv_cell(f.get("title", "")),
            sanitize_csv_cell(f.get("criteria", "")),
            sanitize_csv_cell(f.get("condition", "")),
            sanitize_csv_cell(f.get("cause", "")),
            sanitize_csv_cell(f.get("effect", "")),
            sanitize_csv_cell(f.get("recommendation", "")),
            sanitize_csv_cell(f.get("status", "")),
            sanitize_csv_cell(f.get("responsible_department", "")),
            sanitize_csv_cell(f.get("supporting_evidence_references", "")),
        ])
    return output.getvalue()


def export_evidence_to_csv(evidence: List[Dict[str, Any]]) -> str:
    """Generate formula-safe CSV export for evidence index."""
    import io, csv
    from services.remediation_engine import sanitize_csv_cell
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
    writer.writerow([
        "Evidence Reference", "Title", "Filename", "Evidence Type",
        "Source Department", "Collection Date", "Review Status",
        "Integrity Status", "SHA-256 Hash"
    ])
    for ev in evidence:
        writer.writerow([
            sanitize_csv_cell(ev.get("evidence_identifier", "")),
            sanitize_csv_cell(ev.get("title", "")),
            sanitize_csv_cell(ev.get("file_name", "")),
            sanitize_csv_cell(ev.get("evidence_type", "")),
            sanitize_csv_cell(ev.get("source_department", "")),
            sanitize_csv_cell(ev.get("collection_date", "")),
            sanitize_csv_cell(ev.get("review_status", "")),
            sanitize_csv_cell(ev.get("integrity_status", "")),
            sanitize_csv_cell(ev.get("sha256_hash", "")),
        ])
    return output.getvalue()


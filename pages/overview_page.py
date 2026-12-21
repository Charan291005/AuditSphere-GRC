"""
Overview Dashboard page view for AuditSphere.

Displays genuine metrics and visualizations derived strictly from SQLite database records.
Integrates live Phase 2 control assessment posture, coverage, weighted readiness scores,
and category breakdowns using Plotly. Does not display synthetic or fake percentages.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from services.dashboard_service import get_dashboard_summary
from services.control_service import create_fincore_demo_assessment
from services.report_service import get_app_settings
from ui_components import (
    render_kpi_card,
    render_status_badge,
    render_event_badge,
    render_empty_state,
    render_educational_disclaimer,
)

# Professional GRC accessible color palette
STATUS_COLORS = {
    "Implemented": "#15803D",
    "Partially Implemented": "#D97706",
    "Not Implemented": "#DC2626",
    "Not Assessed": "#9CA3AF",
    "Not Applicable": "#4B5563",
}


def render_overview_page():
    """Render the primary dashboard overview."""
    st.markdown("## Overview Dashboard")
    st.markdown(
        "<p style='color: #6B7280; font-size: 0.95rem; margin-top: -0.5rem;'>"
        "High-level ISMS assessment posture, active assessment workspace context, and recent lifecycle events."
        "</p>",
        unsafe_allow_html=True,
    )

    render_educational_disclaimer()

    active_id = st.session_state.get("active_assessment_id")
    summary = get_dashboard_summary(active_assessment_id=active_id)

    # Top KPI Metrics Row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        render_kpi_card(
            label="Total Assessments",
            value=summary["total_assessments"],
            description="All recorded assessments in database",
        )
    with col2:
        render_kpi_card(
            label="Active Assessments",
            value=summary["active_assessments"],
            description="Assessments currently in flight",
        )
    with col3:
        render_kpi_card(
            label="Archived Assessments",
            value=summary["archived_assessments"],
            description="Historical or retired assessment records",
        )
    with col4:
        active_title = (
            summary["active_assessment"]["title"]
            if summary["active_assessment"]
            else "None Selected"
        )
        if len(active_title) > 22:
            active_title = active_title[:20] + "..."
        render_kpi_card(
            label="Active Context",
            value=active_title,
            description="Currently selected workspace target",
        )

    # Active Assessment Details & Pipeline Status
    c_left, c_right = st.columns([3, 2])

    with c_left:
        st.markdown(
            '<div class="grc-card-title">Active Assessment Details</div>',
            unsafe_allow_html=True,
        )

        active = summary["active_assessment"]
        if active:
            st.markdown(
                f"""
                <div class="grc-card" style="margin-bottom: 0;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.75rem;">
                        <div>
                            <span style="font-size: 1.15rem; font-weight: 700; color: #1F2937;">{active['title']}</span>
                            <div style="font-size: 0.85rem; color: #6B7280;">{active['organization']} &bull; {active['industry']}</div>
                        </div>
                        <div>
                            {render_status_badge(active['status'])}
                        </div>
                    </div>
                    <div style="font-size: 0.825rem; color: #4B5563; margin-bottom: 0.5rem;">
                        <strong>Reference:</strong> #{active['id']} &nbsp;|&nbsp;
                        <strong>Framework:</strong> {active['standard']} &nbsp;|&nbsp;
                        <strong>Lead Assessor:</strong> {active['lead_assessor']} &nbsp;|&nbsp;
                        <strong>Assessment Date:</strong> {active['assessment_date']} &nbsp;|&nbsp;
                        <strong>Last Updated:</strong> {active.get('updated_at', 'N/A')[:19].replace('T', ' ')}
                    </div>
                    <div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid #E5E7EB;">
                        <div style="font-size: 0.8rem; font-weight: 600; color: #374151; margin-bottom: 0.25rem;">Defined Scope:</div>
                        <div style="font-size: 0.85rem; color: #4B5563; background-color: #F9FAFB; padding: 0.5rem 0.75rem; border-radius: 3px; border: 1px solid #F3F4F6;">
                            {active['scope']}
                        </div>
                    </div>
                    {f'''
                    <div style="margin-top: 0.5rem;">
                        <div style="font-size: 0.8rem; font-weight: 600; color: #374151; margin-bottom: 0.25rem;">Objectives:</div>
                        <div style="font-size: 0.85rem; color: #4B5563; background-color: #F9FAFB; padding: 0.5rem 0.75rem; border-radius: 3px; border: 1px solid #F3F4F6;">
                            {active['objectives']}
                        </div>
                    </div>
                    ''' if active.get('objectives') else ''}
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            render_empty_state(
                title="No Active Assessment Selected",
                message="Select an active assessment from the left sidebar or Assessment Management to load its contextual workspace.",
            )
            if st.button("Load FinCore Technologies Demo Assessment"):
                demo = create_fincore_demo_assessment()
                st.session_state["active_assessment_id"] = demo["assessment"]["id"]
                st.success("Loaded FinCore Technologies demonstration assessment.")
                st.rerun()

    with c_right:
        st.markdown(
            '<div class="grc-card-title">Assessment Pipeline Status</div>',
            unsafe_allow_html=True,
        )

        status_dist = summary["status_distribution"]
        all_statuses = ["Draft", "In Progress", "In Review", "Completed", "Archived"]

        st.markdown(
            """
            <div class="grc-card" style="margin-bottom: 0;">
            """,
            unsafe_allow_html=True,
        )

        for status_name in all_statuses:
            count = status_dist.get(status_name, 0)
            st.markdown(
                f"""
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.4rem 0; border-bottom: 1px solid #F3F4F6;">
                    <span style="font-size: 0.875rem; color: #374151;">{render_status_badge(status_name)}</span>
                    <span style="font-size: 0.95rem; font-weight: 700; color: #1F2937;">{count}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            """
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<hr/>", unsafe_allow_html=True)

    # EXECUTIVE MANAGEMENT ATTENTION ITEMS
    attention = summary.get("management_attention")
    if active and attention:
        crit_r = attention.get("critical_residual_risks", [])
        high_r = attention.get("high_residual_risks", [])
        crit_f = attention.get("open_critical_or_high_findings", [])
        overdue_rem = attention.get("overdue_remediations", [])
        integ_warn = attention.get("integrity_warnings_count", 0)
        overdue_rev = attention.get("overdue_reviews_count", 0)

        total_attention = len(crit_r) + len(high_r) + len(crit_f) + len(overdue_rem) + (1 if integ_warn > 0 else 0) + (1 if overdue_rev > 0 else 0)
        if total_attention > 0:
            st.markdown('<div class="grc-card-title">⚠️ Executive Management Attention Items</div>', unsafe_allow_html=True)
            att_cols = st.columns([1, 1])
            with att_cols[0]:
                if crit_r:
                    for r in crit_r:
                        st.error(f"**Critical Residual Risk:** #{r.get('risk_identifier')} – {r.get('title')} (Residual Score: {r.get('residual_risk_score')})")
                if high_r:
                    for r in high_r:
                        st.warning(f"**High Residual Risk:** #{r.get('risk_identifier')} – {r.get('title')} (Residual Score: {r.get('residual_risk_score')})")
                if crit_f:
                    for f in crit_f:
                        st.error(f"**Open {f.get('severity')} Finding:** #{f.get('finding_identifier')} – {f.get('title')}")
            with att_cols[1]:
                if overdue_rem:
                    for a in overdue_rem:
                        st.error(f"**Overdue Remediation:** #{a.get('remediation_identifier')} – {a.get('action_title')} (Target: {a.get('target_date')})")
                if overdue_rev > 0:
                    st.warning(f"**Overdue Risk Reviews:** {overdue_rev} risk scenario(s) have passed their scheduled review date.")
                if integ_warn > 0:
                    st.error(f"**Evidence Integrity Discrepancies:** {integ_warn} artifact(s) have hash mismatches or missing storage files.")
            st.markdown("<hr/>", unsafe_allow_html=True)

    # PHASE 2: CONTROL READINESS & COMPLIANCE TELEMETRY
    st.markdown(
        '<div class="grc-card-title">ISO/IEC 27001:2022 Control Implementation Posture (Selected 20 Controls)</div>',
        unsafe_allow_html=True,
    )

    ctrl_metrics = summary.get("control_metrics")
    if ctrl_metrics and active:
        # Control KPI row
        k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
        with k1:
            render_kpi_card(
                label="Selected Controls",
                value=f"{ctrl_metrics['total_controls']}",
                description="Annex A subset",
            )
        with k2:
            cov_str = (
                f"{ctrl_metrics['coverage_pct']:.1f}%"
                if ctrl_metrics["coverage_pct"] is not None
                else "N/A"
            )
            render_kpi_card(
                label="Coverage",
                value=cov_str,
                description=f"{ctrl_metrics['assessed_controls']} / {ctrl_metrics['applicable_controls']} assessed",
            )
        with k3:
            read_str = (
                f"{ctrl_metrics['weighted_readiness_pct']:.1f}%"
                if ctrl_metrics["weighted_readiness_pct"] is not None
                else "N/A"
            )
            render_kpi_card(
                label="Weighted Readiness",
                value=read_str,
                description="Assessed controls score",
            )
        with k4:
            render_kpi_card(
                label="Implemented",
                value=ctrl_metrics["status_counts"].get("Implemented", 0),
                description="Full conformity",
            )
        with k5:
            render_kpi_card(
                label="Potential Gaps",
                value=ctrl_metrics["potential_gaps"],
                description="Partial + Not Impl.",
            )
        with k6:
            render_kpi_card(
                label="Pending",
                value=ctrl_metrics["pending_controls"],
                description="Not assessed yet",
            )
        with k7:
            render_kpi_card(
                label="Not Applicable",
                value=ctrl_metrics["status_counts"].get("Not Applicable", 0),
                description="Out of scope",
            )

        # Plotly Visualizations Row
        st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
        g1, g2 = st.columns([1, 1])

        with g1:
            _render_status_donut_chart(ctrl_metrics["status_counts"])

        with g2:
            _render_category_progress_chart(ctrl_metrics["category_summary"])

        # Category Readiness Score Bar Chart
        st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
        _render_category_readiness_bar(ctrl_metrics["category_summary"])

    else:
        render_empty_state(
            title="No Control Evaluations Available",
            message="Select an active assessment to view control implementation posture, or navigate to ISO 27001 Control Assessment to evaluate controls.",
        )

    st.markdown("<hr/>", unsafe_allow_html=True)

    # PHASE 3: AUDIT EVIDENCE, TESTING & FINDINGS ASSURANCE
    ev_metrics = summary.get("evidence_metrics")
    fnd_metrics = summary.get("findings_metrics")
    tst_metrics = summary.get("test_metrics")

    if active and (ev_metrics or fnd_metrics or tst_metrics):
        st.markdown(
            '<div class="grc-card-title">Audit Evidence, Control Testing & Formal Findings</div>',
            unsafe_allow_html=True,
        )

        p3_col1, p3_col2, p3_col3, p3_col4, p3_col5 = st.columns(5)
        with p3_col1:
            tot_ev = ev_metrics["total_evidence"] if ev_metrics else 0
            acc_ev = ev_metrics["review_counts"].get("Accepted", 0) if ev_metrics else 0
            render_kpi_card(
                label="Evidence Records",
                value=f"{tot_ev}",
                description=f"{acc_ev} accepted by auditor",
            )
        with p3_col2:
            integ_errs = ev_metrics["integrity_issues"] if ev_metrics else 0
            render_kpi_card(
                label="Integrity Alerts",
                value=f"{integ_errs}",
                description="SHA-256 mismatch or missing" if integ_errs > 0 else "All local files intact",
            )
        with p3_col3:
            tot_tests = tst_metrics["total_tests"] if tst_metrics else 0
            pass_tests = tst_metrics["pass_count"] if tst_metrics else 0
            fail_tests = tst_metrics["fail_count"] if tst_metrics else 0
            render_kpi_card(
                label="Control Tests",
                value=f"{tot_tests}",
                description=f"{pass_tests} Pass &bull; {fail_tests} Fail",
            )
        with p3_col4:
            tot_fnd = fnd_metrics["total_findings"] if fnd_metrics else 0
            open_fnd = fnd_metrics["open_findings"] if fnd_metrics else 0
            render_kpi_card(
                label="Formal Findings",
                value=f"{tot_fnd}",
                description=f"{open_fnd} open / actionable",
            )
        with p3_col5:
            crit_high = (
                (fnd_metrics["severity_counts"].get("Critical", 0) + fnd_metrics["severity_counts"].get("High", 0))
                if fnd_metrics
                else 0
            )
            render_kpi_card(
                label="Critical & High",
                value=f"{crit_high}",
                description="Elevated risk non-conformities",
            )

        st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
        ef1, ef2 = st.columns([1, 1])

        with ef1:
            _render_findings_severity_chart(fnd_metrics["severity_counts"] if fnd_metrics else {})

        with ef2:
            _render_evidence_status_chart(ev_metrics["review_counts"] if ev_metrics else {})

        st.markdown("<hr/>", unsafe_allow_html=True)

    # PHASE 4: RISK MANAGEMENT & RESIDUAL EXPOSURE TELEMETRY
    rsk_metrics = summary.get("risk_metrics")
    if active and rsk_metrics and rsk_metrics["total_risks"] > 0:
        st.markdown(
            '<div class="grc-card-title">Information Security Risk Posture (Residual Exposure)</div>',
            unsafe_allow_html=True,
        )

        p4_c1, p4_c2, p4_c3, p4_c4, p4_c5, p4_c6 = st.columns(6)
        with p4_c1:
            render_kpi_card(
                label="Total Risks",
                value=f"{rsk_metrics['total_risks']}",
                description="Identified risk scenarios",
            )
        with p4_c2:
            render_kpi_card(
                label="Critical Residual",
                value=f"{rsk_metrics['critical_risks']}",
                description="Score 20-25 (Urgent)",
            )
        with p4_c3:
            render_kpi_card(
                label="High Residual",
                value=f"{rsk_metrics['high_risks']}",
                description="Score 12-19 (Elevated)",
            )
        with p4_c4:
            render_kpi_card(
                label="Medium / Low",
                value=f"{rsk_metrics['medium_risks'] + rsk_metrics['low_risks']}",
                description="Managed exposure",
            )
        with p4_c5:
            render_kpi_card(
                label="Accepted Risks",
                value=f"{rsk_metrics['accepted_risks']}",
                description="Approved decisions",
            )
        with p4_c6:
            render_kpi_card(
                label="Overdue Reviews",
                value=f"{rsk_metrics['overdue_reviews']}",
                description="Review date expired" if rsk_metrics['overdue_reviews'] > 0 else "All reviews current",
            )

        st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
        rf1, rf2 = st.columns([1, 1])

        with rf1:
            _render_risk_severity_bar(rsk_metrics)

        with rf2:
            _render_treatment_donut_chart(rsk_metrics["treatment_counts"])

        # Three-tier comparison bar chart & inline 5x5 residual heatmap
        if summary.get("risk_comparison"):
            st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
            rc_left, rc_right = st.columns([1, 1])
            with rc_left:
                _render_risk_comparison_bar(summary["risk_comparison"])
            with rc_right:
                _render_residual_heatmap(summary.get("residual_heatmap"))

        st.markdown("<hr/>", unsafe_allow_html=True)

    # PHASE 5: REMEDIATION & CORRECTIVE ACTION TELEMETRY
    rem_metrics = summary.get("remediation_metrics")
    if rem_metrics and active:
        st.markdown(
            '<div class="grc-card-title">Corrective Actions & Remediation Telemetry</div>',
            unsafe_allow_html=True,
        )

        p5_c1, p5_c2, p5_c3, p5_c4, p5_c5, p5_c6, p5_c7 = st.columns(7)
        with p5_c1:
            render_kpi_card(
                label="Total Actions",
                value=f"{rem_metrics['total_actions']}",
                description="Registered actions",
            )
        with p5_c2:
            render_kpi_card(
                label="Open",
                value=f"{rem_metrics['open']}",
                description="Awaiting start",
            )
        with p5_c3:
            render_kpi_card(
                label="In Progress",
                value=f"{rem_metrics['in_progress']}",
                description="Under treatment",
            )
        with p5_c4:
            render_kpi_card(
                label="Awaiting Verif",
                value=f"{rem_metrics['awaiting_verification']}",
                description="Completed 100%",
            )
        with p5_c5:
            render_kpi_card(
                label="Closed",
                value=f"{rem_metrics['closed']}",
                description="Verified effective",
            )
        with p5_c6:
            render_kpi_card(
                label="Overdue",
                value=f"{rem_metrics['overdue']}",
                description="Target date expired" if rem_metrics['overdue'] > 0 else "All on schedule",
            )
        with p5_c7:
            rate_str = f"{rem_metrics['verified_closure_rate']:.1f}%" if rem_metrics['verified_closure_rate'] is not None else "N/A"
            render_kpi_card(
                label="Closure Rate",
                value=rate_str,
                description="Verified / Active",
            )

        st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
        rem_f1, rem_f2 = st.columns([1, 1])
        with rem_f1:
            _render_remediation_status_donut(rem_metrics["status_counts"])
        with rem_f2:
            _render_remediation_priority_bar(rem_metrics["priority_counts"])

        # Upcoming Deadlines Table
        if summary.get("upcoming_deadlines"):
            st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
            _render_upcoming_deadlines_table(summary["upcoming_deadlines"])

        st.markdown("<hr/>", unsafe_allow_html=True)

    # Activity Stream Row
    st.markdown(
        '<div class="grc-card-title">Recent Assessment Activity</div>',
        unsafe_allow_html=True,
    )

    activities = summary["recent_activities"]
    if activities:
        configured_tz = get_app_settings().get("default_timezone", "UTC")
        rows = []
        for act in activities:
            time_str = _format_timestamp_tz(act["timestamp"], configured_tz)
            ctrl_ref = act.get("control_reference") or "-"
            rows.append(
                {
                    "Timestamp": time_str,
                    "Assessment": act.get("assessment_title")
                    or f"ID #{act.get('assessment_id')}",
                    "Control Ref": ctrl_ref,
                    "Event": act["event_type"].replace("ASSESSMENT_", "").replace("CONTROL_", "").title(),
                    "Description": act["description"],
                    "Actor": act["actor"],
                }
            )

        df_activity = pd.DataFrame(rows)
        st.dataframe(
            df_activity,
            width="stretch",
            hide_index=True,
        )
    else:
        render_empty_state(
            title="No Activity Logged Yet",
            message="Assessment lifecycle and control evaluation events will automatically appear in this feed.",
        )

    # Subsequent Modules Notice
    st.markdown(
        """
        <div style="margin-top: 1.5rem; padding: 0.85rem 1rem; background-color: #FFFFFF; border: 1px dashed #D1D5DB; border-radius: 4px; font-size: 0.825rem; color: #6B7280;">
            <strong>AuditSphere v0.6.0 (Phase 6):</strong> Executive Dashboard consolidation, 7-Type ReportLab PDF generation, cryptographic artifact integrity verification, report versioning, and CSV exports are operational across all modules. In compliance with strict GRC integrity standards, no artificial or mock percentages are displayed.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_status_donut_chart(status_counts: Dict[str, int]):
    """Render Plotly donut chart showing implementation status breakdown."""
    st.markdown("**Control Implementation Status Distribution**")

    labels = ["Implemented", "Partially Implemented", "Not Implemented", "Not Assessed", "Not Applicable"]
    values = [status_counts.get(l, 0) for l in labels]
    colors = [STATUS_COLORS[l] for l in labels]

    if sum(values) == 0:
        st.info("No controls to display.")
        return

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.48,
                marker=dict(colors=colors, line=dict(color="#FFFFFF", width=1.5)),
                textinfo="value+percent",
                hoverinfo="label+value+percent",
                sort=False,
            )
        ]
    )

    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=260,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5, font=dict(size=10)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )

    st.plotly_chart(fig, width="stretch")


def _render_category_progress_chart(cat_summary: Dict[str, Dict[str, Any]]):
    """Render stacked horizontal bar chart showing control statuses per domain."""
    st.markdown("**Assessment Progress by Control Theme**")

    categories = ["Organizational", "People", "Physical", "Technological"]
    statuses = ["Implemented", "Partially Implemented", "Not Implemented", "Not Assessed", "Not Applicable"]

    data = []
    for s in statuses:
        s_key = s.lower().replace(" ", "_")
        vals = [cat_summary.get(c, {}).get(s_key, 0) for c in categories]
        data.append(
            go.Bar(
                name=s,
                y=categories,
                x=vals,
                orientation="h",
                marker=dict(color=STATUS_COLORS[s]),
            )
        )

    fig = go.Figure(data=data)
    fig.update_layout(
        barmode="stack",
        margin=dict(t=10, b=10, l=10, r=10),
        height=260,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5, font=dict(size=10)),
        xaxis=dict(title="Number of Controls", dtick=2),
        yaxis=dict(autorange="reversed"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )

    st.plotly_chart(fig, width="stretch")


def _render_category_readiness_bar(cat_summary: Dict[str, Dict[str, Any]]):
    """Render bar chart showing Weighted Readiness Score (%) across the 4 themes."""
    st.markdown("**Domain Weighted Readiness Scores (%)**")

    categories = ["Organizational", "People", "Physical", "Technological"]
    readiness_vals = []
    coverage_vals = []

    for c in categories:
        data = cat_summary.get(c, {})
        r = data.get("weighted_readiness_pct")
        readiness_vals.append(r if r is not None else 0.0)
        cov = data.get("coverage_pct")
        coverage_vals.append(cov if cov is not None else 0.0)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Weighted Readiness (%)",
            x=categories,
            y=readiness_vals,
            marker_color="#751C35",
            text=[f"{v:.1f}%" if v > 0 else "N/A" for v in readiness_vals],
            textposition="auto",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Assessment Coverage (%)",
            x=categories,
            y=coverage_vals,
            marker_color="#D1D5DB",
            text=[f"{v:.1f}%" if v > 0 else "0%" for v in coverage_vals],
            textposition="auto",
        )
    )

    fig.update_layout(
        barmode="group",
        yaxis=dict(title="Percentage (%)", range=[0, 105]),
        margin=dict(t=20, b=10, l=10, r=10),
        height=260,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5, font=dict(size=11)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )

    st.plotly_chart(fig, width="stretch")


def _render_findings_severity_chart(severity_counts: Dict[str, int]):
    """Render horizontal bar chart for findings by severity."""
    st.markdown("**Findings by Severity**")
    severities = ["Critical", "High", "Medium", "Low", "Informational"]
    colors = {
        "Critical": "#DC2626",
        "High": "#EA580C",
        "Medium": "#D97706",
        "Low": "#2563EB",
        "Informational": "#6B7280",
    }
    vals = [severity_counts.get(s, 0) for s in severities]

    if sum(vals) == 0:
        st.info("No formal findings recorded for this assessment.")
        return

    fig = go.Figure(
        data=[
            go.Bar(
                x=vals,
                y=severities,
                orientation="h",
                marker=dict(color=[colors[s] for s in severities]),
                text=[str(v) if v > 0 else "" for v in vals],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=240,
        xaxis=dict(title="Findings Count", dtick=1),
        yaxis=dict(autorange="reversed"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_evidence_status_chart(review_counts: Dict[str, int]):
    """Render donut chart for evidence review status distribution."""
    st.markdown("**Evidence Review Status**")
    statuses = ["Accepted", "Pending Review", "Needs Clarification", "Rejected"]
    colors = {
        "Accepted": "#15803D",
        "Pending Review": "#D97706",
        "Needs Clarification": "#2563EB",
        "Rejected": "#DC2626",
    }
    vals = [review_counts.get(s, 0) for s in statuses]

    if sum(vals) == 0:
        st.info("No audit evidence files uploaded for this assessment.")
        return

    fig = go.Figure(
        data=[
            go.Pie(
                labels=statuses,
                values=vals,
                hole=0.48,
                marker=dict(colors=[colors[s] for s in statuses], line=dict(color="#FFFFFF", width=1.5)),
                textinfo="value+percent",
                hoverinfo="label+value+percent",
                sort=False,
            )
        ]
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=240,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5, font=dict(size=10)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_risk_severity_bar(rsk_metrics: Dict[str, Any]):
    """Render horizontal bar chart for current residual risk distribution."""
    st.markdown("**Current Residual Risk Distribution**")
    levels = ["Critical", "High", "Medium", "Low", "Unassessed"]
    counts = [
        rsk_metrics["critical_risks"],
        rsk_metrics["high_risks"],
        rsk_metrics["medium_risks"],
        rsk_metrics["low_risks"],
        rsk_metrics["unassessed_risks"],
    ]
    colors = ["#DC2626", "#EA580C", "#D97706", "#15803D", "#6B7280"]

    fig = go.Figure(
        data=[
            go.Bar(
                x=counts,
                y=levels,
                orientation="h",
                marker=dict(color=colors),
                text=[str(c) if c > 0 else "" for c in counts],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=240,
        xaxis=dict(title="Number of Risks", dtick=1),
        yaxis=dict(autorange="reversed"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_treatment_donut_chart(treatment_counts: Dict[str, int]):
    """Render donut chart for risk treatment strategies."""
    st.markdown("**Risk Treatment Strategies**")
    strategies = ["Mitigate", "Accept", "Transfer", "Avoid"]
    colors = {
        "Mitigate": "#751C35",
        "Accept": "#15803D",
        "Transfer": "#2563EB",
        "Avoid": "#D97706",
    }
    vals = [treatment_counts.get(s, 0) for s in strategies]

    if sum(vals) == 0:
        st.info("No treatment strategies recorded.")
        return

    fig = go.Figure(
        data=[
            go.Pie(
                labels=strategies,
                values=vals,
                hole=0.48,
                marker=dict(colors=[colors[s] for s in strategies], line=dict(color="#FFFFFF", width=1.5)),
                textinfo="value+percent",
                hoverinfo="label+value+percent",
                sort=False,
            )
        ]
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=240,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5, font=dict(size=10)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_remediation_status_donut(status_counts: Dict[str, int]):
    """Render donut chart for corrective action lifecycle status distribution."""
    st.markdown("**Corrective Action Lifecycle Status**")
    statuses = ["Open", "In Progress", "Awaiting Verification", "Closed", "Reopened", "Cancelled"]
    colors = {
        "Open": "#6B7280",
        "In Progress": "#2563EB",
        "Awaiting Verification": "#D97706",
        "Closed": "#15803D",
        "Reopened": "#751C35",
        "Cancelled": "#9CA3AF",
    }
    vals = [status_counts.get(s, 0) for s in statuses]

    if sum(vals) == 0:
        st.info("No corrective actions recorded.")
        return

    fig = go.Figure(
        data=[
            go.Pie(
                labels=statuses,
                values=vals,
                hole=0.48,
                marker=dict(colors=[colors.get(s, "#6B7280") for s in statuses], line=dict(color="#FFFFFF", width=1.5)),
                textinfo="value+percent",
                hoverinfo="label+value+percent",
                sort=False,
            )
        ]
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=240,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5, font=dict(size=10)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_remediation_priority_bar(priority_counts: Dict[str, int]):
    """Render horizontal bar chart for action priority distribution."""
    st.markdown("**Corrective Action Priority Distribution**")
    priorities = ["Critical", "High", "Medium", "Low"]
    colors = ["#751C35", "#D9534F", "#F0AD4E", "#5CB85C"]
    counts = [priority_counts.get(p, 0) for p in priorities]

    if sum(counts) == 0:
        st.info("No priority distribution data.")
        return

    fig = go.Figure(
        data=[
            go.Bar(
                x=counts,
                y=priorities,
                orientation="h",
                marker=dict(color=colors),
                text=[str(c) if c > 0 else "" for c in counts],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=240,
        xaxis=dict(title="Number of Actions", dtick=1),
        yaxis=dict(autorange="reversed"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_risk_comparison_bar(risk_comparison: Dict[str, Dict[str, int]]):
    """Render grouped bar chart comparing Inherent vs Residual vs Target risk distributions."""
    st.markdown("**Three-Tier Risk Comparison (Inherent vs Current Residual vs Target Residual)**")
    levels = ["Critical", "High", "Medium", "Low", "Not Assessed"]

    inh = [risk_comparison.get("inherent", {}).get(lvl, 0) for lvl in levels]
    res = [risk_comparison.get("current_residual", {}).get(lvl, 0) for lvl in levels]
    tar = [risk_comparison.get("target_residual", {}).get(lvl, 0) for lvl in levels]

    fig = go.Figure(
        data=[
            go.Bar(name="Inherent (Pre-Control)", x=levels, y=inh, marker_color="#4B5563"),
            go.Bar(name="Current Residual (Active)", x=levels, y=res, marker_color="#751C35"),
            go.Bar(name="Target Residual (Goal)", x=levels, y=tar, marker_color="#2563EB"),
        ]
    )
    fig.update_layout(
        barmode="group",
        margin=dict(t=10, b=10, l=10, r=10),
        height=260,
        yaxis=dict(title="Number of Risks", dtick=1),
        xaxis=dict(title="Severity Tier"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=10)),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")


def _render_upcoming_deadlines_table(upcoming_actions: List[Dict[str, Any]]):
    """Render table of top upcoming or overdue remediation deadlines."""
    st.markdown("**Upcoming & Overdue Remediation Deadlines**")
    if not upcoming_actions:
        st.info("No active corrective actions with scheduled deadlines.")
        return

    rows = []
    for a in upcoming_actions:
        rows.append(
            {
                "Ref": a.get("remediation_identifier", ""),
                "Action Title": a.get("action_title", ""),
                "Owner": a.get("action_owner", "Unassigned"),
                "Priority": a.get("action_priority", "Medium"),
                "Target Date": a.get("target_date", ""),
                "Progress": f"{a.get('progress_percentage', 0)}%",
                "Status": a.get("status", "Open"),
            }
        )
    df_deadlines = pd.DataFrame(rows)
    st.dataframe(df_deadlines, width="stretch", hide_index=True)


def _format_timestamp_tz(iso_ts: str, tz_name: str = "UTC") -> str:
    """Format an ISO UTC timestamp using the configured timezone, falling back to UTC."""
    try:
        clean = iso_ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if tz_name and tz_name != "UTC":
            try:
                from zoneinfo import ZoneInfo
                dt = dt.astimezone(ZoneInfo(tz_name))
                return dt.strftime(f"%Y-%m-%d %H:%M:%S {dt.tzname() or tz_name}")
            except Exception:
                pass
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return iso_ts.replace("T", " ").replace("Z", " UTC")


def _render_residual_heatmap(heatmap_data: Optional[Dict[str, Any]]):
    """Render inline 5x5 Current Residual Risk Heatmap on the Executive Dashboard."""
    st.markdown("**Current Residual Risk Heatmap (5×5)**")
    if not heatmap_data or not isinstance(heatmap_data, dict):
        st.info("No residual risk heatmap data available.")
        return

    cells_list = heatmap_data.get("cells") or []
    cell_lookup = {
        (c["likelihood"], c["impact"]): c for c in cells_list if isinstance(c, dict)
    }
    z_scores = [[lk * imp for imp in range(1, 6)] for lk in range(1, 6)]
    text_labels = []
    hover_texts = []
    for lk in range(1, 6):
        t_row = []
        h_row = []
        for imp in range(1, 6):
            cell = cell_lookup.get((lk, imp), {})
            cnt = cell.get("count", 0)
            refs = [r.get("risk_identifier", "") for r in (cell.get("risks") or [])]
            score = lk * imp
            t_row.append(f"{cnt}" if cnt > 0 else "")
            ref_str = ", ".join(refs) if refs else "None"
            h_row.append(f"L{lk} × I{imp} = Score {score}<br>Risks ({cnt}): {ref_str}")
        text_labels.append(t_row)
        hover_texts.append(h_row)

    colorscale = [
        [0.0, "#DCFCE7"],
        [0.2, "#DCFCE7"],
        [0.201, "#FEF3C7"],
        [0.44, "#FEF3C7"],
        [0.441, "#FFEDD5"],
        [0.76, "#FFEDD5"],
        [0.761, "#FEE2E2"],
        [1.0, "#FCA5A5"],
    ]

    fig = go.Figure(
        data=go.Heatmap(
            z=z_scores,
            x=["I1", "I2", "I3", "I4", "I5"],
            y=["L1", "L2", "L3", "L4", "L5"],
            text=text_labels,
            texttemplate="%{text}",
            textfont=dict(size=13, color="#1F2937"),
            hovertext=hover_texts,
            hoverinfo="text",
            colorscale=colorscale,
            zmin=1,
            zmax=25,
            showscale=False,
            xgap=2,
            ygap=2,
        )
    )
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        height=260,
        xaxis=dict(title="Impact"),
        yaxis=dict(title="Likelihood"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig, width="stretch")
    unassessed = heatmap_data.get("unassessed_count", 0)
    if unassessed > 0:
        st.caption(f"Unassessed residual risks excluded from heatmap: {unassessed}")

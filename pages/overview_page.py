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

    # Top KPI Metrics Row (Executive Snapshot)
    col1, col2, col3, col4 = st.columns(4)
    ctrl_metrics = summary.get("control_metrics")
    ev_metrics = summary.get("evidence_metrics")
    fnd_metrics = summary.get("findings_metrics")
    tst_metrics = summary.get("test_metrics")
    rsk_metrics = summary.get("risk_metrics")
    rem_metrics = summary.get("remediation_metrics")
    active = summary["active_assessment"]

    with col1:
        if active and ctrl_metrics:
            cov_str = f"{ctrl_metrics['coverage_pct']:.1f}%" if ctrl_metrics["coverage_pct"] is not None else "N/A"
            render_kpi_card("Assessment Coverage", cov_str, f"{ctrl_metrics['assessed_controls']} of {ctrl_metrics['applicable_controls']} applicable controls")
        else:
            render_kpi_card("Total Assessments", summary["total_assessments"], f"{summary['active_assessments']} active · {summary['archived_assessments']} archived")
    with col2:
        if active and ctrl_metrics:
            read_str = f"{ctrl_metrics['weighted_readiness_pct']:.1f}%" if ctrl_metrics["weighted_readiness_pct"] is not None else "N/A"
            render_kpi_card("Weighted Readiness", read_str, f"{ctrl_metrics['status_counts'].get('Implemented', 0)} implemented · {ctrl_metrics['potential_gaps']} gaps")
        else:
            render_kpi_card("Active Assessments", summary["active_assessments"], "Workspaces currently in flight")
    with col3:
        if active and fnd_metrics:
            crit_high_f = fnd_metrics["severity_counts"].get("Critical", 0) + fnd_metrics["severity_counts"].get("High", 0)
            render_kpi_card("Open Findings", fnd_metrics["open_findings"], f"{crit_high_f} Critical/High · {fnd_metrics['total_findings']} total")
        else:
            render_kpi_card("Archived Assessments", summary["archived_assessments"], "Historical or retired records")
    with col4:
        if active and rsk_metrics:
            elev_r = rsk_metrics["critical_risks"] + rsk_metrics["high_risks"]
            render_kpi_card("Critical / High Risks", elev_r, f"{rsk_metrics['critical_risks']} critical · {rsk_metrics['high_risks']} high residual")
        else:
            render_kpi_card("Active Context", "None Selected", "Select or load a workspace")

    # Active Assessment Context Card
    if active:
        st.markdown(
            f"""
            <div class="grc-card" style="padding: 1rem 1.25rem; margin-bottom: 0.75rem;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; flex-wrap: wrap;">
                    <div>
                        <span style="font-size: 1.05rem; font-weight: 700; color: #1F2937;">{active['title']}</span>
                        <div style="font-size: 0.825rem; color: #6B7280; margin-top: 0.15rem;">
                            {active['organization']} &bull; {active['industry']} &bull; Ref #{active['id']} &bull; {active['standard']} &bull; Lead: {active['lead_assessor']}
                        </div>
                    </div>
                    <div>{render_status_badge(active['status'])}</div>
                </div>
                <div style="margin-top: 0.6rem; font-size: 0.81rem; color: #4B5563;">
                    <strong>Scope:</strong> {active['scope']}
                    {f" &nbsp;|&nbsp; <strong>Updated:</strong> {active.get('updated_at', 'N/A')[:10]}" if active.get('updated_at') else ""}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # One-click Audit Lifecycle Quick-Navigation Bar
        qn_labels = [
            ("Controls →", "ISO 27001 Control Assessment"),
            ("Evidence →", "Evidence Management"),
            ("Findings →", "Gap Analysis"),
            ("Risk Register →", "Risk Register"),
            ("Remediation →", "Remediation Tracker"),
            ("Reports →", "Assessment Reports"),
        ]
        qn_cols = st.columns(len(qn_labels))
        for col, (lbl, target_mod) in zip(qn_cols, qn_labels):
            with col:
                if st.button(lbl, key=f"qn_{target_mod}", width="stretch"):
                    st.session_state["navigation_page"] = target_mod
                    st.rerun()
    else:
        render_empty_state(
            title="No Active Assessment Selected",
            message="Select an active assessment from the left sidebar or load the sample FinCore Technologies dataset to explore the full ISMS lifecycle.",
        )
        if st.button("Load FinCore Technologies Demo Assessment", type="primary"):
            demo = create_fincore_demo_assessment()
            st.session_state["active_assessment_id"] = demo["assessment"]["id"]
            st.success("Loaded FinCore Technologies demonstration assessment.")
            st.rerun()

    # Executive Management Attention Items (compact, scannable)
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
            with st.expander(f"Management Attention Required ({total_attention} item{'s' if total_attention != 1 else ''})", expanded=True):
                att_cols = st.columns([1, 1])
                with att_cols[0]:
                    for r in crit_r:
                        st.error(f"**Critical Risk:** {r.get('risk_identifier')} – {r.get('title')} (Score: {r.get('residual_risk_score')})")
                    for r in high_r:
                        st.warning(f"**High Risk:** {r.get('risk_identifier')} – {r.get('title')} (Score: {r.get('residual_risk_score')})")
                    for f in crit_f:
                        st.error(f"**Open {f.get('severity')} Finding:** {f.get('finding_identifier')} – {f.get('title')}")
                with att_cols[1]:
                    for a in overdue_rem:
                        st.error(f"**Overdue Action:** {a.get('remediation_identifier')} – {a.get('action_title')} (Due: {a.get('target_date')})")
                    if overdue_rev > 0:
                        st.warning(f"**Overdue Risk Reviews:** {overdue_rev} risk(s) past scheduled review date.")
                    if integ_warn > 0:
                        st.error(f"**Evidence Integrity Alerts:** {integ_warn} file(s) with hash mismatch or missing.")

    st.markdown("<div style='margin-top: 0.75rem;'></div>", unsafe_allow_html=True)

    # Focused, easy-to-scan auditor tabs (no giant scrolling wall)
    tab_ctrl, tab_ev, tab_risk, tab_rem, tab_act = st.tabs([
        "Controls & Readiness",
        "Evidence & Findings",
        "Risk Exposure",
        "Remediation & Deadlines",
        "Activity & Pipeline",
    ])

    with tab_ctrl:
        if ctrl_metrics and active:
            k1, k2, k3, k4, k5 = st.columns(5)
            with k1:
                render_kpi_card("Selected", f"{ctrl_metrics['total_controls']}", "Annex A subset")
            with k2:
                render_kpi_card("Implemented", ctrl_metrics["status_counts"].get("Implemented", 0), "Full implementation")
            with k3:
                render_kpi_card("Potential Gaps", ctrl_metrics["potential_gaps"], "Partial + Not Impl.")
            with k4:
                render_kpi_card("Pending", ctrl_metrics["pending_controls"], "Not assessed yet")
            with k5:
                render_kpi_card("Not Applicable", ctrl_metrics["status_counts"].get("Not Applicable", 0), "Out of scope")

            g1, g2 = st.columns([1, 1])
            with g1:
                _render_status_donut_chart(ctrl_metrics["status_counts"])
            with g2:
                _render_category_progress_chart(ctrl_metrics["category_summary"])

            _render_category_readiness_bar(ctrl_metrics["category_summary"])
        else:
            render_empty_state(
                title="No Control Evaluations Available",
                message="Select an active assessment to view control implementation posture.",
            )

    with tab_ev:
        if active and (ev_metrics or fnd_metrics or tst_metrics):
            p3_col1, p3_col2, p3_col3, p3_col4, p3_col5 = st.columns(5)
            with p3_col1:
                tot_ev = ev_metrics["total_evidence"] if ev_metrics else 0
                acc_ev = ev_metrics["review_counts"].get("Accepted", 0) if ev_metrics else 0
                render_kpi_card("Evidence Records", f"{tot_ev}", f"{acc_ev} accepted")
            with p3_col2:
                integ_errs = ev_metrics["integrity_issues"] if ev_metrics else 0
                render_kpi_card("Integrity Alerts", f"{integ_errs}", "Mismatch / missing" if integ_errs > 0 else "All files intact")
            with p3_col3:
                tot_tests = tst_metrics["total_tests"] if tst_metrics else 0
                pass_tests = tst_metrics["pass_count"] if tst_metrics else 0
                fail_tests = tst_metrics["fail_count"] if tst_metrics else 0
                render_kpi_card("Control Tests", f"{tot_tests}", f"{pass_tests} Pass · {fail_tests} Fail")
            with p3_col4:
                tot_fnd = fnd_metrics["total_findings"] if fnd_metrics else 0
                open_fnd = fnd_metrics["open_findings"] if fnd_metrics else 0
                render_kpi_card("Formal Findings", f"{tot_fnd}", f"{open_fnd} open")
            with p3_col5:
                crit_high = (
                    (fnd_metrics["severity_counts"].get("Critical", 0) + fnd_metrics["severity_counts"].get("High", 0))
                    if fnd_metrics
                    else 0
                )
                render_kpi_card("Critical & High", f"{crit_high}", "Elevated findings")

            ef1, ef2 = st.columns([1, 1])
            with ef1:
                _render_findings_severity_chart(fnd_metrics["severity_counts"] if fnd_metrics else {})
            with ef2:
                _render_evidence_status_chart(ev_metrics["review_counts"] if ev_metrics else {})
        else:
            render_empty_state(
                title="No Evidence or Findings Yet",
                message="Upload evidence or record control tests to view assurance metrics.",
            )

    with tab_risk:
        if active and rsk_metrics and rsk_metrics["total_risks"] > 0:
            p4_c1, p4_c2, p4_c3, p4_c4, p4_c5 = st.columns(5)
            with p4_c1:
                render_kpi_card("Total Risks", f"{rsk_metrics['total_risks']}", "Active scenarios")
            with p4_c2:
                render_kpi_card("Critical Residual", f"{rsk_metrics['critical_risks']}", "Score 20–25")
            with p4_c3:
                render_kpi_card("High Residual", f"{rsk_metrics['high_risks']}", "Score 12–19")
            with p4_c4:
                render_kpi_card("Accepted", f"{rsk_metrics['accepted_risks']}", "Approved decisions")
            with p4_c5:
                render_kpi_card("Overdue Reviews", f"{rsk_metrics['overdue_reviews']}", "Past review date" if rsk_metrics['overdue_reviews'] > 0 else "Current")

            if summary.get("risk_comparison"):
                rc_left, rc_right = st.columns([1, 1])
                with rc_left:
                    _render_risk_comparison_bar(summary["risk_comparison"])
                with rc_right:
                    _render_residual_heatmap(summary.get("residual_heatmap"))

            rf1, rf2 = st.columns([1, 1])
            with rf1:
                _render_risk_severity_bar(rsk_metrics)
            with rf2:
                _render_treatment_donut_chart(rsk_metrics["treatment_counts"])
        else:
            render_empty_state(
                title="No Risks Registered Yet",
                message="Create risks in the Risk Register or promote confirmed findings to visualize exposure.",
            )

    with tab_rem:
        if rem_metrics and active and rem_metrics["total_actions"] > 0:
            p5_c1, p5_c2, p5_c3, p5_c4, p5_c5 = st.columns(5)
            with p5_c1:
                render_kpi_card("Total Actions", f"{rem_metrics['total_actions']}", "Registered actions")
            with p5_c2:
                render_kpi_card("In Progress", f"{rem_metrics['in_progress']}", f"{rem_metrics['open']} open")
            with p5_c3:
                render_kpi_card("Awaiting Verif.", f"{rem_metrics['awaiting_verification']}", "Ready to verify")
            with p5_c4:
                render_kpi_card("Overdue", f"{rem_metrics['overdue']}", "Past deadline" if rem_metrics['overdue'] > 0 else "On schedule")
            with p5_c5:
                rate_str = f"{rem_metrics['verified_closure_rate']:.1f}%" if rem_metrics['verified_closure_rate'] is not None else "N/A"
                render_kpi_card("Closure Rate", rate_str, f"{rem_metrics['closed']} verified closed")

            rem_f1, rem_f2 = st.columns([1, 1])
            with rem_f1:
                _render_remediation_status_donut(rem_metrics["status_counts"])
            with rem_f2:
                _render_remediation_priority_bar(rem_metrics["priority_counts"])

            if summary.get("upcoming_deadlines"):
                _render_upcoming_deadlines_table(summary["upcoming_deadlines"])
        else:
            render_empty_state(
                title="No Corrective Actions Yet",
                message="Track findings and risk treatments in the Remediation Tracker to monitor deadlines and closure.",
            )

    with tab_act:
        act_left, act_right = st.columns([3, 1])
        with act_left:
            st.markdown("**Recent Assessment Activity**")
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
                            "Control Ref": ctrl_ref,
                            "Event": act["event_type"].replace("ASSESSMENT_", "").replace("CONTROL_", "").replace("_", " ").title(),
                            "Description": act["description"],
                            "Actor": act["actor"],
                        }
                    )
                st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            else:
                render_empty_state(
                    title="No Activity Logged Yet",
                    message="Lifecycle and evaluation events will appear here automatically.",
                )
        with act_right:
            st.markdown("**Workspace Pipeline**")
            status_dist = summary["status_distribution"]
            pipeline_html = '<div class="grc-card" style="padding: 0.9rem 1rem;">'
            for status_name in ["Draft", "In Progress", "In Review", "Completed", "Archived"]:
                count = status_dist.get(status_name, 0)
                pipeline_html += (
                    f'<div style="display: flex; justify-content: space-between; align-items: center; '
                    f'padding: 0.38rem 0; border-bottom: 1px solid #F3F4F6;">'
                    f'{render_status_badge(status_name)}'
                    f'<span style="font-size: 0.92rem; font-weight: 700; color: #1F2937;">{count}</span>'
                    f'</div>'
                )
            pipeline_html += '</div>'
            st.markdown(pipeline_html, unsafe_allow_html=True)

    st.caption(
        "AuditSphere v0.6.0 · Educational ISO/IEC 27001:2022 simulation · All metrics are calculated directly from SQLite records (no synthetic percentages)."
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

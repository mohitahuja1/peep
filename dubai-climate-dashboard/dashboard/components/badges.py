"""
Data quality and provenance badge components for the Dubai Climate Dashboard
"""

import streamlit as st
from typing import Optional

def render_quality_badge(method: Optional[str], confidence: Optional[str], 
                         freshness_minutes: Optional[float]) -> None:
    """
    Render data quality badge showing method, confidence, and freshness.
    
    Args:
        method: Data method ('direct', 'derived', 'baseline')
        confidence: Confidence level ('high', 'medium', 'low')  
        freshness_minutes: Data age in minutes
    """
    
    # Method badge
    if method == 'direct':
        method_color = "🟢"
        method_text = "DIRECT"
    elif method == 'derived':
        method_color = "🟡"
        method_text = "DERIVED"
    elif method == 'baseline':
        method_color = "🔴" 
        method_text = "BASELINE"
    else:
        method_color = "⚪"
        method_text = "UNKNOWN"
    
    # Confidence badge
    if confidence == 'high':
        conf_color = "🟢"
        conf_text = "HIGH"
    elif confidence == 'medium':
        conf_color = "🟡"
        conf_text = "MED"
    elif confidence == 'low':
        conf_color = "🔴"
        conf_text = "LOW"
    else:
        conf_color = "⚪"
        conf_text = "N/A"
    
    # Freshness badge
    if freshness_minutes is not None:
        if freshness_minutes < 60:  # Less than 1 hour
            fresh_color = "🟢"
            fresh_text = f"{freshness_minutes:.0f}m"
        elif freshness_minutes < 180:  # Less than 3 hours
            fresh_color = "🟡"
            fresh_text = f"{freshness_minutes/60:.1f}h"
        else:  # Older than 3 hours
            fresh_color = "🔴"
            fresh_text = f"{freshness_minutes/60:.1f}h"
    else:
        fresh_color = "⚪"
        fresh_text = "N/A"
    
    # Display badges in columns
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.caption(f"{method_color} {method_text}")
    
    with col2:
        st.caption(f"{conf_color} {conf_text}")
    
    with col3:
        st.caption(f"{fresh_color} {fresh_text}")


def render_source_badge(source_name: Optional[str], endpoint: Optional[str]) -> None:
    """
    Render data source information badge.
    
    Args:
        source_name: Name of data source API/service
        endpoint: API endpoint used
    """
    
    if source_name:
        # Clean source name for display
        display_source = source_name.replace('_', ' ').title()
        
        if endpoint:
            st.caption(f"📡 {display_source}")
            st.caption(f"🔗 {endpoint}")
        else:
            st.caption(f"📡 {display_source}")
    else:
        st.caption("📡 Unknown Source")


def render_policy_status_badge(status: str, violations: list = None) -> None:
    """
    Render real-time policy compliance status badge.
    
    Args:
        status: Policy status ('ok', 'policy_violation', 'no_data')
        violations: List of policy violation messages
    """
    
    if status == 'ok':
        st.success("✅ Policy Compliant")
    elif status == 'policy_violation':
        st.error("❌ Policy Violation")
        if violations:
            for violation in violations:
                st.caption(f"⚠️ {violation}")
    elif status == 'no_data':
        st.warning("📭 No Data Available")
    else:
        st.info(f"ℹ️ Status: {status}")


def render_freshness_indicator(freshness_minutes: Optional[float], 
                              max_allowed_minutes: Optional[float] = None) -> None:
    """
    Render data freshness indicator with policy compliance.
    
    Args:
        freshness_minutes: Data age in minutes
        max_allowed_minutes: Maximum allowed staleness per policy
    """
    
    if freshness_minutes is None:
        st.warning("⏰ No timestamp available")
        return
    
    # Determine status based on age and policy
    if max_allowed_minutes and freshness_minutes > max_allowed_minutes:
        status_color = "🔴"
        status_text = f"STALE ({freshness_minutes:.0f}m > {max_allowed_minutes:.0f}m)"
        st.error(f"{status_color} {status_text}")
    elif freshness_minutes < 60:
        status_color = "🟢"
        status_text = f"FRESH ({freshness_minutes:.0f}m)"
        st.success(f"{status_color} {status_text}")
    elif freshness_minutes < 180:
        status_color = "🟡"
        status_text = f"RECENT ({freshness_minutes/60:.1f}h)"
        st.warning(f"{status_color} {status_text}")
    else:
        status_color = "🔴"
        status_text = f"OLD ({freshness_minutes/60:.1f}h)"
        st.error(f"{status_color} {status_text}")


def render_comprehensive_provenance(data_row: dict, domain: str) -> None:
    """
    Render comprehensive provenance information for a data point.
    
    Args:
        data_row: Dictionary with all provenance fields for a domain
        domain: Domain name (weather, aqi, power, etc.)
    """
    
    st.subheader(f"🔍 {domain.title()} Data Provenance")
    
    # Extract provenance fields with domain prefix
    method = data_row.get(f"{domain}_method")
    source_name = data_row.get(f"{domain}_source_name") 
    endpoint = data_row.get(f"{domain}_source_endpoint")
    observed_at = data_row.get(f"{domain}_observed_at")
    fetched_at = data_row.get(f"{domain}_fetched_at") 
    freshness_sec = data_row.get(f"{domain}_freshness_sec")
    confidence = data_row.get(f"{domain}_confidence")
    notes = data_row.get(f"{domain}_notes")
    
    # Display in organized layout
    col1, col2 = st.columns(2)
    
    with col1:
        st.text(f"Method: {method or 'Unknown'}")
        st.text(f"Source: {source_name or 'Unknown'}")
        st.text(f"Endpoint: {endpoint or 'N/A'}")
        st.text(f"Confidence: {confidence or 'Unknown'}")
    
    with col2:
        if observed_at:
            st.text(f"Observed: {observed_at}")
        if fetched_at:
            st.text(f"Fetched: {fetched_at}")
        if freshness_sec is not None:
            st.text(f"Freshness: {freshness_sec/60:.1f} minutes")
    
    if notes:
        st.caption(f"📝 {notes}")
    
    # Render quality badges
    freshness_min = freshness_sec/60 if freshness_sec else None
    render_quality_badge(method, confidence, freshness_min)
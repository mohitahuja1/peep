"""
Dubai Climate Dashboard - Streamlit Application
Real-time environmental monitoring with strict data provenance and freshness enforcement.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import json
import os
import yaml
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import dashboard components
from components import charts, badges

# Configure Streamlit page
st.set_page_config(
    page_title="Dubai Climate Dashboard",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

@st.cache_data(ttl=300)  # Cache for 5 minutes
def load_data() -> tuple[pd.DataFrame, Dict[str, Any], Dict[str, Any]]:
    """
    Load the latest dataset and validation results.
    
    Returns:
        Tuple of (dataframe, validation_results, configs)
    """
    
    try:
        # Load main dataset
        data_path = os.path.join('data_store', 'dubai_daily_emissions.csv')
        if os.path.exists(data_path):
            df = pd.read_csv(data_path)
            df['date'] = pd.to_datetime(df['date']).dt.date
        else:
            df = pd.DataFrame()
            st.warning("⚠️ No data file found. Run the pipeline first: `python scripts/run_daily_pipeline.py`")
        
        # Load validation results
        validation_path = os.path.join('data_store', 'validation.json')
        if os.path.exists(validation_path):
            with open(validation_path, 'r') as f:
                validation = json.load(f)
        else:
            validation = {'status': 'no_validation', 'domains': {}}
        
        # Load configuration
        config_path = os.path.join('configs', 'settings.yaml')
        with open(config_path, 'r') as f:
            configs = yaml.safe_load(f)
        
        return df, validation, configs
        
    except Exception as e:
        logger.error(f"Error loading data: {e}")
        return pd.DataFrame(), {'status': 'error', 'domains': {}}, {}


def main():
    """Main dashboard application."""
    
    # Load data and configuration
    df, validation, configs = load_data()
    
    # Get dashboard and policy configuration
    dashboard_config = configs.get('dashboard', {})
    policy_config = configs.get('realtime_policy', {})
    
    # Dashboard header
    st.title(dashboard_config.get('title', 'Dubai Climate Dashboard'))
    st.markdown(dashboard_config.get('subtitle', 'Real-time environmental monitoring with data provenance'))
    
    # Sidebar configuration
    st.sidebar.header("📊 Dashboard Controls")
    
    # Real-time policy status
    st.sidebar.subheader("🔍 Real-time Policy")
    require_realtime = policy_config.get('require_realtime', True)
    
    if require_realtime:
        st.sidebar.success("✅ Real-time Only Mode")
        st.sidebar.caption("Only direct, fresh data shown in KPIs")
    else:
        st.sidebar.info("ℹ️ Mixed Data Mode")
        st.sidebar.caption("All data types shown with labels")
    
    # Data freshness overview
    st.sidebar.subheader("⏱️ Data Freshness")
    _display_freshness_sidebar(validation, policy_config)
    
    # Time range selector
    st.sidebar.subheader("📅 Time Range")
    if not df.empty:
        min_date = df['date'].min()
        max_date = df['date'].max()
        
        date_range = st.sidebar.date_input(
            "Select Date Range",
            value=(max_date - timedelta(days=7), max_date),
            min_value=min_date,
            max_value=max_date
        )
        
        if len(date_range) == 2:
            start_date, end_date = date_range
            df_filtered = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
        else:
            df_filtered = df
    else:
        df_filtered = df
        st.sidebar.warning("No data available")
    
    # Main dashboard content
    if df_filtered.empty:
        st.error("📭 No data available for selected date range")
        st.info("Run the data pipeline to fetch environmental data: `python scripts/run_daily_pipeline.py`")
        return
    
    # Key Performance Indicators (KPIs) - with real-time policy enforcement
    st.header("🎯 Key Performance Indicators")
    _display_kpi_tiles(df_filtered, validation, policy_config)
    
    # Data source provenance
    st.header("🔍 Data Provenance")
    _display_data_sources(df_filtered, validation)
    
    # Historical trends
    st.header("📈 Historical Trends")
    _display_trend_charts(df_filtered, validation, policy_config)
    
    # Detailed metrics
    st.header("📊 Detailed Metrics")
    _display_detailed_metrics(df_filtered, policy_config)


def _display_freshness_sidebar(validation: Dict[str, Any], policy_config: Dict[str, Any]) -> None:
    """Display data freshness information in sidebar."""
    
    domains = validation.get('domains', {})
    max_freshness = policy_config.get('max_freshness_minutes', {})
    
    for domain, result in domains.items():
        if result.get('status') == 'no_data':
            st.sidebar.text(f"{domain}: No data")
            continue
            
        freshness_min = result.get('freshness_minutes')
        if freshness_min is not None:
            max_allowed = max_freshness.get(domain, 'N/A')
            
            if isinstance(max_allowed, (int, float)) and freshness_min > max_allowed:
                st.sidebar.error(f"{domain}: {freshness_min:.0f}m (>{max_allowed}m)")
            else:
                st.sidebar.success(f"{domain}: {freshness_min:.0f}m")
        else:
            st.sidebar.text(f"{domain}: No timestamp")


def _display_kpi_tiles(df: pd.DataFrame, validation: Dict[str, Any], policy_config: Dict[str, Any]) -> None:
    """Display KPI tiles with real-time policy enforcement."""
    
    require_realtime = policy_config.get('require_realtime', True)
    latest_data = df.iloc[-1] if not df.empty else pd.Series()
    domains = validation.get('domains', {})
    
    # Create KPI columns
    col1, col2, col3, col4 = st.columns(4)
    
    # Temperature KPI
    with col1:
        _render_kpi_tile(
            title="🌡️ Temperature",
            domain="weather",
            value_col="weather_temp_max_c",
            unit="°C",
            latest_data=latest_data,
            validation=domains.get('weather', {}),
            require_realtime=require_realtime
        )
    
    # Air Quality KPI  
    with col2:
        _render_kpi_tile(
            title="💨 Air Quality",
            domain="aqi", 
            value_col="air_quality_aqi_us",
            unit="AQI",
            latest_data=latest_data,
            validation=domains.get('aqi', {}),
            require_realtime=require_realtime
        )
    
    # Power Consumption KPI
    with col3:
        _render_kpi_tile(
            title="⚡ Power",
            domain="power",
            value_col="power_energy_power_consumption_mwh", 
            unit="MWh",
            latest_data=latest_data,
            validation=domains.get('power', {}),
            require_realtime=require_realtime
        )
    
    # Total Emissions KPI
    with col4:
        _render_kpi_tile(
            title="🏭 Total Emissions",
            domain="total",
            value_col="total_tco2e",
            unit="tCO₂e",
            latest_data=latest_data,
            validation={'method': latest_data.get('total_method'), 'status': 'ok'},  # Special handling for total
            require_realtime=require_realtime
        )


def _render_kpi_tile(title: str, domain: str, value_col: str, unit: str, 
                     latest_data: pd.Series, validation: Dict[str, Any], 
                     require_realtime: bool) -> None:
    """Render individual KPI tile with policy enforcement."""
    
    method = validation.get('method')
    status = validation.get('status', 'unknown')
    violations = validation.get('violations', [])
    
    # Check if KPI should be displayed based on policy
    show_kpi = True
    status_message = ""
    status_color = "normal"
    
    if require_realtime and method != 'direct':
        show_kpi = False
        status_message = "⛔ Hidden (policy: realtime only)"
        status_color = "error"
    elif status == 'policy_violation':
        if require_realtime:
            show_kpi = False
            status_message = "⛔ Hidden (policy violation)"
            status_color = "error"
        else:
            status_message = "⚠️ Policy violation"
            status_color = "warning"
    elif status == 'no_data':
        show_kpi = False
        status_message = "📭 No data available"
        status_color = "error"
    
    # Render tile
    if show_kpi and value_col in latest_data:
        value = latest_data[value_col]
        if pd.notna(value):
            # Format value appropriately
            if unit in ['MWh', 'tCO₂e'] and value >= 1000:
                formatted_value = f"{value/1000:.1f}k"
            elif isinstance(value, float):
                formatted_value = f"{value:.1f}"
            else:
                formatted_value = str(value)
            
            st.metric(
                label=title,
                value=f"{formatted_value} {unit}",
                help=f"Source: {validation.get('source', 'Unknown')}"
            )
            
            # Add data quality badge
            badges.render_quality_badge(method, validation.get('confidence'), validation.get('freshness_minutes'))
            
        else:
            st.metric(label=title, value="No data")
    else:
        # Show policy enforcement message
        st.metric(label=title, value=status_message)
        if violations:
            st.caption("\\n".join(violations))


def _display_data_sources(df: pd.DataFrame, validation: Dict[str, Any]) -> None:
    """Display data source information and provenance."""
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📡 Active Data Sources")
        
        domains = validation.get('domains', {})
        for domain, result in domains.items():
            source = result.get('source', 'Unknown')
            method = result.get('method', 'Unknown') 
            status = result.get('status', 'Unknown')
            
            if status == 'ok':
                icon = "✅"
            elif status == 'policy_violation':
                icon = "⚠️"
            else:
                icon = "❌"
            
            st.text(f"{icon} {domain}: {source} ({method})")
    
    with col2:
        st.subheader("⏰ Last Updated")
        
        validated_at = validation.get('validated_at')
        if validated_at:
            update_time = datetime.fromisoformat(validated_at.replace('Z', '+00:00'))
            st.text(f"Validation: {update_time.strftime('%H:%M:%S UTC')}")
        
        # Show individual domain freshness
        for domain, result in domains.items():
            freshness_min = result.get('freshness_minutes')
            if freshness_min is not None:
                st.text(f"{domain}: {freshness_min:.0f} minutes ago")


def _display_trend_charts(df: pd.DataFrame, validation: Dict[str, Any], policy_config: Dict[str, Any]) -> None:
    """Display trend charts with direct/derived data distinction."""
    
    require_realtime = policy_config.get('require_realtime', True)
    
    # Temperature and Air Quality trends
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🌡️ Temperature Trends")
        charts.render_temperature_chart(df, require_realtime)
    
    with col2:
        st.subheader("💨 Air Quality Trends") 
        charts.render_aqi_chart(df, require_realtime)
    
    # Power and Emissions trends
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("⚡ Power Consumption")
        charts.render_power_chart(df, require_realtime)
    
    with col2:
        st.subheader("🏭 CO₂ Emissions")
        charts.render_emissions_chart(df, require_realtime)


def _display_detailed_metrics(df: pd.DataFrame, policy_config: Dict[str, Any]) -> None:
    """Display detailed metrics table with all data."""
    
    require_realtime = policy_config.get('require_realtime', True)
    
    st.subheader("📋 Detailed Data Table")
    
    # Select columns to display
    display_columns = ['date']
    
    # Add data columns with method indicators
    for col in df.columns:
        if col.endswith(('_tco2e', '_mwh', '_ugm3', '_c', '_pct')) and not col.startswith(('date', 'total')):
            display_columns.append(col)
    
    if 'total_tco2e' in df.columns:
        display_columns.append('total_tco2e')
    
    # Filter dataframe for display
    if display_columns:
        display_df = df[display_columns].copy()
        
        # Round numeric columns
        numeric_cols = display_df.select_dtypes(include=['float64', 'int64']).columns
        display_df[numeric_cols] = display_df[numeric_cols].round(2)
        
        # Show table
        st.dataframe(display_df, use_container_width=True)
        
        # Download button
        csv = display_df.to_csv(index=False)
        st.download_button(
            label="📥 Download CSV",
            data=csv,
            file_name=f"dubai_climate_data_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv"
        )


if __name__ == "__main__":
    main()
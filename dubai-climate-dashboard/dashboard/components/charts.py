"""
Chart components for the Dubai Climate Dashboard
Handles visualization of time series data with direct/derived method distinction.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from typing import Optional

def render_temperature_chart(df: pd.DataFrame, require_realtime: bool = True) -> None:
    """
    Render temperature trend chart with method distinction.
    
    Args:
        df: DataFrame with weather data
        require_realtime: Whether to highlight only direct data
    """
    
    if df.empty:
        st.info("No temperature data available")
        return
    
    # Check for temperature columns
    temp_cols = [col for col in df.columns if 'temp_' in col and col.endswith('_c')]
    method_col = 'weather_method'
    
    if not temp_cols:
        st.info("No temperature data found")
        return
    
    fig = go.Figure()
    
    # Use the first available temperature column
    temp_col = temp_cols[0]
    
    # Split data by method if method column exists
    if method_col in df.columns:
        for method in df[method_col].dropna().unique():
            method_data = df[df[method_col] == method]
            
            line_style = dict(width=3) if method == 'direct' else dict(width=2, dash='dash')
            color = '#FF6B6B' if method == 'direct' else '#FFB366'
            
            fig.add_trace(go.Scatter(
                x=method_data['date'],
                y=method_data[temp_col],
                mode='lines+markers',
                name=f'Temperature ({method})',
                line=line_style,
                marker=dict(color=color, size=6),
                hovertemplate='<b>%{y:.1f}°C</b><br>Date: %{x}<br>Method: ' + method + '<extra></extra>'
            ))
    else:
        # Simple line if no method column
        fig.add_trace(go.Scatter(
            x=df['date'],
            y=df[temp_col], 
            mode='lines+markers',
            name='Temperature',
            line=dict(color='#FF6B6B', width=3),
            hovertemplate='<b>%{y:.1f}°C</b><br>Date: %{x}<extra></extra>'
        ))
    
    fig.update_layout(
        title="Daily Temperature (°C)",
        xaxis_title="Date",
        yaxis_title="Temperature (°C)",
        hovermode='x unified',
        showlegend=True if method_col in df.columns else False,
        height=300
    )
    
    if require_realtime and method_col in df.columns:
        fig.add_annotation(
            text="Bold lines = Direct data | Dashed lines = Derived/Baseline data",
            xref="paper", yref="paper",
            x=0.5, y=-0.15,
            showarrow=False,
            font=dict(size=10, color="gray")
        )
    
    st.plotly_chart(fig, use_container_width=True)


def render_aqi_chart(df: pd.DataFrame, require_realtime: bool = True) -> None:
    """
    Render AQI trend chart with method distinction and color coding.
    
    Args:
        df: DataFrame with air quality data
        require_realtime: Whether to highlight only direct data
    """
    
    if df.empty:
        st.info("No air quality data available")
        return
    
    # Check for AQI columns
    aqi_col = None
    for col in df.columns:
        if 'aqi' in col.lower() and not col.endswith('_method'):
            aqi_col = col
            break
    
    method_col = 'air_quality_method'
    
    if not aqi_col:
        st.info("No AQI data found")
        return
    
    fig = go.Figure()
    
    # AQI color scale
    def get_aqi_color(aqi_value):
        if aqi_value <= 50:
            return '#00E400'  # Green
        elif aqi_value <= 100:
            return '#FFFF00'  # Yellow
        elif aqi_value <= 150:
            return '#FF7E00'  # Orange
        elif aqi_value <= 200:
            return '#FF0000'  # Red
        elif aqi_value <= 300:
            return '#8F3F97'  # Purple
        else:
            return '#7E0023'  # Maroon
    
    # Split data by method if available
    if method_col in df.columns:
        for method in df[method_col].dropna().unique():
            method_data = df[df[method_col] == method]
            
            line_style = dict(width=3) if method == 'direct' else dict(width=2, dash='dash')
            
            # Use average AQI color for the line
            avg_aqi = method_data[aqi_col].mean() if not method_data[aqi_col].empty else 75
            color = get_aqi_color(avg_aqi)
            
            fig.add_trace(go.Scatter(
                x=method_data['date'],
                y=method_data[aqi_col],
                mode='lines+markers',
                name=f'AQI ({method})',
                line=line_style,
                marker=dict(color=color, size=6),
                hovertemplate='<b>AQI %{y}</b><br>Date: %{x}<br>Method: ' + method + '<extra></extra>'
            ))
    else:
        # Simple line if no method column
        avg_aqi = df[aqi_col].mean() if not df[aqi_col].empty else 75
        color = get_aqi_color(avg_aqi)
        
        fig.add_trace(go.Scatter(
            x=df['date'],
            y=df[aqi_col],
            mode='lines+markers', 
            name='AQI',
            line=dict(color=color, width=3),
            hovertemplate='<b>AQI %{y}</b><br>Date: %{x}<extra></extra>'
        ))
    
    # Add AQI category background zones
    fig.add_hrect(y0=0, y1=50, fillcolor="green", opacity=0.1, line_width=0)
    fig.add_hrect(y0=50, y1=100, fillcolor="yellow", opacity=0.1, line_width=0)
    fig.add_hrect(y0=100, y1=150, fillcolor="orange", opacity=0.1, line_width=0)
    fig.add_hrect(y0=150, y1=200, fillcolor="red", opacity=0.1, line_width=0)
    
    fig.update_layout(
        title="Air Quality Index (AQI)",
        xaxis_title="Date",
        yaxis_title="AQI",
        hovermode='x unified',
        showlegend=True if method_col in df.columns else False,
        height=300
    )
    
    st.plotly_chart(fig, use_container_width=True)


def render_power_chart(df: pd.DataFrame, require_realtime: bool = True) -> None:
    """
    Render power consumption chart with method distinction.
    
    Args:
        df: DataFrame with power/energy data
        require_realtime: Whether to highlight only direct data
    """
    
    if df.empty:
        st.info("No power data available")
        return
    
    # Check for power consumption column
    power_col = None
    for col in df.columns:
        if 'power_consumption' in col or 'consumption_mwh' in col:
            power_col = col
            break
    
    method_col = 'power_energy_method'
    
    if not power_col:
        st.info("No power consumption data found")
        return
    
    fig = go.Figure()
    
    # Split data by method if available
    if method_col in df.columns:
        for method in df[method_col].dropna().unique():
            method_data = df[df[method_col] == method]
            
            line_style = dict(width=3) if method == 'direct' else dict(width=2, dash='dash')
            color = '#2E86AB' if method == 'direct' else '#A23B72'
            
            fig.add_trace(go.Scatter(
                x=method_data['date'],
                y=method_data[power_col],
                mode='lines+markers',
                name=f'Power ({method})',
                line=line_style,
                marker=dict(color=color, size=6),
                hovertemplate='<b>%{y:.0f} MWh</b><br>Date: %{x}<br>Method: ' + method + '<extra></extra>'
            ))
    else:
        # Simple line if no method column
        fig.add_trace(go.Scatter(
            x=df['date'],
            y=df[power_col],
            mode='lines+markers',
            name='Power Consumption',
            line=dict(color='#2E86AB', width=3),
            hovertemplate='<b>%{y:.0f} MWh</b><br>Date: %{x}<extra></extra>'
        ))
    
    fig.update_layout(
        title="Power Consumption (MWh)",
        xaxis_title="Date", 
        yaxis_title="Energy (MWh)",
        hovermode='x unified',
        showlegend=True if method_col in df.columns else False,
        height=300
    )
    
    st.plotly_chart(fig, use_container_width=True)


def render_emissions_chart(df: pd.DataFrame, require_realtime: bool = True) -> None:
    """
    Render emissions chart with sectoral breakdown and method distinction.
    
    Args:
        df: DataFrame with emissions data
        require_realtime: Whether to highlight only direct data
    """
    
    if df.empty:
        st.info("No emissions data available")
        return
    
    # Find emission columns
    emission_cols = []
    for col in df.columns:
        if col.endswith('_tco2e'):
            emission_cols.append(col)
    
    if not emission_cols:
        st.info("No emissions data found")
        return
    
    # Create stacked area chart for different emission sources
    fig = go.Figure()
    
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD']
    
    for i, col in enumerate(emission_cols):
        if col == 'total_tco2e':
            continue  # Skip total, show sectors only
        
        # Clean column name for display
        display_name = col.replace('_tco2e', '').replace('_emissions', '').replace('_', ' ').title()
        
        fig.add_trace(go.Scatter(
            x=df['date'],
            y=df[col],
            mode='lines',
            fill='tonexty' if i > 0 else 'tozeroy',
            name=display_name,
            line=dict(color=colors[i % len(colors)], width=0),
            fillcolor=colors[i % len(colors)],
            hovertemplate=f'<b>{display_name}: %{{y:.0f}} tCO₂e</b><br>Date: %{{x}}<extra></extra>'
        ))
    
    # Add total emissions line if available
    if 'total_tco2e' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['date'],
            y=df['total_tco2e'],
            mode='lines',
            name='Total Emissions',
            line=dict(color='#2C3E50', width=3),
            hovertemplate='<b>Total: %{y:.0f} tCO₂e</b><br>Date: %{x}<extra></extra>'
        ))
    
    fig.update_layout(
        title="CO₂ Emissions by Sector (tCO₂e)",
        xaxis_title="Date",
        yaxis_title="Emissions (tCO₂e)", 
        hovermode='x unified',
        showlegend=True,
        height=300
    )
    
    st.plotly_chart(fig, use_container_width=True)
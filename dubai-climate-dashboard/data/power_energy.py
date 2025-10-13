"""
Power and energy data module - ElectricityMaps API integration
Provides direct real-time power consumption, generation mix, and carbon intensity data.
"""

import pandas as pd
import aiohttp
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

async def fetch_data(start_date: str, end_date: str, configs: dict) -> pd.DataFrame:
    """
    Fetch power/energy data from ElectricityMaps API with provenance tracking.
    
    Args:
        start_date: YYYY-MM-DD format
        end_date: YYYY-MM-DD format
        configs: Configuration dictionary from settings.yaml
        
    Returns:
        DataFrame with columns:
        - date: YYYY-MM-DD
        - power_consumption_mwh: Daily energy consumption (MWh)
        - power_production_mwh: Daily energy production (MWh)
        - carbon_intensity_gco2_kwh: Average carbon intensity (gCO2eq/kWh)
        - renewable_percentage: Renewable energy share (%)
        - fossil_free_percentage: Fossil-free energy share (%)
        - power_tco2e: Total power sector CO2 emissions (tonnes)
        - source_name: 'electricitymaps'
        - source_endpoint: API endpoint used
        - method: 'direct'
        - observed_at: ISO timestamp from API
        - fetched_at: Pipeline runtime timestamp
        - freshness_sec: Seconds between observed_at and fetched_at
        - confidence: Data quality indicator
        - notes: Additional metadata
    """
    
    import os
    
    # Get API credentials and config
    api_key = os.environ.get('ELECTRICITYMAPS_TOKEN')
    if not api_key:
        logger.warning("No ElectricityMaps API key available")
        return _empty_power_dataframe()
    
    city_config = configs.get('city', {})
    api_config = configs.get('apis', {}).get('electricitymaps', {})
    
    zone = city_config.get('electricitymaps_zone', 'AE')
    base_url = api_config.get('base_url', 'https://api.electricitymap.org/v3')
    timeout = api_config.get('timeout_seconds', 30)
    
    fetched_at = datetime.now(timezone.utc)
    
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
            
            headers = {'auth-token': api_key}
            
            # Fetch power breakdown data for the date range
            power_data = await _fetch_power_breakdown_history(session, base_url, headers, 
                                                             zone, start_date, end_date, fetched_at)
            
            # Fetch carbon intensity data for the date range  
            carbon_data = await _fetch_carbon_intensity_history(session, base_url, headers,
                                                              zone, start_date, end_date, fetched_at)
            
            # Combine and process the data
            combined_data = _combine_power_carbon_data(power_data, carbon_data, fetched_at)
            
            return combined_data
            
    except Exception as e:
        logger.error(f"Error fetching power/energy data: {e}")
        return _empty_power_dataframe()


async def _fetch_power_breakdown_history(session: aiohttp.ClientSession, base_url: str, 
                                        headers: dict, zone: str, start_date: str, 
                                        end_date: str, fetched_at: datetime) -> List[Dict]:
    """Fetch historical power breakdown data."""
    
    endpoint = f"{base_url}/power-breakdown/history"
    params = {
        'zone': zone,
        'datetime_from': f"{start_date}T00:00:00Z",
        'datetime_to': f"{end_date}T23:59:59Z"
    }
    
    try:
        async with session.get(endpoint, params=params, headers=headers) as response:
            if response.status != 200:
                logger.warning(f"ElectricityMaps power breakdown API returned status {response.status}")
                return []
            
            data = await response.json()
            history = data.get('history', [])
            
            logger.info(f"Retrieved {len(history)} power breakdown records for {zone}")
            return history
            
    except Exception as e:
        logger.error(f"Error fetching power breakdown history: {e}")
        return []


async def _fetch_carbon_intensity_history(session: aiohttp.ClientSession, base_url: str,
                                         headers: dict, zone: str, start_date: str,
                                         end_date: str, fetched_at: datetime) -> List[Dict]:
    """Fetch historical carbon intensity data."""
    
    endpoint = f"{base_url}/carbon-intensity/history"
    params = {
        'zone': zone,
        'datetime_from': f"{start_date}T00:00:00Z", 
        'datetime_to': f"{end_date}T23:59:59Z"
    }
    
    try:
        async with session.get(endpoint, params=params, headers=headers) as response:
            if response.status != 200:
                logger.warning(f"ElectricityMaps carbon intensity API returned status {response.status}")
                return []
            
            data = await response.json()
            history = data.get('history', [])
            
            logger.info(f"Retrieved {len(history)} carbon intensity records for {zone}")
            return history
            
    except Exception as e:
        logger.error(f"Error fetching carbon intensity history: {e}")
        return []


def _combine_power_carbon_data(power_data: List[Dict], carbon_data: List[Dict], 
                              fetched_at: datetime) -> pd.DataFrame:
    """Combine power and carbon data, aggregate by day, and calculate emissions."""
    
    if not power_data and not carbon_data:
        return _empty_power_dataframe()
    
    # Convert to DataFrames for easier processing
    power_df = pd.DataFrame(power_data) if power_data else pd.DataFrame()
    carbon_df = pd.DataFrame(carbon_data) if carbon_data else pd.DataFrame()
    
    results = []
    
    # Process power data by day
    if not power_df.empty:
        # Extract date from datetime
        power_df['date'] = pd.to_datetime(power_df['datetime']).dt.date
        
        # Group by date and aggregate
        for date, group in power_df.groupby('date'):
            date_str = date.strftime('%Y-%m-%d')
            
            # Calculate daily totals (convert MW to MWh assuming hourly data)
            consumption_values = group['powerConsumptionTotal'].dropna()
            production_values = group['powerProductionTotal'].dropna()
            renewable_pct_values = group['renewablePercentage'].dropna()
            fossil_free_pct_values = group['fossilFreePercentage'].dropna()
            
            if len(consumption_values) == 0:
                continue
                
            # Calculate daily energy (MWh) - integrate MW over time intervals
            # Assuming typical 15-minute to 1-hour intervals
            hours_per_interval = 24 / len(consumption_values) if len(consumption_values) > 0 else 1
            
            daily_consumption_mwh = consumption_values.sum() * hours_per_interval
            daily_production_mwh = production_values.sum() * hours_per_interval if len(production_values) > 0 else daily_consumption_mwh
            
            # Average percentages
            renewable_pct = renewable_pct_values.mean() * 100 if len(renewable_pct_values) > 0 else 0
            fossil_free_pct = fossil_free_pct_values.mean() * 100 if len(fossil_free_pct_values) > 0 else 0
            
            # Get carbon intensity for this date
            carbon_intensity = _get_carbon_intensity_for_date(carbon_df, date_str)
            
            # Calculate power sector emissions (tonnes CO2e)
            power_tco2e = daily_consumption_mwh * carbon_intensity / 1000  # Convert kWh to MWh, g to tonnes
            
            # Determine observed_at (most recent timestamp in the group)
            observed_timestamps = pd.to_datetime(group['datetime'])
            observed_at = observed_timestamps.max().to_pydatetime().replace(tzinfo=timezone.utc)
            
            freshness_sec = int((fetched_at - observed_at).total_seconds())
            
            # Confidence based on data coverage
            coverage_pct = (len(consumption_values) / 96) * 100  # Assuming 15-min intervals (96 per day)
            confidence = 'high' if coverage_pct >= 80 else 'medium' if coverage_pct >= 50 else 'low'
            
            results.append({
                'date': date_str,
                'power_consumption_mwh': round(daily_consumption_mwh, 2),
                'power_production_mwh': round(daily_production_mwh, 2), 
                'carbon_intensity_gco2_kwh': round(carbon_intensity, 1),
                'renewable_percentage': round(renewable_pct, 2),
                'fossil_free_percentage': round(fossil_free_pct, 2),
                'power_tco2e': round(power_tco2e, 2),
                'source_name': 'electricitymaps',
                'source_endpoint': '/power-breakdown/history + /carbon-intensity/history',
                'method': 'direct',
                'observed_at': observed_at.isoformat(),
                'fetched_at': fetched_at.isoformat(),
                'freshness_sec': freshness_sec,
                'confidence': confidence,
                'notes': f'Daily aggregate from {len(consumption_values)} intervals, {coverage_pct:.1f}% coverage'
            })
    
    if results:
        df = pd.DataFrame(results)
        df['date'] = pd.to_datetime(df['date']).dt.date
        return df.sort_values('date').reset_index(drop=True)
    else:
        return _empty_power_dataframe()


def _get_carbon_intensity_for_date(carbon_df: pd.DataFrame, date_str: str) -> float:
    """Get average carbon intensity for a specific date."""
    
    if carbon_df.empty:
        return 450.0  # Default UAE grid intensity
    
    # Extract date from carbon intensity data
    carbon_df['date'] = pd.to_datetime(carbon_df['datetime']).dt.date
    date_obj = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    # Get values for this date
    date_values = carbon_df[carbon_df['date'] == date_obj]['carbonIntensity'].dropna()
    
    if len(date_values) > 0:
        return date_values.mean()
    else:
        return 450.0  # Default UAE grid intensity


def _empty_power_dataframe() -> pd.DataFrame:
    """Return empty DataFrame with proper power/energy schema."""
    return pd.DataFrame(columns=[
        'date', 'power_consumption_mwh', 'power_production_mwh', 
        'carbon_intensity_gco2_kwh', 'renewable_percentage', 'fossil_free_percentage',
        'power_tco2e', 'source_name', 'source_endpoint', 'method',
        'observed_at', 'fetched_at', 'freshness_sec', 'confidence', 'notes'
    ])
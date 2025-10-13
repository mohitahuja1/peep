"""
Air quality data module - OpenAQ API v3 integration
Provides direct real-time air quality data with US AQI calculation and full provenance tracking.
"""

import pandas as pd
import aiohttp
import asyncio
import math
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

def pm25_to_aqi(pm25_concentration: float) -> int:
    """
    Convert PM2.5 concentration (μg/m³) to US AQI using EPA breakpoints.
    
    Args:
        pm25_concentration: PM2.5 concentration in μg/m³
        
    Returns:
        US AQI value (0-500)
    """
    
    # US EPA AQI breakpoints for PM2.5 (24-hour average)
    breakpoints = [
        (0.0, 12.0, 0, 50),      # Good
        (12.1, 35.4, 51, 100),   # Moderate  
        (35.5, 55.4, 101, 150),  # Unhealthy for Sensitive Groups
        (55.5, 150.4, 151, 200), # Unhealthy
        (150.5, 250.4, 201, 300), # Very Unhealthy
        (250.5, 350.4, 301, 400), # Hazardous
        (350.5, 500.4, 401, 500)  # Hazardous
    ]
    
    for bp_low, bp_high, aqi_low, aqi_high in breakpoints:
        if bp_low <= pm25_concentration <= bp_high:
            # Linear interpolation within breakpoint range
            aqi = ((aqi_high - aqi_low) / (bp_high - bp_low)) * (pm25_concentration - bp_low) + aqi_low
            return round(aqi)
    
    # If concentration exceeds all breakpoints, return maximum AQI
    return 500


def aqi_to_category(aqi: int) -> str:
    """Convert AQI value to descriptive category."""
    if aqi <= 50:
        return "Good"
    elif aqi <= 100:
        return "Moderate"
    elif aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    elif aqi <= 200:
        return "Unhealthy"
    elif aqi <= 300:
        return "Very Unhealthy"
    else:
        return "Hazardous"


async def fetch_data(start_date: str, end_date: str, configs: dict) -> pd.DataFrame:
    """
    Fetch air quality data from OpenAQ API v3 with provenance tracking.
    
    Args:
        start_date: YYYY-MM-DD format
        end_date: YYYY-MM-DD format
        configs: Configuration dictionary from settings.yaml
        
    Returns:
        DataFrame with columns:
        - date: YYYY-MM-DD
        - aqi_us: US EPA AQI calculated from PM2.5
        - pm25_ugm3: PM2.5 concentration (μg/m³)
        - aqi_category: AQI category description
        - sensor_count: Number of sensors used in calculation
        - source_name: 'openaq_v3'
        - source_endpoint: API endpoint used
        - method: 'direct'
        - observed_at: ISO timestamp from sensors
        - fetched_at: Pipeline runtime timestamp  
        - freshness_sec: Seconds between observed_at and fetched_at
        - confidence: Data quality indicator
        - notes: Additional metadata
    """
    
    import os
    
    # Get API credentials and config
    api_key = os.environ.get('OPENAQ_TOKEN')
    if not api_key:
        logger.warning("No OpenAQ API key available")
        return _empty_aqi_dataframe()
    
    city_config = configs.get('city', {})
    api_config = configs.get('apis', {}).get('openaq', {})
    
    latitude = city_config.get('coordinates', {}).get('latitude', 25.2048)
    longitude = city_config.get('coordinates', {}).get('longitude', 55.2708)
    base_url = api_config.get('base_url', 'https://api.openaq.org/v3')
    timeout = api_config.get('timeout_seconds', 30)
    search_radius = api_config.get('search_radius_km', 25)
    
    fetched_at = datetime.now(timezone.utc)
    
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
            
            headers = {'x-api-key': api_key}
            
            # Step 1: Find locations near Dubai
            locations = await _get_nearby_locations(session, base_url, headers, 
                                                   latitude, longitude, search_radius)
            
            if not locations:
                logger.warning("No OpenAQ locations found near Dubai")
                return _empty_aqi_dataframe()
            
            # Step 2: Get PM2.5 sensors from locations
            sensors = await _get_pm25_sensors(session, base_url, headers, locations)
            
            if not sensors:
                logger.warning("No PM2.5 sensors found in Dubai area")
                return _empty_aqi_dataframe()
            
            # Step 3: Fetch daily measurements for date range
            daily_data = await _fetch_daily_measurements(session, base_url, headers, 
                                                       sensors, start_date, end_date, fetched_at)
            
            return daily_data
            
    except Exception as e:
        logger.error(f"Error fetching air quality data: {e}")
        return _empty_aqi_dataframe()


async def _get_nearby_locations(session: aiohttp.ClientSession, base_url: str, headers: dict,
                               latitude: float, longitude: float, radius_km: int) -> List[Dict]:
    """Find OpenAQ locations near Dubai coordinates."""
    
    endpoint = f"{base_url}/locations"
    params = {
        'coordinates': f"{latitude},{longitude}",
        'radius': radius_km * 1000,  # API expects meters
        'limit': 10
    }
    
    try:
        async with session.get(endpoint, params=params, headers=headers) as response:
            if response.status != 200:
                logger.warning(f"OpenAQ locations API returned status {response.status}")
                return []
            
            data = await response.json()
            locations = data.get('results', [])
            
            logger.info(f"Found {len(locations)} OpenAQ locations near Dubai")
            return locations
            
    except Exception as e:
        logger.error(f"Error fetching OpenAQ locations: {e}")
        return []


async def _get_pm25_sensors(session: aiohttp.ClientSession, base_url: str, headers: dict, 
                           locations: List[Dict]) -> List[Dict]:
    """Get PM2.5 sensors from locations."""
    
    all_sensors = []
    
    for location in locations:
        location_id = location.get('id')
        if not location_id:
            continue
            
        endpoint = f"{base_url}/locations/{location_id}/sensors"
        
        try:
            async with session.get(endpoint, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    sensors = data.get('results', [])
                    
                    # Filter for PM2.5 sensors
                    for sensor in sensors:
                        parameter = sensor.get('parameter', {})
                        param_name = parameter.get('name', '').lower()
                        
                        if param_name == 'pm25':
                            sensor['location_name'] = location.get('name', 'Unknown')
                            all_sensors.append(sensor)
                            
        except Exception as e:
            logger.warning(f"Error fetching sensors for location {location_id}: {e}")
            continue
    
    logger.info(f"Found {len(all_sensors)} PM2.5 sensors in Dubai area")
    return all_sensors


async def _fetch_daily_measurements(session: aiohttp.ClientSession, base_url: str, headers: dict,
                                   sensors: List[Dict], start_date: str, end_date: str, 
                                   fetched_at: datetime) -> pd.DataFrame:
    """Fetch daily measurements from sensors and aggregate by date."""
    
    all_measurements = []
    
    # Fetch measurements from each sensor
    for sensor in sensors:
        sensor_id = sensor.get('id')
        if not sensor_id:
            continue
            
        endpoint = f"{base_url}/sensors/{sensor_id}/days"
        params = {
            'date_from': start_date,
            'date_to': end_date,
            'limit': 1000
        }
        
        try:
            async with session.get(endpoint, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    days = data.get('results', [])
                    
                    for day in days:
                        measurement_date = day.get('day', '')
                        avg_value = day.get('average')
                        
                        if measurement_date and avg_value is not None:
                            all_measurements.append({
                                'date': measurement_date,
                                'pm25_ugm3': avg_value,
                                'sensor_id': sensor_id,
                                'location_name': sensor.get('location_name', 'Unknown'),
                                'datetime': day.get('datetime', {})
                            })
                            
        except Exception as e:
            logger.warning(f"Error fetching measurements for sensor {sensor_id}: {e}")
            continue
    
    if not all_measurements:
        logger.warning("No measurements retrieved from any sensors")
        return _empty_aqi_dataframe()
    
    # Convert to DataFrame and aggregate by date
    measurements_df = pd.DataFrame(all_measurements)
    
    # Group by date and calculate daily averages
    daily_aggregated = []
    
    for date, group in measurements_df.groupby('date'):
        pm25_values = group['pm25_ugm3'].dropna()
        
        if len(pm25_values) == 0:
            continue
            
        # Calculate average PM2.5 across sensors for this date
        avg_pm25 = pm25_values.mean()
        aqi_us = pm25_to_aqi(avg_pm25)
        category = aqi_to_category(aqi_us)
        
        # Determine observed_at (use the most recent measurement timestamp)
        observed_timestamps = []
        for _, row in group.iterrows():
            dt_info = row.get('datetime', {})
            if isinstance(dt_info, dict) and 'utc' in dt_info:
                try:
                    observed_timestamps.append(datetime.fromisoformat(dt_info['utc'].replace('Z', '+00:00')))
                except:
                    pass
        
        if observed_timestamps:
            observed_at = max(observed_timestamps)
        else:
            # Default to start of day for the date
            observed_at = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        
        freshness_sec = int((fetched_at - observed_at).total_seconds())
        
        # Confidence based on number of sensors and data quality
        sensor_count = len(group['sensor_id'].unique())
        if sensor_count >= 3:
            confidence = 'high'
        elif sensor_count >= 1:
            confidence = 'medium' 
        else:
            confidence = 'low'
        
        daily_aggregated.append({
            'date': date,
            'aqi_us': aqi_us,
            'pm25_ugm3': round(avg_pm25, 2),
            'aqi_category': category,
            'sensor_count': sensor_count,
            'source_name': 'openaq_v3',
            'source_endpoint': '/sensors/{id}/days',
            'method': 'direct',
            'observed_at': observed_at.isoformat(),
            'fetched_at': fetched_at.isoformat(),
            'freshness_sec': freshness_sec,
            'confidence': confidence,
            'notes': f'Daily average from {sensor_count} PM2.5 sensors'
        })
    
    if daily_aggregated:
        df = pd.DataFrame(daily_aggregated)
        df['date'] = pd.to_datetime(df['date']).dt.date
        return df.sort_values('date').reset_index(drop=True)
    else:
        return _empty_aqi_dataframe()


def _empty_aqi_dataframe() -> pd.DataFrame:
    """Return empty DataFrame with proper AQI schema."""
    return pd.DataFrame(columns=[
        'date', 'aqi_us', 'pm25_ugm3', 'aqi_category', 'sensor_count',
        'source_name', 'source_endpoint', 'method',
        'observed_at', 'fetched_at', 'freshness_sec', 'confidence', 'notes'
    ])
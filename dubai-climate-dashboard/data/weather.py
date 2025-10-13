"""
Weather data module - Open-Meteo API integration
Provides direct real-time weather data with full provenance tracking.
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
    Fetch weather data from Open-Meteo API with provenance tracking.
    
    Args:
        start_date: YYYY-MM-DD format
        end_date: YYYY-MM-DD format  
        configs: Configuration dictionary from settings.yaml
        
    Returns:
        DataFrame with columns:
        - date: YYYY-MM-DD
        - temp_min_c: Daily minimum temperature (°C)
        - temp_max_c: Daily maximum temperature (°C) 
        - humidity_pct: Average relative humidity (%)
        - source_name: 'open-meteo'
        - source_endpoint: API endpoint used
        - method: 'direct'
        - observed_at: ISO timestamp from API
        - fetched_at: Pipeline runtime timestamp
        - freshness_sec: Seconds between observed_at and fetched_at
        - confidence: Data quality indicator
        - notes: Additional metadata
    """
    
    city_config = configs.get('city', {})
    api_config = configs.get('apis', {}).get('openmeteo', {})
    
    latitude = city_config.get('coordinates', {}).get('latitude', 25.2048)
    longitude = city_config.get('coordinates', {}).get('longitude', 55.2708)
    base_url = api_config.get('base_url', 'https://api.open-meteo.com/v1')
    timeout = api_config.get('timeout_seconds', 30)
    
    # Current timestamp for provenance
    fetched_at = datetime.now(timezone.utc)
    
    results = []
    
    try:
        # Determine if we need current or historical data
        today = datetime.now(timezone.utc).date()
        start_dt = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_dt = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
            
            # Fetch current weather for today if in range
            if start_dt <= today <= end_dt:
                current_data = await _fetch_current_weather(session, base_url, latitude, longitude, fetched_at)
                if current_data:
                    results.extend(current_data)
            
            # Fetch historical data for past dates
            if start_dt < today:
                historical_end = min(end_dt, today - timedelta(days=1))
                if start_dt <= historical_end:
                    historical_data = await _fetch_historical_weather(
                        session, base_url, latitude, longitude, 
                        start_date, historical_end.strftime('%Y-%m-%d'), fetched_at
                    )
                    if historical_data:
                        results.extend(historical_data)
        
        # Convert to DataFrame
        if results:
            df = pd.DataFrame(results)
            df['date'] = pd.to_datetime(df['date']).dt.date
            return df.sort_values('date').reset_index(drop=True)
        else:
            # Return empty DataFrame with proper schema
            return _empty_weather_dataframe()
            
    except Exception as e:
        logger.error(f"Error fetching weather data: {e}")
        return _empty_weather_dataframe()


async def _fetch_current_weather(session: aiohttp.ClientSession, base_url: str, 
                                latitude: float, longitude: float, fetched_at: datetime) -> List[Dict]:
    """Fetch current weather data."""
    
    endpoint = f"{base_url}/forecast"
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'current': 'temperature_2m,relative_humidity_2m',
        'daily': 'temperature_2m_min,temperature_2m_max,relative_humidity_2m_mean',
        'timezone': 'auto',
        'forecast_days': 1
    }
    
    try:
        async with session.get(endpoint, params=params) as response:
            if response.status != 200:
                logger.warning(f"Current weather API returned status {response.status}")
                return []
            
            data = await response.json()
            current = data.get('current', {})
            daily = data.get('daily', {})
            
            # Get today's date
            today = datetime.now(timezone.utc).date()
            
            # Parse observed time from API response
            current_time = current.get('time', '')
            if current_time:
                observed_at = datetime.fromisoformat(current_time.replace('T', ' '))
                if observed_at.tzinfo is None:
                    observed_at = observed_at.replace(tzinfo=timezone.utc)
            else:
                observed_at = fetched_at
            
            # Calculate freshness
            freshness_sec = int((fetched_at - observed_at).total_seconds())
            
            # Extract daily values (today)
            temp_min = daily.get('temperature_2m_min', [None])[0]
            temp_max = daily.get('temperature_2m_max', [None])[0]  
            humidity = daily.get('relative_humidity_2m_mean', [None])[0]
            
            # Determine confidence based on data completeness
            data_points = sum(1 for x in [temp_min, temp_max, humidity] if x is not None)
            confidence = 'high' if data_points == 3 else 'medium' if data_points >= 2 else 'low'
            
            return [{
                'date': today.strftime('%Y-%m-%d'),
                'temp_min_c': temp_min,
                'temp_max_c': temp_max,
                'humidity_pct': humidity,
                'source_name': 'open-meteo',
                'source_endpoint': '/forecast',
                'method': 'direct',
                'observed_at': observed_at.isoformat(),
                'fetched_at': fetched_at.isoformat(),
                'freshness_sec': freshness_sec,
                'confidence': confidence,
                'notes': f'Current weather data, {data_points}/3 metrics available'
            }]
            
    except Exception as e:
        logger.error(f"Error fetching current weather: {e}")
        return []


async def _fetch_historical_weather(session: aiohttp.ClientSession, base_url: str,
                                   latitude: float, longitude: float,
                                   start_date: str, end_date: str, fetched_at: datetime) -> List[Dict]:
    """Fetch historical weather data."""
    
    endpoint = f"{base_url}/archive"
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'start_date': start_date,
        'end_date': end_date,
        'daily': 'temperature_2m_min,temperature_2m_max,relative_humidity_2m_mean',
        'timezone': 'auto'
    }
    
    try:
        async with session.get(endpoint, params=params) as response:
            if response.status != 200:
                logger.warning(f"Historical weather API returned status {response.status}")
                return []
            
            data = await response.json()
            daily = data.get('daily', {})
            
            dates = daily.get('time', [])
            temp_mins = daily.get('temperature_2m_min', [])
            temp_maxs = daily.get('temperature_2m_max', [])
            humidities = daily.get('relative_humidity_2m_mean', [])
            
            results = []
            for i, date_str in enumerate(dates):
                # For historical data, observed_at is the date itself (start of day)
                observed_at = datetime.strptime(date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
                freshness_sec = int((fetched_at - observed_at).total_seconds())
                
                temp_min = temp_mins[i] if i < len(temp_mins) else None
                temp_max = temp_maxs[i] if i < len(temp_maxs) else None
                humidity = humidities[i] if i < len(humidities) else None
                
                # Confidence based on data availability
                data_points = sum(1 for x in [temp_min, temp_max, humidity] if x is not None)
                confidence = 'high' if data_points == 3 else 'medium' if data_points >= 2 else 'low'
                
                results.append({
                    'date': date_str,
                    'temp_min_c': temp_min,
                    'temp_max_c': temp_max,
                    'humidity_pct': humidity,
                    'source_name': 'open-meteo',
                    'source_endpoint': '/archive',
                    'method': 'direct',
                    'observed_at': observed_at.isoformat(),
                    'fetched_at': fetched_at.isoformat(),
                    'freshness_sec': freshness_sec,
                    'confidence': confidence,
                    'notes': f'Historical weather data, {data_points}/3 metrics available'
                })
            
            return results
            
    except Exception as e:
        logger.error(f"Error fetching historical weather: {e}")
        return []


def _empty_weather_dataframe() -> pd.DataFrame:
    """Return empty DataFrame with proper weather schema."""
    return pd.DataFrame(columns=[
        'date', 'temp_min_c', 'temp_max_c', 'humidity_pct',
        'source_name', 'source_endpoint', 'method', 
        'observed_at', 'fetched_at', 'freshness_sec', 'confidence', 'notes'
    ])
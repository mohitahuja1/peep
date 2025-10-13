"""
Data combination and validation module
Merges all data sources into a unified daily dataset and validates real-time policy compliance.
"""

import pandas as pd
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional
import logging
import importlib
import yaml
import os

logger = logging.getLogger(__name__)

# Import all data modules
from . import weather, air_quality, power_energy, transport_emissions, industry_emissions, buildings_emissions, waste_emissions

async def fetch_all_data(start_date: str, end_date: str, configs: dict) -> pd.DataFrame:
    """
    Fetch data from all modules and combine into unified dataset.
    
    Args:
        start_date: YYYY-MM-DD format
        end_date: YYYY-MM-DD format
        configs: Configuration dictionary from settings.yaml
        
    Returns:
        Combined DataFrame with all metrics and provenance data
    """
    
    logger.info(f"Fetching data from all modules for {start_date} to {end_date}")
    
    # Define all data modules
    modules = {
        'weather': weather,
        'air_quality': air_quality, 
        'power_energy': power_energy,
        'transport_emissions': transport_emissions,
        'industry_emissions': industry_emissions,
        'buildings_emissions': buildings_emissions,
        'waste_emissions': waste_emissions
    }
    
    # Fetch data from all modules concurrently
    tasks = []
    for name, module in modules.items():
        logger.info(f"Starting data fetch for {name}")
        task = asyncio.create_task(module.fetch_data(start_date, end_date, configs))
        tasks.append((name, task))
    
    # Collect results
    dataframes = {}
    for name, task in tasks:
        try:
            df = await task
            dataframes[name] = df
            logger.info(f"✅ {name}: {len(df)} records fetched")
        except Exception as e:
            logger.error(f"❌ {name}: Error fetching data - {e}")
            dataframes[name] = pd.DataFrame()  # Empty DataFrame as fallback
    
    # Combine all dataframes
    combined_df = _merge_dataframes(dataframes)
    
    # Calculate total emissions
    combined_df = _calculate_total_emissions(combined_df)
    
    logger.info(f"Combined dataset: {len(combined_df)} records with {len(combined_df.columns)} columns")
    return combined_df


def _merge_dataframes(dataframes: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Merge all dataframes by date using outer joins.
    
    Args:
        dataframes: Dictionary of module name -> DataFrame
        
    Returns:
        Combined DataFrame with all metrics
    """
    
    if not dataframes:
        return pd.DataFrame()
    
    # Start with the first non-empty dataframe
    combined = None
    
    for name, df in dataframes.items():
        if df.empty:
            logger.warning(f"Skipping empty dataframe for {name}")
            continue
            
        # Rename columns to include module prefix (except common columns)
        common_cols = ['date']
        provenance_cols = ['source_name', 'source_endpoint', 'method', 'observed_at', 
                          'fetched_at', 'freshness_sec', 'confidence', 'notes']
        
        # Create column mapping
        column_mapping = {}
        for col in df.columns:
            if col in common_cols:
                continue  # Keep as-is
            elif col in provenance_cols:
                column_mapping[col] = f"{name}_{col}"
            else:
                # Data columns get module prefix
                column_mapping[col] = f"{name}_{col}" if not col.startswith(name) else col
        
        # Rename columns
        df_renamed = df.rename(columns=column_mapping)
        
        if combined is None:
            combined = df_renamed
        else:
            # Outer join on date
            combined = pd.merge(combined, df_renamed, on='date', how='outer')
    
    if combined is not None:
        # Sort by date
        combined = combined.sort_values('date').reset_index(drop=True)
        
        # Convert date back to string for consistency
        combined['date'] = combined['date'].astype(str)
    else:
        combined = pd.DataFrame()
    
    return combined


def _calculate_total_emissions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate total emissions from all sectors with proper provenance tracking.
    
    Args:
        df: Combined dataframe with sector emissions
        
    Returns:
        DataFrame with added total_tco2e column and provenance
    """
    
    if df.empty:
        return df
    
    # Define emission columns to sum
    emission_cols = []
    direct_emission_cols = []
    
    # Map emission columns and check their methods
    for col in df.columns:
        if col.endswith('_tco2e') and not col.startswith('total_'):
            emission_cols.append(col)
            
            # Check if this emission source uses direct method
            module_name = col.split('_')[0]
            method_col = f"{module_name}_method"
            
            if method_col in df.columns:
                # Check if any rows have direct method for this module
                if (df[method_col] == 'direct').any():
                    direct_emission_cols.append(col)
    
    if emission_cols:
        # Calculate total emissions (sum of all available sectors)
        df['total_tco2e'] = df[emission_cols].sum(axis=1, skipna=True)
        
        # Determine method for total emissions
        if direct_emission_cols:
            # If any direct emissions available, mark as mixed
            df['total_method'] = 'derived'  # Mixed direct + baseline = derived
            source_methods = []
            for col in direct_emission_cols:
                module_name = col.split('_')[0] 
                source_methods.append(f"{module_name}(direct)")
            for col in set(emission_cols) - set(direct_emission_cols):
                module_name = col.split('_')[0]
                source_methods.append(f"{module_name}(baseline)")
                
            df['total_source_name'] = 'combined_sectors'
            df['total_notes'] = f"Sum of emissions from: {', '.join(source_methods)}"
        else:
            # All baseline/derived data
            df['total_method'] = 'baseline'
            df['total_source_name'] = 'baseline_estimates'
            df['total_notes'] = f"Baseline estimates from {len(emission_cols)} sectors"
        
        # Add other provenance fields for total
        df['total_fetched_at'] = datetime.now(timezone.utc).isoformat()
        df['total_confidence'] = 'medium' if direct_emission_cols else 'low'
        
    return df


def validate_realtime(df: pd.DataFrame, policy: dict) -> Dict[str, Any]:
    """
    Validate data against real-time policy requirements.
    
    Args:
        df: Combined dataframe with all data
        policy: Real-time policy configuration from settings.yaml
        
    Returns:
        Dictionary with validation results for each domain
    """
    
    if df.empty:
        return {'status': 'no_data', 'domains': {}}
    
    require_realtime = policy.get('require_realtime', True)
    max_freshness = policy.get('max_freshness_minutes', {})
    
    # Get most recent date for validation (typically what dashboard displays)
    latest_date = df['date'].max()
    latest_data = df[df['date'] == latest_date]
    
    if latest_data.empty:
        return {'status': 'no_recent_data', 'domains': {}}
    
    validation_results = {
        'status': 'ok',
        'require_realtime': require_realtime,
        'latest_date': latest_date,
        'domains': {}
    }
    
    # Check each domain
    domains = ['weather', 'aqi', 'power', 'transport', 'industry', 'buildings', 'waste']
    
    for domain in domains:
        domain_result = _validate_domain(latest_data, domain, require_realtime, max_freshness)
        validation_results['domains'][domain] = domain_result
        
        # Update overall status if any domain fails
        if domain_result['status'] != 'ok':
            validation_results['status'] = 'policy_violations'
    
    return validation_results


def _validate_domain(latest_data: pd.DataFrame, domain: str, require_realtime: bool, 
                     max_freshness: Dict[str, int]) -> Dict[str, Any]:
    """
    Validate a specific domain against real-time policy.
    
    Args:
        latest_data: DataFrame row(s) for latest date
        domain: Domain name (weather, aqi, power, etc.)
        require_realtime: Whether to require method='direct'
        max_freshness: Maximum freshness minutes by domain
        
    Returns:
        Validation result for this domain
    """
    
    # Map domain to expected column prefixes
    domain_mapping = {
        'weather': 'weather',
        'aqi': 'air_quality', 
        'power': 'power_energy',
        'transport': 'transport_emissions',
        'industry': 'industry_emissions', 
        'buildings': 'buildings_emissions',
        'waste': 'waste_emissions'
    }
    
    prefix = domain_mapping.get(domain, domain)
    method_col = f"{prefix}_method"
    freshness_col = f"{prefix}_freshness_sec"
    source_col = f"{prefix}_source_name"
    
    result = {
        'status': 'ok',
        'method': None,
        'freshness_sec': None,
        'freshness_minutes': None,
        'source': None,
        'violations': []
    }
    
    # Check if domain data exists
    if method_col not in latest_data.columns:
        result['status'] = 'no_data'
        result['violations'].append('No data available for domain')
        return result
    
    # Get domain values from latest data
    method_values = latest_data[method_col].dropna()
    if freshness_col in latest_data.columns:
        freshness_values = latest_data[freshness_col].dropna() 
    else:
        freshness_values = pd.Series(dtype=float)
    
    if source_col in latest_data.columns:
        source_values = latest_data[source_col].dropna()
    else:
        source_values = pd.Series(dtype=str)
    
    if len(method_values) == 0:
        result['status'] = 'no_data'
        result['violations'].append('No method data available')
        return result
    
    # Use first available values (could enhance to handle multiple sensors)
    method = method_values.iloc[0]
    freshness_sec = freshness_values.iloc[0] if len(freshness_values) > 0 else None
    source = source_values.iloc[0] if len(source_values) > 0 else None
    
    result['method'] = method
    result['freshness_sec'] = freshness_sec
    result['source'] = source
    
    if freshness_sec is not None:
        result['freshness_minutes'] = freshness_sec / 60
    
    # Check real-time policy violations
    if require_realtime and method != 'direct':
        result['status'] = 'policy_violation'
        result['violations'].append(f"Method '{method}' != 'direct' (realtime policy requires direct)")
    
    # Check freshness policy
    if freshness_sec is not None and domain in max_freshness:
        max_freshness_sec = max_freshness[domain] * 60
        if freshness_sec > max_freshness_sec:
            result['status'] = 'policy_violation' if result['status'] == 'ok' else result['status']
            result['violations'].append(f"Data too stale: {result['freshness_minutes']:.1f} min > {max_freshness[domain]} min limit")
    
    return result


async def save_validation_report(validation_results: Dict[str, Any], output_path: str) -> None:
    """
    Save validation results to JSON file for dashboard consumption.
    
    Args:
        validation_results: Results from validate_realtime()
        output_path: Path to save validation.json
    """
    
    import json
    
    # Add timestamp
    validation_results['validated_at'] = datetime.now(timezone.utc).isoformat()
    
    try:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(validation_results, f, indent=2, default=str)
        
        logger.info(f"Validation report saved to {output_path}")
        
    except Exception as e:
        logger.error(f"Error saving validation report: {e}")
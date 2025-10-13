"""
Test data combination and joining functionality.
"""

import pytest
import pandas as pd
from datetime import datetime, timezone
import sys
import os

# Add parent directory for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from data.combine import _merge_dataframes, _calculate_total_emissions


class TestDataFrameMerging:
    """Test dataframe merging and combination logic."""
    
    def test_simple_merge(self):
        """Test basic merging of two dataframes."""
        
        # Create test dataframes
        weather_df = pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02'],
            'temp_max_c': [25.0, 26.0],
            'source_name': ['open-meteo', 'open-meteo'],
            'method': ['direct', 'direct']
        })
        
        aqi_df = pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02'], 
            'aqi_us': [75, 82],
            'source_name': ['openaq_v3', 'openaq_v3'],
            'method': ['direct', 'direct']
        })
        
        dataframes = {
            'weather': weather_df,
            'air_quality': aqi_df
        }
        
        result = _merge_dataframes(dataframes)
        
        # Check result structure
        assert not result.empty
        assert len(result) == 2  # Two dates
        assert 'date' in result.columns
        assert 'weather_temp_max_c' in result.columns  # Renamed with prefix
        assert 'air_quality_aqi_us' in result.columns  # Renamed with prefix
        
        # Check provenance columns are renamed
        assert 'weather_source_name' in result.columns
        assert 'air_quality_source_name' in result.columns
    
    def test_outer_join_behavior(self):
        """Test that merging uses outer joins to preserve all data."""
        
        # Create dataframes with different date ranges
        weather_df = pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'temp_max_c': [25.0, 26.0, 27.0],
            'method': ['direct', 'direct', 'direct']
        })
        
        aqi_df = pd.DataFrame({
            'date': ['2024-01-02', '2024-01-03', '2024-01-04'],
            'aqi_us': [75, 82, 68],
            'method': ['direct', 'direct', 'direct']
        })
        
        dataframes = {
            'weather': weather_df,
            'air_quality': aqi_df
        }
        
        result = _merge_dataframes(dataframes)
        
        # Should have all dates from both dataframes
        assert len(result) == 4  # Union of all dates
        assert set(result['date'].astype(str)) == {'2024-01-01', '2024-01-02', '2024-01-03', '2024-01-04'}
        
        # Check NaN values where data doesn't exist
        jan_01_row = result[result['date'] == '2024-01-01']
        assert pd.isna(jan_01_row['air_quality_aqi_us'].iloc[0])  # No AQI for this date
        
        jan_04_row = result[result['date'] == '2024-01-04']
        assert pd.isna(jan_04_row['weather_temp_max_c'].iloc[0])  # No weather for this date
    
    def test_empty_dataframe_handling(self):
        """Test handling of empty dataframes in merging."""
        
        # Mix of empty and non-empty dataframes
        weather_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'temp_max_c': [25.0],
            'method': ['direct']
        })
        
        empty_df = pd.DataFrame()
        
        dataframes = {
            'weather': weather_df,
            'air_quality': empty_df,
            'power_energy': empty_df
        }
        
        result = _merge_dataframes(dataframes)
        
        # Should still produce result with weather data
        assert not result.empty
        assert len(result) == 1
        assert 'weather_temp_max_c' in result.columns
        
        # Should not have columns from empty dataframes
        assert not any(col.startswith('air_quality_') for col in result.columns)
    
    def test_column_renaming_logic(self):
        """Test column renaming logic with prefixes."""
        
        # Create dataframe with various column types
        test_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'temp_max_c': [25.0],          # Data column - should get prefix
            'source_name': ['open-meteo'],  # Provenance column - should get prefix
            'method': ['direct'],           # Provenance column - should get prefix  
            'notes': ['Test note']          # Provenance column - should get prefix
        })
        
        dataframes = {'weather': test_df}
        
        result = _merge_dataframes(dataframes)
        
        # Check column renaming
        assert 'date' in result.columns  # Common column preserved
        assert 'weather_temp_max_c' in result.columns  # Data column prefixed
        assert 'weather_source_name' in result.columns  # Provenance column prefixed
        assert 'weather_method' in result.columns  # Provenance column prefixed
        assert 'weather_notes' in result.columns  # Provenance column prefixed


class TestEmissionsCalculation:
    """Test total emissions calculation logic."""
    
    def test_total_emissions_calculation(self):
        """Test calculation of total emissions from sectors."""
        
        # Create test dataframe with sectoral emissions
        test_df = pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02'],
            'power_energy_tco2e': [100.0, 110.0],
            'transport_emissions_tco2e': [200.0, 210.0],
            'industry_emissions_tco2e': [150.0, 160.0],
            'power_energy_method': ['direct', 'direct'],
            'transport_emissions_method': ['baseline', 'baseline'],
            'industry_emissions_method': ['baseline', 'baseline']
        })
        
        result = _calculate_total_emissions(test_df)
        
        # Check total emissions calculation
        assert 'total_tco2e' in result.columns
        assert result['total_tco2e'].iloc[0] == 450.0  # 100 + 200 + 150
        assert result['total_tco2e'].iloc[1] == 480.0  # 110 + 210 + 160
        
        # Check method determination (mixed direct + baseline = derived)
        assert 'total_method' in result.columns
        assert result['total_method'].iloc[0] == 'derived'  # Mixed methods
    
    def test_all_direct_emissions(self):
        """Test total emissions when all sectors are direct."""
        
        test_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'power_energy_tco2e': [100.0],
            'transport_emissions_tco2e': [200.0],
            'power_energy_method': ['direct'],
            'transport_emissions_method': ['direct']
        })
        
        result = _calculate_total_emissions(test_df)
        
        assert result['total_tco2e'].iloc[0] == 300.0
        assert result['total_method'].iloc[0] == 'derived'  # Still derived as it's calculated from inputs
    
    def test_all_baseline_emissions(self):
        """Test total emissions when all sectors are baseline."""
        
        test_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'power_energy_tco2e': [100.0],
            'transport_emissions_tco2e': [200.0],
            'power_energy_method': ['baseline'],
            'transport_emissions_method': ['baseline']
        })
        
        result = _calculate_total_emissions(test_df)
        
        assert result['total_tco2e'].iloc[0] == 300.0
        assert result['total_method'].iloc[0] == 'baseline'  # All baseline sources
    
    def test_missing_emission_columns(self):
        """Test handling when no emission columns exist."""
        
        test_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'temp_max_c': [25.0],
            'aqi_us': [75]
        })
        
        result = _calculate_total_emissions(test_df)
        
        # Should return dataframe unchanged (no emission columns to sum)
        assert 'total_tco2e' not in result.columns
        assert len(result.columns) == len(test_df.columns)
    
    def test_nan_handling_in_emissions(self):
        """Test handling of NaN values in emission calculations."""
        
        test_df = pd.DataFrame({
            'date': ['2024-01-01', '2024-01-02'],
            'power_energy_tco2e': [100.0, None],  # Missing value for second date
            'transport_emissions_tco2e': [200.0, 210.0],
            'power_energy_method': ['direct', 'direct'],
            'transport_emissions_method': ['baseline', 'baseline']
        })
        
        result = _calculate_total_emissions(test_df)
        
        # Should handle NaN by summing only available values
        assert result['total_tco2e'].iloc[0] == 300.0  # 100 + 200
        assert result['total_tco2e'].iloc[1] == 210.0  # 0 + 210 (NaN treated as 0 by pandas sum with skipna=True)


class TestDataIntegration:
    """Test end-to-end data integration scenarios."""
    
    def test_complete_daily_dataset(self):
        """Test creation of complete daily dataset."""
        
        # Simulate data from all modules
        weather_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'temp_max_c': [25.0],
            'humidity_pct': [65],
            'source_name': ['open-meteo'],
            'method': ['direct'],
            'confidence': ['high']
        })
        
        aqi_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'aqi_us': [75],
            'pm25_ugm3': [20.5],
            'source_name': ['openaq_v3'],
            'method': ['direct'],
            'confidence': ['medium']
        })
        
        power_df = pd.DataFrame({
            'date': ['2024-01-01'],
            'power_consumption_mwh': [480000],
            'power_tco2e': [192000],
            'source_name': ['electricitymaps'],
            'method': ['direct'],
            'confidence': ['high']
        })
        
        dataframes = {
            'weather': weather_df,
            'air_quality': aqi_df,
            'power_energy': power_df
        }
        
        # Merge all data
        merged = _merge_dataframes(dataframes)
        
        # Calculate total emissions
        final = _calculate_total_emissions(merged)
        
        # Verify complete dataset
        assert not final.empty
        assert len(final) == 1
        
        # Check all domains represented
        assert 'weather_temp_max_c' in final.columns
        assert 'air_quality_aqi_us' in final.columns
        assert 'power_energy_power_consumption_mwh' in final.columns
        
        # Check provenance preserved
        assert 'weather_method' in final.columns
        assert 'air_quality_method' in final.columns
        assert 'power_energy_method' in final.columns
        
        # Check total emissions calculated
        assert 'total_tco2e' in final.columns
        assert final['total_tco2e'].iloc[0] == 192000  # Only power emissions in this example


if __name__ == "__main__":
    pytest.main([__file__])
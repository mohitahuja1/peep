"""
Test mathematical calculations and integrations in the pipeline.
"""

import pytest
import pandas as pd
from datetime import datetime, timezone
import sys
import os

# Add parent directory for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from data.air_quality import pm25_to_aqi, aqi_to_category
from data.power_energy import _get_carbon_intensity_for_date


class TestAQICalculations:
    """Test air quality index calculations."""
    
    def test_pm25_to_aqi_conversion(self):
        """Test PM2.5 concentration to US AQI conversion."""
        
        # Test known breakpoints
        assert pm25_to_aqi(0.0) == 0
        assert pm25_to_aqi(12.0) == 50
        assert pm25_to_aqi(35.4) == 100
        assert pm25_to_aqi(55.4) == 150
        assert pm25_to_aqi(150.4) == 200
        
        # Test interpolation within ranges
        assert 25 <= pm25_to_aqi(25.0) <= 75  # Should be in moderate range
        assert 100 < pm25_to_aqi(45.0) < 150  # Should be in USG range
        
        # Test extreme values
        assert pm25_to_aqi(600.0) == 500  # Should cap at 500
        
    def test_aqi_category_mapping(self):
        """Test AQI value to category mapping."""
        
        assert aqi_to_category(25) == "Good"
        assert aqi_to_category(75) == "Moderate" 
        assert aqi_to_category(125) == "Unhealthy for Sensitive Groups"
        assert aqi_to_category(175) == "Unhealthy"
        assert aqi_to_category(250) == "Very Unhealthy"
        assert aqi_to_category(450) == "Hazardous"
    
    def test_aqi_edge_cases(self):
        """Test edge cases in AQI calculations."""
        
        # Boundary values
        assert aqi_to_category(50) == "Good"
        assert aqi_to_category(51) == "Moderate"
        assert aqi_to_category(100) == "Moderate"
        assert aqi_to_category(101) == "Unhealthy for Sensitive Groups"


class TestPowerCalculations:
    """Test power and emissions calculations."""
    
    def test_carbon_intensity_lookup(self):
        """Test carbon intensity lookup from dataframe."""
        
        # Create test carbon intensity data
        test_data = [
            {'datetime': '2024-01-01T00:00:00Z', 'carbonIntensity': 400},
            {'datetime': '2024-01-01T01:00:00Z', 'carbonIntensity': 420},
            {'datetime': '2024-01-01T02:00:00Z', 'carbonIntensity': 380},
        ]
        
        df = pd.DataFrame(test_data)
        
        # Test lookup for date with data
        intensity = _get_carbon_intensity_for_date(df, '2024-01-01')
        assert 380 <= intensity <= 420  # Should be average of the three values
        
        # Test lookup for date without data
        intensity_missing = _get_carbon_intensity_for_date(df, '2024-01-02')
        assert intensity_missing == 450.0  # Should return default
        
        # Test empty dataframe
        empty_df = pd.DataFrame()
        intensity_empty = _get_carbon_intensity_for_date(empty_df, '2024-01-01')
        assert intensity_empty == 450.0  # Should return default
    
    def test_mw_to_mwh_integration(self):
        """Test MW to MWh integration calculations."""
        
        # Simulate hourly MW data for a day
        hourly_mw = [1000] * 24  # Constant 1000 MW for 24 hours
        
        # Should integrate to 24,000 MWh for the day
        daily_mwh = sum(hourly_mw)  # 1 hour intervals
        assert daily_mwh == 24000
        
        # Test 15-minute intervals (96 intervals per day)
        quarterly_mw = [1000] * 96  # 1000 MW for each 15-min interval
        hours_per_interval = 24 / 96  # 0.25 hours per interval
        daily_mwh_quarterly = sum(quarterly_mw) * hours_per_interval
        assert daily_mwh_quarterly == 24000
    
    def test_emissions_calculation(self):
        """Test CO2 emissions calculation from power consumption."""
        
        # Test data: 1000 MWh consumption, 400 gCO2/kWh intensity
        consumption_mwh = 1000
        carbon_intensity_gco2_kwh = 400
        
        # Convert MWh to kWh and calculate emissions in tonnes
        expected_emissions_tonnes = (consumption_mwh * 1000 * carbon_intensity_gco2_kwh) / 1_000_000
        assert expected_emissions_tonnes == 400.0  # tonnes CO2
        
        # Test with different values
        consumption_mwh_2 = 500
        carbon_intensity_2 = 300
        emissions_2 = (consumption_mwh_2 * 1000 * carbon_intensity_2) / 1_000_000
        assert emissions_2 == 150.0  # tonnes CO2


class TestDataValidation:
    """Test data validation and quality checks."""
    
    def test_freshness_calculation(self):
        """Test data freshness calculation."""
        
        observed_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        fetched_time = datetime(2024, 1, 1, 12, 30, 0, tzinfo=timezone.utc)
        
        freshness_seconds = (fetched_time - observed_time).total_seconds()
        assert freshness_seconds == 1800  # 30 minutes = 1800 seconds
        
        freshness_minutes = freshness_seconds / 60
        assert freshness_minutes == 30.0
    
    def test_confidence_scoring(self):
        """Test confidence level determination."""
        
        # Test sensor count based confidence
        def calculate_confidence(sensor_count, coverage_pct=100):
            if sensor_count >= 3 and coverage_pct >= 80:
                return 'high'
            elif sensor_count >= 1 and coverage_pct >= 50:
                return 'medium'
            else:
                return 'low'
        
        assert calculate_confidence(5, 90) == 'high'
        assert calculate_confidence(2, 70) == 'medium'
        assert calculate_confidence(1, 30) == 'low'
        assert calculate_confidence(0, 100) == 'low'


if __name__ == "__main__":
    pytest.main([__file__])
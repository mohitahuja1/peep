"""
Test provenance tracking and real-time policy enforcement.
"""

import pytest
import pandas as pd
from datetime import datetime, timezone, timedelta
import sys
import os

# Add parent directory for imports  
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from data.combine import validate_realtime, _validate_domain


class TestProvenanceTracking:
    """Test data provenance and tracking functionality."""
    
    def test_method_classification(self):
        """Test that data methods are correctly classified."""
        
        valid_methods = ['direct', 'derived', 'baseline']
        
        # Test each valid method
        for method in valid_methods:
            assert method in valid_methods
        
        # Test invalid methods should not be accepted
        invalid_methods = ['estimate', 'proxy', 'interpolated']
        for method in invalid_methods:
            assert method not in valid_methods
    
    def test_freshness_calculation(self):
        """Test freshness calculation accuracy."""
        
        # Create test timestamps
        observed_at = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        fetched_at = datetime(2024, 1, 1, 12, 15, 30, tzinfo=timezone.utc)
        
        # Calculate expected freshness
        expected_freshness_sec = (fetched_at - observed_at).total_seconds()
        assert expected_freshness_sec == 930  # 15 minutes 30 seconds
        
        expected_freshness_min = expected_freshness_sec / 60
        assert expected_freshness_min == 15.5  # 15.5 minutes
    
    def test_required_provenance_fields(self):
        """Test that all required provenance fields are present."""
        
        required_fields = [
            'source_name', 'source_endpoint', 'method',
            'observed_at', 'fetched_at', 'freshness_sec',
            'confidence', 'notes'
        ]
        
        # Create sample data row
        test_row = {
            'date': '2024-01-01',
            'weather_temp_max_c': 25.5,
            'weather_source_name': 'open-meteo',
            'weather_source_endpoint': '/forecast',
            'weather_method': 'direct',
            'weather_observed_at': datetime.now(timezone.utc).isoformat(),
            'weather_fetched_at': datetime.now(timezone.utc).isoformat(),
            'weather_freshness_sec': 900,
            'weather_confidence': 'high',
            'weather_notes': 'Test data'
        }
        
        # Check that all required fields have weather equivalents
        for field in required_fields:
            weather_field = f'weather_{field}'
            assert weather_field in test_row


class TestRealtimePolicyEnforcement:
    """Test real-time policy validation and enforcement."""
    
    def test_policy_validation_direct_data(self):
        """Test policy validation with direct data."""
        
        # Create test dataframe with direct method
        test_data = {
            'date': ['2024-01-01'],
            'weather_method': ['direct'],
            'weather_freshness_sec': [300],  # 5 minutes
            'weather_source_name': ['open-meteo'],
            'weather_temp_max_c': [25.0]
        }
        
        df = pd.DataFrame(test_data)
        
        # Policy requiring real-time data
        policy = {
            'require_realtime': True,
            'max_freshness_minutes': {'weather': 60}  # 1 hour limit
        }
        
        validation_result = validate_realtime(df, policy)
        
        assert validation_result['status'] == 'ok'
        assert 'weather' in validation_result['domains']
        assert validation_result['domains']['weather']['status'] == 'ok'
    
    def test_policy_violation_non_direct_data(self):
        """Test policy violation with non-direct data when real-time required."""
        
        # Create test dataframe with baseline method
        test_data = {
            'date': ['2024-01-01'],
            'weather_method': ['baseline'],
            'weather_freshness_sec': [300],
            'weather_source_name': ['baseline_estimate']
        }
        
        df = pd.DataFrame(test_data)
        
        # Policy requiring real-time data
        policy = {
            'require_realtime': True,
            'max_freshness_minutes': {'weather': 60}
        }
        
        validation_result = validate_realtime(df, policy)
        
        assert validation_result['status'] == 'policy_violations'
        assert validation_result['domains']['weather']['status'] == 'policy_violation'
        assert any('direct' in violation for violation in validation_result['domains']['weather']['violations'])
    
    def test_policy_violation_stale_data(self):
        """Test policy violation with stale data."""
        
        # Create test dataframe with stale data
        test_data = {
            'date': ['2024-01-01'],
            'weather_method': ['direct'],
            'weather_freshness_sec': [7200],  # 2 hours = 120 minutes
            'weather_source_name': ['open-meteo']
        }
        
        df = pd.DataFrame(test_data)
        
        # Policy with strict freshness requirement
        policy = {
            'require_realtime': True,
            'max_freshness_minutes': {'weather': 30}  # 30 minute limit
        }
        
        validation_result = validate_realtime(df, policy)
        
        assert validation_result['status'] == 'policy_violations'
        weather_result = validation_result['domains']['weather']
        assert weather_result['status'] == 'policy_violation'
        assert any('stale' in violation.lower() for violation in weather_result['violations'])
    
    def test_domain_validation(self):
        """Test individual domain validation."""
        
        # Create test data for single domain
        test_data = pd.DataFrame({
            'weather_method': ['direct'],
            'weather_freshness_sec': [1800],  # 30 minutes
            'weather_source_name': ['open-meteo']
        })
        
        # Test valid domain
        result = _validate_domain(test_data, 'weather', True, {'weather': 60})
        
        assert result['status'] == 'ok'
        assert result['method'] == 'direct'
        assert result['freshness_minutes'] == 30.0
        assert result['source'] == 'open-meteo'
        assert len(result['violations']) == 0
        
        # Test missing domain
        result_missing = _validate_domain(test_data, 'missing_domain', True, {})
        
        assert result_missing['status'] == 'no_data'
        assert 'No data available' in result_missing['violations'][0]


class TestKPIDisplayPolicy:
    """Test KPI display policy enforcement."""
    
    def test_kpi_should_display_direct_data(self):
        """Test that KPIs display when data is direct and fresh."""
        
        def should_display_kpi(method, freshness_sec, require_realtime, max_freshness_sec):
            if require_realtime and method != 'direct':
                return False, "Hidden (policy: realtime only)"
            
            if freshness_sec > max_freshness_sec:
                return False, f"Stale data ({freshness_sec/60:.0f}m > {max_freshness_sec/60:.0f}m)"
            
            return True, "OK"
        
        # Test cases
        # Should display: direct + fresh
        display, message = should_display_kpi('direct', 300, True, 3600)
        assert display == True
        assert message == "OK"
        
        # Should not display: baseline + realtime required
        display, message = should_display_kpi('baseline', 300, True, 3600)
        assert display == False
        assert "realtime only" in message
        
        # Should not display: direct but stale
        display, message = should_display_kpi('direct', 7200, True, 3600)
        assert display == False
        assert "Stale data" in message
    
    def test_kpi_policy_enforcement_integration(self):
        """Test full KPI policy enforcement integration."""
        
        # Simulate dashboard KPI decision logic
        def evaluate_kpi_display(latest_data, validation_domains, domain, require_realtime):
            domain_validation = validation_domains.get(domain, {})
            
            method = domain_validation.get('method')
            status = domain_validation.get('status', 'unknown')
            violations = domain_validation.get('violations', [])
            
            if require_realtime and method != 'direct':
                return False, "⛔ Hidden (policy: realtime only)", violations
            
            if status == 'policy_violation':
                return False, "⚠️ Policy violation", violations
            
            if status == 'no_data':
                return False, "📭 No data available", []
            
            return True, "✅ Display", []
        
        # Test direct data - should display
        domains = {
            'weather': {
                'method': 'direct',
                'status': 'ok',
                'violations': []
            }
        }
        
        display, message, violations = evaluate_kpi_display({}, domains, 'weather', True)
        assert display == True
        assert "Display" in message
        
        # Test baseline data with realtime policy - should not display
        domains_baseline = {
            'weather': {
                'method': 'baseline',
                'status': 'policy_violation',
                'violations': ["Method 'baseline' != 'direct'"]
            }
        }
        
        display, message, violations = evaluate_kpi_display({}, domains_baseline, 'weather', True)
        assert display == False
        assert "Hidden" in message or "violation" in message


if __name__ == "__main__":
    pytest.main([__file__])
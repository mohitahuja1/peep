import requests
import sys
from datetime import datetime
import json

class DubaiEnvironmentalAPITester:
    def __init__(self, base_url="https://eco-dubai-monitor.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def run_test(self, name, method, endpoint, expected_status, params=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=params, headers=headers, timeout=30)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                
                # Try to parse JSON response
                try:
                    json_data = response.json()
                    if isinstance(json_data, list) and len(json_data) > 0:
                        print(f"   📊 Returned {len(json_data)} data points")
                    elif isinstance(json_data, dict):
                        print(f"   📊 Returned data keys: {list(json_data.keys())}")
                except:
                    print(f"   📊 Response length: {len(response.text)} chars")
                    
                return True, response.json() if response.text else {}
            else:
                self.tests_passed += 0
                error_msg = f"Expected {expected_status}, got {response.status_code}"
                print(f"❌ Failed - {error_msg}")
                print(f"   Response: {response.text[:200]}...")
                self.failed_tests.append({
                    "test": name,
                    "endpoint": endpoint,
                    "error": error_msg,
                    "response": response.text[:200]
                })
                return False, {}

        except requests.exceptions.Timeout:
            error_msg = "Request timeout (30s)"
            print(f"❌ Failed - {error_msg}")
            self.failed_tests.append({
                "test": name,
                "endpoint": endpoint,
                "error": error_msg
            })
            return False, {}
        except Exception as e:
            error_msg = f"Error: {str(e)}"
            print(f"❌ Failed - {error_msg}")
            self.failed_tests.append({
                "test": name,
                "endpoint": endpoint,
                "error": error_msg
            })
            return False, {}

    def test_root_endpoint(self):
        """Test API root endpoint"""
        return self.run_test("API Root", "GET", "", 200)

    def test_dashboard_stats(self):
        """Test dashboard statistics endpoint"""
        success, response = self.run_test("Dashboard Stats", "GET", "dashboard/stats", 200)
        
        if success and response:
            # Validate required fields
            required_fields = [
                'current_temperature', 'current_aqi', 'aqi_category',
                'energy_consumption_today', 'emissions_today', 'renewable_percentage',
                'temperature_trend', 'aqi_trend'
            ]
            
            missing_fields = [field for field in required_fields if field not in response]
            if missing_fields:
                print(f"   ⚠️  Missing fields: {missing_fields}")
                return False
            else:
                print(f"   ✅ All required fields present")
                print(f"   📊 Current temp: {response.get('current_temperature')}°C")
                print(f"   📊 Current AQI: {response.get('current_aqi')} ({response.get('aqi_category')})")
                print(f"   📊 Energy: {response.get('energy_consumption_today')} MW")
                print(f"   📊 Emissions: {response.get('emissions_today')} tons")
        
        return success

    def test_temperature_historical(self):
        """Test temperature historical data endpoint"""
        # Test different time ranges and granularities
        test_cases = [
            {"days": 7, "granularity": "daily"},
            {"days": 30, "granularity": "daily"},
            {"days": 90, "granularity": "weekly"},
            {"days": 365, "granularity": "monthly"},
            {"days": 1825, "granularity": "monthly"}  # 5 years
        ]
        
        all_passed = True
        for case in test_cases:
            success, response = self.run_test(
                f"Temperature Historical ({case['days']} days, {case['granularity']})",
                "GET",
                "temperature/historical",
                200,
                params=case
            )
            
            if success and response:
                # Validate data structure
                if isinstance(response, list) and len(response) > 0:
                    first_item = response[0]
                    required_fields = ['id', 'timestamp', 'temperature', 'feels_like', 'humidity', 'location']
                    missing_fields = [field for field in required_fields if field not in first_item]
                    if missing_fields:
                        print(f"   ⚠️  Missing fields in data: {missing_fields}")
                        all_passed = False
                else:
                    print(f"   ⚠️  Expected list with data, got: {type(response)}")
                    all_passed = False
            else:
                all_passed = False
        
        return all_passed

    def test_aqi_historical(self):
        """Test AQI historical data endpoint"""
        success, response = self.run_test(
            "AQI Historical (30 days, daily)",
            "GET",
            "aqi/historical",
            200,
            params={"days": 30, "granularity": "daily"}
        )
        
        if success and response:
            if isinstance(response, list) and len(response) > 0:
                first_item = response[0]
                required_fields = ['id', 'timestamp', 'aqi', 'pm25', 'pm10', 'co', 'no2', 'so2', 'o3', 'category', 'location']
                missing_fields = [field for field in required_fields if field not in first_item]
                if missing_fields:
                    print(f"   ⚠️  Missing fields in AQI data: {missing_fields}")
                    return False
                else:
                    print(f"   ✅ AQI data structure valid")
                    print(f"   📊 Sample AQI: {first_item.get('aqi')} ({first_item.get('category')})")
        
        return success

    def test_energy_historical(self):
        """Test energy historical data endpoint"""
        success, response = self.run_test(
            "Energy Historical (30 days, daily)",
            "GET",
            "energy/historical",
            200,
            params={"days": 30, "granularity": "daily"}
        )
        
        if success and response:
            if isinstance(response, list) and len(response) > 0:
                first_item = response[0]
                required_fields = ['id', 'timestamp', 'total_consumption', 'renewable_percentage', 'peak_demand', 'residential', 'commercial', 'industrial']
                missing_fields = [field for field in required_fields if field not in first_item]
                if missing_fields:
                    print(f"   ⚠️  Missing fields in energy data: {missing_fields}")
                    return False
                else:
                    print(f"   ✅ Energy data structure valid")
                    print(f"   📊 Sample consumption: {first_item.get('total_consumption')} MW")
                    print(f"   📊 Renewable %: {first_item.get('renewable_percentage')}%")
        
        return success

    def test_emissions_historical(self):
        """Test emissions historical data endpoint"""
        success, response = self.run_test(
            "Emissions Historical (30 days, daily)",
            "GET",
            "emissions/historical",
            200,
            params={"days": 30, "granularity": "daily"}
        )
        
        if success and response:
            if isinstance(response, list) and len(response) > 0:
                first_item = response[0]
                required_fields = ['id', 'timestamp', 'co2_emissions', 'transport_emissions', 'industrial_emissions', 'building_emissions', 'renewable_offset']
                missing_fields = [field for field in required_fields if field not in first_item]
                if missing_fields:
                    print(f"   ⚠️  Missing fields in emissions data: {missing_fields}")
                    return False
                else:
                    print(f"   ✅ Emissions data structure valid")
                    print(f"   📊 Sample CO2: {first_item.get('co2_emissions')} tons")
        
        return success

    def test_comparative_metrics(self):
        """Test comparative metrics endpoint"""
        success, response = self.run_test(
            "Comparative Metrics",
            "GET",
            "compare/metrics",
            200,
            params={"days": 30, "metrics": "temperature,aqi,energy,emissions"}
        )
        
        if success and response:
            expected_metrics = ['temperature', 'aqi', 'energy', 'emissions']
            missing_metrics = [metric for metric in expected_metrics if metric not in response]
            if missing_metrics:
                print(f"   ⚠️  Missing metrics: {missing_metrics}")
                return False
            else:
                print(f"   ✅ All metrics present")
                for metric in expected_metrics:
                    metric_data = response[metric]
                    if 'timestamps' in metric_data and 'values' in metric_data:
                        print(f"   📊 {metric}: {len(metric_data['values'])} data points")
                    else:
                        print(f"   ⚠️  Invalid structure for {metric}")
                        return False
        
        return success

    def test_invalid_endpoints(self):
        """Test invalid endpoints return proper error codes"""
        invalid_tests = [
            ("Invalid Endpoint", "GET", "nonexistent", 404, None),
            ("Invalid Granularity", "GET", "temperature/historical", 422, {"days": 30, "granularity": "invalid"}),
            ("Invalid Days Range", "GET", "temperature/historical", 422, {"days": 10000, "granularity": "daily"})
        ]
        
        all_passed = True
        for test_name, method, endpoint, expected_status, params in invalid_tests:
            success, _ = self.run_test(test_name, method, endpoint, expected_status, params)
            if not success:
                all_passed = False
        
        return all_passed

def main():
    print("🌍 Dubai Environmental Monitor API Testing")
    print("=" * 50)
    
    tester = DubaiEnvironmentalAPITester()
    
    # Run all tests
    test_results = []
    
    print("\n📡 Testing API Connectivity...")
    test_results.append(("API Root", tester.test_root_endpoint()))
    
    print("\n📊 Testing Dashboard Endpoints...")
    test_results.append(("Dashboard Stats", tester.test_dashboard_stats()))
    
    print("\n🌡️ Testing Temperature Data...")
    test_results.append(("Temperature Historical", tester.test_temperature_historical()))
    
    print("\n💨 Testing Air Quality Data...")
    test_results.append(("AQI Historical", tester.test_aqi_historical()))
    
    print("\n⚡ Testing Energy Data...")
    test_results.append(("Energy Historical", tester.test_energy_historical()))
    
    print("\n🏭 Testing Emissions Data...")
    test_results.append(("Emissions Historical", tester.test_emissions_historical()))
    
    print("\n📈 Testing Comparative Metrics...")
    test_results.append(("Comparative Metrics", tester.test_comparative_metrics()))
    
    print("\n❌ Testing Error Handling...")
    test_results.append(("Error Handling", tester.test_invalid_endpoints()))
    
    # Print final results
    print("\n" + "=" * 50)
    print("📋 FINAL TEST RESULTS")
    print("=" * 50)
    
    passed_tests = []
    failed_tests = []
    
    for test_name, result in test_results:
        if result:
            passed_tests.append(test_name)
            print(f"✅ {test_name}")
        else:
            failed_tests.append(test_name)
            print(f"❌ {test_name}")
    
    print(f"\n📊 Summary: {tester.tests_passed}/{tester.tests_run} tests passed")
    print(f"📊 Success Rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if tester.failed_tests:
        print(f"\n❌ Failed Tests Details:")
        for failed_test in tester.failed_tests:
            print(f"   • {failed_test['test']}: {failed_test['error']}")
    
    # Return appropriate exit code
    return 0 if len(failed_tests) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
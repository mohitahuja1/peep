import asyncio
import aiohttp
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Union
import os
# Using direct API calls instead of openaq library for better compatibility
import random
import math

logger = logging.getLogger(__name__)

class RealEnvironmentalData:
    """Real API integration for environmental data"""
    
    def __init__(self):
        self.openaq_token = os.environ.get('OPENAQ_TOKEN')
        self.electricitymaps_token = os.environ.get('ELECTRICITYMAPS_TOKEN', '').strip()
        self.electricitymaps_base = os.environ.get('ELECTRICITYMAPS_BASE', 'https://api.electricitymap.org')
        self.electricitymaps_zone = os.environ.get('ELECTRICITYMAPS_ZONE', 'AE')
        self.session: Optional[aiohttp.ClientSession] = None
        
    async def __aenter__(self):
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.disconnect()
    
    async def connect(self):
        """Initialize HTTP session"""
        if not self.session:
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(timeout=timeout)
            logger.info("Real API clients connected")
    
    async def disconnect(self):
        """Close HTTP session"""
        if self.session:
            await self.session.close()
            logger.info("Real API clients disconnected")

    async def get_real_air_quality_data(self) -> dict:
        """Get real air quality data from OpenAQ v3 API for Dubai area"""
        try:
            if not self.openaq_token:
                logger.warning("No OpenAQ API key available, using fallback data")
                return self._generate_fallback_aqi_data()
            
            # Use the correct OpenAQ v3 API structure
            base_url = "https://api.openaq.org/v3"
            headers = {"x-api-key": self.openaq_token}
            
            # Get locations near Dubai coordinates
            locations_url = f"{base_url}/locations"
            params = {
                "coordinates": "25.2048,55.2708",
                "radius": 25000,  # 25km radius 
                "limit": 5,
                "sort_order": "desc"
            }
            
            async with self.session.get(locations_url, params=params, headers=headers) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.warning(f"OpenAQ locations API returned status {response.status}: {error_text}")
                    return self._generate_fallback_aqi_data()
                
                locations_data = await response.json()
                locations = locations_data.get("results", [])
                
                if not locations:
                    logger.warning("No OpenAQ locations found near Dubai")
                    return self._generate_fallback_aqi_data()
                
                logger.info(f"Found {len(locations)} OpenAQ locations near Dubai")
                
                # Get the latest measurements for the first location
                location = locations[0]
                location_id = location.get("id")
                location_name = location.get("name", "Dubai Area")
                
                # First get sensors to understand parameters
                sensors_url = f"{base_url}/locations/{location_id}/sensors"
                
                async with self.session.get(sensors_url, headers=headers) as sensors_response:
                    if sensors_response.status != 200:
                        logger.warning(f"OpenAQ sensors API returned status {sensors_response.status}")
                        return self._generate_fallback_aqi_data()
                    
                    sensors_data = await sensors_response.json()
                    sensors = sensors_data.get("results", [])
                    
                    if not sensors:
                        logger.warning(f"No sensors found for {location_name}")
                        return self._generate_fallback_aqi_data()
                    
                    # Create sensor ID to parameter mapping
                    sensor_params = {}
                    air_quality_params = ['pm25', 'pm10', 'no2', 'so2', 'o3', 'co']
                    
                    for sensor in sensors:
                        sensor_id = sensor.get("id")
                        parameter = sensor.get("parameter", {})
                        param_name = parameter.get("name", "").lower()
                        param_units = parameter.get("units", "")
                        
                        if param_name in air_quality_params and sensor_id:
                            sensor_params[sensor_id] = {
                                'name': param_name,
                                'units': param_units
                            }
                    
                    if not sensor_params:
                        logger.warning(f"No air quality sensors found for {location_name}")
                        fallback_data = self._generate_fallback_aqi_data()
                        fallback_data["source"] = f"Fallback Data (No AQ sensors at {location_name})"
                        return fallback_data
                    
                    # Get latest measurements for this location
                    latest_url = f"{base_url}/locations/{location_id}/latest"
                    
                    async with self.session.get(latest_url, headers=headers) as latest_response:
                        if latest_response.status != 200:
                            logger.warning(f"OpenAQ latest measurements returned status {latest_response.status}")
                            return self._generate_fallback_aqi_data()
                        
                        latest_data = await latest_response.json()
                        measurements = latest_data.get("results", [])
                        
                        if not measurements:
                            logger.warning(f"No latest measurements available for {location_name}")
                            return self._generate_fallback_aqi_data()
                        
                        # Process real measurements using sensor parameter mapping
                        latest_by_parameter = {}
                        
                        for measurement in measurements:
                            sensor_id = measurement.get("sensorsId")
                            value = measurement.get("value")
                            datetime_info = measurement.get("datetime", {})
                            
                            if sensor_id in sensor_params and value is not None and datetime_info:
                                try:
                                    measurement_date = datetime.fromisoformat(
                                        datetime_info.get("utc", "").replace("Z", "+00:00")
                                    )
                                    
                                    param_info = sensor_params[sensor_id]
                                    param_name = param_info['name']
                                    
                                    latest_by_parameter[param_name] = {
                                        'value': float(value),
                                        'unit': param_info['units'],
                                        'date': measurement_date,
                                        'location': location_name,
                                        'sensor_id': sensor_id
                                    }
                                    
                                except (ValueError, TypeError) as e:
                                    logger.warning(f"Error parsing measurement data for sensor {sensor_id}: {e}")
                                    continue
                    
                    if not latest_by_parameter:
                        logger.warning("No valid parameter measurements found")
                        fallback_data = self._generate_fallback_aqi_data()
                        fallback_data["source"] = f"Fallback Data (OpenAQ location found: {location_name})"
                        return fallback_data
                    
                    # Calculate AQI from real measurements
                    aqi_data = self._calculate_aqi_from_measurements(latest_by_parameter)
                    aqi_data["source"] = f"OpenAQ API v3 - Real Data from {location_name}"
                    aqi_data["location"] = location_name
                    aqi_data["parameters_found"] = list(latest_by_parameter.keys())
                    
                    logger.info(f"✅ Retrieved REAL air quality data with {len(latest_by_parameter)} parameters from {location_name}")
                    logger.info(f"Parameters: {list(latest_by_parameter.keys())}")
                    
                    return aqi_data
            
        except Exception as e:
            logger.error(f"Error fetching real air quality data: {e}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            # Fall back to realistic mock data
            fallback_data = self._generate_fallback_aqi_data()
            fallback_data["source"] = f"Fallback Data (OpenAQ API Error: {str(e)})"
            return fallback_data
    
    def _calculate_aqi_from_measurements(self, measurements: dict) -> dict:
        """Calculate AQI from real measurements using US EPA standard"""
        
        # US EPA AQI breakpoints for PM2.5
        pm25_breakpoints = [
            (0.0, 12.0, 0, 50),      # Good
            (12.1, 35.4, 51, 100),   # Moderate
            (35.5, 55.4, 101, 150),  # Unhealthy for Sensitive Groups
            (55.5, 150.4, 151, 200), # Unhealthy
            (150.5, 250.4, 201, 300), # Very Unhealthy
            (250.5, 350.4, 301, 400), # Hazardous
            (350.5, 500.4, 401, 500)  # Hazardous
        ]
        
        def calculate_aqi(concentration, breakpoints):
            for bp_low, bp_high, aqi_low, aqi_high in breakpoints:
                if bp_low <= concentration <= bp_high:
                    aqi = ((aqi_high - aqi_low) / (bp_high - bp_low)) * (concentration - bp_low) + aqi_low
                    return round(aqi)
            return 500  # Hazardous if above all breakpoints
        
        # Use PM2.5 for primary AQI calculation if available
        primary_aqi = 50  # Default moderate
        category = "Moderate"
        
        if 'pm25' in measurements:
            pm25_value = measurements['pm25']['value']
            primary_aqi = calculate_aqi(pm25_value, pm25_breakpoints)
        elif 'pm10' in measurements:
            # Estimate PM2.5 from PM10 (rough approximation)
            pm10_value = measurements['pm10']['value']
            estimated_pm25 = pm10_value * 0.6  # Rough conversion
            primary_aqi = calculate_aqi(estimated_pm25, pm25_breakpoints)
        
        # Determine category
        if primary_aqi <= 50:
            category = "Good"
        elif primary_aqi <= 100:
            category = "Moderate"
        elif primary_aqi <= 150:
            category = "Unhealthy for Sensitive Groups"
        elif primary_aqi <= 200:
            category = "Unhealthy"
        elif primary_aqi <= 300:
            category = "Very Unhealthy"
        else:
            category = "Hazardous"
        
        return {
            "aqi": primary_aqi,
            "category": category,
            "pm25": measurements.get('pm25', {}).get('value', 0),
            "pm10": measurements.get('pm10', {}).get('value', 0),
            "co": measurements.get('co', {}).get('value', 0),
            "no2": measurements.get('no2', {}).get('value', 0),
            "so2": measurements.get('so2', {}).get('value', 0),
            "o3": measurements.get('o3', {}).get('value', 0),
            "last_updated": max([m['date'] for m in measurements.values()]) if measurements else datetime.now(timezone.utc),
            "source": "OpenAQ API"
        }
    
    def _generate_fallback_aqi_data(self) -> dict:
        """Generate realistic Dubai AQI data when API is unavailable"""
        now = datetime.now(timezone.utc)
        month = now.month
        hour = now.hour
        
        # Dubai AQI patterns: worse during summer, rush hours
        if month in [6, 7, 8, 9]:  # Summer months
            base_aqi = random.randint(80, 150)
        elif month in [12, 1, 2]:  # Winter months
            base_aqi = random.randint(40, 90)
        else:
            base_aqi = random.randint(50, 120)
        
        # Rush hour effect
        if hour in [7, 8, 9] or hour in [17, 18, 19]:
            base_aqi += random.randint(10, 30)
        
        # Determine category
        if base_aqi <= 50:
            category = "Good"
        elif base_aqi <= 100:
            category = "Moderate"
        elif base_aqi <= 150:
            category = "Unhealthy for Sensitive Groups"
        elif base_aqi <= 200:
            category = "Unhealthy"
        else:
            category = "Very Unhealthy"
        
        return {
            "aqi": base_aqi,
            "category": category,
            "pm25": base_aqi * 0.4 + random.uniform(-5, 5),
            "pm10": base_aqi * 0.6 + random.uniform(-5, 10),
            "co": round(random.uniform(0.5, 2.5), 2),
            "no2": round(random.uniform(10, 40), 2),
            "so2": round(random.uniform(5, 20), 2),
            "o3": round(random.uniform(20, 80), 2),
            "last_updated": now,
            "source": "Fallback Data (OpenAQ unavailable)"
        }

    async def get_real_weather_data(self, latitude: float = 25.2048, longitude: float = 55.2708) -> dict:
        """Get real weather data from Open-Meteo API"""
        try:
            url = "https://api.open-meteo.com/v1/forecast"
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,pressure_msl,weather_code",
                "timezone": "auto"
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    raise Exception(f"Weather API request failed with status {response.status}")
                
                data = await response.json()
                current = data["current"]
                
                # Weather condition descriptions
                weather_descriptions = {
                    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
                    45: "Fog", 51: "Light drizzle", 61: "Slight rain", 63: "Moderate rain",
                    80: "Rain showers", 95: "Thunderstorm"
                }
                
                weather_code = current.get("weather_code", 0)
                weather_desc = weather_descriptions.get(weather_code, "Unknown")
                
                # Calculate feels like temperature (heat index approximation)
                temp = current.get("temperature_2m", 25)
                humidity = current.get("relative_humidity_2m", 50)
                feels_like = temp + (humidity - 50) * 0.1  # Simplified calculation
                
                return {
                    "temperature": temp,
                    "feels_like": round(feels_like, 1),
                    "humidity": int(humidity),
                    "wind_speed": current.get("wind_speed_10m", 0),
                    "wind_direction": current.get("wind_direction_10m", 0),
                    "pressure": current.get("pressure_msl", 1013),
                    "weather_description": weather_desc,
                    "weather_code": weather_code,
                    "last_updated": datetime.now(timezone.utc),
                    "source": "Open-Meteo API"
                }
                
        except Exception as e:
            logger.error(f"Error fetching real weather data: {e}")
            # Fall back to realistic mock data
            return self._generate_fallback_weather_data()
    
    def _generate_fallback_weather_data(self) -> dict:
        """Generate realistic Dubai weather data when API is unavailable"""
        now = datetime.now(timezone.utc)
        month = now.month
        hour = now.hour
        
        # Dubai temperature patterns
        monthly_avg_temp = {
            1: 19, 2: 21, 3: 25, 4: 30, 5: 35, 6: 38,
            7: 40, 8: 40, 9: 37, 10: 33, 11: 27, 12: 22
        }
        
        base_temp = monthly_avg_temp[month]
        
        # Daily variation
        if 6 <= hour <= 18:  # Day
            temp_variation = 5 * math.sin((hour - 6) * math.pi / 12)
        else:  # Night
            temp_variation = -3 + random.uniform(-2, 2)
        
        temperature = base_temp + temp_variation + random.uniform(-3, 3)
        feels_like = temperature + random.uniform(0, 5)
        humidity = max(20, min(85, 60 - (temperature - 25) * 0.8 + random.uniform(-15, 15)))
        
        return {
            "temperature": round(temperature, 1),
            "feels_like": round(feels_like, 1),
            "humidity": int(humidity),
            "wind_speed": round(random.uniform(5, 25), 1),
            "wind_direction": random.randint(0, 360),
            "pressure": round(random.uniform(1010, 1020), 1),
            "weather_description": random.choice(["Clear sky", "Partly cloudy", "Sunny"]),
            "weather_code": random.choice([0, 1, 2]),
            "last_updated": now,
            "source": "Fallback Data (Weather API unavailable)"
        }

    async def get_real_energy_data(self) -> dict:
        """Get real energy consumption data from ElectricityMap for UAE"""
        try:
            if not self.electricitymaps_token:
                logger.warning("No ElectricityMaps API key available, using enhanced model")
                enhanced_data = self._generate_enhanced_energy_data()
                enhanced_data["source"] = "Enhanced Dubai Energy Model (ElectricityMaps token required for real data)"
                return enhanced_data
            
            headers = {"auth-token": self.electricitymaps_token}
            
            # Get power breakdown data for UAE
            power_url = f"{self.electricitymaps_base}/v3/power-breakdown/latest?zone={self.electricitymaps_zone}"
            carbon_url = f"{self.electricitymaps_base}/v3/carbon-intensity/latest?zone={self.electricitymaps_zone}"
            
            # Fetch power breakdown data
            async with self.session.get(power_url, headers=headers) as power_response:
                if power_response.status != 200:
                    error_text = await power_response.text()
                    logger.warning(f"ElectricityMaps power breakdown API returned status {power_response.status}: {error_text}")
                    enhanced_data = self._generate_enhanced_energy_data()
                    
                    if power_response.status == 401:
                        enhanced_data["source"] = "Enhanced Dubai Energy Model (ElectricityMaps: UAE zone access requires Pro subscription)"
                    else:
                        enhanced_data["source"] = f"Enhanced Dubai Energy Model (ElectricityMaps API Error: {power_response.status})"
                    return enhanced_data
                
                power_data = await power_response.json()
                
                # Fetch carbon intensity data
                carbon_intensity = 450  # Default fallback
                try:
                    async with self.session.get(carbon_url, headers=headers) as carbon_response:
                        if carbon_response.status == 200:
                            carbon_data = await carbon_response.json()
                            carbon_intensity = carbon_data.get("carbonIntensity", 450)
                except Exception as e:
                    logger.warning(f"Could not fetch carbon intensity: {e}")
                
                # Extract real energy data from ElectricityMaps response
                total_consumption = power_data.get("powerConsumptionTotal", 0)  # MW
                total_production = power_data.get("powerProductionTotal", 0)  # MW
                production_breakdown = power_data.get("powerProductionBreakdown", {})
                consumption_breakdown = power_data.get("powerConsumptionBreakdown", {})
                
                # Get renewable and fossil-free percentages
                renewable_percentage = power_data.get("renewablePercentage", 0) * 100 if power_data.get("renewablePercentage") else 0
                fossil_free_percentage = power_data.get("fossilFreePercentage", 0) * 100 if power_data.get("fossilFreePercentage") else 0
                
                # Extract production by source from breakdown
                gas_generation = production_breakdown.get("gas", 0)
                solar_generation = production_breakdown.get("solar", 0)
                nuclear_generation = production_breakdown.get("nuclear", 0)
                oil_generation = production_breakdown.get("oil", 0)
                wind_generation = production_breakdown.get("wind", 0)
                
                # Calculate sectoral breakdown using consumption breakdown if available
                residential = consumption_breakdown.get("residential", total_consumption * 0.42)
                commercial = consumption_breakdown.get("commercial", total_consumption * 0.33)
                industrial = consumption_breakdown.get("industrial", total_consumption * 0.25)
                
                # If consumption breakdown not available, use estimates
                if not consumption_breakdown:
                    residential = total_consumption * 0.42  # 42% residential
                    commercial = total_consumption * 0.33   # 33% commercial
                    industrial = total_consumption * 0.25   # 25% industrial
                
                data_timestamp = power_data.get("datetime", "")
                updated_at = power_data.get("updatedAt", "")
                
                result = {
                    "total_consumption": round(total_consumption, 2),
                    "renewable_percentage": round(renewable_percentage, 2),
                    "fossil_free_percentage": round(fossil_free_percentage, 2),
                    "peak_demand": round(total_consumption * 1.15, 2),  # Estimated peak
                    "residential": round(residential, 2),
                    "commercial": round(commercial, 2),
                    "industrial": round(industrial, 2),
                    "gas_generation": round(gas_generation, 2),
                    "solar_generation": round(solar_generation, 2),
                    "nuclear_generation": round(nuclear_generation, 2),
                    "oil_generation": round(oil_generation, 2),
                    "wind_generation": round(wind_generation, 2),
                    "carbon_intensity": round(carbon_intensity, 1),
                    "total_production": round(total_production, 2),
                    "production_breakdown": production_breakdown,
                    "consumption_breakdown": consumption_breakdown,
                    "data_timestamp": data_timestamp,
                    "updated_at": updated_at,
                    "last_updated": datetime.now(timezone.utc),
                    "source": f"ElectricityMaps API - Real UAE Grid Data (Updated: {updated_at[:16] if updated_at else 'N/A'})"
                }
                
                logger.info(f"✅ Retrieved REAL energy data from ElectricityMaps for UAE: {total_consumption} MW consumption, {renewable_percentage:.1f}% renewable, {carbon_intensity} gCO2eq/kWh")
                return result
                
        except Exception as e:
            logger.error(f"Error fetching real energy data from ElectricityMaps: {e}")
            enhanced_data = self._generate_enhanced_energy_data()
            enhanced_data["source"] = f"Enhanced Dubai Energy Model (ElectricityMaps API Exception: {str(e)})"
            return enhanced_data
    
    def _generate_enhanced_energy_data(self) -> dict:
        """Generate enhanced energy data based on real Dubai consumption patterns"""
        now = datetime.now(timezone.utc)
        month = now.month
        hour = now.hour
        
        # Dubai's actual energy consumption patterns
        # Summer: 8000-12000 MW, Winter: 4000-7000 MW
        if month in [6, 7, 8, 9]:  # Summer peak (AC usage)
            base_consumption = random.uniform(8000, 12000)
        elif month in [12, 1, 2]:  # Winter low
            base_consumption = random.uniform(4000, 7000)
        else:  # Moderate seasons
            base_consumption = random.uniform(6000, 9000)
        
        # Daily peak patterns
        if 12 <= hour <= 18:  # Afternoon peak (AC)
            base_consumption *= 1.3
        elif 19 <= hour <= 23:  # Evening peak
            base_consumption *= 1.2
        elif 0 <= hour <= 6:  # Night low
            base_consumption *= 0.8
        
        # Dubai's renewable energy targets (currently ~10-15%)
        renewable_percentage = random.uniform(8, 18)
        
        return {
            "total_consumption": round(base_consumption, 2),
            "renewable_percentage": round(renewable_percentage, 2),
            "peak_demand": round(base_consumption * 1.15, 2),
            "residential": round(base_consumption * 0.42, 2),  # ~42% residential
            "commercial": round(base_consumption * 0.33, 2),   # ~33% commercial  
            "industrial": round(base_consumption * 0.25, 2),   # ~25% industrial
            "gas_generation": round(base_consumption * 0.75, 2),  # ~75% gas
            "solar_generation": round(base_consumption * renewable_percentage / 100, 2),
            "nuclear_generation": round(base_consumption * 0.15, 2),  # Barakah nuclear
            "last_updated": now,
            "source": "Enhanced Dubai Energy Model"
        }

    async def get_real_emissions_data(self, energy_data: dict) -> dict:
        """Calculate real emissions based on energy consumption and real carbon intensity"""
        
        # Use real carbon intensity from ElectricityMaps if available, otherwise use Dubai estimate
        carbon_intensity = energy_data.get("carbon_intensity", random.uniform(420, 480))  # gCO2/kWh
        
        total_consumption_mwh = energy_data["total_consumption"]
        
        # Calculate emissions (convert MW to MWh for hourly calculation)
        total_emissions = (carbon_intensity * total_consumption_mwh) / 1000  # Convert to tons CO2
        
        # Break down by sector based on UAE/Dubai patterns
        transport_emissions = total_emissions * 0.28  # ~28% transport
        industrial_emissions = total_emissions * 0.35  # ~35% industrial
        building_emissions = total_emissions * 0.25    # ~25% buildings
        other_emissions = total_emissions * 0.12       # ~12% other
        
        # Renewable offset based on actual renewable percentage
        renewable_offset = total_emissions * (energy_data["renewable_percentage"] / 100)
        
        # Determine source based on energy data source
        if "ElectricityMaps" in energy_data.get("source", ""):
            emissions_source = "Real UAE Carbon Model (ElectricityMaps carbon intensity)"
        else:
            emissions_source = "Enhanced Dubai Carbon Model"
        
        return {
            "co2_emissions": round(total_emissions, 2),
            "transport_emissions": round(transport_emissions, 2),
            "industrial_emissions": round(industrial_emissions, 2),
            "building_emissions": round(building_emissions, 2),
            "other_emissions": round(other_emissions, 2),
            "renewable_offset": round(renewable_offset, 2),
            "carbon_intensity": round(carbon_intensity, 1),
            "net_emissions": round(total_emissions - renewable_offset, 2),
            "grid_source": energy_data.get("source", "Unknown"),
            "last_updated": datetime.now(timezone.utc),
            "source": emissions_source
        }

# Async context manager for the real API service
async def get_real_environmental_data():
    """Get comprehensive real environmental data for Dubai"""
    async with RealEnvironmentalData() as real_apis:
        # Fetch all data concurrently
        air_quality_task = real_apis.get_real_air_quality_data()
        weather_task = real_apis.get_real_weather_data()
        energy_task = real_apis.get_real_energy_data()
        
        air_quality, weather, energy = await asyncio.gather(
            air_quality_task, weather_task, energy_task
        )
        
        # Calculate emissions based on energy data
        emissions = await real_apis.get_real_emissions_data(energy)
        
        return {
            "air_quality": air_quality,
            "weather": weather,
            "energy": energy,
            "emissions": emissions,
            "last_updated": datetime.now(timezone.utc)
        }
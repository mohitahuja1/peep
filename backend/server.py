from fastapi import FastAPI, APIRouter, Query, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any
import uuid
from datetime import datetime, timezone, timedelta
import random
import math
import requests
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Dubai Environmental Monitor API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Environmental Data Models
class TemperatureReading(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime
    temperature: float  # Celsius
    feels_like: float
    humidity: int
    location: str = "Dubai, UAE"

class AQIReading(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime
    aqi: int
    pm25: float
    pm10: float
    co: float
    no2: float
    so2: float
    o3: float
    category: str
    location: str = "Dubai, UAE"

class EnergyReading(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime
    total_consumption: float  # MW
    renewable_percentage: float
    peak_demand: float
    residential: float
    commercial: float
    industrial: float

class EmissionReading(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime
    co2_emissions: float  # tons
    transport_emissions: float
    industrial_emissions: float
    building_emissions: float
    renewable_offset: float

class DashboardStats(BaseModel):
    current_temperature: float
    current_aqi: int
    aqi_category: str
    energy_consumption_today: float
    emissions_today: float
    renewable_percentage: float
    temperature_trend: str
    aqi_trend: str

class TimeSeriesData(BaseModel):
    timestamps: List[str]
    values: List[float]
    metric: str

# Helper functions for realistic Dubai data generation
def generate_realistic_temperature(base_date: datetime) -> dict:
    """Generate realistic temperature data based on Dubai's climate patterns"""
    month = base_date.month
    hour = base_date.hour
    
    # Dubai temperature patterns (monthly averages)
    monthly_avg_temp = {
        1: 19, 2: 21, 3: 25, 4: 30, 5: 35, 6: 38,
        7: 40, 8: 40, 9: 37, 10: 33, 11: 27, 12: 22
    }
    
    base_temp = monthly_avg_temp[month]
    
    # Daily temperature variation (cooler at night, hotter in afternoon)
    if 6 <= hour <= 18:  # Day time
        temp_variation = 5 * math.sin((hour - 6) * math.pi / 12)
    else:  # Night time
        temp_variation = -3 + random.uniform(-2, 2)
    
    temperature = base_temp + temp_variation + random.uniform(-3, 3)
    feels_like = temperature + random.uniform(0, 5)
    humidity = max(20, min(85, 60 - (temperature - 25) * 0.8 + random.uniform(-15, 15)))
    
    return {
        "temperature": round(temperature, 1),
        "feels_like": round(feels_like, 1),
        "humidity": int(humidity)
    }

def generate_realistic_aqi(base_date: datetime) -> dict:
    """Generate realistic AQI data for Dubai"""
    month = base_date.month
    hour = base_date.hour
    
    # Dubai typically has moderate to unhealthy AQI during summer months
    if month in [6, 7, 8, 9]:  # Summer months
        base_aqi = random.randint(80, 150)
    elif month in [12, 1, 2]:  # Winter months (better air quality)
        base_aqi = random.randint(40, 90)
    else:  # Spring/Fall
        base_aqi = random.randint(50, 120)
    
    # Worse air quality during rush hours
    if hour in [7, 8, 9] or hour in [17, 18, 19]:
        base_aqi += random.randint(10, 30)
    
    # Generate related pollutants
    pm25 = base_aqi * 0.4 + random.uniform(-5, 5)
    pm10 = pm25 * 1.5 + random.uniform(0, 10)
    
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
        "pm25": round(pm25, 2),
        "pm10": round(pm10, 2),
        "co": round(random.uniform(0.5, 2.5), 2),
        "no2": round(random.uniform(10, 40), 2),
        "so2": round(random.uniform(5, 20), 2),
        "o3": round(random.uniform(20, 80), 2),
        "category": category
    }

def generate_realistic_energy(base_date: datetime) -> dict:
    """Generate realistic energy consumption data for Dubai"""
    month = base_date.month
    hour = base_date.hour
    
    # Dubai's energy consumption peaks during summer (AC usage)
    if month in [6, 7, 8, 9]:  # Summer peak
        base_consumption = 8000 + random.uniform(-500, 500)  # MW
    elif month in [12, 1, 2]:  # Winter low
        base_consumption = 5000 + random.uniform(-300, 300)
    else:  # Moderate seasons
        base_consumption = 6500 + random.uniform(-400, 400)
    
    # Daily peak during afternoon/evening
    if 12 <= hour <= 18:  # Peak hours
        base_consumption *= 1.2
    elif 20 <= hour <= 23:  # Evening peak
        base_consumption *= 1.15
    elif 0 <= hour <= 6:  # Night low
        base_consumption *= 0.8
    
    renewable_percentage = min(25, max(5, 15 + random.uniform(-5, 5)))
    
    return {
        "total_consumption": round(base_consumption, 2),
        "renewable_percentage": round(renewable_percentage, 2),
        "peak_demand": round(base_consumption * 1.1, 2),
        "residential": round(base_consumption * 0.4, 2),
        "commercial": round(base_consumption * 0.35, 2),
        "industrial": round(base_consumption * 0.25, 2)
    }

def generate_realistic_emissions(base_date: datetime, energy_data: dict) -> dict:
    """Generate realistic emissions data based on energy consumption"""
    # Emissions roughly correlate with energy consumption
    base_emissions = energy_data["total_consumption"] * 0.6  # Approximate ratio
    
    return {
        "co2_emissions": round(base_emissions, 2),
        "transport_emissions": round(base_emissions * 0.3, 2),
        "industrial_emissions": round(base_emissions * 0.35, 2),
        "building_emissions": round(base_emissions * 0.25, 2),
        "renewable_offset": round(base_emissions * energy_data["renewable_percentage"] / 100, 2)
    }

# API Endpoints
@api_router.get("/")
async def root():
    return {"message": "Dubai Environmental Monitor API"}

@api_router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats():
    """Get current dashboard statistics"""
    now = datetime.now(timezone.utc)
    
    # Generate current data
    temp_data = generate_realistic_temperature(now)
    aqi_data = generate_realistic_aqi(now)
    energy_data = generate_realistic_energy(now)
    emissions_data = generate_realistic_emissions(now, energy_data)
    
    # Calculate trends (mock for now)
    temp_trend = random.choice(["rising", "stable", "falling"])
    aqi_trend = random.choice(["improving", "stable", "worsening"])
    
    return DashboardStats(
        current_temperature=temp_data["temperature"],
        current_aqi=aqi_data["aqi"],
        aqi_category=aqi_data["category"],
        energy_consumption_today=energy_data["total_consumption"],
        emissions_today=emissions_data["co2_emissions"],
        renewable_percentage=energy_data["renewable_percentage"],
        temperature_trend=temp_trend,
        aqi_trend=aqi_trend
    )

@api_router.get("/temperature/historical")
async def get_temperature_historical(
    days: int = Query(30, ge=1, le=1825),  # Max 5 years
    granularity: str = Query("daily", regex="^(hourly|daily|weekly|monthly)$")
):
    """Get historical temperature data"""
    end_date = datetime.now(timezone.utc)
    
    if granularity == "hourly":
        delta = timedelta(hours=1)
        points = min(days * 24, 720)  # Max 30 days of hourly data
    elif granularity == "daily":
        delta = timedelta(days=1)
        points = days
    elif granularity == "weekly":
        delta = timedelta(days=7)
        points = days // 7
    else:  # monthly
        delta = timedelta(days=30)
        points = days // 30
    
    data = []
    current_date = end_date - timedelta(days=days)
    
    for i in range(points):
        timestamp = current_date + (delta * i)
        temp_data = generate_realistic_temperature(timestamp)
        
        reading = TemperatureReading(
            timestamp=timestamp,
            **temp_data
        )
        data.append(reading)
    
    return data

@api_router.get("/aqi/historical")
async def get_aqi_historical(
    days: int = Query(30, ge=1, le=1825),
    granularity: str = Query("daily", regex="^(hourly|daily|weekly|monthly)$")
):
    """Get historical AQI data"""
    end_date = datetime.now(timezone.utc)
    
    if granularity == "hourly":
        delta = timedelta(hours=1)
        points = min(days * 24, 720)
    elif granularity == "daily":
        delta = timedelta(days=1)
        points = days
    elif granularity == "weekly":
        delta = timedelta(days=7)
        points = days // 7
    else:  # monthly
        delta = timedelta(days=30)
        points = days // 30
    
    data = []
    current_date = end_date - timedelta(days=days)
    
    for i in range(points):
        timestamp = current_date + (delta * i)
        aqi_data = generate_realistic_aqi(timestamp)
        
        reading = AQIReading(
            timestamp=timestamp,
            **aqi_data
        )
        data.append(reading)
    
    return data

@api_router.get("/energy/historical")
async def get_energy_historical(
    days: int = Query(30, ge=1, le=1825),
    granularity: str = Query("daily", regex="^(hourly|daily|weekly|monthly)$")
):
    """Get historical energy consumption data"""
    end_date = datetime.now(timezone.utc)
    
    if granularity == "hourly":
        delta = timedelta(hours=1)
        points = min(days * 24, 720)
    elif granularity == "daily":
        delta = timedelta(days=1)
        points = days
    elif granularity == "weekly":
        delta = timedelta(days=7)
        points = days // 7
    else:  # monthly
        delta = timedelta(days=30)
        points = days // 30
    
    data = []
    current_date = end_date - timedelta(days=days)
    
    for i in range(points):
        timestamp = current_date + (delta * i)
        energy_data = generate_realistic_energy(timestamp)
        
        reading = EnergyReading(
            timestamp=timestamp,
            **energy_data
        )
        data.append(reading)
    
    return data

@api_router.get("/emissions/historical")
async def get_emissions_historical(
    days: int = Query(30, ge=1, le=1825),
    granularity: str = Query("daily", regex="^(hourly|daily|weekly|monthly)$")
):
    """Get historical emissions data"""
    end_date = datetime.now(timezone.utc)
    
    if granularity == "hourly":
        delta = timedelta(hours=1)
        points = min(days * 24, 720)
    elif granularity == "daily":
        delta = timedelta(days=1)
        points = days
    elif granularity == "weekly":
        delta = timedelta(days=7)
        points = days // 7
    else:  # monthly
        delta = timedelta(days=30)
        points = days // 30
    
    data = []
    current_date = end_date - timedelta(days=days)
    
    for i in range(points):
        timestamp = current_date + (delta * i)
        energy_data = generate_realistic_energy(timestamp)
        emissions_data = generate_realistic_emissions(timestamp, energy_data)
        
        reading = EmissionReading(
            timestamp=timestamp,
            **emissions_data
        )
        data.append(reading)
    
    return data

@api_router.get("/compare/metrics")
async def get_comparative_metrics(
    days: int = Query(30, ge=7, le=365),
    metrics: str = Query("temperature,aqi,energy,emissions")
):
    """Get comparative data for multiple metrics"""
    metric_list = [m.strip() for m in metrics.split(',')]
    end_date = datetime.now(timezone.utc)
    delta = timedelta(days=1)
    
    result = {}
    
    for metric in metric_list:
        data = []
        timestamps = []
        
        for i in range(days):
            timestamp = end_date - timedelta(days=days-i-1)
            timestamps.append(timestamp.isoformat())
            
            if metric == "temperature":
                temp_data = generate_realistic_temperature(timestamp)
                data.append(temp_data["temperature"])
            elif metric == "aqi":
                aqi_data = generate_realistic_aqi(timestamp)
                data.append(aqi_data["aqi"])
            elif metric == "energy":
                energy_data = generate_realistic_energy(timestamp)
                data.append(energy_data["total_consumption"])
            elif metric == "emissions":
                energy_data = generate_realistic_energy(timestamp)
                emissions_data = generate_realistic_emissions(timestamp, energy_data)
                data.append(emissions_data["co2_emissions"])
        
        result[metric] = {
            "timestamps": timestamps,
            "values": data,
            "metric": metric
        }
    
    return result

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
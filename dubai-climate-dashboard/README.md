# Dubai Climate Dashboard

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

A modular, open-source **real-time environmental monitoring dashboard** for Dubai, UAE. Ingests multiple data streams (weather, air quality, grid energy, emissions) with strict **data provenance tracking** and **real-time policy enforcement**.

## 🎯 Purpose & Scope

The Dubai Climate Dashboard provides:
- **Real-time environmental monitoring** with multiple data sources
- **Strict data provenance** tracking for every metric
- **Policy enforcement** ensuring only fresh, direct data appears in KPIs
- **Modular architecture** supporting easy integration of new data sources
- **Open-source foundation** for climate monitoring initiatives

### What Makes This Different
- **Provenance-First Design**: Every data point includes source, method, freshness, and confidence
- **Real-time Policy Enforcement**: KPIs hide automatically if data doesn't meet freshness/directness requirements
- **Modular Data Sources**: Easy to add new APIs while maintaining consistent interface
- **Production Ready**: Comprehensive testing, error handling, and validation

## 🏗️ Architecture & Data Flow

```mermaid
graph TD
    A[External APIs] --> B[Data Modules]
    B --> C[Combine & Validate]
    C --> D[CSV Dataset]
    C --> E[Validation Report]
    D --> F[Streamlit Dashboard]
    E --> F
    
    A1[OpenAQ API v3] --> B1[air_quality.py]
    A2[Open-Meteo API] --> B2[weather.py] 
    A3[ElectricityMaps API] --> B3[power_energy.py]
    A4[Future APIs] --> B4[transport/industry/buildings/waste.py]
    
    B1 --> C
    B2 --> C
    B3 --> C
    B4 --> C
```

### Data Pipeline Flow
1. **Fetch**: Each module fetches data from its API with consistent interface
2. **Combine**: Outer join all data sources by date with provenance tracking
3. **Validate**: Check real-time policy compliance (method='direct', freshness limits)
4. **Store**: Save to CSV with validation report JSON
5. **Display**: Dashboard shows only policy-compliant data in KPIs

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- API keys (see [API Keys](#-api-keys) section)

### Installation

```bash
git clone https://github.com/your-org/dubai-climate-dashboard.git
cd dubai-climate-dashboard

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp configs/.env.example configs/.env
# Edit configs/.env with your API keys
```

### API Keys Required

Create `configs/.env` with:

```bash
# OpenAQ API v3 - Air Quality Data (Free)
# Get your key at: https://api.openaq.org/docs
OPENAQ_TOKEN=your_openaq_api_key_here

# ElectricityMaps API - Power Grid Data (Paid)  
# Get your key at: https://www.electricitymaps.com/api
ELECTRICITYMAPS_TOKEN=your_electricitymaps_token_here

# Open-Meteo API - Weather Data (No key required)
```

#### Getting API Keys

1. **OpenAQ (Free)**: Register at [api.openaq.org](https://api.openaq.org/docs)
2. **ElectricityMaps (Paid)**: Subscribe at [electricitymaps.com/api](https://www.electricitymaps.com/api)
   - Note: UAE (AE) zone requires Pro subscription
3. **Open-Meteo (Free)**: No registration required for basic usage

### Run Pipeline & Dashboard

```bash
# Fetch data (last 7 days by default)
python scripts/run_daily_pipeline.py

# Run dashboard
cd dashboard
streamlit run app.py
```

Dashboard will be available at `http://localhost:8501`

## 📊 Current Data Sources

### ✅ **Real-Time APIs (method='direct')**

| Domain | Source | Update Frequency | Coverage |
|--------|--------|------------------|----------|
| **Weather** | Open-Meteo API | Hourly | Dubai coordinates |
| **Air Quality** | OpenAQ API v3 | Hourly | Dubai area sensors (PM2.5 → US AQI) |
| **Power Grid** | ElectricityMaps API | 15-60 minutes | UAE national grid |

### 🔄 **Enhanced Models (method='baseline')**

| Domain | Source | Note |
|--------|--------|------|
| **Transport** | RTA Strategic Plan 2030 | Ready for direct API integration |
| **Industry** | Dubai Industrial Strategy | Ready for facility monitoring |
| **Buildings** | DEWA Annual Report | Ready for smart meter integration |
| **Waste** | Municipality Strategy | Ready for facility monitoring |

*Baseline data is used for analysis but **hidden from KPIs** per real-time policy.*

## 🔍 Data Provenance Schema

Every metric includes full provenance tracking:

```python
{
    "date": "2024-01-15",
    "aqi_us": 85,                                    # Metric value
    "source_name": "openaq_v3",                      # API source
    "source_endpoint": "/sensors/12345/days",        # Specific endpoint
    "method": "direct",                              # direct|derived|baseline
    "observed_at": "2024-01-15T12:00:00Z",          # When measured
    "fetched_at": "2024-01-15T12:05:00Z",           # When retrieved
    "freshness_sec": 300,                           # Age in seconds
    "confidence": "high",                           # Data quality
    "notes": "Daily average from 3 PM2.5 sensors"  # Additional context
}
```

### Method Definitions
- **`direct`**: Raw from API payloads (unit conversion only)
- **`derived`**: Computed from other variables (e.g., AQI from PM2.5)
- **`baseline`**: Static/periodic estimates (hidden from KPIs by policy)

## ⚙️ Real-Time Policy

The dashboard enforces strict data quality policies:

### Policy Configuration (`configs/settings.yaml`)
```yaml
realtime_policy:
  require_realtime: true    # Hide non-direct data from KPIs
  max_freshness_minutes:
    weather: 120           # 2 hours max age
    aqi: 180              # 3 hours max age  
    power: 60             # 1 hour max age
```

### KPI Display Rules
- **✅ Show**: `method='direct'` AND `freshness <= limit`
- **⛔ Hide**: `method='baseline'` OR `method='derived'` OR stale data
- **Status**: Clear indicators when data is hidden and why

### Example KPI States
```
🌡️ Temperature: 32.1°C    ✅ (direct, 15min old)
💨 Air Quality: ⛔ Hidden (policy: realtime only)  
⚡ Power: ⚠️ 4,582 MW (stale: 75min > 60min limit)
```

## 🧮 Emissions Methodology

### Power Sector Emissions (Direct)
```python
# For each time interval i:
energy_mwh_i = load_mw_i × Δt_hours_i
emissions_tonnes_i = energy_mwh_i × 1000 × carbon_intensity_gco2_kwh_i / 1e6

# Daily total:
daily_power_emissions = Σ(emissions_tonnes_i)
```

### Sectoral Emission Factors
| Source | Factor | Reference |
|--------|--------|-----------|
| Natural Gas | 490 gCO₂eq/kWh | IPCC AR5 |
| Coal | 820 gCO₂eq/kWh | IPCC AR5 |
| Gasoline | 2,310 gCO₂eq/L | EPA 2023 |
| Diesel | 2,680 gCO₂eq/L | EPA 2023 |

*Full factors available in `configs/emission_factors.json`*

## 📁 Repository Structure

```
dubai-climate-dashboard/
├── data/                    # Modular data source implementations
│   ├── air_quality.py      # OpenAQ v3 → US AQI calculation
│   ├── weather.py          # Open-Meteo current + historical
│   ├── power_energy.py     # ElectricityMaps grid data
│   ├── transport_emissions.py    # Future: RTA/traffic APIs
│   ├── industry_emissions.py     # Future: facility monitoring
│   ├── buildings_emissions.py    # Future: DEWA smart meters
│   ├── waste_emissions.py        # Future: municipality tracking
│   └── combine.py          # Data merging + validation
├── configs/
│   ├── settings.yaml       # Policy + API configuration
│   ├── emission_factors.json     # IPCC/EPA factors
│   └── sector_baselines.yaml     # Baseline estimates
├── dashboard/
│   ├── app.py             # Main Streamlit application
│   └── components/        # UI components
├── scripts/
│   ├── run_daily_pipeline.py    # Daily data pipeline
│   └── backfill_year.py         # Historical backfill
├── tests/                 # Comprehensive test suite
└── data_store/           # Output datasets + validation
```

## 🧪 Testing

Run the comprehensive test suite:

```bash
# Run all tests
pytest

# Specific test categories
pytest tests/test_integration_math.py      # Math & calculations
pytest tests/test_provenance_policy.py    # Policy enforcement
pytest tests/test_combine_join.py         # Data combination

# Test with coverage
pytest --cov=data tests/
```

### Test Coverage
- **Math Tests**: AQI calculations, MW→MWh integration, emissions math
- **Policy Tests**: Real-time enforcement, KPI display rules, freshness validation  
- **Integration Tests**: Data merging, provenance tracking, end-to-end pipeline

## 📈 Usage Examples

### Daily Pipeline
```bash
# Fetch last 7 days
python scripts/run_daily_pipeline.py

# Specific date range
python scripts/run_daily_pipeline.py --start 2024-01-01 --end 2024-01-07

# Custom configuration
python scripts/run_daily_pipeline.py --config configs/production.yaml
```

### Historical Backfill
```bash
# Backfill 2023 data
python scripts/backfill_year.py --start 2023-01-01 --end 2023-12-31

# Merge with main dataset  
python scripts/backfill_year.py --start 2023-01-01 --merge-main
```

### Dashboard Customization
```python
# Custom KPI thresholds in configs/settings.yaml
realtime_policy:
  require_realtime: false  # Show all data types
  max_freshness_minutes:
    weather: 240          # 4 hours for weather
    aqi: 360             # 6 hours for air quality
```

## 🔮 Roadmap & Future APIs

### Transport Sector (Direct APIs Planned)
- **Dubai RTA API**: Real-time traffic, vehicle counts
- **Google Traffic API**: Congestion patterns → fuel consumption
- **Dubai Airports API**: Aviation emissions
- **Port Authority API**: Marine transport emissions

### Industry Sector (Direct APIs Planned)  
- **Dubai Municipality**: Industrial facility monitoring
- **ENOC/ADNOC**: Refinery emissions data
- **JAFZA**: Industrial zone aggregate monitoring
- **Continuous Emission Monitoring Systems (CEMS)**: Direct facility feeds

### Buildings Sector (Direct APIs Planned)
- **DEWA Smart Meters**: Real-time electricity consumption by building type
- **District Cooling APIs**: Empower, Tabreed consumption data
- **Natural Gas Distribution**: Sectoral consumption tracking

### Waste Sector (Direct APIs Planned)
- **Dubai Municipality**: Waste collection and processing tracking
- **Al Warsan Landfill**: Methane monitoring systems
- **Waste-to-Energy Plant**: Operational data (when online)

## 🤝 Contributing

We welcome contributions! The modular architecture makes it easy to add new data sources.

### Adding a New Data Source

1. **Create module**: `data/new_source.py`
2. **Implement interface**:
   ```python
   async def fetch_data(start_date: str, end_date: str, configs: dict) -> pd.DataFrame:
       # Your implementation
       return df_with_provenance_columns
   ```
3. **Add to combine.py**: Include in modules dictionary
4. **Add configuration**: Update `configs/settings.yaml` 
5. **Write tests**: Add to appropriate test file
6. **Update documentation**: README + docstrings

### Development Setup
```bash
# Install development dependencies
pip install -r requirements.txt

# Run linting
black data/ dashboard/ scripts/
flake8 data/ dashboard/ scripts/

# Type checking  
mypy data/
```

## 📋 Known Limitations

### API Limitations
- **OpenAQ**: Historical data availability varies by location
- **ElectricityMaps**: UAE zone requires paid subscription, limited free-tier history
- **Open-Meteo**: Historical data older than 1 year may have gaps

### Current Gaps
- **Transport**: No direct real-time APIs integrated (baseline estimates used)
- **Industry**: No facility-level monitoring access (baseline estimates used)  
- **Buildings**: No smart meter integration (baseline estimates used)
- **Waste**: No real-time facility monitoring (baseline estimates used)

### Future Enhancements
- **Satellite Data Integration**: NASA MODIS, Sentinel-5P for validation
- **ML Predictions**: Air quality forecasting, demand prediction
- **Alerts**: Threshold notifications, policy compliance monitoring
- **API Rate Limiting**: Enhanced handling for high-frequency requests

## 📄 License

This project is licensed under the **Apache License 2.0** - see the [LICENSE](LICENSE) file for details.

## 🆘 Support & Contact

- **Issues**: [GitHub Issues](https://github.com/your-org/dubai-climate-dashboard/issues)
- **Documentation**: [Wiki](https://github.com/your-org/dubai-climate-dashboard/wiki)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/dubai-climate-dashboard/discussions)

---

**Built with ❤️ for transparent environmental monitoring in Dubai, UAE**
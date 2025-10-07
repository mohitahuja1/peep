import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import axios from 'axios';
import { format, subDays } from 'date-fns';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  Legend, 
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  ComposedChart
} from 'recharts';
import { 
  Thermometer, 
  Wind, 
  Zap, 
  Factory, 
  TrendingUp, 
  TrendingDown, 
  Minus,
  Calendar,
  Download,
  RefreshCw,
  AlertTriangle,
  Leaf
} from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card';
import { Button } from './components/ui/button';
import { Badge } from './components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './components/ui/select';
import { Progress } from './components/ui/progress';
import './App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Dashboard Component
const Dashboard = () => {
  const [dashboardStats, setDashboardStats] = useState(null);
  const [temperatureData, setTemperatureData] = useState([]);
  const [aqiData, setAqiData] = useState([]);
  const [energyData, setEnergyData] = useState([]);
  const [emissionsData, setEmissionsData] = useState([]);
  const [timeRange, setTimeRange] = useState('30');
  const [granularity, setGranularity] = useState('daily');
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(new Date());

  // Fetch dashboard statistics
  const fetchDashboardStats = async () => {
    try {
      const response = await axios.get(`${API}/dashboard/stats`);
      setDashboardStats(response.data);
    } catch (error) {
      console.error('Error fetching dashboard stats:', error);
    }
  };

  // Fetch historical data
  const fetchHistoricalData = async () => {
    setLoading(true);
    try {
      const [tempRes, aqiRes, energyRes, emissionsRes] = await Promise.all([
        axios.get(`${API}/temperature/historical?days=${timeRange}&granularity=${granularity}`),
        axios.get(`${API}/aqi/historical?days=${timeRange}&granularity=${granularity}`),
        axios.get(`${API}/energy/historical?days=${timeRange}&granularity=${granularity}`),
        axios.get(`${API}/emissions/historical?days=${timeRange}&granularity=${granularity}`)
      ]);

      setTemperatureData(tempRes.data);
      setAqiData(aqiRes.data);
      setEnergyData(energyRes.data);
      setEmissionsData(emissionsRes.data);
      setLastUpdated(new Date());
    } catch (error) {
      console.error('Error fetching historical data:', error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchDashboardStats();
    fetchHistoricalData();
    
    // Auto-refresh every 5 minutes
    const interval = setInterval(() => {
      fetchDashboardStats();
    }, 5 * 60 * 1000);

    return () => clearInterval(interval);
  }, [timeRange, granularity]);

  // Helper function to get AQI color
  const getAQIColor = (aqi) => {
    if (aqi <= 50) return '#10B981'; // Green
    if (aqi <= 100) return '#F59E0B'; // Yellow
    if (aqi <= 150) return '#EF4444'; // Red
    if (aqi <= 200) return '#8B5CF6'; // Purple
    return '#7C2D12'; // Brown
  };

  // Helper function to get trend icon
  const getTrendIcon = (trend) => {
    if (trend === 'rising' || trend === 'worsening') return <TrendingUp className="w-4 h-4 text-red-500" />;
    if (trend === 'falling' || trend === 'improving') return <TrendingDown className="w-4 h-4 text-green-500" />;
    return <Minus className="w-4 h-4 text-gray-500" />;
  };

  // Format data for charts with better date formatting
  const formatChartData = (data, key) => {
    return data.map(item => ({
      timestamp: format(new Date(item.timestamp), timeRange === '7' ? 'MMM dd HH:mm' : 
                        timeRange === '30' ? 'MMM dd' : 
                        timeRange === '365' ? 'MMM yyyy' : 'MMM dd'),
      value: item[key],
      ...item
    }));
  };

  // Stats Cards Component
  const StatsCards = () => {
    if (!dashboardStats) return <div className="animate-pulse bg-gray-200 rounded h-24"></div>;

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* Temperature Card */}
        <Card data-testid="temperature-card" className="border-l-4 border-l-orange-500">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Temperature</CardTitle>
            <Thermometer className="h-4 w-4 text-orange-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{dashboardStats.current_temperature}°C</div>
            <div className="flex items-center text-xs text-muted-foreground">
              {getTrendIcon(dashboardStats.temperature_trend)}
              <span className="ml-1">{dashboardStats.temperature_trend}</span>
            </div>
          </CardContent>
        </Card>

        {/* AQI Card */}
        <Card data-testid="aqi-card" className="border-l-4" style={{ borderLeftColor: getAQIColor(dashboardStats.current_aqi) }}>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Air Quality</CardTitle>
            <Wind className="h-4 w-4" style={{ color: getAQIColor(dashboardStats.current_aqi) }} />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{dashboardStats.current_aqi}</div>
            <div className="flex items-center justify-between">
              <Badge 
                variant="outline" 
                className="text-xs"
                style={{ borderColor: getAQIColor(dashboardStats.current_aqi) }}
              >
                {dashboardStats.aqi_category}
              </Badge>
              <div className="flex items-center text-xs text-muted-foreground">
                {getTrendIcon(dashboardStats.aqi_trend)}
                <span className="ml-1">{dashboardStats.aqi_trend}</span>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Energy Card */}
        <Card data-testid="energy-card" className="border-l-4 border-l-blue-500">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Energy Consumption</CardTitle>
            <Zap className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{dashboardStats.energy_consumption_today.toLocaleString()} MW</div>
            <div className="flex items-center justify-between">
              <div className="flex items-center text-xs text-muted-foreground">
                <Leaf className="w-3 h-3 text-green-500 mr-1" />
                {dashboardStats.renewable_percentage}% Renewable
              </div>
            </div>
            <Progress value={dashboardStats.renewable_percentage} className="mt-2" />
          </CardContent>
        </Card>

        {/* Emissions Card */}
        <Card data-testid="emissions-card" className="border-l-4 border-l-red-500">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">CO₂ Emissions</CardTitle>
            <Factory className="h-4 w-4 text-red-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{dashboardStats.emissions_today.toLocaleString()} tons</div>
            <div className="text-xs text-muted-foreground">Today's total emissions</div>
          </CardContent>
        </Card>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 p-6">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-4xl font-bold text-slate-800 mb-2">Dubai Environmental Monitor</h1>
              <p className="text-slate-600">Real-time environmental data and 5-year trends</p>
            </div>
            <div className="flex items-center space-x-4">
              <div className="text-sm text-slate-600">
                Last updated: {format(lastUpdated, 'HH:mm:ss')}
              </div>
              <Button 
                data-testid="refresh-button"
                onClick={() => {
                  fetchDashboardStats();
                  fetchHistoricalData();
                }} 
                variant="outline" 
                size="sm"
                disabled={loading}
              >
                <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
            </div>
          </div>
        </div>

        {/* Stats Cards */}
        <div className="mb-8">
          <StatsCards />
        </div>

        {/* Controls */}
        <div className="mb-6 flex flex-wrap gap-4">
          <div className="flex items-center space-x-2">
            <Calendar className="w-4 h-4 text-slate-600" />
            <Select value={timeRange} onValueChange={setTimeRange}>
              <SelectTrigger className="w-40">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="7">Last 7 days</SelectItem>
                <SelectItem value="30">Last 30 days</SelectItem>
                <SelectItem value="90">Last 3 months</SelectItem>
                <SelectItem value="365">Last year</SelectItem>
                <SelectItem value="1825">Last 5 years</SelectItem>
              </SelectContent>
            </Select>
          </div>
          
          <Select value={granularity} onValueChange={setGranularity}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="hourly">Hourly</SelectItem>
              <SelectItem value="daily">Daily</SelectItem>
              <SelectItem value="weekly">Weekly</SelectItem>
              <SelectItem value="monthly">Monthly</SelectItem>
            </SelectContent>
          </Select>
          
          <Button variant="outline" size="sm">
            <Download className="w-4 h-4 mr-2" />
            Export Data
          </Button>
        </div>

        {/* Charts Tabs */}
        <Tabs defaultValue="overview" className="w-full">
          <TabsList className="grid w-full grid-cols-6">
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="temperature">Temperature</TabsTrigger>
            <TabsTrigger value="air-quality">Air Quality</TabsTrigger>
            <TabsTrigger value="aqi-sources">AQI Sources</TabsTrigger>
            <TabsTrigger value="energy">Energy</TabsTrigger>
            <TabsTrigger value="emissions">Emissions</TabsTrigger>
          </TabsList>

          {/* Overview Tab */}
          <TabsContent value="overview" className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Temperature & AQI Combined Chart */}
              <Card>
                <CardHeader>
                  <CardTitle>Temperature & Air Quality Trends</CardTitle>
                  <CardDescription>Daily temperature and AQI over time</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <ComposedChart data={formatChartData(temperatureData, 'temperature').map((tempItem, index) => ({
                      ...tempItem,
                      aqi: aqiData[index]?.aqi || 0
                    }))}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis yAxisId="temp" />
                      <YAxis yAxisId="aqi" orientation="right" />
                      <Tooltip />
                      <Legend />
                      <Area 
                        yAxisId="temp"
                        type="monotone" 
                        dataKey="temperature" 
                        stroke="#F97316" 
                        fill="#FED7AA" 
                        name="Temperature (°C)"
                      />
                      <Line 
                        yAxisId="aqi"
                        type="monotone" 
                        dataKey="aqi" 
                        stroke="#EF4444" 
                        name="AQI"
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              {/* Energy & Emissions Combined Chart */}
              <Card>
                <CardHeader>
                  <CardTitle>Energy & Emissions Correlation</CardTitle>
                  <CardDescription>Energy consumption vs CO₂ emissions</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <ComposedChart data={formatChartData(energyData, 'total_consumption')}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis yAxisId="energy" />
                      <YAxis yAxisId="emissions" orientation="right" />
                      <Tooltip />
                      <Legend />
                      <Bar 
                        yAxisId="energy"
                        dataKey="total_consumption" 
                        fill="#3B82F6" 
                        name="Energy (MW)"
                      />
                      <Line 
                        yAxisId="emissions"
                        type="monotone" 
                        dataKey="value" 
                        stroke="#DC2626" 
                        name="CO₂ Emissions (tons)"
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Temperature Tab */}
          <TabsContent value="temperature">
            <Card>
              <CardHeader>
                <CardTitle>Temperature Analysis</CardTitle>
                <CardDescription>Historical temperature data with humidity levels</CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={400}>
                  <LineChart data={formatChartData(temperatureData, 'temperature')}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="timestamp" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Line 
                      type="monotone" 
                      dataKey="temperature" 
                      stroke="#F97316" 
                      strokeWidth={2}
                      name="Temperature (°C)"
                    />
                    <Line 
                      type="monotone" 
                      dataKey="feels_like" 
                      stroke="#FB923C" 
                      strokeDasharray="5 5"
                      name="Feels Like (°C)"
                    />
                    <Line 
                      type="monotone" 
                      dataKey="humidity" 
                      stroke="#06B6D4" 
                      name="Humidity (%)"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Air Quality Tab */}
          <TabsContent value="air-quality">
            <div className="space-y-6">
              {/* Data Source Warning */}
              {dashboardStats?.data_sources?.air_quality?.includes('Fallback') && (
                <Card className="border-orange-200 bg-orange-50">
                  <CardContent className="pt-4">
                    <div className="flex items-center space-x-2">
                      <AlertTriangle className="h-5 w-5 text-orange-600" />
                      <div>
                        <p className="font-medium text-orange-800">Limited Real Data Available</p>
                        <p className="text-sm text-orange-600">
                          Using enhanced Dubai air quality models. Real-time sensor data may be limited in this region.
                          Source: {dashboardStats?.data_sources?.air_quality}
                        </p>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )}
              
              <Card>
                <CardHeader>
                  <CardTitle>Air Quality Index (AQI)</CardTitle>
                  <CardDescription>AQI trends and pollutant levels - {dashboardStats?.data_sources?.air_quality}</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <AreaChart data={formatChartData(aqiData, 'aqi')}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis />
                      <Tooltip />
                      <Area 
                        type="monotone" 
                        dataKey="aqi" 
                        stroke="#EF4444" 
                        fill="#FEE2E2" 
                        name="AQI"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
              
              <Card>
                <CardHeader>
                  <CardTitle>Pollutant Breakdown</CardTitle>
                  <CardDescription>Individual pollutant concentrations (μg/m³)</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={formatChartData(aqiData, 'pm25')}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="pm25" stroke="#DC2626" name="PM2.5 (μg/m³)" />
                      <Line type="monotone" dataKey="pm10" stroke="#F59E0B" name="PM10 (μg/m³)" />
                      <Line type="monotone" dataKey="no2" stroke="#7C3AED" name="NO₂ (μg/m³)" />
                      <Line type="monotone" dataKey="o3" stroke="#059669" name="O₃ (μg/m³)" />
                    </LineChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* AQI Sources Tab - New */}
          <TabsContent value="aqi-sources">
            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle>Air Quality Index Sources Analysis</CardTitle>
                  <CardDescription>Understanding what drives Dubai's air quality levels</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Primary Sources */}
                    <div className="space-y-4">
                      <h3 className="text-lg font-semibold">Primary AQI Contributors in Dubai</h3>
                      <div className="space-y-3">
                        <div className="flex justify-between items-center p-3 bg-red-50 rounded-lg">
                          <div>
                            <span className="font-medium">Vehicle Emissions</span>
                            <p className="text-sm text-gray-600">Traffic, heavy vehicles, diesel engines</p>
                          </div>
                          <span className="text-red-600 font-bold">35-45%</span>
                        </div>
                        <div className="flex justify-between items-center p-3 bg-orange-50 rounded-lg">
                          <div>
                            <span className="font-medium">Industrial Activities</span>
                            <p className="text-sm text-gray-600">Manufacturing, petrochemicals, cement</p>
                          </div>
                          <span className="text-orange-600 font-bold">25-30%</span>
                        </div>
                        <div className="flex justify-between items-center p-3 bg-yellow-50 rounded-lg">
                          <div>
                            <span className="font-medium">Construction & Dust</span>
                            <p className="text-sm text-gray-600">Building activities, road dust, sandstorms</p>
                          </div>
                          <span className="text-yellow-600 font-bold">20-25%</span>
                        </div>
                        <div className="flex justify-between items-center p-3 bg-blue-50 rounded-lg">
                          <div>
                            <span className="font-medium">Power Generation</span>
                            <p className="text-sm text-gray-600">Gas-fired power plants, district cooling</p>
                          </div>
                          <span className="text-blue-600 font-bold">10-15%</span>
                        </div>
                      </div>
                    </div>

                    {/* Seasonal Patterns */}
                    <div className="space-y-4">
                      <h3 className="text-lg font-semibold">Seasonal AQI Patterns</h3>
                      <div className="space-y-3">
                        <div className="p-3 border rounded-lg">
                          <h4 className="font-medium text-red-600">Summer (Jun-Sep)</h4>
                          <p className="text-sm text-gray-600 mb-2">Highest AQI levels (80-150)</p>
                          <ul className="text-xs text-gray-500 space-y-1">
                            <li>• Increased dust due to dry conditions</li>
                            <li>• Higher AC usage → more power generation</li>
                            <li>• Thermal inversions trap pollutants</li>
                          </ul>
                        </div>
                        <div className="p-3 border rounded-lg">
                          <h4 className="font-medium text-green-600">Winter (Dec-Feb)</h4>
                          <p className="text-sm text-gray-600 mb-2">Lowest AQI levels (40-90)</p>
                          <ul className="text-xs text-gray-500 space-y-1">
                            <li>• Lower AC demand</li>
                            <li>• Better air circulation</li>
                            <li>• Reduced dust storms</li>
                          </ul>
                        </div>
                        <div className="p-3 border rounded-lg">
                          <h4 className="font-medium text-orange-600">Transition (Mar-May, Oct-Nov)</h4>
                          <p className="text-sm text-gray-600 mb-2">Moderate AQI (50-120)</p>
                          <ul className="text-xs text-gray-500 space-y-1">
                            <li>• Sandstorm season (spring)</li>
                            <li>• Variable wind patterns</li>
                          </ul>
                        </div>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Daily Patterns */}
                <Card>
                  <CardHeader>
                    <CardTitle>Daily AQI Patterns</CardTitle>
                    <CardDescription>How air quality changes throughout the day</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-3">
                      <div className="flex justify-between items-center p-2 bg-red-50 rounded">
                        <span className="font-medium">Rush Hours (7-9 AM, 5-7 PM)</span>
                        <span className="text-red-600">Peak AQI</span>
                      </div>
                      <div className="flex justify-between items-center p-2 bg-yellow-50 rounded">
                        <span className="font-medium">Midday (11 AM - 3 PM)</span>
                        <span className="text-yellow-600">Moderate AQI</span>
                      </div>
                      <div className="flex justify-between items-center p-2 bg-green-50 rounded">
                        <span className="font-medium">Early Morning (4-6 AM)</span>
                        <span className="text-green-600">Lowest AQI</span>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Mitigation Efforts */}
                <Card>
                  <CardHeader>
                    <CardTitle>Dubai's Air Quality Initiatives</CardTitle>
                    <CardDescription>Government efforts to improve air quality</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-2">
                      <div className="text-sm">
                        <span className="font-medium">• Dubai Clean Energy Strategy 2050</span>
                        <p className="text-gray-600 ml-2">75% clean energy by 2050</p>
                      </div>
                      <div className="text-sm">
                        <span className="font-medium">• Electric Vehicle Initiative</span>
                        <p className="text-gray-600 ml-2">10% of vehicles electric by 2030</p>
                      </div>
                      <div className="text-sm">
                        <span className="font-medium">• Green Building Regulations</span>
                        <p className="text-gray-600 ml-2">Mandatory green standards for new buildings</p>
                      </div>
                      <div className="text-sm">
                        <span className="font-medium">• Public Transport Expansion</span>
                        <p className="text-gray-600 ml-2">Metro, tram, and bus network growth</p>
                      </div>
                      <div className="text-sm">
                        <span className="font-medium">• Industrial Emission Controls</span>
                        <p className="text-gray-600 ml-2">Stricter standards for industries</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </div>
          </TabsContent>

          {/* Energy Tab */}
          <TabsContent value="energy">
            <div className="space-y-6">
              {/* Data Source Status */}
              {dashboardStats?.data_sources?.energy?.includes('ElectricityMaps') ? (
                <Card className="border-green-200 bg-green-50">
                  <CardContent className="pt-4">
                    <div className="flex items-center space-x-2">
                      <Leaf className="h-5 w-5 text-green-600" />
                      <div>
                        <p className="font-medium text-green-800">Real UAE Grid Data Active</p>
                        <p className="text-sm text-green-600">
                          Live energy consumption and generation data from ElectricityMaps API for United Arab Emirates national grid.
                          Source: {dashboardStats?.data_sources?.energy}
                        </p>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ) : (
                <Card className="border-blue-200 bg-blue-50">
                  <CardContent className="pt-4">
                    <div className="flex items-center space-x-2">
                      <AlertTriangle className="h-5 w-5 text-blue-600" />
                      <div>
                        <p className="font-medium text-blue-800">Enhanced Energy Model</p>
                        <p className="text-sm text-blue-600">
                          Based on actual DEWA (Dubai Electricity & Water Authority) consumption patterns.
                          Source: {dashboardStats?.data_sources?.energy}
                        </p>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )}

              <Card>
                <CardHeader>
                  <CardTitle>Dubai Energy Consumption by DEWA Grid</CardTitle>
                  <CardDescription>Total energy consumption across Dubai's electrical grid - Source: Enhanced DEWA Model</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <AreaChart data={formatChartData(energyData, 'total_consumption')}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis />
                      <Tooltip />
                      <Area 
                        type="monotone" 
                        dataKey="total_consumption" 
                        stroke="#3B82F6" 
                        fill="#DBEAFE" 
                        name="Total Consumption (MW)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                  <CardHeader>
                    <CardTitle>Energy by Major Sectors</CardTitle>
                    <CardDescription>DEWA sectoral consumption breakdown</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ResponsiveContainer width="100%" height={250}>
                      <BarChart data={formatChartData(energyData.slice(-7), 'residential')}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="timestamp" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="residential" stackId="a" fill="#10B981" name="Residential (42%)" />
                        <Bar dataKey="commercial" stackId="a" fill="#3B82F6" name="Commercial (33%)" />
                        <Bar dataKey="industrial" stackId="a" fill="#F59E0B" name="Industrial (25%)" />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Dubai's Renewable Energy Progress</CardTitle>
                    <CardDescription>Progress toward Dubai Clean Energy Strategy 2050</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ResponsiveContainer width="100%" height={250}>
                      <LineChart data={formatChartData(energyData, 'renewable_percentage')}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="timestamp" />
                        <YAxis />
                        <Tooltip />
                        <Line 
                          type="monotone" 
                          dataKey="renewable_percentage" 
                          stroke="#10B981" 
                          strokeWidth={3}
                          name="Renewable % (Target: 75% by 2050)"
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              </div>

              {/* Granular Energy Sources */}
              <Card>
                <CardHeader>
                  <CardTitle>Dubai Energy Generation Assets & Companies</CardTitle>
                  <CardDescription>Detailed breakdown by generation facility and operator</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Major Power Plants */}
                    <div>
                      <h3 className="font-semibold mb-4">Major Power Generation Facilities</h3>
                      <div className="space-y-3">
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium text-blue-600">DEWA Jebel Ali Power Plant</h4>
                          <p className="text-sm text-gray-600">Capacity: ~9,000 MW (Gas-fired)</p>
                          <p className="text-xs text-gray-500">Primary baseload generation</p>
                        </div>
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium text-green-600">Mohammed bin Rashid Al Maktoum Solar Park</h4>
                          <p className="text-sm text-gray-600">Planned: 5,000 MW by 2030 (Currently ~1,600 MW)</p>
                          <p className="text-xs text-gray-500">World's largest single-site solar park</p>
                        </div>
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium text-purple-600">Hassyan Clean Coal Plant</h4>
                          <p className="text-sm text-gray-600">Capacity: 2,400 MW (Clean Coal)</p>
                          <p className="text-xs text-gray-500">Advanced emission controls</p>
                        </div>
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium text-cyan-600">DEWA Distributed Solar</h4>
                          <p className="text-sm text-gray-600">Rooftop solar program (Shams Dubai)</p>
                          <p className="text-xs text-gray-500">Net metering for residential/commercial</p>
                        </div>
                      </div>
                    </div>

                    {/* Energy Companies */}
                    <div>
                      <h3 className="font-semibold mb-4">Key Energy Sector Players</h3>
                      <div className="space-y-3">
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium">DEWA (Dubai Electricity & Water Authority)</h4>
                          <p className="text-sm text-gray-600">Primary utility serving Dubai</p>
                          <p className="text-xs text-gray-500">Owns generation, transmission, distribution</p>
                        </div>
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium">ACWA Power</h4>
                          <p className="text-sm text-gray-600">Solar park development partner</p>
                          <p className="text-xs text-gray-500">Independent power producer</p>
                        </div>
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium">Masdar</h4>
                          <p className="text-sm text-gray-600">Renewable energy development</p>
                          <p className="text-xs text-gray-500">Clean energy initiatives</p>
                        </div>
                        <div className="border rounded-lg p-3">
                          <h4 className="font-medium">Emirates Nuclear Energy Corporation</h4>
                          <p className="text-sm text-gray-600">Barakah Nuclear Power Plant</p>
                          <p className="text-xs text-gray-500">Supplies ~25% of UAE's electricity</p>
                        </div>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Emissions Tab */}
          <TabsContent value="emissions">
            <div className="space-y-6">
              {/* Data Source Warning */}
              <Card className="border-red-200 bg-red-50">
                <CardContent className="pt-4">
                  <div className="flex items-center space-x-2">
                    <AlertTriangle className="h-5 w-5 text-red-600" />
                    <div>
                      <p className="font-medium text-red-800">Enhanced Carbon Model</p>
                      <p className="text-sm text-red-600">
                        Based on Dubai's energy mix, industrial data, and IPCC carbon factors.
                        Real-time facility-level emissions require direct industrial monitoring access.
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Dubai CO₂ Emissions Trends</CardTitle>
                  <CardDescription>Total carbon emissions based on energy consumption and activity data</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <AreaChart data={formatChartData(emissionsData, 'co2_emissions')}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis />
                      <Tooltip />
                      <Area 
                        type="monotone" 
                        dataKey="co2_emissions" 
                        stroke="#DC2626" 
                        fill="#FEE2E2" 
                        name="CO₂ Emissions (tons)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                  <CardHeader>
                    <CardTitle>Emissions by Major Sector</CardTitle>
                    <CardDescription>CO₂ sources breakdown (tons)</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ResponsiveContainer width="100%" height={250}>
                      <BarChart data={formatChartData(emissionsData.slice(-7), 'transport_emissions')}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="timestamp" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="transport_emissions" stackId="a" fill="#DC2626" name="Transport (28%)" />
                        <Bar dataKey="industrial_emissions" stackId="a" fill="#F59E0B" name="Industrial (35%)" />
                        <Bar dataKey="building_emissions" stackId="a" fill="#8B5CF6" name="Buildings (25%)" />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Carbon Offset from Renewables</CardTitle>
                    <CardDescription>CO₂ emissions avoided through clean energy</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ResponsiveContainer width="100%" height={250}>
                      <AreaChart data={formatChartData(emissionsData, 'renewable_offset')}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="timestamp" />
                        <YAxis />
                        <Tooltip />
                        <Area 
                          type="monotone" 
                          dataKey="renewable_offset" 
                          stroke="#10B981" 
                          fill="#D1FAE5" 
                          name="CO₂ Offset (tons)"
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              </div>

              {/* Granular Emissions Sources */}
              <Card>
                <CardHeader>
                  <CardTitle>Detailed CO₂ Emissions Sources in Dubai</CardTitle>
                  <CardDescription>Granular breakdown by specific emission sources and facilities</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Transport Emissions Detail */}
                    <div>
                      <h3 className="font-semibold mb-4 text-red-600">Transport Emissions (28% of total)</h3>
                      <div className="space-y-3">
                        <div className="border-l-4 border-red-500 pl-3">
                          <h4 className="font-medium">Road Transport</h4>
                          <div className="text-sm text-gray-600 space-y-1">
                            <p>• Private vehicles: ~18% of total emissions</p>
                            <p>• Commercial trucks & delivery: ~6%</p>
                            <p>• Public buses: ~2%</p>
                            <p>• Motorcycles & taxis: ~2%</p>
                          </div>
                        </div>
                        <div className="border-l-4 border-orange-500 pl-3">
                          <h4 className="font-medium">Aviation</h4>
                          <div className="text-sm text-gray-600">
                            <p>• Dubai International Airport operations</p>
                            <p>• Al Maktoum International Airport</p>
                          </div>
                        </div>
                        <div className="border-l-4 border-blue-500 pl-3">
                          <h4 className="font-medium">Marine Transport</h4>
                          <div className="text-sm text-gray-600">
                            <p>• Port Rashid cargo operations</p>
                            <p>• Jebel Ali Port shipping</p>
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Industrial Emissions Detail */}
                    <div>
                      <h3 className="font-semibold mb-4 text-orange-600">Industrial Emissions (35% of total)</h3>
                      <div className="space-y-3">
                        <div className="border-l-4 border-gray-500 pl-3">
                          <h4 className="font-medium">Power Generation</h4>
                          <div className="text-sm text-gray-600 space-y-1">
                            <p>• DEWA Jebel Ali Power Plant: ~20%</p>
                            <p>• Hassyan Clean Coal Plant: ~8%</p>
                            <p>• District cooling plants: ~4%</p>
                          </div>
                        </div>
                        <div className="border-l-4 border-yellow-500 pl-3">
                          <h4 className="font-medium">Manufacturing</h4>
                          <div className="text-sm text-gray-600 space-y-1">
                            <p>• Dubai Industrial City facilities</p>
                            <p>• Al Quoz industrial area</p>
                            <p>• JAFZA manufacturing plants</p>
                          </div>
                        </div>
                        <div className="border-l-4 border-pink-500 pl-3">
                          <h4 className="font-medium">Petrochemicals & Refining</h4>
                          <div className="text-sm text-gray-600">
                            <p>• ENOC refinery operations</p>
                            <p>• Chemical processing facilities</p>
                          </div>
                        </div>
                        <div className="border-l-4 border-green-500 pl-3">
                          <h4 className="font-medium">Construction Materials</h4>
                          <div className="text-sm text-gray-600">
                            <p>• Cement production (DUCEM, RAK Cement)</p>
                            <p>• Steel & aluminum processing</p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Building Emissions */}
                  <div className="mt-6">
                    <h3 className="font-semibold mb-4 text-purple-600">Building Emissions (25% of total)</h3>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      <div className="border rounded-lg p-3">
                        <h4 className="font-medium">Residential Buildings</h4>
                        <div className="text-sm text-gray-600 mt-2">
                          <p>• Air conditioning: ~60% of building emissions</p>
                          <p>• Water heating: ~20%</p>
                          <p>• Lighting & appliances: ~20%</p>
                        </div>
                      </div>
                      <div className="border rounded-lg p-3">
                        <h4 className="font-medium">Commercial Buildings</h4>
                        <div className="text-sm text-gray-600 mt-2">
                          <p>• Shopping malls (Dubai Mall, Mall of Emirates)</p>
                          <p>• Office towers (DIFC, Business Bay)</p>
                          <p>• Hotels & hospitality sector</p>
                        </div>
                      </div>
                      <div className="border rounded-lg p-3">
                        <h4 className="font-medium">Government Buildings</h4>
                        <div className="text-sm text-gray-600 mt-2">
                          <p>• Dubai Municipality facilities</p>
                          <p>• Schools & universities</p>
                          <p>• Healthcare facilities</p>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Carbon Intensity Factors */}
                  <div className="mt-6 p-4 bg-gray-50 rounded-lg">
                    <h4 className="font-semibold mb-2">Carbon Intensity Factors Used</h4>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                      <div>
                        <span className="font-medium">Natural Gas:</span>
                        <p>0.202 kg CO₂/kWh</p>
                      </div>
                      <div>
                        <span className="font-medium">Coal:</span>
                        <p>0.341 kg CO₂/kWh</p>
                      </div>
                      <div>
                        <span className="font-medium">Gasoline:</span>
                        <p>2.31 kg CO₂/liter</p>
                      </div>
                      <div>
                        <span className="font-medium">Diesel:</span>
                        <p>2.68 kg CO₂/liter</p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
};

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Dashboard />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
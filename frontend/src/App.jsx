import { useState, useEffect, useCallback } from 'react'
import { RefreshCw, Wind, MapPin, Activity, AlertCircle, Github } from 'lucide-react'
import { getCurrentAQI, getHistory, getForecast, getMetrics, refreshData } from './api'
import AlertBanner from './components/AlertBanner'
import CurrentAQICard from './components/CurrentAQICard'
import WeatherCard from './components/WeatherCard'
import HistoryChart from './components/HistoryChart'
import ForecastChart from './components/ForecastChart'
import MetricsCard from './components/MetricsCard'

function App() {
  const [data, setData] = useState({
    current: null,
    history: [],
    forecast: [],
    metrics: []
  });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchAllData = useCallback(async () => {
    try {
      setError(null);
      const [currentRes, historyRes, forecastRes, metricsRes] = await Promise.all([
        getCurrentAQI().catch(e => { console.error("Current AQI error", e); return null; }),
        getHistory(7).catch(e => { console.error("History error", e); return []; }),
        getForecast(72).catch(e => { console.error("Forecast error", e); return []; }),
        getMetrics().catch(e => { console.error("Metrics error", e); return []; })
      ]);

      setData({
        current: currentRes,
        history: historyRes,
        forecast: forecastRes,
        metrics: metricsRes
      });
      setLastUpdated(new Date());
    } catch (err) {
      console.error("Error fetching data:", err);
      setError("Failed to connect to the LahoreAir API. Please ensure the backend is running.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    fetchAllData();
  }, [fetchAllData]);

  const hasForecast = data.forecast.length > 0;

  useEffect(() => {
    const refreshInterval = hasForecast ? 10 * 60 * 1000 : 30 * 1000;
    const interval = setInterval(() => {
      setRefreshing(true);
      fetchAllData();
    }, refreshInterval);
    
    return () => clearInterval(interval);
  }, [fetchAllData, hasForecast]);

  const handleManualRefresh = async () => {
    setRefreshing(true);
    try {
      await refreshData();
      await fetchAllData();
    } catch (err) {
      console.error("Refresh failed:", err);
      // Fallback to just re-fetching what's there
      await fetchAllData();
    }
  };

  if (loading && !data.current) {
    return (
      <div className="min-h-screen bg-smog-900 flex flex-col items-center justify-center text-gray-300">
        <Wind className="w-16 h-16 animate-pulse text-blue-400 mb-6" />
        <h1 className="text-2xl font-bold mb-2">LahoreAir</h1>
        <p className="text-gray-500 flex items-center gap-2">
          <RefreshCw className="w-4 h-4 animate-spin" /> Loading air quality data...
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-smog-900 text-gray-100 font-sans selection:bg-blue-500/30">
      {/* Header */}
      <header className="sticky top-0 z-50 bg-smog-900/80 backdrop-blur-md border-b border-smog-700 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-blue-500/20 p-2 rounded-lg">
              <Wind className="w-6 h-6 text-blue-400" />
            </div>
            <div>
              <h1 className="font-bold text-xl leading-tight">LahoreAir</h1>
              <p className="text-xs text-gray-400 hidden sm:block">AQI Forecasting Dashboard · Punjab, Pakistan</p>
            </div>
            <a
              href="https://github.com/fahadjavaid114/LahoreAir"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="LahoreAir on GitHub (opens in a new tab)"
              className="inline-flex shrink-0 items-center gap-2 rounded-lg border border-smog-600 bg-smog-800 p-2 text-sm transition-colors hover:bg-smog-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400"
            >
              <Github className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">GitHub</span>
            </a>
          </div>
          
          <div className="flex items-center gap-4">
            <span className="text-xs text-gray-500 hidden sm:inline-block">
              {lastUpdated ? `Last updated: ${lastUpdated.toLocaleTimeString()}` : ''}
            </span>
            <button 
              onClick={handleManualRefresh}
              disabled={refreshing}
              className="flex items-center gap-2 px-3 py-1.5 bg-smog-800 hover:bg-smog-700 border border-smog-600 rounded-lg text-sm transition-colors disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin text-blue-400' : ''}`} />
              <span className="hidden sm:inline">{refreshing ? 'Refreshing...' : 'Refresh'}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        {error ? (
          <div className="bg-red-900/20 border border-red-500/50 p-6 rounded-2xl flex items-start gap-4">
            <AlertCircle className="w-6 h-6 text-red-400 shrink-0 mt-1" />
            <div>
              <h3 className="text-lg font-semibold text-red-200">Connection Error</h3>
              <p className="text-red-300/80 mt-1 mb-4">{error}</p>
              <button onClick={fetchAllData} className="px-4 py-2 bg-red-500/20 hover:bg-red-500/30 text-red-300 rounded-lg transition-colors text-sm font-medium">
                Try Again
              </button>
            </div>
          </div>
        ) : (
          <>
            {/* Alert Banner for Unhealthy AQI */}
            {data.current && <AlertBanner aqi={data.current.aqi} recommendation={data.current.health_recommendation} />}

            {/* Top Row: Current AQI & Weather */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2">
                <CurrentAQICard data={data.current} />
              </div>
              <div className="lg:col-span-1">
                <WeatherCard weather={data.current} />
              </div>
            </div>

            {/* Middle Row: History */}
            <div className="w-full">
              <HistoryChart data={data.history} />
            </div>

            {/* Bottom Row: Forecast */}
            <div className="w-full">
              <ForecastChart data={data.forecast} />
            </div>

            {/* Metrics Row */}
            <div className="w-full">
              <MetricsCard metrics={data.metrics} />
            </div>
          </>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-smog-800 mt-12 py-8 bg-smog-900">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row justify-between items-center text-xs text-gray-500">
          <p>© {new Date().getFullYear()} LahoreAir. All rights reserved.</p>
          <div className="flex gap-4 mt-4 sm:mt-0">
            <span>Data sources: Open-Meteo, OpenAQ</span>
            <span>·</span>
            <span>Model: Prophet + Random Forest</span>
          </div>
        </div>
      </footer>
    </div>
  )
}

export default App

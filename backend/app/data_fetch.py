import requests
import pandas as pd
from datetime import datetime, timedelta
import logging
import os
from . import db

logger = logging.getLogger(__name__)

def pm25_to_aqi(pm25):
    """Convert PM2.5 to US EPA AQI."""
    if pm25 is None or pd.isna(pm25):
        return None
    
    if pm25 <= 12.0:
        return ((50 - 0) / (12.0 - 0.0)) * (pm25 - 0.0) + 0
    elif pm25 <= 35.4:
        return ((100 - 51) / (35.4 - 12.1)) * (pm25 - 12.1) + 51
    elif pm25 <= 55.4:
        return ((150 - 101) / (55.4 - 35.5)) * (pm25 - 35.5) + 101
    elif pm25 <= 150.4:
        return ((200 - 151) / (150.4 - 55.5)) * (pm25 - 55.5) + 151
    elif pm25 <= 250.4:
        return ((300 - 201) / (250.4 - 150.5)) * (pm25 - 150.5) + 201
    elif pm25 <= 350.4:
        return ((400 - 301) / (350.4 - 250.5)) * (pm25 - 250.5) + 301
    elif pm25 <= 500.4:
        return ((500 - 401) / (500.4 - 350.5)) * (pm25 - 350.5) + 401
    else:
        return 500

def fetch_openmeteo_air_quality(start_date, end_date):
    """Fetch AQI data from Open-Meteo Air Quality API."""
    url = f"https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": 31.5497,
        "longitude": 74.3436,
        "hourly": "pm2_5",
        "start_date": start_date,
        "end_date": end_date
    }
    
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        if "hourly" not in data:
            return pd.DataFrame()
            
        df = pd.DataFrame({
            "timestamp": data["hourly"]["time"],
            "pm25": data["hourly"]["pm2_5"]
        })
        
        # Convert timestamps to UTC ISO format strings assuming they might be local or ISO already
        df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%dT%H:%M:%S')
        df['aqi'] = df['pm25'].apply(pm25_to_aqi)
        df['city'] = 'Lahore'
        
        return df.dropna(subset=['pm25'])
    except Exception as e:
        logger.error(f"Error fetching Open-Meteo AQI: {e}")
        return pd.DataFrame()

def fetch_openmeteo_weather_historical(start_date, end_date):
    """Fetch historical weather data from Open-Meteo."""
    url = f"https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": 31.5497,
        "longitude": 74.3436,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,precipitation",
        "start_date": start_date,
        "end_date": end_date
    }
    
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        if "hourly" not in data:
            return pd.DataFrame()
            
        df = pd.DataFrame({
            "timestamp": data["hourly"]["time"],
            "temperature_2m": data["hourly"]["temperature_2m"],
            "relative_humidity_2m": data["hourly"]["relative_humidity_2m"],
            "wind_speed_10m": data["hourly"]["wind_speed_10m"],
            "wind_direction_10m": data["hourly"]["wind_direction_10m"],
            "precipitation": data["hourly"]["precipitation"]
        })
        
        df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%dT%H:%M:%S')
        return df
    except Exception as e:
        logger.error(f"Error fetching Open-Meteo historical weather: {e}")
        return pd.DataFrame()

def fetch_openmeteo_weather_forecast():
    """Fetch 7-day weather forecast from Open-Meteo."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": 31.5497,
        "longitude": 74.3436,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,precipitation",
        "timezone": "UTC"
    }
    
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        if "hourly" not in data:
            return pd.DataFrame()
            
        df = pd.DataFrame({
            "timestamp": data["hourly"]["time"],
            "temperature_2m": data["hourly"]["temperature_2m"],
            "relative_humidity_2m": data["hourly"]["relative_humidity_2m"],
            "wind_speed_10m": data["hourly"]["wind_speed_10m"],
            "wind_direction_10m": data["hourly"]["wind_direction_10m"],
            "precipitation": data["hourly"]["precipitation"]
        })
        
        df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%dT%H:%M:%S')
        return df
    except Exception as e:
        logger.error(f"Error fetching Open-Meteo weather forecast: {e}")
        return pd.DataFrame()

def fetch_waqi_current(token):
    """Fetch current AQI from WAQI."""
    if not token:
        return None
        
    url = f"https://api.waqi.info/feed/lahore/?token={token}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if data.get("status") == "ok":
            d = data["data"]
            return {
                "aqi": d.get("aqi"),
                "pm25": d.get("iaqi", {}).get("pm25", {}).get("v"),
                "timestamp": d.get("time", {}).get("iso"),
                "dominentpol": d.get("dominentpol")
            }
    except Exception as e:
        logger.error(f"Error fetching WAQI: {e}")
    return None

def fetch_openaq_lahore(days=90):
    """Fetch data from OpenAQ v3 API as secondary source."""
    api_key = os.getenv("OPENAQ_API_KEY")
    if not api_key:
        return pd.DataFrame()
    headers = {"X-API-Key": api_key}
    
    locations_url = "https://api.openaq.org/v3/locations?city=Lahore&country_id=PK&limit=10"
    try:
        loc_resp = requests.get(locations_url, headers=headers, timeout=15)
        loc_resp.raise_for_status()
        locations = loc_resp.json().get("results", [])
        
        if not locations:
            return pd.DataFrame()
            
        location_id = locations[0]["id"]
        
        date_from = (datetime.utcnow() - timedelta(days=days)).strftime('%Y-%m-%d')
        measurements_url = f"https://api.openaq.org/v3/locations/{location_id}/measurements?parameter=pm25&date_from={date_from}&limit=1000"
        
        meas_resp = requests.get(measurements_url, headers=headers, timeout=20)
        meas_resp.raise_for_status()
        measurements = meas_resp.json().get("results", [])
        
        if not measurements:
            return pd.DataFrame()
            
        df = pd.DataFrame([{
            "timestamp": m["period"]["datetimeFrom"]["utc"],
            "pm25": m["value"]
        } for m in measurements])
        
        df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%dT%H:%M:%S')
        df['aqi'] = df['pm25'].apply(pm25_to_aqi)
        df['city'] = 'Lahore'
        
        return df
    except Exception as e:
        logger.error(f"Error fetching OpenAQ: {e}")
        return pd.DataFrame()

def run_full_data_fetch():
    """Orchestrate data fetching and caching."""
    end_dt = datetime.utcnow()
    start_dt = end_dt - timedelta(days=90)
    
    start_str = start_dt.strftime('%Y-%m-%d')
    end_str = end_dt.strftime('%Y-%m-%d')
    
    logger.info("Fetching Open-Meteo AQI history...")
    aqi_df = fetch_openmeteo_air_quality(start_str, end_str)
    if not aqi_df.empty:
        db.cache_aqi(aqi_df, source='openmeteo')
        
    logger.info("Fetching Open-Meteo Weather history...")
    weather_df = fetch_openmeteo_weather_historical(start_str, end_str)
    if not weather_df.empty:
        db.cache_weather(weather_df, is_forecast=False)
        
    logger.info("Fetching Open-Meteo Weather forecast...")
    forecast_df = fetch_openmeteo_weather_forecast()
    if not forecast_df.empty:
        forecast_df = forecast_df[forecast_df['timestamp'] > end_dt.isoformat()]
        db.cache_weather(forecast_df, is_forecast=True)
        
    # Optional OpenAQ fetch
    logger.info("Fetching OpenAQ data...")
    openaq_df = fetch_openaq_lahore(days=30)
    if not openaq_df.empty:
        db.cache_aqi(openaq_df, source='openaq')
        
    return {
        "status": "success",
        "aqi_records_fetched": len(aqi_df),
        "weather_records_fetched": len(weather_df),
        "forecast_records_fetched": len(forecast_df)
    }

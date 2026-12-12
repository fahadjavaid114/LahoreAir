from fastapi import APIRouter, Query, BackgroundTasks
from . import db, data_fetch, model as ml_model
import pandas as pd
from datetime import datetime, timedelta
import os

router = APIRouter()

def get_aqi_info(aqi):
    if aqi is None or pd.isna(aqi): 
        return {
            'category': 'Unknown', 
            'color': '#808080', 
            'health_recommendation': 'Data unavailable.'
        }
    
    aqi = int(aqi)
    if aqi <= 50: 
        return {
            'category': 'Good', 
            'color': '#00E400', 
            'health_recommendation': 'Air quality is satisfactory. Enjoy outdoor activities.'
        }
    elif aqi <= 100: 
        return {
            'category': 'Moderate', 
            'color': '#FFFF00', 
            'health_recommendation': 'Air quality is acceptable. Sensitive individuals should consider reducing prolonged outdoor exertion.'
        }
    elif aqi <= 150: 
        return {
            'category': 'Unhealthy for Sensitive Groups', 
            'color': '#FF7E00', 
            'health_recommendation': 'Sensitive groups (elderly, children, those with respiratory issues) should reduce outdoor activity.'
        }
    elif aqi <= 200: 
        return {
            'category': 'Unhealthy', 
            'color': '#FF0000', 
            'health_recommendation': 'Everyone may experience health effects. Avoid prolonged outdoor exertion. Wear a mask outdoors.'
        }
    elif aqi <= 300: 
        return {
            'category': 'Very Unhealthy', 
            'color': '#8F3F97', 
            'health_recommendation': 'Health alert! Avoid all outdoor activities. Keep windows closed.'
        }
    else: 
        return {
            'category': 'Hazardous', 
            'color': '#7E0023', 
            'health_recommendation': 'Health emergency! Stay indoors. Avoid all outdoor exposure. Use air purifiers if available.'
        }

@router.get("/health")
def health_check():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}

@router.get("/current")
def get_current():
    # Try WAQI first
    waqi_token = os.getenv("WAQI_TOKEN")
    waqi_data = data_fetch.fetch_waqi_current(waqi_token) if waqi_token else None
    
    # Fallback to DB
    history_df = db.get_aqi_history(days=1)
    weather_df = db.get_weather_history(days=1)
    
    current = {
        "city": "Lahore",
        "country": "Pakistan",
        "aqi": None,
        "pm25": None,
        "temperature": None,
        "humidity": None,
        "wind_speed": None,
        "wind_direction": None,
        "last_updated": None,
    }
    
    if waqi_data and waqi_data['aqi']:
        current["aqi"] = waqi_data["aqi"]
        current["pm25"] = waqi_data["pm25"]
        current["last_updated"] = waqi_data["timestamp"]
    elif not history_df.empty:
        latest = history_df.iloc[-1]
        current["aqi"] = latest["aqi"]
        current["pm25"] = latest["pm25"]
        current["last_updated"] = f'{latest["timestamp"]}Z'
        
    if not weather_df.empty:
        latest_w = weather_df.iloc[-1]
        current["temperature"] = latest_w["temperature_2m"]
        current["humidity"] = latest_w["relative_humidity_2m"]
        current["wind_speed"] = latest_w["wind_speed_10m"]
        current["wind_direction"] = latest_w["wind_direction_10m"]
        
    info = get_aqi_info(current["aqi"])
    current.update(info)
    
    return current

@router.get("/history")
def get_history(days: int = Query(7, le=30)):
    aqi_df = db.get_aqi_history(days)
    weather_df = db.get_weather_history(days)
    
    if aqi_df.empty:
        return []
        
    aqi_df['timestamp'] = pd.to_datetime(aqi_df['timestamp'])
    
    if not weather_df.empty:
        weather_df['timestamp'] = pd.to_datetime(weather_df['timestamp'])
        merged = pd.merge_asof(
            aqi_df.sort_values('timestamp'),
            weather_df.sort_values('timestamp'),
            on='timestamp',
            direction='nearest',
            tolerance=pd.Timedelta(hours=1)
        )
    else:
        merged = aqi_df
        
    merged['timestamp'] = merged['timestamp'].dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    merged = merged.astype(object).where(merged.notna(), None)
    
    # Select relevant columns
    cols = ['timestamp', 'aqi', 'pm25']
    for c in ['temperature_2m', 'relative_humidity_2m', 'wind_speed_10m']:
        if c in merged.columns:
            cols.append(c)
            
    return merged[cols].to_dict(orient='records')

@router.get("/forecast")
def get_forecast(background_tasks: BackgroundTasks, hours: int = Query(72, ge=1, le=168)):
    background_tasks.add_task(ml_model.refresh_forecast)

    forecast_df = db.get_forecast()
    if forecast_df.empty:
        return []
        
    forecast_df['timestamp'] = pd.to_datetime(forecast_df['timestamp'])
    now = datetime.utcnow()
    
    # Filter for future only, up to `hours`
    mask = (forecast_df['timestamp'] >= now) & (forecast_df['timestamp'] <= now + timedelta(hours=hours))
    filtered = forecast_df[mask].copy()
    
    if filtered.empty:
        return []
        
    filtered['timestamp'] = filtered['timestamp'].dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    
    results = []
    for _, row in filtered.iterrows():
        info = get_aqi_info(row['yhat'])
        item = {
            'timestamp': row['timestamp'],
            'yhat': max(0, row['yhat']),
            'yhat_lower': max(0, row['yhat_lower']) if pd.notna(row['yhat_lower']) else None,
            'yhat_upper': max(0, row['yhat_upper']) if pd.notna(row['yhat_upper']) else None,
            'model_name': row['model_name'],
        }
        item.update(info)
        results.append(item)
        
    return results

@router.get("/metrics")
def get_metrics():
    return db.get_metrics()

@router.api_route("/refresh", methods=["GET", "POST"])
def refresh_data(background_tasks: BackgroundTasks):
    background_tasks.add_task(ml_model.refresh_forecast, force=True)
    return {"status": "refresh_started", "message": "Data and forecast refresh started in the background"}

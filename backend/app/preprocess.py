import pandas as pd
from datetime import datetime, timedelta
from . import db

PROPHET_REGRESSORS = ['temperature_2m', 'relative_humidity_2m', 'wind_speed_10m']

def load_training_data(days=90):
    """Load AQI and weather from DB, merge on hourly timestamp."""
    aqi_df = db.get_all_aqi_for_training(days)
    weather_df = db.get_all_weather_for_training(days)
    
    if aqi_df.empty or weather_df.empty:
        return pd.DataFrame()
        
    aqi_df['timestamp'] = pd.to_datetime(aqi_df['timestamp'])
    weather_df['timestamp'] = pd.to_datetime(weather_df['timestamp'])
    
    aqi_df = aqi_df.sort_values('timestamp')
    weather_df = weather_df.sort_values('timestamp')
    
    merged = pd.merge_asof(
        aqi_df, 
        weather_df,
        on='timestamp',
        direction='nearest',
        tolerance=pd.Timedelta('1h')
    )
    
    # Interpolate missing values
    numeric_columns = merged.select_dtypes(include='number').columns
    merged[numeric_columns] = merged[numeric_columns].interpolate(limit=3, limit_area='inside')
    merged = merged.dropna(subset=['aqi'])
    return merged

def engineer_features(df):
    """Add datetime and rolling features."""
    if df.empty:
        return df
        
    df = df.copy()
    
    df['ds'] = df['timestamp']
    df['y'] = df['aqi']
    
    df['hour_of_day'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.dayofweek
    df['month'] = df['timestamp'].dt.month
    df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
    
    # Sort for rolling windows
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    df['rolling_24h_aqi'] = df['y'].rolling(window=24, min_periods=1).mean()
    df['rolling_7d_aqi'] = df['y'].rolling(window=24*7, min_periods=1).mean()
    
    if 'relative_humidity_2m' in df.columns and 'wind_speed_10m' in df.columns:
        df['humidity_wind_interaction'] = df['relative_humidity_2m'] * df['wind_speed_10m']
        
    # Drop rows with NaNs introduced by rolling if needed, but min_periods=1 prevents most
    return df

def get_prophet_dataframe(df):
    """Format df for Prophet. 'y' column is optional (not needed for future prediction)."""
    cols = ['ds']
    if 'y' in df.columns:
        cols.append('y')
    for r in PROPHET_REGRESSORS:
        if r in df.columns:
            cols.append(r)
    return df[cols].copy()

def get_rf_features_target(df):
    """Format df for scikit-learn Random Forest."""
    features = [
        'temperature_2m', 'relative_humidity_2m', 'wind_speed_10m', 'wind_direction_10m',
        'precipitation', 'hour_of_day', 'day_of_week', 'month', 'is_weekend',
        'rolling_24h_aqi', 'rolling_7d_aqi', 'humidity_wind_interaction'
    ]
    
    # Ensure features exist
    actual_features = [f for f in features if f in df.columns]
    
    # Drop NaNs
    valid_df = df.dropna(subset=actual_features + ['y']).copy()
    
    X = valid_df[actual_features]
    y = valid_df['y']
    return X, y

def prepare_forecast_future(weather_forecast_df, periods=72):
    """Create future dataframe for Prophet based on weather forecast."""
    if weather_forecast_df.empty:
        return pd.DataFrame()

    now = datetime.utcnow()
    df = weather_forecast_df.copy()
    df['ds'] = pd.to_datetime(df['timestamp'])
    upcoming = df['ds'].between(now, now + timedelta(hours=periods), inclusive='right')
    return df.loc[upcoming].dropna(subset=PROPHET_REGRESSORS).sort_values('ds')

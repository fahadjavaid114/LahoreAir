import os
from pathlib import Path
import joblib
import pandas as pd
from prophet import Prophet
from sklearn.ensemble import RandomForestRegressor
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error
from datetime import datetime, timedelta
import logging
import warnings
from threading import Lock
from time import monotonic
from . import data_fetch, db, preprocess

# Suppress Prophet logs
logging.getLogger('cmdstanpy').setLevel(logging.WARNING)
warnings.filterwarnings('ignore', category=FutureWarning)

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).parent.parent / 'models'
_refresh_lock = Lock()
_last_refresh_attempt = float('-inf')

def _ensure_models_dir():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

def train_prophet_model(df):
    """Train and save Prophet model."""
    _ensure_models_dir()
    m = Prophet(daily_seasonality=True, weekly_seasonality=True, yearly_seasonality=False)
    
    for r in preprocess.PROPHET_REGRESSORS:
        if r in df.columns:
            m.add_regressor(r)
            
    m.fit(df)
    model_path = MODELS_DIR / 'prophet_model.pkl'
    joblib.dump(m, model_path)
    return m

def train_rf_model(X, y):
    """Train and save RF model."""
    _ensure_models_dir()
    rf = RandomForestRegressor(n_estimators=100, random_state=42)
    rf.fit(X, y)
    model_path = MODELS_DIR / 'rf_model.pkl'
    joblib.dump(rf, model_path)
    return rf

def load_prophet_model():
    path = MODELS_DIR / 'prophet_model.pkl'
    if path.exists():
        return joblib.load(path)
    return None

def load_rf_model():
    path = MODELS_DIR / 'rf_model.pkl'
    if path.exists():
        return joblib.load(path)
    return None

def evaluate_model(y_true, y_pred):
    if len(y_true) == 0 or len(y_pred) == 0:
        return {'mae': 0.0, 'rmse': 0.0}
    mae = mean_absolute_error(y_true, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    return {'mae': float(mae), 'rmse': float(rmse)}

def run_prophet_forecast(model, future_df):
    """Predict using Prophet."""
    forecast = model.predict(future_df)
    return forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']]

def update_prophet_forecast(model, weather_forecast_df):
    future_df = preprocess.prepare_forecast_future(weather_forecast_df)
    if future_df.empty:
        logger.warning('No upcoming weather data available for the AQI forecast')
        return future_df

    forecast_df = run_prophet_forecast(model, preprocess.get_prophet_dataframe(future_df))
    db.cache_forecast(forecast_df, 'Prophet')
    return forecast_df

def cache_openmeteo_forecast():
    now = datetime.utcnow()
    end = now + timedelta(hours=72)
    aqi = data_fetch.fetch_openmeteo_air_quality(now.date().isoformat(), end.date().isoformat())
    if aqi.empty:
        return

    timestamps = pd.to_datetime(aqi['timestamp'])
    upcoming = timestamps.between(now, end, inclusive='right')
    forecast = aqi.loc[upcoming, ['aqi']].rename(columns={'aqi': 'yhat'})
    forecast['ds'] = timestamps.loc[upcoming]
    db.cache_forecast(forecast.dropna(), 'Open-Meteo')

def train_and_evaluate(df, weather_forecast_df):
    """Main pipeline for training and evaluation."""
    if df.empty:
        return None, None, None
        
    df_engineered = preprocess.engineer_features(df)
    
    # Split train/test (last 14 days as test)
    cutoff = df_engineered['ds'].max() - timedelta(days=14)
    train_df = df_engineered[df_engineered['ds'] < cutoff]
    test_df = df_engineered[df_engineered['ds'] >= cutoff]
    
    if train_df.empty or test_df.empty:
        train_df = df_engineered
        test_df = df_engineered.tail(24) # Fallback if less than 14 days of data
        
    # Prophet
    prophet_train = preprocess.get_prophet_dataframe(train_df).dropna()
    if len(prophet_train) < 2:
        logger.warning('Not enough AQI and weather data to train Prophet')
        return None, None, None

    prophet_model = train_prophet_model(prophet_train)
    forecast_df = update_prophet_forecast(prophet_model, weather_forecast_df)

    prophet_test = preprocess.get_prophet_dataframe(test_df).dropna()
    prophet_metrics = None
    if not prophet_test.empty:
        prophet_preds = prophet_model.predict(prophet_test.drop(columns=['y']))
        prophet_metrics = evaluate_model(prophet_test['y'], prophet_preds['yhat'])
        db.cache_metrics('Prophet', prophet_metrics['mae'], prophet_metrics['rmse'])
    
    # RF
    X_train, y_train = preprocess.get_rf_features_target(train_df)
    if not X_train.empty:
        rf_model = train_rf_model(X_train, y_train)
        X_test, y_test = preprocess.get_rf_features_target(test_df)
        if not X_test.empty:
            rf_preds = rf_model.predict(X_test)
            rf_metrics = evaluate_model(y_test, rf_preds)
            db.cache_metrics('RandomForest', rf_metrics['mae'], rf_metrics['rmse'])
        else:
            rf_metrics = {'mae': 0.0, 'rmse': 0.0}
    else:
        rf_metrics = {'mae': 0.0, 'rmse': 0.0}
        
    return prophet_metrics, rf_metrics, forecast_df

def is_model_stale(max_age_hours=24):
    path = MODELS_DIR / 'prophet_model.pkl'
    if not path.exists():
        return True
    
    mtime = datetime.fromtimestamp(os.path.getmtime(path))
    age = (datetime.now() - mtime).total_seconds() / 3600.0
    return age > max_age_hours

def refresh_forecast(force=False):
    """Refresh the forecast when its horizon shrinks, even with a recent model."""
    global _last_refresh_attempt
    if not _refresh_lock.acquire(blocking=False):
        return

    try:
        now = datetime.utcnow()
        if monotonic() - _last_refresh_attempt < 60:
            return

        cached_df = db.get_forecast()
        timestamps = pd.to_datetime(cached_df['timestamp'])
        remaining = timestamps.between(now, now + timedelta(hours=72), inclusive='right')
        if not force and remaining.sum() >= 66:
            return

        _last_refresh_attempt = monotonic()
        data_fetch.run_full_data_fetch()
        weather_future = db.get_weather_forecast()
        forecast = None
        try:
            if force or is_model_stale():
                _, _, forecast = train_and_evaluate(preprocess.load_training_data(days=90), weather_future)
            else:
                forecast = update_prophet_forecast(load_prophet_model(), weather_future)
        except Exception:
            logger.exception('Prophet forecast refresh failed')
            if (pd.to_datetime(db.get_forecast()['created_at']) >= now).any():
                return

        if forecast is None or forecast.empty:
            cache_openmeteo_forecast()
    except Exception:
        logger.exception('Failed to refresh the AQI forecast')
    finally:
        _refresh_lock.release()

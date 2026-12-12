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
from . import db, preprocess

# Suppress Prophet logs
logging.getLogger('cmdstanpy').setLevel(logging.WARNING)
warnings.filterwarnings('ignore', category=FutureWarning)

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).parent.parent / 'models'

def _ensure_models_dir():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

def train_prophet_model(df):
    """Train and save Prophet model."""
    _ensure_models_dir()
    m = Prophet(daily_seasonality=True, weekly_seasonality=True, yearly_seasonality=False)
    
    regressors = ['temperature_2m', 'relative_humidity_2m', 'wind_speed_10m']
    for r in regressors:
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
    prophet_train = preprocess.get_prophet_dataframe(train_df)
    prophet_model = train_prophet_model(prophet_train)
    
    prophet_test = preprocess.get_prophet_dataframe(test_df)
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
        
    # Forecast future using Prophet
    future_df = preprocess.prepare_forecast_future(weather_forecast_df, periods=72)
    prophet_future = preprocess.get_prophet_dataframe(future_df) # to filter cols
    forecast_df = run_prophet_forecast(prophet_model, prophet_future)
    db.cache_forecast(forecast_df, 'Prophet')
    
    return prophet_metrics, rf_metrics, forecast_df

def is_model_stale(max_age_hours=24):
    path = MODELS_DIR / 'prophet_model.pkl'
    if not path.exists():
        return True
    
    mtime = datetime.fromtimestamp(os.path.getmtime(path))
    age = (datetime.now() - mtime).total_seconds() / 3600.0
    return age > max_age_hours

def get_cached_forecast_or_retrain():
    cached_df = db.get_forecast()
    
    # Check if forecast is fresh
    if not cached_df.empty:
        latest = pd.to_datetime(cached_df['created_at']).max()
        age = (datetime.utcnow() - latest).total_seconds() / 3600.0
        if age < 6.0:
            return cached_df
            
    # Retrain
    logger.info("Retraining models and generating new forecast...")
    df = preprocess.load_training_data(days=90)
    weather_future = db.get_weather_forecast()
    _, _, forecast_df = train_and_evaluate(df, weather_future)
    
    if forecast_df is None:
        return cached_df
    return forecast_df

from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
from time import monotonic, time
import logging

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from . import data_fetch, db, preprocess

logger = logging.getLogger(__name__)
MODELS_DIR = Path(__file__).parent.parent / 'models'
MODEL_FILE = 'hourly_forecast_v1.joblib'
TRAINING_DAYS = 400
EVALUATION_DAYS = 21
FORECAST_HOURS = preprocess.FORECAST_HOURS
BASELINES = {
    'Persistence': 'aqi_lag_1',
    'Seasonal Naive': 'seasonal_naive',
    'Recent Seasonal Mean': 'recent_seasonal_mean',
}
BLEND = 'Forecast Blend'
_refresh_lock = Lock()
_last_refresh_attempt = float('-inf')


def predict(frame, name, estimator):
    if name in BASELINES:
        return frame[BASELINES[name]].to_numpy()
    inputs = frame.drop(columns=['issued_at', 'valid_at', 'actual'], errors='ignore')
    return np.clip(estimator.predict(inputs) + frame['recent_seasonal_mean'].to_numpy(), 0, 500)


def blend_predictions(frame, candidates, weights):
    predictions = np.column_stack([predict(frame, name, estimator) for name, estimator in candidates.items()])
    bands = np.searchsorted(preprocess.HORIZONS, frame['lead_hours'])
    return np.sum(predictions * weights[bands], axis=1)


def fit_blend(validation, candidates):
    predictions = np.column_stack([predict(validation, name, estimator) for name, estimator in candidates.items()])
    bands = np.searchsorted(preprocess.HORIZONS, validation['lead_hours'])
    initial = np.full(len(candidates), 1 / len(candidates))
    weights = []
    for band in range(len(preprocess.HORIZONS)):
        panel = predictions[bands == band]
        actual = validation.loc[bands == band, 'actual'].to_numpy()
        if not len(actual):
            weights.append(initial)
            continue

        def loss(coefs):
            errors = panel @ coefs - actual
            return np.sqrt(errors**2 + 1).mean() + 2 * np.sum((coefs - initial)**2)

        result = minimize(
            loss, initial, method='SLSQP', bounds=[(0, 1)] * len(initial),
            constraints={'type': 'eq', 'fun': lambda coefs: coefs.sum() - 1},
        )
        weights.append(result.x if result.success else initial)
    return np.asarray(weights)


def fit_candidates(specifications, training):
    inputs = training.drop(columns=['issued_at', 'valid_at', 'actual'])
    residual = training['actual'] - training['recent_seasonal_mean']
    return {name: clone(estimator).fit(inputs, residual) for name, estimator in specifications.items()}


def train_forecasters(aqi, archived_weather):
    """Choose on a validation block and report scores on a separate chronological holdout."""
    latest = aqi.dropna().index.max()
    if aqi.empty or pd.isna(latest) or latest - aqi.index[0] < pd.Timedelta(days=90):
        return None

    issues = pd.date_range(aqi.index[0].ceil('6h'), latest.floor('6h'), freq='6h')
    frame = preprocess.forecast_features(aqi, issues, archived_weather, archived=True)
    frame['actual'] = aqi.reindex(frame['valid_at']).to_numpy()
    frame = frame.dropna(subset=['actual', *BASELINES.values(), *preprocess.WEATHER_COLUMNS[:3]])
    test_start = (latest - pd.Timedelta(days=EVALUATION_DAYS)).floor('6h')
    validation_start = test_start - pd.Timedelta(days=EVALUATION_DAYS)
    full_horizon = pd.Timedelta(hours=FORECAST_HOURS)

    # Exclude training labels that would not have been available when the next block started.
    selection_train = frame[frame['valid_at'] < validation_start]
    validation = frame[
        (frame['issued_at'] >= validation_start)
        & (frame['issued_at'] + full_horizon < test_start)
    ]
    evaluation = frame[
        (frame['issued_at'] >= test_start)
        & (frame['issued_at'] + full_horizon <= latest)
        & frame['lead_hours'].isin(preprocess.HORIZONS)
    ]
    if len(selection_train) < 5000 or len(validation) < 80 or len(evaluation) < 80:
        return None

    specifications = {
        'Ridge Regression': make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), Ridge(alpha=200)),
        'Random Forest': RandomForestRegressor(
            n_estimators=24, max_depth=9, min_samples_leaf=40, max_features=0.75, random_state=42,
        ),
        'Gradient Boosting': HistGradientBoostingRegressor(
            learning_rate=0.06, max_iter=110, max_leaf_nodes=15, min_samples_leaf=60,
            l2_regularization=5, random_state=42,
        ),
    }
    with threadpool_limits(limits=1):
        # Use two daily training issues to limit fitting time on the Render service.
        candidates = dict.fromkeys(BASELINES) | fit_candidates(
            specifications, selection_train[selection_train['issued_at'].dt.hour % 12 == 0]
        )
        blend_weights = fit_blend(validation, candidates)
        validation_scoring = validation[validation['lead_hours'].isin(preprocess.HORIZONS)]
        validation_mae = {
            name: float(np.abs(predict(validation_scoring, name, estimator) - validation_scoring['actual']).mean())
            for name, estimator in candidates.items()
        }
        blend_validation = blend_predictions(validation_scoring, candidates, blend_weights)
        validation_mae[BLEND] = float(np.abs(blend_validation - validation_scoring['actual']).mean())
        selected = min(validation_mae, key=validation_mae.get)

        evaluation_train = frame[frame['valid_at'] < test_start]
        candidates = dict.fromkeys(BASELINES) | fit_candidates(
            specifications, evaluation_train[evaluation_train['issued_at'].dt.hour % 12 == 0]
        )
        evaluation_predictions = {name: predict(evaluation, name, estimator) for name, estimator in candidates.items()}
        evaluation_predictions[BLEND] = blend_predictions(evaluation, candidates, blend_weights)
        scores = []
        for name, predictions in evaluation_predictions.items():
            errors = predictions - evaluation['actual']
            for horizon in preprocess.HORIZONS:
                horizon_errors = errors[evaluation['lead_hours'] == horizon]
                if horizon_errors.empty:
                    continue
                scores.append({
                    'model_name': name, 'horizon_hours': horizon, 'samples': len(horizon_errors),
                    'mae': float(np.abs(horizon_errors).mean()), 'rmse': float(np.sqrt((horizon_errors**2).mean())),
                    'selected': name == selected,
                })

        serving_specifications = specifications if selected == BLEND else {
            name: estimator for name, estimator in specifications.items() if name == selected
        }
        serving_models = fit_candidates(serving_specifications, frame[frame['issued_at'].dt.hour % 12 == 0])
        estimator = (dict.fromkeys(BASELINES) | serving_models, blend_weights) if selected == BLEND else serving_models.get(selected)
    return selected, estimator, scores, test_start, latest


def cache_openmeteo_forecast(now):
    end = now + timedelta(hours=FORECAST_HOURS)
    aqi = data_fetch.fetch_openmeteo_air_quality(now.date().isoformat(), end.date().isoformat())
    if aqi.empty:
        return
    timestamps = pd.to_datetime(aqi['timestamp'])
    upcoming = timestamps.between(now, end, inclusive='right')
    forecast = aqi.loc[upcoming, ['aqi']].rename(columns={'aqi': 'yhat'})
    forecast['ds'] = timestamps.loc[upcoming]
    db.cache_forecast(forecast.dropna(), 'Open-Meteo')


def live_model_forecast(aqi, issued_at, name, estimator):
    end = issued_at + timedelta(hours=FORECAST_HOURS)
    issue = pd.DatetimeIndex([pd.Timestamp(issued_at).floor('h')])
    start_date = (issued_at - timedelta(days=1)).date().isoformat()
    end_date = end.date().isoformat()
    weather = data_fetch.fetch_openmeteo_weather_runs(start_date, end_date)
    for archived in (True, False):
        if not archived:
            weather = data_fetch.fetch_openmeteo_weather_forecast()
        if weather.empty:
            continue
        features = preprocess.forecast_features(aqi, issue, weather, archived=archived)
        inputs = features[[*BASELINES.values(), *preprocess.WEATHER_COLUMNS[:3]]]
        if inputs.isna().any().any():
            continue
        with threadpool_limits(limits=1):
            values = blend_predictions(features, *estimator) if name == BLEND else predict(features, name, estimator)
        if np.isfinite(values).all():
            return pd.DataFrame({'ds': features['valid_at'], 'yhat': values})

    logger.warning('AQI model is missing required recent AQI or forecast weather for this issue')
    return pd.DataFrame()


def refresh_forecast(force=False):
    """Publish hourly forecasts and periodically rebuild the backtested model."""
    global _last_refresh_attempt
    if not _refresh_lock.acquire(blocking=False):
        return

    try:
        now = datetime.utcnow()
        if monotonic() - _last_refresh_attempt < 60:
            return
        cached = db.get_forecast()
        timestamps = pd.to_datetime(cached['timestamp'])
        remaining = timestamps.between(now, now + timedelta(hours=FORECAST_HOURS), inclusive='right')
        path = MODELS_DIR / MODEL_FILE
        if not force and remaining.sum() >= 66 and (path.exists() or monotonic() - _last_refresh_attempt < 3600):
            return

        _last_refresh_attempt = monotonic()
        retrain = not path.exists() or time() - path.stat().st_mtime > 24 * 3600
        if not remaining.any():
            cache_openmeteo_forecast(now)
        data_fetch.run_full_data_fetch(days=TRAINING_DAYS if retrain else 7)
        aqi = preprocess.hourly_aqi(db.get_all_aqi_for_training(days=TRAINING_DAYS))
        if retrain and not aqi.empty:
            try:
                archive = data_fetch.fetch_openmeteo_weather_runs(
                    aqi.index.min().date().isoformat(), aqi.index.max().date().isoformat(),
                )
                result = train_forecasters(aqi, archive) if not archive.empty else None
                if result:
                    name, estimator, scores, test_start, latest = result
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = path.with_suffix('.tmp')
                    joblib.dump((name, estimator), temporary)
                    db.cache_evaluation(scores, test_start, latest)
                    temporary.replace(path)
            except Exception:
                logger.exception('Could not update the AQI model evaluation')

        if path.exists() and not aqi.empty:
            try:
                name, estimator = joblib.load(path)
                forecast = live_model_forecast(aqi, datetime.utcnow(), name, estimator)
                if not forecast.empty:
                    db.cache_forecast(forecast, name)
                    return
            except Exception:
                logger.exception('Could not serve the local AQI model')
        cache_openmeteo_forecast(datetime.utcnow())
    except Exception:
        logger.exception('Failed to refresh the AQI forecast')
    finally:
        _refresh_lock.release()

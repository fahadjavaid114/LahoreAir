import numpy as np
import pandas as pd

FORECAST_HOURS = 72
HORIZONS = (6, 24, 48, 72)
WEATHER_COLUMNS = (
    'temperature_2m', 'relative_humidity_2m', 'wind_speed_10m',
    'wind_direction_10m', 'precipitation',
)
WEATHER_ARCHIVE_DAYS = (1, 2, 3, 4)
AQI_LAGS = (1, 3, 6, 12, 24, 48, 72, 168)
AQI_WINDOWS = (6, 24, 72, 168)


def hourly_aqi(rows):
    """Build an hourly series without filling targets or borrowing future readings."""
    if rows.empty:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    series = rows.set_index(pd.to_datetime(rows['timestamp']))['aqi'].sort_index()
    return series[~series.index.duplicated(keep='last')].asfreq('h')


def forecast_features(aqi, issues, weather, *, archived):
    """Each row describes an issue time and one future target hour."""
    hours = np.tile(np.arange(1, FORECAST_HOURS + 1), len(issues))
    issue_times = issues.repeat(FORECAST_HOURS)
    target_times = issue_times + pd.to_timedelta(hours, unit='h')
    aqi_inputs = pd.DataFrame(index=issues)
    for lag in AQI_LAGS:
        # Allow one hour for the latest AQI estimate to be available.
        lagged = issues - pd.Timedelta(hours=lag)
        aqi_inputs[f'aqi_lag_{lag}'] = aqi.reindex(lagged).to_numpy()
    for window in AQI_WINDOWS:
        past_mean = aqi.shift(1).rolling(window, min_periods=window * 3 // 4).mean()
        aqi_inputs[f'aqi_mean_{window}'] = past_mean.reindex(issues).to_numpy()

    features = aqi_inputs.reindex(issue_times).reset_index(drop=True)
    features['lead_hours'] = hours
    local_hour = (target_times.hour + 5) % 24
    features['hour_sin'] = np.sin(2 * np.pi * local_hour / 24)
    features['hour_cos'] = np.cos(2 * np.pi * local_hour / 24)

    # Find the last occurrence of the target's local hour before the issue time.
    offset = pd.to_timedelta(24 * (hours // 24 + 1), unit='h')
    previous_same_hour = target_times - offset
    recent_hours = pd.DataFrame({
        day: aqi.reindex(previous_same_hour - pd.Timedelta(days=day)).to_numpy()
        for day in range(7)
    })
    features['seasonal_naive'] = recent_hours[0]
    features['recent_seasonal_mean'] = recent_hours.mean(axis=1).where(recent_hours.count(axis=1) >= 4)

    if archived:
        # These forecasts were initialized at least six hours before the AQI issue time.
        vintage = (hours + 6 + 23) // 24
        for day in WEATHER_ARCHIVE_DAYS:
            mask = vintage == day
            columns = {f'{name}_previous_day{day}': name for name in WEATHER_COLUMNS}
            vintage_weather = weather[list(columns)].rename(columns=columns)
            add_weather(features, mask, target_times[mask], vintage_weather)
    else:
        add_weather(features, slice(None), target_times, weather)

    features['issued_at'] = issue_times
    features['valid_at'] = target_times
    return features


def add_weather(features, rows, target_times, weather):
    wind_degrees = np.deg2rad(weather['wind_direction_10m'])
    wind_speed = weather['wind_speed_10m']
    inputs = weather[['temperature_2m', 'relative_humidity_2m', 'wind_speed_10m']].copy()
    inputs['wind_east'] = -wind_speed * np.sin(wind_degrees)
    inputs['wind_north'] = -wind_speed * np.cos(wind_degrees)
    inputs['wind_mean_12h'] = wind_speed.rolling(12, min_periods=8).mean()
    inputs['rain_24h'] = weather['precipitation'].rolling(24, min_periods=18).sum()
    features.loc[rows, inputs.columns.tolist()] = inputs.reindex(target_times).to_numpy()

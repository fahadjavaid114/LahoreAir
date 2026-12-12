"""
db.py — SQLite caching layer for LahoreAir.
Tables: aqi_measurements, weather_data, forecast_evaluation, aqi_forecasts
"""
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / 'data' / 'lahoreair.db'

def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create tables if they don't exist."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS aqi_measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                pm25 REAL,
                aqi REAL,
                source TEXT,
                city TEXT DEFAULT 'Lahore',
                UNIQUE(timestamp, source)
            );
            CREATE TABLE IF NOT EXISTS weather_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL UNIQUE,
                temperature_2m REAL,
                relative_humidity_2m REAL,
                wind_speed_10m REAL,
                wind_direction_10m REAL,
                precipitation REAL,
                is_forecast INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS forecast_evaluation (
                model_name TEXT NOT NULL,
                horizon_hours INTEGER NOT NULL,
                samples INTEGER NOT NULL,
                mae REAL NOT NULL,
                rmse REAL NOT NULL,
                selected INTEGER NOT NULL,
                evaluation_start TEXT NOT NULL,
                evaluation_end TEXT NOT NULL,
                trained_at TEXT NOT NULL,
                PRIMARY KEY(model_name, horizon_hours)
            );
            CREATE TABLE IF NOT EXISTS aqi_forecasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL UNIQUE,
                yhat REAL,
                yhat_lower REAL,
                yhat_upper REAL,
                model_name TEXT,
                created_at TEXT
            );
        """)
        conn.commit()
        logger.info('Database initialized at %s', DB_PATH)
    finally:
        conn.close()

def cache_aqi(df: pd.DataFrame, source: str = 'openaq'):
    """Insert or replace AQI rows."""
    if df.empty:
        return
    conn = get_connection()
    try:
        for _, row in df.iterrows():
            conn.execute(
                """INSERT OR REPLACE INTO aqi_measurements
                   (timestamp, pm25, aqi, source, city)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    str(row.get('timestamp', row.get('ds', ''))),
                    float(row['pm25']) if pd.notna(row.get('pm25')) else None,
                    float(row['aqi']) if pd.notna(row.get('aqi')) else None,
                    source,
                    row.get('city', 'Lahore'),
                )
            )
        conn.commit()
    finally:
        conn.close()

def cache_weather(df: pd.DataFrame, is_forecast: bool = False):
    """Insert or replace weather rows."""
    if df.empty:
        return
    conn = get_connection()
    try:
        for _, row in df.iterrows():
            conn.execute(
                """INSERT OR REPLACE INTO weather_data
                   (timestamp, temperature_2m, relative_humidity_2m,
                    wind_speed_10m, wind_direction_10m, precipitation, is_forecast)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(row['timestamp']),
                    row.get('temperature_2m'),
                    row.get('relative_humidity_2m'),
                    row.get('wind_speed_10m'),
                    row.get('wind_direction_10m'),
                    row.get('precipitation'),
                    1 if is_forecast else 0,
                )
            )
        conn.commit()
    finally:
        conn.close()

def cache_forecast(df: pd.DataFrame, model_name: str):
    """Store AQI forecast."""
    if df.empty:
        return
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        # Clear old forecasts
        conn.execute('DELETE FROM aqi_forecasts')
        for _, row in df.iterrows():
            conn.execute(
                """INSERT OR REPLACE INTO aqi_forecasts
                   (timestamp, yhat, yhat_lower, yhat_upper, model_name, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    str(row['ds']),
                    float(row['yhat']),
                    float(row['yhat_lower']) if pd.notna(row.get('yhat_lower')) else None,
                    float(row['yhat_upper']) if pd.notna(row.get('yhat_upper')) else None,
                    model_name,
                    now,
                )
            )
        conn.commit()
    finally:
        conn.close()

def cache_evaluation(scores, test_start, latest):
    conn = get_connection()
    try:
        metadata = {
            'evaluation_start': test_start.isoformat(),
            'evaluation_end': latest.isoformat(),
            'trained_at': datetime.utcnow().isoformat(),
        }
        conn.execute('DELETE FROM forecast_evaluation')
        conn.executemany(
            """INSERT INTO forecast_evaluation (
                   model_name, horizon_hours, samples, mae, rmse, selected,
                   evaluation_start, evaluation_end, trained_at
               ) VALUES (
                   :model_name, :horizon_hours, :samples, :mae, :rmse, :selected,
                   :evaluation_start, :evaluation_end, :trained_at
               )""",
            [score | metadata for score in scores],
        )
        conn.commit()
    finally:
        conn.close()

def get_aqi_history(days: int = 7) -> pd.DataFrame:
    now = datetime.utcnow()
    cutoff = (now - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            'SELECT * FROM aqi_measurements WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp',
            conn, params=(cutoff, now.isoformat())
        )
        return df
    finally:
        conn.close()

def get_weather_history(days: int = 7) -> pd.DataFrame:
    now = datetime.utcnow()
    cutoff = (now - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            'SELECT * FROM weather_data WHERE timestamp BETWEEN ? AND ? AND is_forecast=0 ORDER BY timestamp',
            conn, params=(cutoff, now.isoformat())
        )
        return df
    finally:
        conn.close()

def get_forecast() -> pd.DataFrame:
    conn = get_connection()
    try:
        return pd.read_sql_query(
            'SELECT * FROM aqi_forecasts ORDER BY timestamp',
            conn
        )
    finally:
        conn.close()

def get_metrics() -> list:
    conn = get_connection()
    try:
        cursor = conn.execute(
            'SELECT * FROM forecast_evaluation ORDER BY horizon_hours, selected DESC, mae'
        )
        return [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()

def get_all_aqi_for_training(days: int = 90) -> pd.DataFrame:
    now = datetime.utcnow()
    cutoff = (now - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            """SELECT timestamp, aqi, pm25 FROM aqi_measurements
               WHERE source = 'openmeteo' AND timestamp BETWEEN ? AND ?
               ORDER BY timestamp""",
            conn, params=(cutoff, now.isoformat())
        )
        return df
    finally:
        conn.close()

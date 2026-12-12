"""
db.py — SQLite caching layer for LahoreAir.
Tables: aqi_measurements, weather_data, model_metrics, aqi_forecasts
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
            CREATE TABLE IF NOT EXISTS model_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_name TEXT NOT NULL,
                mae REAL,
                rmse REAL,
                trained_at TEXT,
                UNIQUE(model_name)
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
                    float(row.get('yhat_lower', row['yhat'])),
                    float(row.get('yhat_upper', row['yhat'])),
                    model_name,
                    now,
                )
            )
        conn.commit()
    finally:
        conn.close()

def cache_metrics(model_name: str, mae: float, rmse: float):
    conn = get_connection()
    try:
        conn.execute(
            """INSERT OR REPLACE INTO model_metrics (model_name, mae, rmse, trained_at)
               VALUES (?, ?, ?, ?)""",
            (model_name, mae, rmse, datetime.utcnow().isoformat())
        )
        conn.commit()
    finally:
        conn.close()

def get_aqi_history(days: int = 7) -> pd.DataFrame:
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            'SELECT * FROM aqi_measurements WHERE timestamp >= ? ORDER BY timestamp',
            conn, params=(cutoff,)
        )
        return df
    finally:
        conn.close()

def get_weather_history(days: int = 7) -> pd.DataFrame:
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            'SELECT * FROM weather_data WHERE timestamp >= ? AND is_forecast=0 ORDER BY timestamp',
            conn, params=(cutoff,)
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
        cursor = conn.execute('SELECT * FROM model_metrics')
        return [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()

def get_all_aqi_for_training(days: int = 90) -> pd.DataFrame:
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            """SELECT timestamp, aqi, pm25 FROM aqi_measurements
               WHERE timestamp >= ?
               ORDER BY timestamp""",
            conn, params=(cutoff,)
        )
        return df
    finally:
        conn.close()

def get_all_weather_for_training(days: int = 90) -> pd.DataFrame:
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            """SELECT * FROM weather_data
               WHERE timestamp >= ?
               ORDER BY timestamp""",
            conn, params=(cutoff,)
        )
        return df
    finally:
        conn.close()

def get_weather_forecast() -> pd.DataFrame:
    conn = get_connection()
    try:
        return pd.read_sql_query(
            'SELECT * FROM weather_data WHERE is_forecast=1 ORDER BY timestamp',
            conn
        )
    finally:
        conn.close()

def is_data_fresh(table: str, max_age_hours: float = 6.0) -> bool:
    """Check if the most recent row in a table is within max_age_hours."""
    conn = get_connection()
    try:
        cursor = conn.execute(f'SELECT MAX(timestamp) as latest FROM {table}')
        row = cursor.fetchone()
        if not row or not row['latest']:
            return False
        latest = datetime.fromisoformat(str(row['latest']).replace('Z', '+00:00').split('+')[0])
        age_hours = (datetime.utcnow() - latest).total_seconds() / 3600
        return age_hours <= max_age_hours
    except Exception:
        return False
    finally:
        conn.close()

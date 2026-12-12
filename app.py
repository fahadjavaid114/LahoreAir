import streamlit as st
import pandas as pd
import requests
from datetime import datetime

st.set_page_config(
    page_title="LahoreAir — Smog & AQI Forecasting Dashboard",
    page_icon="🌫️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Colors matching US EPA standard
EPA_COLORS = {
    "Good": "#00E400",
    "Moderate": "#FFFF00",
    "Unhealthy for Sensitive Groups": "#FF7E00",
    "Unhealthy": "#FF0000",
    "Very Unhealthy": "#8F3F97",
    "Hazardous": "#7E0023"
}

API_BASE = "http://localhost:8000/api"

st.markdown("""
<style>
    .big-aqi { font-size: 4rem; font-weight: 800; line-height: 1; }
    .badge { padding: 4px 12px; border-radius: 9999px; font-weight: 600; display: inline-block; }
    .stAlert { border-radius: 12px; }
</style>
""", unsafe_allow_html=True)

# Title & Header
st.title("🌫️ LahoreAir — AQI Forecasting Dashboard")
st.caption("Real-time Smog & Air Quality Index Monitoring and 72-Hour Forecasting for Lahore, Punjab, Pakistan")

# Fetch data from backend or direct fallback
@st.cache_data(ttl=300)
def fetch_api_data():
    try:
        curr = requests.get(f"{API_BASE}/current", timeout=5).json()
        hist = requests.get(f"{API_BASE}/history?days=7", timeout=5).json()
        fore = requests.get(f"{API_BASE}/forecast?hours=72", timeout=5).json()
        metr = requests.get(f"{API_BASE}/metrics", timeout=5).json()
        return curr, hist, fore, metr, None
    except Exception as e:
        return None, None, None, None, str(e)

current, history, forecast, metrics, err = fetch_api_data()

if err:
    st.warning(f"Note: Backend API is not currently active on {API_BASE} ({err}). Showing offline status.")
else:
    # Alert banner if AQI > 150
    if current and current.get("aqi") and current["aqi"] > 150:
        st.error(f"🚨 **SMOG ALERT — {current.get('category', 'Unhealthy')} Air Quality ({int(current['aqi'])} AQI)**\n\n{current.get('health_recommendation')}")
    elif current and current.get("aqi") and current["aqi"] > 100:
        st.warning(f"⚠️ **AIR QUALITY WARNING — {current.get('category')} ({int(current['aqi'])} AQI)**\n\n{current.get('health_recommendation')}")

    col1, col2, col3, col4 = st.columns([1.5, 1, 1, 1])

    with col1:
        st.subheader("Current AQI")
        aqi_val = current.get("aqi", 0)
        color = current.get("color", "#FF7E00")
        cat = current.get("category", "Moderate")
        st.markdown(f"<div class='big-aqi' style='color:{color};'>{int(aqi_val) if aqi_val else '--'}</div>", unsafe_allow_html=True)
        st.markdown(f"<span class='badge' style='background:{color}33; color:{color}; border: 1px solid {color};'>{cat}</span>", unsafe_allow_html=True)
        st.write(f"**PM2.5:** {current.get('pm25', '--')} μg/m³")
        st.caption(f"Last updated: {current.get('last_updated', 'Just now')}")

    with col2:
        st.subheader("Temperature")
        st.metric("Temp", f"{current.get('temperature', '--')} °C")

    with col3:
        st.subheader("Humidity")
        st.metric("Humidity", f"{current.get('humidity', '--')} %")

    with col4:
        st.subheader("Wind Speed")
        st.metric("Wind", f"{current.get('wind_speed', '--')} km/h")

    st.markdown("---")

    # History Chart
    if history:
        st.subheader("📈 7-Day Historical AQI Trend")
        df_hist = pd.DataFrame(history)
        if "timestamp" in df_hist.columns and "aqi" in df_hist.columns:
            df_hist["timestamp"] = pd.to_datetime(df_hist["timestamp"])
            st.line_chart(df_hist.set_index("timestamp")[["aqi"]])

    # Forecast Chart
    if forecast:
        st.subheader("72-hour AQI forecast")
        df_fore = pd.DataFrame(forecast)
        if "timestamp" in df_fore.columns and "yhat" in df_fore.columns:
            df_fore["timestamp"] = pd.to_datetime(df_fore["timestamp"])
            st.caption(f"Source: {forecast[0].get('model_name', 'LahoreAir')}")
            forecasts = df_fore.set_index("timestamp")[["yhat", "yhat_lower", "yhat_upper"]]
            st.line_chart(forecasts.dropna(axis="columns", how="all"))

    # Model Evaluation Metrics
    if metrics:
        st.subheader("Forecast accuracy")
        df_metr = pd.DataFrame(metrics)
        columns = ["model_name", "horizon_hours", "samples", "mae", "rmse"]
        st.dataframe(df_metr[[column for column in columns if column in df_metr]], hide_index=True)

st.sidebar.title("About LahoreAir")
st.sidebar.info("""
**LahoreAir** monitors and forecasts Air Quality Index (AQI) for Lahore and the Punjab region.

- **Data Sources:** Open-Meteo Air Quality & Weather APIs, OpenAQ, WAQI
- **Forecasts:** Regression models and a forecast blend compared with simple AQI baselines
- **Stack:** FastAPI, React (Vite) + Tailwind CSS, Streamlit
""")

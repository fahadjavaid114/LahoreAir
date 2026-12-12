# 🌫️ LahoreAir — AQI Forecasting Dashboard

**[Open the live dashboard](https://lahoreair-frontend.onrender.com)**

**Real-time Air Quality Index (AQI) monitoring and 72-hour forecasting for Punjab, Pakistan (Lahore)**

[![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react)](https://react.dev)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-3.4-38B2AC?logo=tailwind-css)](https://tailwindcss.com)

---

## 📌 Problem Statement

Lahore, Pakistan consistently ranks among the world's most polluted cities, with air quality plummeting during the winter smog season (October–January) due to crop burning, vehicle emissions, brick kilns, and low wind conditions. This project provides a data-driven, publicly accessible dashboard that:

1. **Ingests historical air-quality estimates** from Open-Meteo, with optional OpenAQ and WAQI data
2. **Backtests hourly forecasts** from statistical and machine-learning models against simple AQI baselines
3. **Displays a live, interactive dashboard** with color-coded AQI levels, smog alerts, and health recommendations
4. **Forecasts the next 24–72 hours** of AQI to help residents make informed outdoor activity decisions

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        LahoreAir                                 │
│                                                                   │
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────────────┐ │
│  │ Data Sources│───▶│  FastAPI     │◀──▶│    React Frontend   │ │
│  │             │    │  Backend     │    │    (Vite + Tailwind) │ │
│  │ Open-Meteo  │    │  (Python)    │    │                     │ │
│  │ OpenAQ      │    │  ┌─────────┐ │    │  ┌────────────────┐ │ │
│  │ WAQI        │    │  │ SQLite  │ │    │  │  AQI Dashboard │ │ │
│  └─────────────┘    │  │  Cache  │ │    │  │  Charts        │ │ │
│                     │  └─────────┘ │    │  │  Alerts        │ │ │
│                     │  ┌─────────┐ │    │  └────────────────┘ │ │
│                     │  │ AQI     │ │    └─────────────────────┘ │
│                     │  │ models  │ │                             │
│                     │  └─────────┘ │                             │
│                     └──────────────┘                             │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔬 Model Approach

### Data Pipeline
- **AQI data**: LahoreAir uses up to 400 days of hourly Open-Meteo PM2.5 estimates. It converts them to AQI points for a consistent target across training and evaluation. Scores measure agreement with these estimates. A separate evaluation against ground monitoring stations would establish local measurement accuracy.
- **Weather data**: Open-Meteo supplies archived NOAA GFS forecasts for training and evaluation, and the latest GFS forecasts for live predictions. During backtesting, LahoreAir uses archived runs initialized at least six hours before each AQI forecast issue time.
- **Fallback**: Open-Meteo supplies the 72-hour air-quality forecast when the local model or its required inputs are unavailable. WAQI can supply current readings when configured.
- **Caching**: AQI, weather, and model results are stored in SQLite (`backend/data/lahoreair.db`). The backend prepares the forecast at startup and refreshes it in the background when fewer than 66 future hourly points remain. The dashboard checks again automatically if the forecast is temporarily unavailable.

### Feature Engineering
| Feature | Description |
|---|---|
| Recent AQI | Lags and rolling averages through the hour before the forecast issue |
| Daily AQI pattern | Most recent estimate at the target's local hour and its recent seven-day mean |
| Lead time and local hour | Forecast step from 1 to 72 and the target hour in Lahore |
| Forecast weather | Temperature, humidity, wind speed and components, recent wind, and accumulated rain |

### Models

Ridge Regression, Random Forest, and Gradient Boosting predict the difference from a recent AQI average for the same local hour. The forecast blend combines those predictions and simple baselines using lead-time weights learned on a chronological validation block.

The validation block selects the method. A later evaluation block scores all methods against persistence, the last available estimate for the same local hour, and the recent average for that hour. The backtest only includes issue dates with a 72-hour target window. The dashboard reports errors at 6, 24, 48, and 72 hours. The chosen method is then fitted on the latest available history for live forecasts.

### AQI Scale (US EPA Standard)
| AQI | Category | Color | Health Impact |
|---|---|---|---|
| 0–50 | Good | 🟢 Green | Minimal impact |
| 51–100 | Moderate | 🟡 Yellow | Acceptable |
| 101–150 | Unhealthy for Sensitive Groups | 🟠 Orange | Sensitive groups affected |
| 151–200 | Unhealthy | 🔴 Red | Everyone affected |
| 201–300 | Very Unhealthy | 🟣 Purple | Health alert |
| 301–500 | Hazardous | 🟤 Maroon | Emergency conditions |

---

## 🚀 Using LahoreAir

### Method 1 — Open the live app

Open the [LahoreAir dashboard](https://lahoreair-frontend.onrender.com) in your browser. Render hosts the dashboard and its [FastAPI backend](https://lahoreair-backend.onrender.com/docs). No local setup is required.

### Method 2 — Run locally with Python and Node.js

Prerequisites

- Python 3.11+
- Node.js 18+
- pip and npm

**Backend:**
```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment variables (optional)
copy .env.example .env
# Edit .env and add your WAQI_TOKEN if you have one

# Start the API server
uvicorn app.main:app --reload --port 8000
```

The backend will automatically:
1. Initialize the SQLite database
2. Fetch historical AQI estimates and archived weather forecasts from Open-Meteo
3. Compare the forecasting methods and prepare the selected method in the background
4. Start serving the API at `http://localhost:8000`

**Frontend:**
```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Open `http://localhost:5173` in your browser.

---

### Method 3 — Run locally with Docker Compose

Install Docker with the Compose plugin, then run these commands from the repository root.

```bash
# Copy env file
copy .env.example .env
# Edit .env if needed

# Start everything
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/current` | Current AQI, weather, category, recommendation |
| GET | `/api/history?days=7` | Historical AQI + weather (max 30 days) |
| GET | `/api/forecast?hours=72` | Hourly AQI predictions with the serving method |
| GET | `/api/metrics` | MAE, RMSE, sample count, and evaluation dates by method and lead time |
| GET | `/api/refresh` | Request a background data and forecast refresh |

### Example: `/api/current`
```json
{
  "aqi": 187,
  "pm25": 72.4,
  "category": "Unhealthy",
  "color": "#FF0000",
  "health_recommendation": "Everyone may experience health effects. Avoid prolonged outdoor exertion. Wear a mask outdoors.",
  "temperature": 22.3,
  "humidity": 68,
  "wind_speed": 8.2,
  "wind_direction": 245,
  "last_updated": "2024-01-15T08:00:00",
  "city": "Lahore",
  "country": "Pakistan"
}
```

### Example: `/api/forecast?hours=24`
```json
[
  {
    "timestamp": "2024-01-15T09:00:00",
    "yhat": 195.2,
    "yhat_lower": null,
    "yhat_upper": null,
    "model_name": "Forecast Blend",
    "category": "Unhealthy",
    "color": "#FF0000"
  },
  ...
]
```

---

## 📁 Project Structure

```
LahoreAir/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py          # FastAPI app, CORS, lifespan startup
│   │   ├── data_fetch.py    # Open-Meteo, OpenAQ, WAQI API calls
│   │   ├── preprocess.py    # Data cleaning, merging, feature engineering
│   │   ├── model.py         # Backtesting, model selection, and hourly inference
│   │   ├── routes.py        # /api/* endpoints
│   │   └── db.py            # SQLite caching layer
│   ├── data/                # SQLite DB + CSV cache (gitignored)
│   ├── models/              # Saved model files (gitignored)
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AQIBadge.jsx
│   │   │   ├── AlertBanner.jsx
│   │   │   ├── CurrentAQICard.jsx
│   │   │   ├── WeatherCard.jsx
│   │   │   ├── HistoryChart.jsx
│   │   │   ├── ForecastChart.jsx
│   │   │   └── MetricsCard.jsx
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── main.jsx
│   │   └── index.css
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   ├── vite.config.js
│   └── tailwind.config.js
├── notebooks/
│   └── model_exploration.ipynb
├── docker-compose.yml
├── .gitignore
├── .env.example
└── README.md
```

---

## 🌐 Data Sources

| Source | Usage | API Key Required |
|---|---|---|
| [Open-Meteo Air Quality](https://open-meteo.com/en/docs/air-quality-api) | Primary AQI (PM2.5) source — historical + forecast | ❌ No |
| [Open-Meteo Weather](https://open-meteo.com/en/docs) | Historical + forecast weather | ❌ No |
| [OpenAQ v3](https://docs.openaq.org) | Cross-validation AQI data | Optional (free) |
| [WAQI (aqicn.org)](https://aqicn.org/api/) | Current AQI fallback | ✅ Free at aqicn.org/data-platform/token/ |

---

## 🔧 Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
# Optional: WAQI API token for real-time current AQI
WAQI_TOKEN=your_token_here

# Optional: OpenAQ API key for higher rate limits  
OPENAQ_API_KEY=your_key_here

# Log level
LAHOREAIR_LOG_LEVEL=INFO
```

The app works without any API keys — Open-Meteo requires no authentication and provides all historical AQI and weather data needed for training and forecasting.

---

## 📊 Model Performance

The dashboard reports MAE and RMSE in AQI points, with the sample count and dates for each forecast horizon. Compare methods at the same horizon. The forecast chart identifies the model or data source currently serving predictions.

The forecast blend was selected in both of these backtests. Each 72-hour comparison used 73 forecast issue times.

| Evaluation period | Blend MAE | Blend RMSE | Best simple baseline MAE |
|---|---:|---:|---:|
| Nov 21–Dec 12, 2026 | 33.47 | 42.94 | 47.60 |
| Feb 22–Mar 15, 2026 | 20.57 | 25.93 | 25.13 |

Run the same evaluation locally in [the model exploration notebook](notebooks/model_exploration.ipynb).

---

## 🚢 Deployment

### Render (Backend)
1. Create a new Web Service on [render.com](https://render.com)
2. Connect your GitHub repo, set root to `backend/`
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables in Render dashboard

### Vercel/Netlify (Frontend)
1. Set root to `frontend/`
2. Build command: `npm run build`
3. Set `VITE_API_URL` to your Render backend URL

---

## 🤝 Contributing

PRs welcome! Areas for improvement:
- Add more Punjab cities (Faisalabad, Multan, Rawalpindi)
- Implement LSTM/GRU model for comparison
- Add SMS/email alerts for hazardous AQI
- Add satellite imagery overlay

---

## 📄 License

MIT License — see [LICENSE](LICENSE)

---

*Built with ❤️ for the people of Punjab. Breathe easy.*

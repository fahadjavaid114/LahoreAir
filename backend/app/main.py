from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
import threading
from . import db, data_fetch, model as ml_model
from .routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # On startup: init DB, then in a background thread: fetch data + train model if stale
    db.init_db()
    def startup_tasks():
        try:
            if not db.is_data_fresh('aqi_measurements', max_age_hours=12):
                data_fetch.run_full_data_fetch()
            if ml_model.is_model_stale(max_age_hours=24):
                ml_model.get_cached_forecast_or_retrain()
        except Exception as e:
            logging.error('Startup task failed: %s', e)
    t = threading.Thread(target=startup_tasks, daemon=True)
    t.start()
    yield

app = FastAPI(
    title='LahoreAir API',
    description='AQI Forecasting Dashboard for Punjab, Pakistan',
    version='1.0.0',
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173', 'http://localhost:3000', '*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(router, prefix='/api')

@app.get('/')
async def root():
    return {'message': 'LahoreAir API is running. Visit /docs for API documentation.'}

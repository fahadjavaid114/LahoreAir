from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import threading
from . import db, model as ml_model
from .routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    threading.Thread(target=ml_model.refresh_forecast, daemon=True).start()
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

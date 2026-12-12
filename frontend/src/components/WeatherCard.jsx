import React from 'react';
import { Thermometer, Droplets, Wind, Compass } from 'lucide-react';

const getWindDirection = (degrees) => {
  if (degrees === null || degrees === undefined) return 'Unknown';
  const val = Math.floor((degrees / 22.5) + 0.5);
  const arr = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
  return arr[(val % 16)];
};

const WeatherCard = ({ weather }) => {
  if (!weather) return <div className="card h-full flex items-center justify-center">Loading Weather...</div>;

  const { temperature, humidity, wind_speed, wind_direction } = weather;

  return (
    <div className="card h-full flex flex-col">
      <h3 className="text-lg font-semibold text-gray-300 mb-6 flex items-center gap-2">
        Current Weather
      </h3>

      <div className="grid grid-cols-2 gap-4 flex-1">
        <div className="bg-smog-900/50 p-4 rounded-xl flex flex-col items-center justify-center border border-smog-700/50">
          <Thermometer className="w-8 h-8 text-orange-400 mb-2" />
          <div className="text-2xl font-bold text-gray-100">{Number.isFinite(temperature) ? `${Math.round(temperature)}°C` : '--'}</div>
          <div className="text-xs text-gray-500 mt-1">Temperature</div>
        </div>

        <div className="bg-smog-900/50 p-4 rounded-xl flex flex-col items-center justify-center border border-smog-700/50">
          <Droplets className="w-8 h-8 text-blue-400 mb-2" />
          <div className="text-2xl font-bold text-gray-100">{Number.isFinite(humidity) ? `${Math.round(humidity)}%` : '--'}</div>
          <div className="text-xs text-gray-500 mt-1">Humidity</div>
        </div>

        <div className="bg-smog-900/50 p-4 rounded-xl flex flex-col items-center justify-center border border-smog-700/50">
          <Wind className="w-8 h-8 text-teal-400 mb-2" />
          <div className="text-2xl font-bold text-gray-100">{Number.isFinite(wind_speed) ? `${Math.round(wind_speed)} km/h` : '--'}</div>
          <div className="text-xs text-gray-500 mt-1">Wind Speed</div>
        </div>

        <div className="bg-smog-900/50 p-4 rounded-xl flex flex-col items-center justify-center border border-smog-700/50">
          <Compass className="w-8 h-8 text-purple-400 mb-2" />
          <div className="text-2xl font-bold text-gray-100">{Number.isFinite(wind_direction) ? getWindDirection(wind_direction) : '--'}</div>
          <div className="text-xs text-gray-500 mt-1">Wind Direction</div>
        </div>
      </div>

      <div className="mt-4 pt-4 border-t border-smog-700 text-xs text-gray-500 text-center">
        Weather data from Open-Meteo
      </div>
    </div>
  );
};

export default WeatherCard;

import React from 'react';
import { MapPin, Activity } from 'lucide-react';
import { getAQIInfo } from '../api';
import AQIBadge from './AQIBadge';

const CurrentAQICard = ({ data }) => {
  if (!data) return <div className="card h-full flex items-center justify-center">Loading...</div>;

  const { aqi, pm25, last_updated, health_recommendation } = data;
  const { color } = getAQIInfo(aqi);

  // SVG Arc Calculation
  const radius = 80;
  const stroke = 12;
  const normalizedRadius = radius - stroke * 2;
  const circumference = normalizedRadius * 2 * Math.PI;
  // Map 0-500 to a partial arc (e.g., 270 degrees)
  const aqiPercentage = Math.min(Math.max(aqi / 500, 0), 1);
  const strokeDashoffset = circumference - aqiPercentage * circumference;

  return (
    <div className="card h-full flex flex-col justify-between bg-gradient-to-br from-smog-800 to-smog-900 border-smog-700 shadow-xl relative overflow-hidden">
      {/* Decorative gradient blur in background */}
      <div
        className="absolute top-0 right-0 w-64 h-64 rounded-full blur-3xl opacity-20 transform translate-x-1/3 -translate-y-1/3"
        style={{ backgroundColor: color }}
      ></div>

      <div className="relative z-10 flex justify-between items-start mb-4">
        <div className="flex items-center text-gray-300 gap-2">
          <MapPin className="w-5 h-5 text-gray-400" />
          <h2 className="text-xl font-semibold tracking-wide">Lahore, Punjab</h2>
        </div>
        <div className="text-sm text-gray-500 font-medium">
          Updated: {last_updated ? new Date(last_updated).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'Unknown'}
        </div>
      </div>

      <div className="relative z-10 flex flex-col items-center justify-center flex-1 my-6">
        <AQIBadge aqi={aqi} />
        <div
          className="text-9xl font-black mt-4 mb-2 tracking-tighter drop-shadow-md"
          style={{ color: color, textShadow: `0 0 20px ${color}40` }}
        >
          {Math.round(aqi)}
        </div>
        <div className="text-gray-400 font-medium text-lg flex items-center gap-2">
          <Activity className="w-5 h-5" />
          PM2.5: <span className="text-gray-200 font-bold">{pm25 ? pm25.toFixed(1) : '--'} μg/m³</span>
        </div>
      </div>

      <div className="relative z-10 mt-auto bg-smog-800/50 rounded-xl p-4 border border-smog-700/50 backdrop-blur-sm">
        <p className="text-gray-300 text-sm leading-relaxed">
          <span className="font-bold text-gray-200 mr-2">Health Advice:</span>
          {health_recommendation || "Data unavailable"}
        </p>
      </div>
    </div>
  );
};

export default CurrentAQICard;

import React from 'react';
import { AlertTriangle, Info } from 'lucide-react';
import { getAQIInfo } from '../api';

const AlertBanner = ({ aqi, recommendation }) => {
  if (aqi === null || aqi === undefined || aqi <= 100) return null;

  const { color, bgColor } = getAQIInfo(aqi);

  return (
    <div
      className="w-full flex items-center justify-between p-4 mb-6 rounded-lg shadow-md border"
      style={{
        backgroundColor: bgColor,
        borderColor: `${color}80`,
      }}
    >
      <div className="flex items-center gap-4">
        <div className="p-2 rounded-full" style={{ backgroundColor: `${color}30` }}>
          <AlertTriangle
            className="w-6 h-6 animate-pulse"
            style={{ color: color }}
          />
        </div>
        <div>
          <h3 className="font-bold text-lg" style={{ color: color }}>
            Air Quality Alert (AQI: {Math.round(aqi)})
          </h3>
          <p className="text-sm mt-1 text-gray-200">
            {recommendation || "Take precautions when outdoors."}
          </p>
        </div>
      </div>
      <div>
        <Info className="w-5 h-5 text-gray-400" />
      </div>
    </div>
  );
};

export default AlertBanner;
